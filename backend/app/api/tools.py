"""Tools endpoint — list MCP tools discovered dynamically."""

from __future__ import annotations

import logging
from fastapi import APIRouter, HTTPException

from app.contracts import ToolSpec
from app.mcp_client import client as mcp_client

router = APIRouter(tags=["tools"])
logger = logging.getLogger(__name__)


@router.get("/tools", response_model=list[ToolSpec])
async def list_tools() -> list[ToolSpec]:
    """List tools discovered dynamically from the MCP server.

    Never hard-codes the tool schemas. Discovers via mcp_client.list_tools().
    Returns 503 if the MCP server is unavailable.
    """
    try:
        return await mcp_client.list_tools()
    except Exception as e:
        logger.error("Failed to list tools from MCP client: %s", e)
        raise HTTPException(
            status_code=503,
            detail={"code": 503, "message": "MCP server is currently unavailable."},
        )
