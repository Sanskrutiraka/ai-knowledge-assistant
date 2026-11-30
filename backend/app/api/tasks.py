"""Tasks endpoint — list tasks created via the MCP tool."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter

from app.config import settings
from app.contracts import TaskOut
from app.mcp_client import client as mcp_client

router = APIRouter(tags=["tasks"])
logger = logging.getLogger(__name__)

# Fallback store when DB is not running
CLIENT_STORED_TASKS: list[dict[str, Any]] = []


def record_task(task_data: dict[str, Any]) -> None:
    """Record task into fallback store."""
    CLIENT_STORED_TASKS.append(task_data)


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks() -> list[TaskOut]:
    """List all tasks created via the MCP create_task tool.

    Queries PostgreSQL if reachable, otherwise returns recorded tasks.
    """
    # 1. Attempt to query database if available
    try:
        from app.db import get_pool
        pool = await get_pool()
        rows = await pool.fetch(
            """
            SELECT id, title, due_date, notes, created_at
            FROM tasks
            ORDER BY created_at DESC
            """
        )
        return [
            TaskOut(
                task_id=str(r["id"]),
                title=r["title"],
                due_date=r["due_date"].isoformat() if r["due_date"] else None,
                notes=r["notes"],
                created_at=r["created_at"].isoformat(),
            )
            for r in rows
        ]
    except Exception as e:
        logger.debug("Database not available for /tasks, using in-memory tasks: %s", e)

    # 2. Return tasks recorded in client memory
    results: list[TaskOut] = []
    for t in CLIENT_STORED_TASKS:
        results.append(
            TaskOut(
                task_id=str(t["task_id"]),
                title=t["title"],
                due_date=t.get("due_date"),
                notes=t.get("notes"),
                created_at=str(t["created_at"]),
            )
        )
    return results
