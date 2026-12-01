"""Embedding generation using Gemini's embedding model.

Owned by Agent 1 (RAG).
Generates embeddings using the official google-genai SDK, batched, with
configurable model and dimension (768), retrieval task types for documents and queries,
per-call timeout, and retry with exponential backoff and jitter on rate limits and
transient errors.
"""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)

# Singleton client instance
_client: genai.Client | None = None


def get_genai_client() -> genai.Client:
    """Return the genai client singleton."""
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def _is_retryable_error(exc: Exception) -> bool:
    """Check if exception is a transient error or rate limit eligible for retry."""
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError, ConnectionError)):
        return True

    err_str = str(exc).lower()
    retryable_keywords = [
        "429",
        "resource_exhausted",
        "quota",
        "rate limit",
        "500",
        "502",
        "503",
        "504",
        "unavailable",
        "deadline_exceeded",
        "timeout",
        "overloaded",
    ]
    return any(keyword in err_str for keyword in retryable_keywords)


async def _embed_batch_with_retry(
    client: genai.Client,
    texts: list[str],
    task_type: str,
    max_retries: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 16.0,
) -> list[list[float]]:
    """Embed a single batch of texts with retry, backoff, and jitter."""
    if not texts:
        return []

    # Format contents as list of Content items for batch embedding
    contents = [
        types.Content(parts=[types.Part.from_text(text=t)])
        for t in texts
    ]

    config = types.EmbedContentConfig(
        output_dimensionality=settings.EMBEDDING_DIMENSION,
        task_type=task_type,
    )

    last_exc: Exception | None = None

    for attempt in range(max_retries):
        try:
            # Per-call timeout
            response = await asyncio.wait_for(
                client.aio.models.embed_content(
                    model=settings.EMBEDDING_MODEL,
                    contents=contents,
                    config=config,
                ),
                timeout=float(settings.EMBEDDING_TIMEOUT),
            )

            if not response.embeddings:
                raise ValueError("Embedding model returned empty embeddings list.")

            vectors = [list(item.values) for item in response.embeddings]
            if len(vectors) != len(texts):
                raise ValueError(
                    f"Embedding count mismatch: expected {len(texts)}, got {len(vectors)}."
                )
            for vec in vectors:
                if len(vec) != settings.EMBEDDING_DIMENSION:
                    raise ValueError(
                        f"Embedding dimension mismatch: expected {settings.EMBEDDING_DIMENSION}, got {len(vec)}."
                    )
            return vectors

        except Exception as exc:
            last_exc = exc
            if attempt < max_retries - 1 and _is_retryable_error(exc):
                jitter = random.uniform(0.1, 0.75)
                backoff = min(base_delay * (2 ** attempt) + jitter, max_delay)
                logger.warning(
                    "Embedding attempt %d/%d failed with %s. Retrying in %.2fs...",
                    attempt + 1,
                    max_retries,
                    exc,
                    backoff,
                )
                await asyncio.sleep(backoff)
            else:
                logger.exception(
                    "Embedding attempt %d/%d failed (model=%s, dim=%d)",
                    attempt + 1,
                    max_retries,
                    settings.EMBEDDING_MODEL,
                    settings.EMBEDDING_DIMENSION,
                )
                break

    raise RuntimeError(
        f"Failed to generate embeddings after {max_retries} attempts: {last_exc}"
    ) from last_exc


async def embed_texts(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
    batch_size: int | None = None,
) -> list[list[float]]:
    """Generate embeddings for a batch of texts using Gemini embedding model.

    Args:
        texts: List of text strings to embed.
        task_type: "RETRIEVAL_DOCUMENT" for indexing, "RETRIEVAL_QUERY" for search.
        batch_size: Maximum texts per API request (defaults to settings.EMBEDDING_BATCH_SIZE).

    Returns:
        List of embedding vectors (each length = settings.EMBEDDING_DIMENSION).
    """
    if not texts:
        return []

    effective_batch_size = batch_size if batch_size is not None else settings.EMBEDDING_BATCH_SIZE
    client = get_genai_client()
    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), effective_batch_size):
        batch = texts[i : i + effective_batch_size]
        batch_embeddings = await _embed_batch_with_retry(
            client=client,
            texts=batch,
            task_type=task_type,
        )
        all_embeddings.extend(batch_embeddings)

    return all_embeddings
