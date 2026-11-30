"""Unit tests for Agent routing, step cap, and error handling with a Fake LLM."""

import pytest
from unittest.mock import MagicMock
from google.genai import types

from app.agent.loop import run_agent, set_search_documents_provider
from app.contracts import ChatMessage, RetrievedChunk
from app.mcp_client import client as mcp_client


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


class FakeLLMClient:
    """Mock Gemini Client that returns predetermined responses based on prompt or call count."""

    def __init__(self, steps):
        self.steps = list(steps)
        self.call_count = 0
        self.models = MagicMock()
        self.models.generate_content = self.generate_content

    def generate_content(self, model, contents, config):
        if self.call_count < len(self.steps):
            resp = self.steps[self.call_count]
            self.call_count += 1
            return resp
        return FakeGenerateContentResponse(text="Default fallback response")


@pytest.fixture(autouse=True)
async def setup_mcp_session():
    """Ensure MCP client is started and stopped around tests."""
    await mcp_client.start_client()
    yield
    await mcp_client.close_client()


@pytest.mark.asyncio
async def test_scenario_s1_search_documents():
    """S1: 'What is our company's annual leave policy?' -> calls search_documents."""
    # Step 1: LLM decides to call search_documents
    fc = MagicMock(name="search_documents")
    fc.name = "search_documents"
    fc.args = {"query": "annual leave policy"}

    step1 = FakeGenerateContentResponse(function_calls=[fc])
    # Step 2: LLM receives retrieved chunks and produces answer
    step2 = FakeGenerateContentResponse(
        text="Employees are entitled to 20 days of annual leave per year [1]."
    )

    fake_client = FakeLLMClient(steps=[step1, step2])

    # Provide custom fake search results
    def fake_search(query, top_k):
        return [
            RetrievedChunk(
                chunk_id="c1",
                document_id="d1",
                document_name="hr_policy.pdf",
                page=5,
                chunk_index=0,
                text="Employees are entitled to 20 days of annual leave per year.",
                score=0.92,
            )
        ]

    set_search_documents_provider(fake_search)
    try:
        response = await run_agent(
            message="What is our company's annual leave policy?",
            llm_client=fake_client,
        )

        assert response.route == "rag"
        assert len(response.sources) == 1
        assert response.sources[0].document == "hr_policy.pdf"
        assert response.sources[0].page == 5
        assert len(response.tool_calls) == 1
        assert response.tool_calls[0].name == "search_documents"
        assert response.tool_calls[0].status == "success"
        assert "20 days" in response.answer
        assert len(response.trace) >= 2
    finally:
        set_search_documents_provider(None)


@pytest.mark.asyncio
async def test_scenario_s2_relative_date_and_create_task():
    """S2: calls get_current_datetime first, then create_task with resolved ISO date."""
    # Step 1: resolve relative date with get_current_datetime
    fc1 = MagicMock()
    fc1.name = "get_current_datetime"
    fc1.args = {"timezone": "Asia/Kolkata"}
    step1 = FakeGenerateContentResponse(function_calls=[fc1])

    # Step 2: call create_task with resolved ISO date
    fc2 = MagicMock()
    fc2.name = "create_task"
    fc2.args = {
        "title": "Review annual leave policy",
        "due_date": "2026-12-01",
    }
    step2 = FakeGenerateContentResponse(function_calls=[fc2])

    # Step 3: LLM produces final confirmation
    step3 = FakeGenerateContentResponse(
        text="I have created task 'Review annual leave policy' due on 2026-12-01."
    )

    fake_client = FakeLLMClient(steps=[step1, step2, step3])

    response = await run_agent(
        message="Create a task to review the annual leave policy tomorrow.",
        llm_client=fake_client,
    )

    assert response.route == "tool"
    assert len(response.tool_calls) == 2
    assert response.tool_calls[0].name == "get_current_datetime"
    assert response.tool_calls[0].status == "success"
    assert response.tool_calls[1].name == "create_task"
    assert response.tool_calls[1].status == "success"
    assert response.tool_calls[1].arguments["due_date"] == "2026-12-01"
    assert "created task" in response.answer.lower()
    assert len(response.trace) >= 3


@pytest.mark.asyncio
async def test_scenario_s3_get_current_datetime():
    """S3: calls get_current_datetime directly and answers."""
    fc1 = MagicMock()
    fc1.name = "get_current_datetime"
    fc1.args = {"timezone": "Asia/Kolkata"}
    step1 = FakeGenerateContentResponse(function_calls=[fc1])

    step2 = FakeGenerateContentResponse(
        text="The current date and time is Monday, 30 November 2026 at 01:30 PM IST."
    )

    fake_client = FakeLLMClient(steps=[step1, step2])

    response = await run_agent(
        message="What is the current date and time?",
        llm_client=fake_client,
    )

    assert response.route == "tool"
    assert len(response.tool_calls) == 1
    assert response.tool_calls[0].name == "get_current_datetime"
    assert response.tool_calls[0].status == "success"
    assert "Monday, 30 November 2026" in response.answer


@pytest.mark.asyncio
async def test_direct_chat_no_tools():
    """Direct route: greeting with no tools called."""
    step1 = FakeGenerateContentResponse(text="Hello! How can I help you today?")
    fake_client = FakeLLMClient(steps=[step1])

    response = await run_agent(
        message="Hello",
        llm_client=fake_client,
    )

    assert response.route == "direct"
    assert len(response.tool_calls) == 0
    assert "Hello" in response.answer


@pytest.mark.asyncio
async def test_step_cap_enforcement():
    """Cap steps at MAX_AGENT_STEPS (4) to prevent infinite loops."""
    # LLM keeps requesting get_current_datetime endlessly
    fc = MagicMock()
    fc.name = "get_current_datetime"
    fc.args = {"timezone": "Asia/Kolkata"}

    steps = [
        FakeGenerateContentResponse(function_calls=[fc]),
        FakeGenerateContentResponse(function_calls=[fc]),
        FakeGenerateContentResponse(function_calls=[fc]),
        FakeGenerateContentResponse(function_calls=[fc]),
        FakeGenerateContentResponse(function_calls=[fc]),
    ]
    fake_client = FakeLLMClient(steps=steps)

    response = await run_agent(
        message="Loop forever please",
        llm_client=fake_client,
    )

    assert len(response.tool_calls) <= 4
    assert any("step limit" in t.decision.lower() for t in response.trace)
    assert "maximum step limit" in response.answer.lower()


@pytest.mark.asyncio
async def test_safety_rule_no_false_task_claim():
    """Safety rule: never state task was created if tool failed."""
    # LLM calls create_task with empty title (which fails validation)
    fc = MagicMock()
    fc.name = "create_task"
    fc.args = {"title": ""}
    step1 = FakeGenerateContentResponse(function_calls=[fc])

    # LLM hallucinates success anyway
    step2 = FakeGenerateContentResponse(
        text="I have created task 'test' successfully!"
    )
    fake_client = FakeLLMClient(steps=[step1, step2])

    response = await run_agent(
        message="Create empty task",
        llm_client=fake_client,
    )

    assert response.tool_calls[0].status == "error"
    # Overridden by safety guard
    assert "could not create the task" in response.answer.lower()
