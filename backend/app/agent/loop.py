"""Agent tool-calling loop.

Owned by Agent 2 (Agent & MCP). This is a stub with the interface contract.
"""

from __future__ import annotations

from app.contracts import AgentResponse, ChatMessage


async def run_agent(message: str, history: list[ChatMessage]) -> AgentResponse:
    """Run the agent loop: route the message, call tools/RAG, produce a final answer.

    The loop:
    1. Send the user message, conversation history, and tool declarations to the LLM.
    2. If the LLM returns a function call, execute it (search_documents, or MCP tool).
    3. Return the tool result to the LLM.
    4. Repeat up to MAX_AGENT_STEPS times.
    5. Produce the final answer with sources, tool call records, and a decision trace.

    Args:
        message: The user's current message.
        history: Previous conversation turns.

    Returns:
        AgentResponse with answer, route, sources, tool_calls, and trace.
    """
    raise NotImplementedError("Stub — Agent 2 will implement this.")
