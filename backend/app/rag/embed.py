"""Embedding generation using Gemini's embedding model.

Owned by Agent 1 (RAG). This is a stub with the interface contract.
"""

from __future__ import annotations


async def embed_texts(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Generate embeddings for a batch of texts using gemini-embedding-2.

    Args:
        texts: List of text strings to embed.
        task_type: "RETRIEVAL_DOCUMENT" for indexing, "RETRIEVAL_QUERY" for search.
                   With gemini-embedding-2, task instruction prefixing
                   (e.g. 'task: document retrieval | text: ...' vs 'task: search result | query: ...')
                   is handled by formatting the input contents.

    Returns:
        List of embedding vectors (each a list of floats with length = EMBEDDING_DIMENSION, 768).

    Uses exponential backoff for rate-limit (429) and transient errors.
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")
