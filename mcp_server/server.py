"""MCP Server — exposes create_task and get_current_datetime tools.

Owned by Agent 2 (Agent & MCP). This is a stub with the interface contract.

Run standalone:  python mcp_server/server.py
The backend starts this as a subprocess and communicates over stdio.
"""

from __future__ import annotations

try:
    # mcp >= 2.0 renamed FastMCP to MCPServer
    from mcp.server import MCPServer as FastMCP
except (ImportError, AttributeError, ModuleNotFoundError):
    from mcp.server.fastmcp import FastMCP

mcp = FastMCP("KnowledgeAssistantTools")


@mcp.tool()
def create_task(title: str, due_date: str | None = None, notes: str | None = None) -> dict:
    """Create a new task with a title, optional due date and optional notes.

    Args:
        title: The task title.
        due_date: ISO 8601 date (YYYY-MM-DD). Optional.
        notes: Additional notes. Optional.

    Returns:
        The created task record with task_id, title, due_date, notes, created_at.
    """
    # Stub — Agent 2 will add database storage here.
    from datetime import datetime, timezone

    return {
        "task_id": "f1e2d3c4-b5a6-7890-abcd-ef1234567890",
        "title": title,
        "due_date": due_date,
        "notes": notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


@mcp.tool()
def get_current_datetime(timezone: str = "Asia/Kolkata") -> dict:
    """Get the current date and time in the specified timezone.

    Args:
        timezone: IANA timezone name. Defaults to Asia/Kolkata.

    Returns:
        Dict with 'iso' (ISO 8601 string) and 'human' (human-readable string).
    """
    from datetime import datetime

    import zoneinfo

    tz = zoneinfo.ZoneInfo(timezone)
    now = datetime.now(tz)
    return {
        "iso": now.isoformat(),
        "human": now.strftime("%A, %d %B %Y at %I:%M %p %Z"),
    }


if __name__ == "__main__":
    mcp.run()
