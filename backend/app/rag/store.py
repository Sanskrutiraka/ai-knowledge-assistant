"""Store chunks and their embeddings in pgvector.

Owned by Agent 1 (RAG). This is a stub with the interface contract.
"""

from __future__ import annotations

from app.contracts import Chunk


async def store_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> int:
    """Insert chunks and their embedding vectors into the database.

    Args:
        chunks: List of Chunk objects (must have chunk_id, document_id, page, chunk_index, text).
        embeddings: Corresponding embedding vectors.

    Returns:
        Number of rows inserted.
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")
