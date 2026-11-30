"""
Database connection pool and helpers.

Uses asyncpg for async PostgreSQL access. The pool is created at startup
and closed at shutdown via FastAPI lifespan events.
"""

from __future__ import annotations

import asyncpg

# The pool is initialised by main.py lifespan; other modules import it.
pool: asyncpg.Pool | None = None


async def init_pool(dsn: str, *, min_size: int = 2, max_size: int = 10) -> asyncpg.Pool:
    """Create the connection pool. Called once at app startup."""
    global pool
    pool = await asyncpg.create_pool(dsn, min_size=min_size, max_size=max_size)
    return pool


async def close_pool() -> None:
    """Close the connection pool. Called at app shutdown."""
    global pool
    if pool is not None:
        await pool.close()
        pool = None


async def get_pool() -> asyncpg.Pool:
    """Return the active pool or raise if not initialised."""
    if pool is None:
        raise RuntimeError(
            "Database pool is not initialised. "
            "Ensure the application lifespan has started."
        )
    return pool
