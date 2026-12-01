"""MCP Server — exposes create_task and get_current_datetime tools.

Owned by Agent 2 (Agent & MCP).
Run standalone:  python mcp_server/server.py
The backend starts this as a subprocess and communicates over stdio.
Also inspectable via the official MCP Inspector.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

# Ensure all MCP server logs go to stderr, never stdout (reserved for stdio protocol)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Load .env when run standalone (e.g. via MCP Inspector) without overriding passed env
try:
    from dotenv import load_dotenv
    load_dotenv(override=False)
except ImportError:
    pass

# Handle FastMCP import across MCP SDK versions
try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except (ImportError, AttributeError, ModuleNotFoundError):
    try:
        from mcp.server.fastmcp import FastMCP
    except (ImportError, AttributeError, ModuleNotFoundError):
        from mcp.server import Server as FastMCP

from mcp.types import CallToolResult, TextContent

mcp = FastMCP("KnowledgeAssistantTools")

# In-memory storage for fallback / standalone / testing mode
IN_MEMORY_TASKS: list[dict[str, Any]] = []

# Timezone fallback mapping if tzdata is not available on Windows
FALLBACK_TIMEZONES: dict[str, timezone] = {
    "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30)),
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "US/Eastern": timezone(timedelta(hours=-5)),
    "US/Pacific": timezone(timedelta(hours=-8)),
    "America/New_York": timezone(timedelta(hours=-5)),
    "America/Los_Angeles": timezone(timedelta(hours=-8)),
    "Europe/London": timezone(timedelta(hours=0)),
}


def _get_timezone(tz_name: str) -> timezone:
    """Resolve timezone by IANA name with fallback support."""
    try:
        import zoneinfo
        return zoneinfo.ZoneInfo(tz_name)
    except Exception:
        if tz_name in FALLBACK_TIMEZONES:
            return FALLBACK_TIMEZONES[tz_name]
        # Check for UTC offset pattern like UTC+5:30 or +05:30
        match = re.match(r"^(?:UTC|GMT)?([+-])(\d{1,2}):?(\d{2})?$", tz_name, re.IGNORECASE)
        if match:
            sign = 1 if match.group(1) == "+" else -1
            hours = int(match.group(2))
            minutes = int(match.group(3) or 0)
            return timezone(sign * timedelta(hours=hours, minutes=minutes))
        raise ValueError(f"Unknown or unsupported timezone: {tz_name}")


async def _save_task_to_db(task_id: str, title: str, due_date_val: date | None, notes: str | None, created_at: datetime) -> bool:
    """Attempt to save task to PostgreSQL if DATABASE_URL is set and reachable."""
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        return False
    try:
        import asyncpg
        conn = await asyncio.wait_for(
            asyncpg.connect(db_url, statement_cache_size=0),
            timeout=3.0,
        )
        try:
            await conn.execute(
                """
                INSERT INTO tasks (id, title, due_date, notes, created_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                uuid.UUID(task_id),
                title,
                due_date_val,
                notes,
                created_at,
            )
            return True
        finally:
            await conn.close()
    except Exception as exc:
        # Log to stderr and fall back to in-memory store if DB is unreachable
        logger.warning("Failed to save task to PostgreSQL: %s", exc)
        return False


@mcp.tool()
async def create_task(title: str, due_date: str | None = None, notes: str | None = None) -> Any:
    """Create a new task with a title, optional due date and optional notes.

    Args:
        title: The task title.
        due_date: ISO 8601 date (YYYY-MM-DD). Optional.
        notes: Additional notes. Optional.

    Returns:
        The created task record with task_id, title, due_date, notes, created_at.
    """
    if not title or not isinstance(title, str) or not title.strip():
        return CallToolResult(
            is_error=True,
            content=[TextContent(type="text", text="Validation error: title must be a non-empty string.")],
        )

    cleaned_title = title.strip()
    parsed_due_date: date | None = None

    if due_date is not None:
        if not isinstance(due_date, str):
            return CallToolResult(
                is_error=True,
                content=[TextContent(type="text", text=f"Validation error: due_date must be a string, got {type(due_date).__name__}.")],
            )
        cleaned_due_date = due_date.strip()
        if cleaned_due_date:
            try:
                # Accept YYYY-MM-DD or full ISO datetime string truncated to date
                if "T" in cleaned_due_date:
                    cleaned_due_date = cleaned_due_date.split("T")[0]
                parsed_due_date = date.fromisoformat(cleaned_due_date)
            except ValueError:
                return CallToolResult(
                    is_error=True,
                    content=[TextContent(type="text", text=f"Validation error: Invalid due_date format: '{due_date}'. Expected ISO date (YYYY-MM-DD).")],
                )
        else:
            cleaned_due_date = None
    else:
        cleaned_due_date = None

    task_id = str(uuid.uuid4())
    default_tz_name = os.environ.get("DEFAULT_TIMEZONE", "Asia/Kolkata")
    try:
        tz = _get_timezone(default_tz_name)
    except Exception:
        tz = timezone.utc

    now = datetime.now(tz)
    created_at_iso = now.isoformat()

    # Attempt to persist in DB
    await _save_task_to_db(task_id, cleaned_title, parsed_due_date, notes, now)

    task_record = {
        "task_id": task_id,
        "title": cleaned_title,
        "due_date": parsed_due_date.isoformat() if parsed_due_date else None,
        "notes": notes,
        "created_at": created_at_iso,
    }

    IN_MEMORY_TASKS.append(task_record)
    return task_record


@mcp.tool()
def get_current_datetime(timezone: str | None = None) -> Any:
    """Get the current date and time in the specified timezone.

    Args:
        timezone: IANA timezone name. Defaults to Asia/Kolkata.

    Returns:
        Dict with 'iso' (ISO 8601 string) and 'human' (human-readable string).
    """
    tz_name = timezone or os.environ.get("DEFAULT_TIMEZONE", "Asia/Kolkata")
    try:
        tz = _get_timezone(tz_name)
    except ValueError as e:
        return CallToolResult(
            is_error=True,
            content=[TextContent(type="text", text=f"Validation error: {e}")],
        )

    now = datetime.now(tz)
    return {
        "iso": now.isoformat(),
        "human": now.strftime("%A, %d %B %Y at %I:%M %p %Z"),
    }


if __name__ == "__main__":
    mcp.run()
