"""Unit tests for MCP server tools and real stdio client session."""

import pytest
import sys
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.session import ClientSession
from app.mcp_client import client as app_mcp_client


@pytest.mark.asyncio
async def test_mcp_tools_via_real_session():
    """Call both MCP tools through a real MCP client session against the real server process."""
    await app_mcp_client.start_client()
    try:
        # 1. Discover tools dynamically
        tools = await app_mcp_client.list_tools()
        tool_names = [t.name for t in tools]
        assert "create_task" in tool_names
        assert "get_current_datetime" in tool_names

        # 2. Call get_current_datetime
        dt_res = await app_mcp_client.call_tool("get_current_datetime", {"timezone": "Asia/Kolkata"})
        assert isinstance(dt_res, dict)
        assert "iso" in dt_res
        assert "human" in dt_res
        assert "+05:30" in dt_res["iso"] or "Asia/Kolkata" in dt_res["human"]

        # 3. Call create_task with valid arguments
        task_res = await app_mcp_client.call_tool(
            "create_task",
            {"title": "Review policy draft", "due_date": "2026-12-02", "notes": "Important"},
        )
        assert isinstance(task_res, dict)
        assert task_res["title"] == "Review policy draft"
        assert task_res["due_date"] == "2026-12-02"
        assert task_res["notes"] == "Important"
        assert "task_id" in task_res
        assert "created_at" in task_res

        # 4. Validation error case: empty title
        with pytest.raises((RuntimeError, ValueError)) as exc_info:
            await app_mcp_client.call_tool("create_task", {"title": ""})
        assert "Validation error" in str(exc_info.value)

        # 5. Validation error case: invalid due_date format
        with pytest.raises((RuntimeError, ValueError)) as exc_info2:
            await app_mcp_client.call_tool("create_task", {"title": "Test", "due_date": "not-a-date"})
        assert "Validation error" in str(exc_info2.value)

    finally:
        await app_mcp_client.close_client()
