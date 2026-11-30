"""Unit tests for text chunking.

Covers:
- Page boundary isolation (chunks never cross page boundaries)
- Overlap between consecutive chunks on the same page
- Short pages and tiny text (< 1000 characters)
- Long paragraphs and long sentences
- Sequential chunk indices across the document
- Empty page handling
"""

from __future__ import annotations

import pytest

from app.contracts import Chunk
from app.rag.chunk import chunk_pages


@pytest.mark.asyncio
async def test_chunk_page_boundaries_never_crossed() -> None:
    """Test that chunks never span across distinct pages."""
    pages = [
        (0, "Page 0 content. " * 30),  # approx 480 chars
        (1, "Page 1 content. " * 30),
        (2, "Page 2 content. " * 30),
    ]

    chunks = await chunk_pages("doc-123", pages, chunk_size=300, chunk_overlap=50)

    for chunk in chunks:
        if chunk.page == 0:
            assert "Page 1" not in chunk.text
            assert "Page 2" not in chunk.text
        elif chunk.page == 1:
            assert "Page 0" not in chunk.text
            assert "Page 2" not in chunk.text
        elif chunk.page == 2:
            assert "Page 0" not in chunk.text
            assert "Page 1" not in chunk.text


@pytest.mark.asyncio
async def test_chunk_overlap() -> None:
    """Test that consecutive chunks on the same page have text overlap."""
    long_text = (
        "Paragraph one is introducing the policy details for all employees. " * 10
        + "\n\n"
        + "Paragraph two is discussing the second stage of leave applications. " * 10
        + "\n\n"
        + "Paragraph three details the medical and compassionate provisions. " * 10
    )
    pages = [(0, long_text)]

    chunks = await chunk_pages("doc-123", pages, chunk_size=500, chunk_overlap=100)
    assert len(chunks) > 1

    for i in range(len(chunks) - 1):
        c1 = chunks[i].text
        c2 = chunks[i + 1].text
        # Check that some tail words from c1 exist near the beginning of c2
        tail_words = [w for w in c1[-100:].split() if len(w) > 4]
        overlap_found = any(w in c2[:200] for w in tail_words)
        assert overlap_found, f"Expected overlap between chunk {i} and {i+1}"


@pytest.mark.asyncio
async def test_chunk_tiny_and_short_pages() -> None:
    """Test that a short page produces exactly one chunk."""
    pages = [(0, "Short page content with only 40 characters.")]
    chunks = await chunk_pages("doc-123", pages, chunk_size=1000, chunk_overlap=200)

    assert len(chunks) == 1
    assert chunks[0].text == "Short page content with only 40 characters."
    assert chunks[0].page == 0
    assert chunks[0].chunk_index == 0
    assert chunks[0].document_id == "doc-123"


@pytest.mark.asyncio
async def test_chunk_empty_pages() -> None:
    """Test that empty or whitespace-only pages produce no chunks."""
    pages = [(0, ""), (1, "   \n\n\t  ")]
    chunks = await chunk_pages("doc-123", pages)
    assert len(chunks) == 0


@pytest.mark.asyncio
async def test_chunk_sequential_indices() -> None:
    """Test that chunk indices are strictly sequential across the document."""
    pages = [
        (0, "Content A " * 100),
        (1, "Content B " * 100),
        (2, "Content C " * 100),
    ]
    chunks = await chunk_pages("doc-123", pages, chunk_size=300, chunk_overlap=50)
    assert len(chunks) >= 3

    for idx, chunk in enumerate(chunks):
        assert chunk.chunk_index == idx
        assert isinstance(chunk, Chunk)
        assert chunk.document_id == "doc-123"
        assert len(chunk.text) > 0


@pytest.mark.asyncio
async def test_chunk_very_long_paragraph_and_sentence() -> None:
    """Test handling of a huge unbroken string or paragraph without standard sentence marks."""
    long_sentence = "UnbrokenWord" * 200  # 2400 chars unbroken
    pages = [(0, long_sentence)]

    chunks = await chunk_pages("doc-123", pages, chunk_size=500, chunk_overlap=50)
    assert len(chunks) >= 4
    for c in chunks:
        assert len(c.text) <= 600  # Within reasonable bounds
