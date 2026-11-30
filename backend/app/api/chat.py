"""Chat endpoint — sends a message to the AI agent."""

from __future__ import annotations

import asyncio
from fastapi import APIRouter, HTTPException

from app.agent.loop import run_agent
from app.contracts import AgentResponse, ChatRequest
from app.llm_retry import LLMUnavailableError

router = APIRouter(tags=["chat"])

# Maximum total time limit per request to prevent hanging phone connections
TOTAL_CHAT_TIMEOUT = 60.0


@router.post("/chat", response_model=AgentResponse)
async def chat(request: ChatRequest) -> AgentResponse:
    """Process a user message through the agent loop.

    The agent decides whether to search documents (RAG), call MCP tools,
    or answer directly, running up to MAX_AGENT_STEPS.
    Returns 503 with a clean JSON error if MCP or LLM is unavailable or timed out.
    """
    try:
        return await asyncio.wait_for(
            run_agent(message=request.message, history=request.history),
            timeout=TOTAL_CHAT_TIMEOUT,
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=503,
            detail={"code": 503, "message": "The assistant took too long to respond. Please try again."},
        )
    except (LLMUnavailableError, RuntimeError) as e:
        err_msg = str(e)
        if "MCP server unavailable" in err_msg:
            raise HTTPException(
                status_code=503,
                detail={"code": 503, "message": f"MCP tool server is currently unavailable: {err_msg}"},
            )
        raise HTTPException(
            status_code=503,
            detail={"code": 503, "message": "The AI service is temporarily unavailable. Please try again shortly."},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail={"code": 503, "message": f"An error occurred while processing your request: {e}"},
        )
