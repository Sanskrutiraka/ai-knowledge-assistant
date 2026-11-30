"""MCP client — connects to the MCP server over stdio.

Owned by Agent 2 (Agent & MCP). This is a stub with the interface contract.

The client starts the MCP server as a subprocess, communicates over stdio,
and exposes list_tools() and call_tool() for the agent loop.
"""

from __future__ import annotations

from typing import Any

from app.contracts import ToolSpec


async def list_tools() -> list[ToolSpec]:
    """Connect to the MCP server and list available tools.

    Uses StdioServerParameters to spawn the server subprocess,
    then calls session.list_tools() and converts the result to ToolSpec models.

    Returns:
        List of ToolSpec objects describing each available tool.
    """
    raise NotImplementedError("Stub — Agent 2 will implement this.")


async def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on the MCP server.

    Args:
        name: The tool name (e.g. "create_task", "get_current_datetime").
        arguments: Keyword arguments to pass to the tool.

    Returns:
        The tool's return value (deserialized from the MCP response).
    """
    raise NotImplementedError("Stub — Agent 2 will implement this.")
