"""Unit tests for text extraction (PDF and TXT).

Covers:
- Sample PDF extraction from eval/
- Sample TXT extraction from eval/
- Encoding fallback (UTF-8 to latin-1)
- Typed error for file size > 10 MB
- Typed error for unsupported file types
- Typed error for corrupt files
- Typed error for scanned / empty PDFs
- Typed error for empty TXT
"""

from __future__ import annotations

import io
from pathlib import Path
import pypdf
import pytest

from app.rag.extract import (
    CorruptFileError,
    EmptyDocumentError,
    FileTooLargeError,
    ScannedPDFError,
    UnsupportedFileTypeError,
    extract_document,
    extract_text_from_pdf,
    extract_text_from_txt,
)

EVAL_DIR = Path(__file__).resolve().parent.parent.parent.parent / "eval"


@pytest.mark.asyncio
async def test_extract_sample_pdf() -> None:
    """Test extracting sample_hr_policy.pdf from eval directory."""
    pdf_path = EVAL_DIR / "sample_hr_policy.pdf"
    assert pdf_path.exists(), f"Sample PDF not found at {pdf_path}"

    content = pdf_path.read_bytes()
    pages = await extract_text_from_pdf(content)

    assert len(pages) == 3
    # Page numbers are 0-based
    assert pages[0][0] == 0
    assert pages[1][0] == 1
    assert pages[2][0] == 2

    # Check content of pages
    assert "Working Hours" in pages[0][1]
    assert "Annual Leave Policy" in pages[1][1]
    assert "20 working days" in pages[1][1]
    assert "Sick Leave" in pages[2][1]


@pytest.mark.asyncio
async def test_extract_sample_txt() -> None:
    """Test extracting sample_hr_policy.txt from eval directory."""
    txt_path = EVAL_DIR / "sample_hr_policy.txt"
    assert txt_path.exists(), f"Sample TXT not found at {txt_path}"

    content = txt_path.read_bytes()
    pages = await extract_text_from_txt(content)

    assert len(pages) == 1
    assert pages[0][0] == 0
    assert "Annual Leave Policy" in pages[0][1]
    assert "20 working days" in pages[0][1]


@pytest.mark.asyncio
async def test_extract_txt_latin1_fallback() -> None:
    """Test fallback decoding for non-UTF-8 text files."""
    # Latin-1 character é (\xe9) invalid in bare UTF-8 sequence
    latin1_bytes = "Réglementation intérieure et congé annuel: 20 jours.".encode("latin-1")
    pages = await extract_text_from_txt(latin1_bytes)
    assert len(pages) == 1
    assert "congé annuel" in pages[0][1]


@pytest.mark.asyncio
async def test_extract_file_too_large() -> None:
    """Test that files > 10 MB raise FileTooLargeError."""
    large_bytes = b"A" * (10 * 1024 * 1024 + 1)
    with pytest.raises(FileTooLargeError):
        await extract_document("large.txt", large_bytes)


@pytest.mark.asyncio
async def test_extract_unsupported_type() -> None:
    """Test that unsupported file types raise UnsupportedFileTypeError."""
    with pytest.raises(UnsupportedFileTypeError):
        await extract_document("document.docx", b"dummy docx bytes")

    with pytest.raises(UnsupportedFileTypeError):
        await extract_document("data.csv", b"col1,col2\n1,2")


@pytest.mark.asyncio
async def test_extract_corrupt_pdf() -> None:
    """Test that malformed PDF bytes raise CorruptFileError."""
    corrupt_bytes = b"%PDF-1.4 completely invalid truncated garbage"
    with pytest.raises(CorruptFileError):
        await extract_text_from_pdf(corrupt_bytes)


@pytest.mark.asyncio
async def test_extract_scanned_pdf_error() -> None:
    """Test that a PDF with blank pages (no extractable text) raises ScannedPDFError."""
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    blank_pdf = buf.getvalue()

    with pytest.raises(ScannedPDFError):
        await extract_text_from_pdf(blank_pdf)


@pytest.mark.asyncio
async def test_extract_empty_txt_error() -> None:
    """Test that empty or whitespace-only TXT raises EmptyDocumentError."""
    with pytest.raises(EmptyDocumentError):
        await extract_text_from_txt(b"")

    with pytest.raises(EmptyDocumentError):
        await extract_text_from_txt(b"   \n\n\t   ")
