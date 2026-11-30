"""Unit tests for similarity threshold logic and retrieval filtering.

Uses fakes for database and embeddings without calling real APIs.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch
import pytest

from app.rag.retrieve import RETRIEVAL_SQL, retrieve_chunks


class FakePool:
    """Fake asyncpg Pool for testing SQL queries and threshold filtering."""

    def __init__(self, mock_rows: list[dict]) -> None:
        self.mock_rows = mock_rows
        self.executed_queries: list[tuple[str, tuple]] = []

    async def fetch(self, query: str, *args, **kwargs) -> list[dict]:
        self.executed_queries.append((query, args))
        query_vector, threshold, limit = args

        # Simulate pgvector query execution: filter by threshold >= $2 and limit $3
        filtered = [
            row for row in self.mock_rows
            if row["score"] >= threshold
        ]
        # Sort descending by score
        sorted_rows = sorted(filtered, key=lambda r: r["score"], reverse=True)
        return sorted_rows[:limit]


@pytest.mark.asyncio
async def test_threshold_filtering_excludes_low_scores() -> None:
    """Verify that chunks with cosine similarity below threshold are excluded."""
    mock_db_rows = [
        {
            "chunk_id": "c1",
            "document_id": "d1",
            "document_name": "hr_policy.pdf",
            "page": 1,
            "chunk_index": 0,
            "text": "Annual leave policy details: 20 days per year.",
            "score": 0.88,
        },
        {
            "chunk_id": "c2",
            "document_id": "d1",
            "document_name": "hr_policy.pdf",
            "page": 2,
            "chunk_index": 1,
            "text": "Sick leave policy: 10 days per year.",
            "score": 0.45,
        },
        {
            "chunk_id": "c3",
            "document_id": "d2",
            "document_name": "travel.pdf",
            "page": 0,
            "chunk_index": 0,
            "text": "Travel reimbursement rules and mileage rates.",
            "score": 0.22,  # Below threshold 0.30
        },
        {
            "chunk_id": "c4",
            "document_id": "d3",
            "document_name": "it_guide.pdf",
            "page": 3,
            "chunk_index": 5,
            "text": "Password reset instructions.",
            "score": 0.15,  # Below threshold 0.30
        },
    ]

    fake_pool = FakePool(mock_db_rows)

    with patch("app.rag.retrieve.embed_texts", new_callable=AsyncMock) as mock_embed:
        mock_embed.return_value = [[0.1] * 768]

        # Test with threshold = 0.30
        results = await retrieve_chunks(
            query="What is the annual leave policy?",
            top_k=5,
            threshold=0.30,
            pool=fake_pool,  # type: ignore[arg-type]
        )

        assert len(results) == 2
        assert results[0].chunk_id == "c1"
        assert results[0].score == 0.88
        assert results[1].chunk_id == "c2"
        assert results[1].score == 0.45

        # Confirm c3 (0.22) and c4 (0.15) were excluded
        result_ids = [r.chunk_id for r in results]
        assert "c3" not in result_ids
        assert "c4" not in result_ids


@pytest.mark.asyncio
async def test_threshold_top_k_limiting() -> None:
    """Verify that results are capped at top_k."""
    mock_db_rows = [
        {
            "chunk_id": f"chunk-{i}",
            "document_id": "d1",
            "document_name": "doc.pdf",
            "page": i,
            "chunk_index": i,
            "text": f"Chunk text {i}",
            "score": 0.90 - (i * 0.05),
        }
        for i in range(10)
    ]
    fake_pool = FakePool(mock_db_rows)

    with patch("app.rag.retrieve.embed_texts", new_callable=AsyncMock) as mock_embed:
        mock_embed.return_value = [[0.1] * 768]

        results = await retrieve_chunks(
            query="test query",
            top_k=3,
            threshold=0.30,
            pool=fake_pool,  # type: ignore[arg-type]
        )

        assert len(results) == 3
        assert results[0].score > results[1].score > results[2].score


@pytest.mark.asyncio
async def test_retrieval_sql_uses_vector_cosine_operator() -> None:
    """Verify that RETRIEVAL_SQL uses pgvector's vector cosine distance operator (<=>)."""
    assert "<=>" in RETRIEVAL_SQL
    assert "c.embedding <=> $1::vector" in RETRIEVAL_SQL
    assert "(1 - (c.embedding <=> $1::vector)) >= $2" in RETRIEVAL_SQL
    assert "ORDER BY c.embedding <=> $1::vector ASC" in RETRIEVAL_SQL
