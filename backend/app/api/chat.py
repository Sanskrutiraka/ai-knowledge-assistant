"""Chat endpoint — sends a message to the AI agent (stub implementation)."""

from __future__ import annotations

from fastapi import APIRouter

from app.contracts import (
    AgentResponse,
    ChatRequest,
    SourceRef,
    ToolCallRecord,
    TraceStep,
)

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=AgentResponse)
async def chat(request: ChatRequest) -> AgentResponse:
    """Process a user message through the agent loop.

    Stub: returns a fixed RAG-style response matching the API contract.
    Agent 2 (Agent & MCP) will replace this with the real agent loop.
    """
    return AgentResponse(
        answer=(
            "According to the HR policy, employees are entitled to 20 days "
            "of annual leave per year [1]."
        ),
        route="rag",
        sources=[
            SourceRef(
                document="hr_policy.pdf",
                page=5,
                snippet=(
                    "All full-time employees are entitled to 20 working days "
                    "of annual leave..."
                ),
                score=0.87,
            )
        ],
        tool_calls=[],
        trace=[
            TraceStep(step=1, decision="User is asking about documents. Calling search_documents."),
            TraceStep(step=2, decision="Retrieved 5 chunks. Generating answer from context."),
        ],
    )
