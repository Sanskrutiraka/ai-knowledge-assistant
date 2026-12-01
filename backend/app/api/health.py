"""Health check endpoints."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Response
from google import genai

from app import db as db_module
from app.config import settings
from app.contracts import DepsHealthResponse, HealthResponse
from app.mcp_client import client as mcp_client

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


async def _check_database() -> str:
    try:
        if db_module.pool is None:
            await asyncio.wait_for(
                db_module.init_pool(settings.DATABASE_URL, timeout=float(settings.DB_TIMEOUT)),
                timeout=float(settings.DB_TIMEOUT),
            )
        pool = await db_module.get_pool()
        await asyncio.wait_for(pool.fetchval("SELECT 1"), timeout=float(settings.DB_TIMEOUT))
        return "ok"
    except Exception as exc:
        logger.warning("Health check database failure: %s", exc)
        return f"error: {type(exc).__name__}"


async def _check_gemini() -> str:
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        await asyncio.wait_for(
            client.aio.models.get(model=settings.LLM_MODEL),
            timeout=float(settings.DB_TIMEOUT),
        )
        return "ok"
    except Exception as exc:
        logger.warning("Health check Gemini failure: %s", exc)
        return f"error: {type(exc).__name__}"


async def _check_mcp() -> str:
    try:
        tools = await asyncio.wait_for(
            mcp_client.list_tools(),
            timeout=float(settings.MCP_TIMEOUT),
        )
        return "ok" if tools is not None else "error: no tools"
    except Exception as exc:
        logger.warning("Health check MCP failure: %s", exc)
        return f"error: {type(exc).__name__}"


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Basic liveness check — no dependencies required."""
    return HealthResponse(status="ok")


@router.get(
    "/health/deps",
    response_model=DepsHealthResponse,
    responses={503: {"model": DepsHealthResponse}},
)
async def health_deps(response: Response) -> DepsHealthResponse:
    """Check database, Gemini API, and MCP server connectivity."""
    db_status, gemini_status, mcp_status = await asyncio.gather(
        _check_database(),
        _check_gemini(),
        _check_mcp(),
    )
    if any(status != "ok" for status in (db_status, gemini_status, mcp_status)):
        response.status_code = 503
    return DepsHealthResponse(
        database=db_status,
        gemini=gemini_status,
        mcp=mcp_status,
    )
