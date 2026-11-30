"""Tasks endpoint — list tasks created via the MCP tool (stub implementation)."""

from __future__ import annotations

from fastapi import APIRouter

from app.contracts import TaskOut

router = APIRouter(tags=["tasks"])


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks() -> list[TaskOut]:
    """List all tasks created via the MCP create_task tool.

    Stub: returns a single sample task matching the API contract.
    """
    return [
        TaskOut(
            task_id="f1e2d3c4-b5a6-7890-abcd-ef1234567890",
            title="Review the annual leave policy",
            due_date="2026-12-01",
            notes=None,
            created_at="2026-11-30T12:00:00+05:30",
        )
    ]
