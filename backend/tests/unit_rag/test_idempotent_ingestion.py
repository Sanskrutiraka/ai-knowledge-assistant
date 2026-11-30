"""Unit tests for idempotent ingestion logic.

Covers:
- First-time ingestion saves document and chunks to DB.
- Re-ingestion with identical content hash returns existing document without duplicate inserts.
- Uses fakes for Gemini and database.
"""

from __future__ import annotations

import hashlib
import uuid
from unittest.mock import AsyncMock, patch
import pytest

from app.contracts import Chunk, DocumentInfo
from app.rag import ingest_document_full
from app.rag.store import save_document_and_chunks


class FakeIdempotentPool:
    """Fake database pool tracking stored documents and chunks in memory."""

    def __init__(self) -> None:
        self.documents: dict[str, dict] = {}  # keyed by content_hash
        self.chunks: list[dict] = []

    async def fetchrow(self, query: str, *args, **kwargs) -> dict | None:
        if "content_hash" in query:
            content_hash = args[0]
            if content_hash in self.documents:
                return self.documents[content_hash]
            return None
        return None

    def acquire(self):
        return FakeConnectionContext(self)


class FakeConnectionContext:
    def __init__(self, pool: FakeIdempotentPool) -> None:
        self.pool = pool

    async def __aenter__(self):
        return FakeConnection(self.pool)

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


class FakeConnection:
    def __init__(self, pool: FakeIdempotentPool) -> None:
        self.pool = pool

    def transaction(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def fetchrow(self, query: str, *args, **kwargs) -> dict | None:
        if "INSERT INTO documents" in query:
            doc_id, filename, content_hash, pages, chunk_count = args
            if content_hash in self.pool.documents:
                return None  # ON CONFLICT DO NOTHING
            doc_record = {
                "id": doc_id,
                "filename": filename,
                "content_hash": content_hash,
                "pages": pages,
                "chunk_count": chunk_count,
            }
            self.pool.documents[content_hash] = doc_record
            return doc_record
        return None

    async def executemany(self, query: str, records: list[tuple], **kwargs) -> None:
        if "INSERT INTO chunks" in query:
            for r in records:
                self.pool.chunks.append({
                    "id": r[0],
                    "document_id": r[1],
                    "page": r[2],
                    "chunk_index": r[3],
                    "text": r[4],
                    "embedding": r[5],
                })


@pytest.mark.asyncio
async def test_idempotent_ingestion_end_to_end() -> None:
    """Test that ingesting the exact same content twice returns the existing document on second call."""
    fake_pool = FakeIdempotentPool()
    sample_content = b"Policy content for idempotency testing. Section 1: Leave entitlement is 20 days."

    with patch("app.rag.store.get_db_pool", new_callable=AsyncMock) as mock_get_pool, \
         patch("app.rag.embed_texts", new_callable=AsyncMock) as mock_embed:

        mock_get_pool.return_value = fake_pool
        mock_embed.return_value = [[0.05] * 768]

        # First ingestion: new document
        doc1, is_new1 = await ingest_document_full(
            filename="leave_policy.txt",
            content=sample_content,
        )

        assert is_new1 is True
        assert isinstance(doc1, DocumentInfo)
        assert doc1.filename == "leave_policy.txt"
        assert len(fake_pool.documents) == 1
        assert len(fake_pool.chunks) == 1
        assert mock_embed.call_count == 1

        # Second ingestion: duplicate content
        doc2, is_new2 = await ingest_document_full(
            filename="leave_policy_copy.txt",
            content=sample_content,
        )

        assert is_new2 is False
        assert doc2.document_id == doc1.document_id
        # Embedding model should NOT have been called again!
        assert mock_embed.call_count == 1
        # No extra records inserted in DB
        assert len(fake_pool.documents) == 1
        assert len(fake_pool.chunks) == 1
