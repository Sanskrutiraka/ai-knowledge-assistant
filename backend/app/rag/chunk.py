"""Text chunking with overlap, respecting page and paragraph boundaries.

Owned by Agent 1 (RAG). This is a stub with the interface contract.
"""

from __future__ import annotations

from app.contracts import Chunk


async def chunk_pages(
    document_id: str,
    pages: list[tuple[int, str]],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[Chunk]:
    """Split extracted pages into overlapping chunks.

    Args:
        document_id: UUID of the parent document.
        pages: List of (page_number, page_text) from extraction.
        chunk_size: Target chunk size in characters.
        chunk_overlap: Overlap between consecutive chunks.

    Returns:
        List of Chunk objects with text, page, and chunk_index set.
        Chunks never cross page boundaries.
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")
