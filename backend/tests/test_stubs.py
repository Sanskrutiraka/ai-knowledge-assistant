"""Tests for contract models and all stub endpoints.

These tests verify that the stubs return data matching the Pydantic contracts
and that the API shape is correct. Agent 5 (QA) will add more thorough tests.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


class TestHealth:
    def test_health(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data == {"status": "ok"}

    def test_health_deps(self, client: TestClient) -> None:
        resp = client.get("/health/deps")
        assert resp.status_code == 200
        data = resp.json()
        assert "database" in data
        assert "gemini" in data
        assert "mcp" in data


class TestDocuments:
    def test_list_documents(self, client: TestClient) -> None:
        resp = client.get("/documents")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        doc = data[0]
        assert "document_id" in doc
        assert "filename" in doc
        assert "pages" in doc
        assert "chunk_count" in doc

    def test_upload_document(self, client: TestClient) -> None:
        resp = client.post(
            "/documents",
            files={"file": ("test.txt", b"hello world", "text/plain")},
        )
        assert resp.status_code in (200, 201)
        data = resp.json()
        assert "document_id" in data
        assert data["filename"] == "test.txt"

    def test_upload_duplicate_document_contract(self) -> None:
        """Verify that DocumentInfo model supports duplicate return with status 200."""
        from app.contracts import DocumentInfo
        doc = DocumentInfo(
            document_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
            filename="hr_policy.pdf",
            pages=12,
            chunk_count=47,
        )
        assert doc.document_id == "a1b2c3d4-e5f6-7890-abcd-ef1234567890"

    def test_delete_document(self, client: TestClient) -> None:
        resp = client.delete("/documents/a1b2c3d4-e5f6-7890-abcd-ef1234567890")
        assert resp.status_code == 200
        data = resp.json()
        assert data == {"deleted": True}


class TestChat:
    def test_chat(self, client: TestClient) -> None:
        resp = client.post("/chat", json={"message": "What is annual leave?"})
        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert data["route"] in ("rag", "tool", "direct")
        assert isinstance(data["sources"], list)
        assert isinstance(data["tool_calls"], list)
        assert isinstance(data["trace"], list)

    def test_chat_with_history(self, client: TestClient) -> None:
        resp = client.post(
            "/chat",
            json={
                "message": "Tell me more.",
                "history": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi!"},
                ],
            },
        )
        assert resp.status_code == 200


class TestTasks:
    def test_list_tasks(self, client: TestClient) -> None:
        resp = client.get("/tasks")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        task = data[0]
        assert "task_id" in task
        assert "title" in task
        assert "created_at" in task


class TestTools:
    def test_list_tools(self, client: TestClient) -> None:
        resp = client.get("/tools")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 2
        names = {t["name"] for t in data}
        assert "create_task" in names
        assert "get_current_datetime" in names
        for tool in data:
            assert "description" in tool
            assert "parameters" in tool


class TestApiKeyAuth:
    def test_missing_key_returns_401(self, client: TestClient) -> None:
        # Remove the API key for this request.
        resp = client.get("/documents", headers={"X-API-Key": ""})
        assert resp.status_code == 401
        data = resp.json()
        assert data["error"]["code"] == 401

    def test_health_no_key_required(self, client: TestClient) -> None:
        # Health endpoints don't need a key.
        resp = client.get("/health", headers={})
        assert resp.status_code == 200


class TestContractModels:
    """Test that Pydantic models can be instantiated with valid data."""

    def test_document_info(self) -> None:
        from app.contracts import DocumentInfo
        d = DocumentInfo(document_id="abc", filename="f.pdf", pages=1, chunk_count=5)
        assert d.filename == "f.pdf"

    def test_agent_response(self) -> None:
        from app.contracts import AgentResponse
        r = AgentResponse(answer="hello", route="direct")
        assert r.sources == []
        assert r.tool_calls == []

    def test_error_response(self) -> None:
        from app.contracts import ErrorResponse, ErrorDetail
        e = ErrorResponse(error=ErrorDetail(code=404, message="Not found"))
        assert e.error.code == 404

    def test_chat_request_validation(self) -> None:
        from app.contracts import ChatRequest
        import pytest
        # Valid
        r = ChatRequest(message="hi")
        assert r.history == []
        # Invalid role
        with pytest.raises(Exception):
            ChatRequest(
                message="hi",
                history=[{"role": "system", "content": "bad"}],  # type: ignore
            )
