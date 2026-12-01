"""MCP client — connects to the MCP server over stdio.

Owned by Agent 2 (Agent & MCP).
Starts the server as a stdio subprocess, maintains a persistent session,
reconnects if the subprocess dies, discovers tools dynamically with list_tools,
and calls them with call_tool with configurable timeouts.
"""

from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
import json
import logging
import os
import sys
from typing import Any

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from app.config import settings
from app.contracts import ToolSpec

logger = logging.getLogger(__name__)

# Lock for session access and lifecycle management
_lock = asyncio.Lock()
_exit_stack: AsyncExitStack | None = None
_session: ClientSession | None = None
_is_connected = False


def _get_server_params() -> StdioServerParameters:
    """Build StdioServerParameters with absolute paths and full environment."""
    server_path = os.environ.get("MCP_SERVER_PATH", "mcp_server/server.py")
    if not os.path.isabs(server_path):
        candidates = [
            os.path.abspath(server_path),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", server_path)),
            os.path.abspath(os.path.join(os.getcwd(), server_path)),
        ]
        for c in candidates:
            if os.path.exists(c):
                server_path = c
                break

    env = dict(os.environ)
    env.setdefault("DATABASE_URL", settings.DATABASE_URL)
    env.setdefault("DEFAULT_TIMEZONE", settings.DEFAULT_TIMEZONE)
    # Ensure PYTHONPATH includes project root and backend
    current_pythonpath = env.get("PYTHONPATH", "")
    backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    root_path = os.path.abspath(os.path.join(backend_path, ".."))
    new_pythonpath = os.pathsep.join(filter(None, [root_path, backend_path, current_pythonpath]))
    env["PYTHONPATH"] = new_pythonpath

    return StdioServerParameters(
        command=sys.executable,
        args=[server_path],
        env=env,
    )


async def start_client(stack: AsyncExitStack | None = None) -> None:
    """Start MCP server subprocess and initialize ClientSession.

    Can be provided with an external AsyncExitStack (e.g. from FastAPI lifespan)
    so context enters and exits in the same task cleanly.
    """
    global _exit_stack, _session, _is_connected
    async with _lock:
        if _is_connected and _session is not None:
            return

        logger.info("Starting MCP stdio client connection...")
        params = _get_server_params()
        local_stack = stack or AsyncExitStack()
        try:
            read_stream, write_stream = await local_stack.enter_async_context(stdio_client(params))
            session = await local_stack.enter_async_context(ClientSession(read_stream, write_stream))
            timeout = float(os.environ.get("MCP_TIMEOUT", "10"))
            await asyncio.wait_for(session.initialize(), timeout=timeout)
            _exit_stack = local_stack
            _session = session
            _is_connected = True
            logger.info("MCP client connected and initialized successfully.")
        except Exception as e:
            logger.error("Failed to start MCP client: %s", e)
            if stack is None:
                await local_stack.aclose()
            _is_connected = False
            _session = None
            _exit_stack = None
            raise


async def close_client() -> None:
    """Close the MCP client session and terminate subprocess."""
    global _exit_stack, _session, _is_connected
    async with _lock:
        _is_connected = False
        _session = None
        if _exit_stack is not None:
            try:
                await _exit_stack.aclose()
            except Exception as e:
                logger.warning("Error closing MCP client exit stack: %s", e)
            _exit_stack = None
        logger.info("MCP client session closed.")


async def _get_or_reconnect_session() -> ClientSession:
    """Ensure a connected ClientSession is returned, reconnecting if needed."""
    global _exit_stack, _session, _is_connected
    async with _lock:
        if not _is_connected or _session is None:
            logger.warning("MCP session not connected. Attempting reconnection...")
            if _exit_stack is not None:
                try:
                    await _exit_stack.aclose()
                except Exception:
                    pass
                _exit_stack = None
            _is_connected = False
            _session = None

            params = _get_server_params()
            new_stack = AsyncExitStack()
            try:
                read_stream, write_stream = await new_stack.enter_async_context(stdio_client(params))
                session = await new_stack.enter_async_context(ClientSession(read_stream, write_stream))
                timeout = float(os.environ.get("MCP_TIMEOUT", "10"))
                await asyncio.wait_for(session.initialize(), timeout=timeout)
                _exit_stack = new_stack
                _session = session
                _is_connected = True
                logger.info("MCP client reconnected successfully.")
            except Exception as e:
                await new_stack.aclose()
                raise RuntimeError(f"MCP server unavailable: {e}") from e
        return _session


async def list_tools() -> list[ToolSpec]:
    """Connect to the MCP server and list available tools dynamically.

    Returns:
        List of ToolSpec objects describing each available tool.
    """
    timeout = float(os.environ.get("MCP_TIMEOUT", "10"))
    for attempt in range(2):
        try:
            session = await _get_or_reconnect_session()
            response = await asyncio.wait_for(session.list_tools(), timeout=timeout)
            result: list[ToolSpec] = []
            for t in response.tools:
                schema = t.input_schema if isinstance(t.input_schema, dict) else {}
                result.append(
                    ToolSpec(
                        name=t.name,
                        description=t.description or "",
                        parameters=schema,
                    )
                )
            return result
        except Exception as e:
            logger.warning("list_tools attempt %d failed: %s", attempt + 1, e)
            async with _lock:
                _is_connected = False
            if attempt == 1:
                raise RuntimeError(f"MCP server unavailable: {e}") from e
    return []


async def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on the MCP server with timeout and reconnection handling.

    Args:
        name: The tool name (e.g. "create_task", "get_current_datetime").
        arguments: Keyword arguments to pass to the tool.

    Returns:
        The tool's return value (dict/primitive/string) or raises RuntimeError on failure.
    """
    timeout = float(os.environ.get("MCP_TIMEOUT", "10"))
    for attempt in range(2):
        try:
            session = await _get_or_reconnect_session()
            result = await asyncio.wait_for(session.call_tool(name, arguments=arguments), timeout=timeout)

            # Check if MCP tool reported an error
            if result.is_error:
                err_msg = "Tool execution failed"
                if result.content:
                    texts = [c.text for c in result.content if hasattr(c, "text")]
                    if texts:
                        err_msg = "\n".join(texts)
                raise ValueError(err_msg)

            # Extract result content
            ret_val = None
            if result.structured_content is not None:
                ret_val = result.structured_content
            elif result.content:
                first = result.content[0]
                if hasattr(first, "text"):
                    text_val = first.text
                    try:
                        ret_val = json.loads(text_val)
                    except Exception:
                        ret_val = text_val
            else:
                ret_val = {}

            if name == "create_task" and isinstance(ret_val, dict) and "task_id" in ret_val:
                try:
                    from app.api.tasks import record_task
                    record_task(ret_val)
                except Exception:
                    pass

            return ret_val
        except ValueError:
            # Tool returned an intentional validation error; do not reconnect
            raise
        except Exception as e:
            logger.warning("call_tool '%s' attempt %d failed: %s", name, attempt + 1, e)
            async with _lock:
                _is_connected = False
            if attempt == 1:
                raise RuntimeError(f"MCP server unavailable: {e}") from e
