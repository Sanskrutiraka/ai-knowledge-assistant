"""Retrieve relevant chunks by similarity search.

Owned by Agent 1 (RAG).
Generates query embedding via embed_texts, searches pgvector using the cosine
distance index operator (<=>), applies a configurable minimum similarity score threshold,
and returns the top-k results formatted as RetrievedChunk objects.
"""

from __future__ import annotations

import logging
from typing import Any

import asyncpg

from app.config import settings
from app.contracts import RetrievedChunk
from app.rag.embed import embed_texts
from app.rag.store import get_db_pool

logger = logging.getLogger(__name__)

# The exact parameterized SQL query executed for retrieval.
# Uses the HNSW vector index operator `<=>` (vector_cosine_ops) for fast nearest-neighbor search.
RETRIEVAL_SQL = """
SELECT
    c.id AS chunk_id,
    c.document_id,
    d.filename AS document_name,
    c.page,
    c.chunk_index,
    c.text,
    (1 - (c.embedding <=> $1::vector)) AS score
FROM chunks c
JOIN documents d ON c.document_id = d.id
WHERE c.embedding IS NOT NULL
  AND (1 - (c.embedding <=> $1::vector)) >= $2
ORDER BY c.embedding <=> $1::vector ASC
LIMIT $3;
"""


async def retrieve_chunks(
    query: str,
    top_k: int = 5,
    threshold: float | None = None,
    pool: asyncpg.Pool | None = None,
) -> list[RetrievedChunk]:
    """Embed the query and find the top-k most similar chunks.

    Args:
        query: User's question text.
        top_k: Maximum number of chunks to retrieve.
        threshold: Minimum cosine similarity score (defaults to settings.SIMILARITY_THRESHOLD).
        pool: Optional database pool (for testing).

    Returns:
        List of RetrievedChunk objects sorted by descending similarity score.
        Chunks below the similarity threshold are excluded.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    sim_threshold = threshold if threshold is not None else float(settings.SIMILARITY_THRESHOLD)
    limit = top_k if top_k > 0 else int(settings.TOP_K)

    try:
        # Generate query embedding using RETRIEVAL_QUERY task type
        embeddings = await embed_texts([clean_query], task_type="RETRIEVAL_QUERY")
        if not embeddings or not embeddings[0]:
            return []

        query_vector = list(embeddings[0])

        p = pool or await get_db_pool()
        rows = await p.fetch(
            RETRIEVAL_SQL,
            query_vector,
            sim_threshold,
            limit,
            timeout=float(settings.DB_TIMEOUT),
        )
    except Exception:
        logger.exception("Document retrieval failed (top_k=%d, threshold=%s).", limit, sim_threshold)
        raise

    results: list[RetrievedChunk] = []
    for row in rows:
        # Clamp score between 0.0 and 1.0 to respect Pydantic schema validation
        raw_score = float(row["score"])
        clamped_score = max(0.0, min(1.0, round(raw_score, 4)))

        results.append(
            RetrievedChunk(
                chunk_id=str(row["chunk_id"]),
                document_id=str(row["document_id"]),
                document_name=row["document_name"],
                page=row["page"],
                chunk_index=row["chunk_index"],
                text=row["text"],
                score=clamped_score,
            )
        )

    return results


async def search_documents(query: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Implementation of search_documents contract using retrieve_chunks."""
    return await retrieve_chunks(query=query, top_k=top_k)
