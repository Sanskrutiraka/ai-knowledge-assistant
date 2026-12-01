"""Unit tests verifying real error propagation (no stub fallbacks) and startup config/DB."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch
import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from app.config import load_settings
from app import db as db_module
from app.main import app
from tests.conftest import DUMMY_API_KEY


@pytest.mark.asyncio
async def test_upload_document_returns_error_when_embedding_raises() -> None:
    """When embedding generation raises, POST /documents must return an error status, never fake success."""
    transport = ASGITransport(app=app)
    with patch("app.rag.get_document_by_hash", new_callable=AsyncMock, return_value=None), \
         patch("app.rag.embed_texts", new_callable=AsyncMock, side_effect=RuntimeError("Gemini embedding network timeout")):
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post(
                "/documents",
                files={"file": ("policy.txt", b"Annual leave is 20 days.", "text/plain")},
                headers={"X-API-Key": DUMMY_API_KEY},
            )

    assert resp.status_code >= 500
    body = resp.json()
    assert "document_id" not in body
    assert body["error"]["code"] == resp.status_code
    assert "a1b2c3d4" not in str(body)


@pytest.mark.asyncio
async def test_upload_document_returns_error_when_database_raises() -> None:
    """When database lookup/save raises, POST /documents must return an error status, never fake success."""
    transport = ASGITransport(app=app)
    with patch(
        "app.rag.get_document_by_hash",
        new_callable=AsyncMock,
        side_effect=asyncpg.PostgresConnectionError("connection refused"),
    ):
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post(
                "/documents",
                files={"file": ("policy.txt", b"Annual leave is 20 days.", "text/plain")},
                headers={"X-API-Key": DUMMY_API_KEY},
            )

    assert resp.status_code >= 500
    body = resp.json()
    assert "document_id" not in body
    assert body["error"]["code"] == resp.status_code


@pytest.mark.asyncio
async def test_list_and_delete_documents_return_error_when_database_raises() -> None:
    """GET /documents and DELETE /documents/{id} must return error JSON on DB failure, never fake data."""
    transport = ASGITransport(app=app)
    with patch(
        "app.rag.store.list_documents",
        new_callable=AsyncMock,
        side_effect=OSError("network unreachable"),
    ), patch(
        "app.rag.store.delete_document",
        new_callable=AsyncMock,
        side_effect=OSError("network unreachable"),
    ):
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            list_resp = await ac.get("/documents", headers={"X-API-Key": DUMMY_API_KEY})
            del_resp = await ac.delete(
                "/documents/00000000-0000-0000-0000-000000000000",
                headers={"X-API-Key": DUMMY_API_KEY},
            )

    assert list_resp.status_code >= 500
    assert list_resp.json()["error"]["code"] == list_resp.status_code
    assert del_resp.status_code >= 500
    assert del_resp.json()["error"]["code"] == del_resp.status_code


def test_config_fails_loudly_naming_missing_or_invalid_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing or invalid required env vars fail at startup naming the variable."""
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "3072")

    with pytest.raises(RuntimeError) as exc_info:
        load_settings()

    msg = str(exc_info.value)
    assert "API_KEY" in msg
    assert "EMBEDDING_DIMENSION" in msg


@pytest.mark.asyncio
async def test_db_init_pool_uses_transaction_pooler_settings() -> None:
    """init_pool disables statement cache and registers pgvector for Supabase transaction pooler."""
    fake_pool = object()
    old_pool = db_module.pool
    db_module.pool = None
    try:
        with patch("app.db.asyncpg.create_pool", new_callable=AsyncMock, return_value=fake_pool) as mock_create:
            pool = await db_module.init_pool("postgresql://user:pass@pooler.supabase.com:6543/postgres")
            assert pool is fake_pool
            kwargs = mock_create.call_args.kwargs
            assert kwargs["statement_cache_size"] == 0
            assert kwargs["init"] is db_module._init_connection
            assert kwargs["min_size"] == 1
            assert kwargs["max_size"] == 5
    finally:
        db_module.pool = old_pool
