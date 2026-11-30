"""Chat endpoint — sends a message to the AI agent."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.agent.loop import run_agent
from app.contracts import AgentResponse, ChatRequest

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=AgentResponse)
async def chat(request: ChatRequest) -> AgentResponse:
    """Process a user message through the agent loop.

    The agent decides whether to search documents (RAG), call MCP tools,
    or answer directly, running up to MAX_AGENT_STEPS.
    Returns 503 if MCP or dependencies are unavailable.
    """
    try:
        return await run_agent(message=request.message, history=request.history)
    except RuntimeError as e:
        if "MCP server unavailable" in str(e):
            raise HTTPException(
                status_code=503,
                detail={"code": 503, "message": f"MCP server unavailable: {e}"},
            )
        raise
    except Exception as e:
        raise
