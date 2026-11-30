"""Text extraction from PDF and TXT files.

Owned by Agent 1 (RAG). This is a stub with the interface contract.
"""

from __future__ import annotations


async def extract_text_from_pdf(content: bytes) -> list[tuple[int, str]]:
    """Extract text from a PDF file, page by page.

    Args:
        content: Raw PDF bytes.

    Returns:
        List of (page_number, page_text) tuples (0-based page numbers).

    Raises:
        ValueError: If the PDF has no extractable text (scanned PDF).
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")


async def extract_text_from_txt(content: bytes) -> list[tuple[int, str]]:
    """Read a TXT file as UTF-8.

    Args:
        content: Raw file bytes.

    Returns:
        List with a single (0, full_text) tuple.
    """
    raise NotImplementedError("Stub — Agent 1 will implement this.")
