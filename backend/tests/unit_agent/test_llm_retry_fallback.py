"""Unit tests for LLM retry on 503, fallback model usage, and HTTP 503 error handling."""

import asyncio
from unittest.mock import MagicMock
import pytest
from httpx import AsyncClient, ASGITransport
from google.genai import types

from app.agent.loop import run_agent
from app.config import settings
from app.llm_retry import LLMUnavailableError
import app.main
from app.mcp_client import client as mcp_client
from tests.conftest import DUMMY_API_KEY


class FakeGenerateContentResponse:
    def __init__(self, text=None, function_calls=None):
        self.text = text
        self.function_calls = function_calls or []
        self.candidates = [
            MagicMock(
                content=types.Content(
                    role="model",
                    parts=(
                        [types.Part.from_text(text=text)]
                        if text
                        else [
                            types.Part.from_function_call(name=fc.name, args=fc.args)
                            for fc in self.function_calls
                        ]
                    ),
                )
            )
        ]


@pytest.fixture(autouse=True)
async def setup_mcp_session():
    """Ensure MCP client is started and stopped around tests."""
    await mcp_client.start_client()
    yield
    await mcp_client.close_client()


async def _instant_sleep(seconds):
    return


@pytest.mark.asyncio
async def test_llm_retries_twice_on_503_then_succeeds(monkeypatch):
    """Test fake client fails twice with 503, then succeeds on the 3rd attempt."""
    import app.llm_retry
    monkeypatch.setattr(app.llm_retry.asyncio, "sleep", _instant_sleep)

    calls = []

    def fake_generate_content(model, contents, config):
        calls.append(model)
        if len(calls) < 3:
            raise RuntimeError("503 Service Unavailable: overloaded")
        return FakeGenerateContentResponse(text="Success on attempt 3")

    fake_client = MagicMock()
    fake_client.models.generate_content = fake_generate_content

    response = await run_agent(
        message="Hello",
        llm_client=fake_client,
    )

    assert len(calls) == 3
    assert all(m == settings.LLM_MODEL for m in calls)
    assert response.answer == "Success on attempt 3"


@pytest.mark.asyncio
async def test_primary_always_fails_fallback_succeeds(monkeypatch):
    """Test primary model always fails with 503, fallback model succeeds and records trace."""
    import app.llm_retry
    monkeypatch.setattr(app.llm_retry.asyncio, "sleep", _instant_sleep)

    calls = []

    def fake_generate_content(model, contents, config):
        calls.append(model)
        if model == settings.LLM_MODEL:
            raise RuntimeError("503 Service Unavailable: backend error")
        elif model == settings.LLM_FALLBACK_MODEL:
            return FakeGenerateContentResponse(text="Fallback model answer")
        raise RuntimeError("Unknown model")

    fake_client = MagicMock()
    fake_client.models.generate_content = fake_generate_content

    response = await run_agent(
        message="Hello",
        llm_client=fake_client,
    )

    # 4 attempts on primary, 1 attempt on fallback
    assert len(calls) == 5
    assert calls[:4] == [settings.LLM_MODEL] * 4
    assert calls[4] == settings.LLM_FALLBACK_MODEL
    assert response.answer == "Fallback model answer"

    # Verify fallback note recorded in trace
    fallback_traces = [t for t in response.trace if "primary model unavailable, used fallback" in t.decision]
    assert len(fallback_traces) >= 1


@pytest.mark.asyncio
async def test_all_llm_attempts_fail_returns_503_endpoint(monkeypatch):
    """Test when all LLM attempts fail, POST /chat returns HTTP 503 clean error."""
    import app.llm_retry
    monkeypatch.setattr(app.llm_retry.asyncio, "sleep", _instant_sleep)

    def always_fail(model, contents, config):
        raise RuntimeError("503 Service Unavailable: completely down")

    # Patch genai.Client in loop.py so endpoint uses failing mock
    mock_genai_client = MagicMock()
    mock_genai_client.models.generate_content = always_fail
    monkeypatch.setattr("app.agent.loop.genai.Client", lambda **kwargs: mock_genai_client)

    transport = ASGITransport(app=app.main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res = await ac.post("/chat", json={"message": "Hello"}, headers={"X-API-Key": DUMMY_API_KEY})
        assert res.status_code == 503
        data = res.json()
        assert "error" in data
        assert data["error"]["code"] == 503
        assert "temporarily unavailable" in data["error"]["message"].lower()
