"""Agent tool-calling loop.

Owned by Agent 2 (Agent & MCP).
Implements the 4-step hand-written tool calling decision loop using Google Gemini
or an injected/mock LLM client. Discovers tools dynamically from MCP server
plus local search_documents.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Callable

from google import genai
from google.genai import types

from app.agent.prompts import AGENT_SYSTEM_PROMPT
from app.config import settings
from app.contracts import (
    AgentResponse,
    ChatMessage,
    RetrievedChunk,
    SourceRef,
    ToolCallRecord,
    TraceStep,
)
from app.llm_retry import LLMUnavailableError, call_with_retry_and_fallback
from app.mcp_client import client as mcp_client

logger = logging.getLogger(__name__)

# Search documents function provider (allows mocking or injecting real RAG)
_search_documents_fn: Callable[[str, int], Any] | None = None


def set_search_documents_provider(fn: Callable[[str, int], Any] | None) -> None:
    """Override or register search_documents provider."""
    global _search_documents_fn
    _search_documents_fn = fn


async def _execute_search_documents(query: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Execute search_documents via registered provider or RAG retrieve_chunks."""
    global _search_documents_fn
    if _search_documents_fn is not None:
        res = _search_documents_fn(query, top_k)
        if asyncio.iscoroutine(res):
            return await res
        return res

    from app.rag.retrieve import retrieve_chunks
    return await retrieve_chunks(query, top_k=top_k)


def _convert_schema_to_gemini(schema: dict[str, Any]) -> dict[str, Any]:
    """Clean and transform JSON Schema into format accepted by Google Gemini types.Schema."""
    if not isinstance(schema, dict):
        return {"type": "OBJECT"}

    schema_type = schema.get("type", "object")
    if isinstance(schema_type, list):
        schema_type = [t for t in schema_type if t != "null"][0] if schema_type else "string"

    type_map = {
        "string": "STRING",
        "integer": "INTEGER",
        "number": "NUMBER",
        "boolean": "BOOLEAN",
        "array": "ARRAY",
        "object": "OBJECT",
    }
    gemini_type = type_map.get(str(schema_type).lower(), "OBJECT")

    result: dict[str, Any] = {"type": gemini_type}
    if "description" in schema:
        result["description"] = schema["description"]

    if gemini_type == "OBJECT":
        props = schema.get("properties", {})
        if props:
            result["properties"] = {
                k: _convert_schema_to_gemini(v) for k, v in props.items()
            }
        req = schema.get("required")
        if req and isinstance(req, list):
            result["required"] = req

    elif gemini_type == "ARRAY":
        items = schema.get("items", {})
        if items:
            result["items"] = _convert_schema_to_gemini(items)

    return result


async def _build_tool_declarations() -> list[types.Tool]:
    """Dynamically build Gemini function declarations from MCP tools + search_documents."""
    mcp_tools = await mcp_client.list_tools()

    func_declarations: list[types.FunctionDeclaration] = []

    # 1. Local search_documents tool
    search_doc_fd = types.FunctionDeclaration(
        name="search_documents",
        description="Search through the uploaded documents (e.g. company HR policy, handbooks) to retrieve relevant excerpts.",
        parameters={
            "type": "OBJECT",
            "properties": {
                "query": {
                    "type": "STRING",
                    "description": "The search query or keywords to look up in the documents.",
                }
            },
            "required": ["query"],
        },
    )
    func_declarations.append(search_doc_fd)

    # 2. Tools from MCP Server
    for t in mcp_tools:
        gemini_schema = _convert_schema_to_gemini(t.parameters)
        fd = types.FunctionDeclaration(
            name=t.name,
            description=t.description,
            parameters=gemini_schema,
        )
        func_declarations.append(fd)

    return [types.Tool(function_declarations=func_declarations)]


async def run_agent(
    message: str,
    history: list[ChatMessage] | None = None,
    llm_client: Any = None,
) -> AgentResponse:
    """Run the hand-written agent loop (maximum 4 steps).

    Args:
        message: The user's input message.
        history: Previous conversation turns.
        llm_client: Optional mock or custom LLM client for testing.

    Returns:
        AgentResponse with answer, route, sources, tool_calls, and trace.
    """
    if history is None:
        history = []

    max_steps = settings.MAX_AGENT_STEPS  # Default 4
    tool_calls: list[ToolCallRecord] = []
    trace: list[TraceStep] = []
    sources: list[SourceRef] = []
    route = "direct"
    step_num = 1

    # Client setup
    client = llm_client
    if client is None:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)

    # Dynamically discover tools from MCP and build declarations
    tools = await _build_tool_declarations()

    # Build conversation contents for Gemini
    contents: list[types.Content] = []
    for turn in history:
        gemini_role = "user" if turn.role == "user" else "model"
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part.from_text(text=turn.content)],
            )
        )

    # Append current user message
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message)],
        )
    )

    config = types.GenerateContentConfig(
        system_instruction=AGENT_SYSTEM_PROMPT,
        tools=tools,
        temperature=0.0,
    )

    final_answer = ""
    fallback_used = False

    while step_num <= max_steps:
        # Step execution with retry, backoff, and fallback
        async def _call_model(model_name: str) -> Any:
            gen_fn = client.models.generate_content
            if asyncio.iscoroutinefunction(gen_fn):
                return await asyncio.wait_for(
                    gen_fn(
                        model=model_name,
                        contents=contents,
                        config=config,
                    ),
                    timeout=settings.LLM_TIMEOUT,
                )
            else:
                return await asyncio.wait_for(
                    asyncio.to_thread(
                        gen_fn,
                        model=model_name,
                        contents=contents,
                        config=config,
                    ),
                    timeout=settings.LLM_TIMEOUT,
                )

        def _on_fallback():
            nonlocal fallback_used
            if not fallback_used:
                fallback_used = True
                trace.append(
                    TraceStep(
                        step=step_num,
                        decision="primary model unavailable, used fallback",
                    )
                )

        try:
            response = await call_with_retry_and_fallback(
                execute_fn=_call_model,
                primary_model=settings.LLM_MODEL,
                fallback_model=settings.LLM_FALLBACK_MODEL,
                on_fallback_used=_on_fallback,
            )
        except Exception as e:
            logger.error("LLM call failed at step %d: %s", step_num, e)
            trace.append(
                TraceStep(
                    step=step_num,
                    decision=f"LLM call failed: {e}.",
                )
            )
            # Re-raise so the API layer returns 503 instead of a 200 apology
            raise LLMUnavailableError(str(e)) from e

        # Inspect response for function calls
        function_calls = response.function_calls if hasattr(response, "function_calls") else None
        candidate = response.candidates[0] if (response.candidates and len(response.candidates) > 0) else None

        # Add model response content to history
        if candidate and candidate.content:
            contents.append(candidate.content)

        if not function_calls:
            # LLM returned text; loop finishes
            text = response.text if hasattr(response, "text") and response.text else ""
            final_answer = text.strip()
            trace.append(
                TraceStep(
                    step=step_num,
                    decision=f"Direct response generated without further tool calls.",
                )
            )
            break

        # Process function call(s)
        call_responses: list[types.Part] = []
        for fc in function_calls:
            fn_name = fc.name
            fn_args = fc.args if isinstance(fc.args, dict) else {}

            decision_msg = f"Model chose tool '{fn_name}' with args {json.dumps(fn_args)}."
            trace.append(TraceStep(step=step_num, decision=decision_msg))

            tool_status = "success"
            tool_result: Any = None

            if fn_name == "search_documents":
                route = "rag"
                query = fn_args.get("query", message)
                try:
                    chunks = await _execute_search_documents(query=query, top_k=settings.TOP_K)
                    tool_result = [c.model_dump() for c in chunks]
                    # Populate sources
                    for c in chunks:
                        snippet = c.text[:150] + "..." if len(c.text) > 150 else c.text
                        sources.append(
                            SourceRef(
                                document=c.document_name,
                                page=c.page,
                                snippet=snippet,
                                score=c.score,
                            )
                        )
                except Exception as ex:
                    logger.exception("search_documents failed for query %r", query)
                    tool_status = "error"
                    tool_result = {"error": f"Failed to search documents: {ex}"}

            elif fn_name in ("get_current_datetime", "create_task"):
                route = "tool"
                try:
                    tool_result = await mcp_client.call_tool(fn_name, fn_args)
                except Exception as ex:
                    tool_status = "error"
                    tool_result = {"error": str(ex)}
            else:
                tool_status = "error"
                tool_result = {"error": f"Unknown tool: {fn_name}"}

            tool_calls.append(
                ToolCallRecord(
                    name=fn_name,
                    arguments=fn_args,
                    result=tool_result,
                    status=tool_status,
                )
            )

            # Format tool response part for next LLM turn
            resp_payload = tool_result if isinstance(tool_result, dict) else {"result": tool_result}
            call_responses.append(
                types.Part.from_function_response(
                    name=fn_name,
                    response=resp_payload,
                )
            )

        # Feed tool result(s) back to the LLM
        contents.append(
            types.Content(
                role="user",
                parts=call_responses,
            )
        )

        step_num += 1

    # Check if step cap exceeded
    if step_num > max_steps and not final_answer:
        trace.append(
            TraceStep(
                step=step_num,
                decision=f"Reached maximum step limit ({max_steps}). Halting loop safely.",
            )
        )
        final_answer = "I reached the maximum step limit while processing your request. Please try a simpler request."

    # Safety check: Never state a task was created unless tool result succeeded
    task_created_claimed = any(
        kw in final_answer.lower()
        for kw in ["created task", "task has been created", "created a task", "i have created the task", "task '"]
    )
    task_tool_succeeded = any(
        tc.name == "create_task" and tc.status == "success" for tc in tool_calls
    )
    if task_created_claimed and not task_tool_succeeded:
        final_answer = "I could not create the task because the task creation tool did not complete successfully."

    # Clear sources if the answer states the information was not found in the documents
    lower_ans = final_answer.lower()
    if any(
        phrase in lower_ans
        for phrase in [
            "could not find this in the uploaded documents",
            "no mention of",
            "does not mention",
            "not mentioned in the",
            "does not contain",
        ]
    ):
        sources = []
    elif sources:
        # Deduplicate sources by (document, page), keeping highest score per page
        deduped_sources: dict[tuple[str, int], SourceRef] = {}
        for src in sources:
            key = (src.document, src.page)
            existing = deduped_sources.get(key)
            if existing is None or src.score > existing.score:
                deduped_sources[key] = src
        sources = list(deduped_sources.values())

    return AgentResponse(
        answer=final_answer,
        route=route,
        sources=sources,
        tool_calls=tool_calls,
        trace=trace,
    )
