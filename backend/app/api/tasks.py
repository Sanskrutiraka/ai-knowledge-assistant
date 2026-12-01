"""Tasks endpoint — list tasks created via the MCP tool."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Query

import app.db as db_module
from app.config import settings
from app.contracts import TaskOut

router = APIRouter(tags=["tasks"])
logger = logging.getLogger(__name__)

# Fallback store when DB is not running
CLIENT_STORED_TASKS: list[dict[str, Any]] = []


def record_task(task_data: dict[str, Any]) -> None:
    """Record task into fallback store."""
    CLIENT_STORED_TASKS.append(task_data)


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(
    limit: int = Query(100, ge=1, le=500, description="Maximum number of tasks to return."),
    offset: int = Query(0, ge=0, description="Number of tasks to skip."),
) -> list[TaskOut]:
    """List tasks created via the MCP create_task tool, newest first.

    Queries PostgreSQL (lazily initializing the pool if needed),
    otherwise returns recorded tasks from fallback memory.
    """
    # 1. Attempt to query database if available
    try:
        if db_module.pool is None:
            await asyncio.wait_for(
                db_module.init_pool(settings.DATABASE_URL),
                timeout=float(settings.DB_TIMEOUT),
            )
        pool = await db_module.get_pool()
        rows = await pool.fetch(
            """
            SELECT id, title, due_date, notes, created_at
            FROM tasks
            ORDER BY created_at DESC
            LIMIT $1 OFFSET $2
            """,
            limit,
            offset,
            timeout=float(settings.DB_TIMEOUT),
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

    # 2. Return tasks recorded in client memory, newest first
    ordered = list(reversed(CLIENT_STORED_TASKS))[offset : offset + limit]
    return [
        TaskOut(
            task_id=str(t["task_id"]),
            title=t["title"],
            due_date=t.get("due_date"),
            notes=t.get("notes"),
            created_at=str(t["created_at"]),
        )
        for t in ordered
    ]
