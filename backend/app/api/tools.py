"""Tools endpoint — list MCP tools discovered dynamically (stub implementation)."""

from __future__ import annotations

from fastapi import APIRouter

from app.contracts import ToolSpec

router = APIRouter(tags=["tools"])


@router.get("/tools", response_model=list[ToolSpec])
async def list_tools() -> list[ToolSpec]:
    """List tools discovered from the MCP server.

    Stub: returns the two expected tools matching the API contract.
    Agent 2 (Agent & MCP) will replace this with dynamic discovery via
    mcp_client.list_tools().
    """
    return [
        ToolSpec(
            name="create_task",
            description="Create a new task with a title, optional due date and optional notes.",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "The task title."},
                    "due_date": {
                        "type": "string",
                        "description": "ISO 8601 date (YYYY-MM-DD). Optional.",
                    },
                    "notes": {
                        "type": "string",
                        "description": "Additional notes. Optional.",
                    },
                },
                "required": ["title"],
            },
        ),
        ToolSpec(
            name="get_current_datetime",
            description="Get the current date and time.",
            parameters={
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "IANA timezone name. Defaults to Asia/Kolkata.",
                    }
                },
                "required": [],
            },
        ),
    ]
