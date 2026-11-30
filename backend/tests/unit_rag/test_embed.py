"""Unit tests for embedding generation and retry logic with fakes.

No real Gemini API calls are made.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.rag.embed import _embed_batch_with_retry, embed_texts


@pytest.mark.asyncio
async def test_embed_batch_retry_on_rate_limit() -> None:
    """Test exponential backoff retry when Gemini API returns 429 Resource Exhausted."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_item = MagicMock()
    mock_item.values = [0.01] * 768
    mock_response.embeddings = [mock_item]

    # First call raises 429, second call succeeds
    mock_client.aio.models.embed_content = AsyncMock(
        side_effect=[
            RuntimeError("429 Resource Exhausted: Quota exceeded"),
            mock_response,
        ]
    )

    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        embeddings = await _embed_batch_with_retry(
            client=mock_client,
            texts=["test chunk"],
            task_type="RETRIEVAL_DOCUMENT",
            max_retries=3,
            base_delay=0.01,
        )

        assert len(embeddings) == 1
        assert len(embeddings[0]) == 768
        assert mock_client.aio.models.embed_content.call_count == 2
        assert mock_sleep.call_count == 1


@pytest.mark.asyncio
async def test_embed_texts_empty_input() -> None:
    """Test that embedding an empty list returns empty list immediately."""
    res = await embed_texts([])
    assert res == []


@pytest.mark.asyncio
async def test_embed_texts_batching() -> None:
    """Test that inputs larger than batch_size are batched."""
    texts = [f"Text piece {i}" for i in range(10)]

    with patch("app.rag.embed._embed_batch_with_retry", new_callable=AsyncMock) as mock_batch:
        mock_batch.side_effect = lambda client, texts, task_type: [[0.1] * 768 for _ in texts]

        res = await embed_texts(texts, task_type="RETRIEVAL_DOCUMENT", batch_size=4)

        assert len(res) == 10
        # 10 items with batch_size 4 should trigger 3 batch calls: 4, 4, 2
        assert mock_batch.call_count == 3
