"""Text extraction from PDF and TXT files.

Owned by Agent 1 (RAG).
Handles PDF (page by page via pypdf) and TXT (UTF-8 with latin-1 fallback).
Raises clear typed errors for empty/scanned PDFs, corrupt files, unsupported types,
and files exceeding 10 MB.
"""

from __future__ import annotations

import io
from pathlib import Path
import pypdf
from pypdf.errors import PdfReadError

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


class ExtractionError(Exception):
    """Base exception for extraction errors."""
    status_code: int = 422

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code


class FileTooLargeError(ExtractionError):
    """Raised when file size exceeds 10 MB limit."""
    status_code: int = 413


class UnsupportedFileTypeError(ExtractionError):
    """Raised when file type is not supported (only PDF and TXT allowed)."""
    status_code: int = 415


class CorruptFileError(ExtractionError):
    """Raised when file is malformed or unreadable."""
    status_code: int = 422


class ScannedPDFError(ExtractionError):
    """Raised when PDF contains no extractable text (e.g. scanned document)."""
    status_code: int = 422


class EmptyDocumentError(ExtractionError):
    """Raised when file contains no text content."""
    status_code: int = 422


def validate_file_size(content: bytes) -> None:
    """Validate that content does not exceed the 10 MB limit."""
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError(
            f"File size ({len(content)} bytes) exceeds the 10 MB limit ({MAX_FILE_SIZE_BYTES} bytes)."
        )


async def extract_text_from_pdf(content: bytes) -> list[tuple[int, str]]:
    """Extract text from a PDF file, page by page.

    Args:
        content: Raw PDF bytes.

    Returns:
        List of (page_number, page_text) tuples (0-based page numbers).

    Raises:
        FileTooLargeError: If file exceeds 10 MB.
        CorruptFileError: If the PDF is malformed or corrupt.
        ScannedPDFError: If the PDF has no extractable text across all pages.
    """
    validate_file_size(content)

    if not content:
        raise EmptyDocumentError("PDF file is empty (0 bytes).")

    try:
        reader = pypdf.PdfReader(io.BytesIO(content))
    except (PdfReadError, Exception) as exc:
        raise CorruptFileError(f"Corrupt or invalid PDF file: {exc}") from exc

    if len(reader.pages) == 0:
        raise ScannedPDFError("PDF has no extractable text. Scanned PDFs are not supported.")

    pages_text: list[tuple[int, str]] = []
    total_text_len = 0

    for idx, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise CorruptFileError(f"Failed to read page {idx}: {exc}") from exc
        stripped = text.strip()
        total_text_len += len(stripped)
        pages_text.append((idx, stripped))

    if total_text_len == 0:
        raise ScannedPDFError("PDF has no extractable text. Scanned PDFs are not supported.")

    return pages_text


async def extract_text_from_txt(content: bytes) -> list[tuple[int, str]]:
    """Read a TXT file as UTF-8 with fallback to latin-1.

    Args:
        content: Raw file bytes.

    Returns:
        List with a single (0, full_text) tuple.

    Raises:
        FileTooLargeError: If file exceeds 10 MB.
        EmptyDocumentError: If text is empty or whitespace only.
    """
    validate_file_size(content)

    if not content:
        raise EmptyDocumentError("TXT file is empty (0 bytes).")

    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = content.decode("latin-1")
        except Exception as exc:
            raise CorruptFileError(f"Failed to decode text file: {exc}") from exc

    stripped = text.strip()
    if not stripped:
        raise EmptyDocumentError("Document contains no text.")

    return [(0, stripped)]


async def extract_document(filename: str, content: bytes) -> list[tuple[int, str]]:
    """Extract text from document based on file extension.

    Args:
        filename: Document filename with extension.
        content: Raw document bytes.

    Returns:
        List of (page_number, text) tuples.

    Raises:
        FileTooLargeError: If file exceeds 10 MB.
        UnsupportedFileTypeError: If file is not PDF or TXT.
        CorruptFileError: If file cannot be parsed.
        ScannedPDFError: If PDF has no extractable text.
        EmptyDocumentError: If document contains no text.
    """
    validate_file_size(content)

    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return await extract_text_from_pdf(content)
    elif suffix in (".txt", ".text"):
        return await extract_text_from_txt(content)
    else:
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix}'. Only PDF and TXT files are supported."
        )
