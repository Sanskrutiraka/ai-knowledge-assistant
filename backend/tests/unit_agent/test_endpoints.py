"""Tests for FastAPI endpoints chat, tasks, tools."""

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.mcp_client import client as mcp_client
from app.agent.loop import set_search_documents_provider
from app.contracts import RetrievedChunk
from tests.conftest import DUMMY_API_KEY


@pytest.fixture(autouse=True)
async def lifespan_mcp():
    await mcp_client.start_client()
    yield
    await mcp_client.close_client()


@pytest.mark.asyncio
async def test_get_tools_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/tools", headers={"X-API-Key": DUMMY_API_KEY})
        assert response.status_code == 200
        data = response.json()
        names = [t["name"] for t in data]
        assert "create_task" in names
        assert "get_current_datetime" in names


@pytest.mark.asyncio
async def test_get_tasks_endpoint():
    # Pre-populate a task via MCP client
    await mcp_client.call_tool("create_task", {"title": "Integration Task", "due_date": "2026-12-10"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/tasks", headers={"X-API-Key": DUMMY_API_KEY})
        assert response.status_code == 200
        tasks = response.json()
        assert len(tasks) >= 1
        titles = [t["title"] for t in tasks]
        assert "Integration Task" in titles


@pytest.mark.asyncio
async def test_api_key_auth_enforcement():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Missing key -> 401
        res1 = await ac.get("/tools")
        assert res1.status_code == 401
        assert res1.json()["error"]["code"] == 401

        # 2. Stub key -> 401
        res2 = await ac.get("/tools", headers={"X-API-Key": "stub-api-key"})
        assert res2.status_code == 401
        assert res2.json()["error"]["code"] == 401

        # 3. Valid key -> 200
        res3 = await ac.get("/tools", headers={"X-API-Key": DUMMY_API_KEY})
        assert res3.status_code == 200


@pytest.mark.asyncio
async def test_get_tasks_pagination_and_ordering():
    await mcp_client.call_tool("create_task", {"title": "First Task"})
    await mcp_client.call_tool("create_task", {"title": "Newest Task"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.get("/tasks?limit=1&offset=0", headers={"X-API-Key": DUMMY_API_KEY})
        assert res.status_code == 200
        tasks = res.json()
        assert len(tasks) == 1
        assert tasks[0]["title"] == "Newest Task"

        res_offset = await ac.get("/tasks?limit=1&offset=1", headers={"X-API-Key": DUMMY_API_KEY})
        assert res_offset.status_code == 200
        tasks_offset = res_offset.json()
        assert len(tasks_offset) == 1
        assert tasks_offset[0]["title"] == "First Task"
