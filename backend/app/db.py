"""
Database connection pool and helpers.

Uses asyncpg for async PostgreSQL access. Configured for Supabase transaction
pooler compatibility (statement_cache_size=0) and pgvector type registration,
with conservative pool limits suited for small free-tier instances.
"""

from __future__ import annotations

import asyncio
import logging

import asyncpg
from pgvector.asyncpg import register_vector

logger = logging.getLogger(__name__)

# The pool is initialised by main.py lifespan (or lazily via get_db_pool); other modules import it.
pool: asyncpg.Pool | None = None


async def _init_connection(conn: asyncpg.Connection) -> None:
    """Register pgvector codecs on each new connection in the pool."""
    try:
        await register_vector(conn)
    except ValueError as exc:
        if "unknown type" in str(exc).lower():
            await register_vector(conn, schema="extensions")
        else:
            raise


async def init_pool(
    dsn: str,
    *,
    min_size: int = 1,
    max_size: int = 5,
    statement_cache_size: int = 0,
    timeout: float = 10.0,
    max_inactive_connection_lifetime: float = 300.0,
) -> asyncpg.Pool:
    """Create the connection pool. Called once at app startup.

    Uses statement_cache_size=0 by default so asyncpg works cleanly with
    Supabase's PgBouncer/Supavisor transaction pooler (port 6543) as well as
    session pooler / direct connections.
    """
    global pool
    if pool is not None:
        pool_loop = getattr(pool, "_loop", None)
        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None
        if pool_loop is not None and (pool_loop.is_closed() or (running_loop is not None and pool_loop is not running_loop)):
            pool = None
        else:
            return pool

    try:
        pool = await asyncpg.create_pool(
            dsn,
            min_size=min_size,
            max_size=max_size,
            statement_cache_size=statement_cache_size,
            timeout=timeout,
            max_inactive_connection_lifetime=max_inactive_connection_lifetime,
            init=_init_connection,
        )
        return pool
    except Exception:
        logger.exception("Failed to initialize PostgreSQL connection pool.")
        raise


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
