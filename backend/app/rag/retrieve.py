"""Retrieve relevant chunks by similarity search.

Owned by Agent 1 (RAG). This is a stub with the interface contract.
"""

from __future__ import annotations

from app.contracts import RetrievedChunk


async def retrieve_chunks(query: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Embed the query and find the top-k most similar chunks.

    Args:
        query: User's question text.
        top_k: Number of chunks to retrieve.

    Returns:
        List of RetrievedChunk objects sorted by descending similarity score.
        Chunks below the SIMILARITY_THRESHOLD are excluded.
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")
