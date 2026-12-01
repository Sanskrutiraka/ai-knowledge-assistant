"""RAG package for AI Knowledge Assistant.

Owned by Agent 1 (RAG).
Exports internal contracts and high-level pipeline functions.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from pathlib import Path

from app.config import settings
from app.contracts import AnswerWithSources, DocumentInfo, RetrievedChunk
from app.rag.answer import answer_from_context, generate_answer
from app.rag.chunk import chunk_pages
from app.rag.embed import embed_texts
from app.rag.extract import (
    CorruptFileError,
    EmptyDocumentError,
    ExtractionError,
    FileTooLargeError,
    ScannedPDFError,
    UnsupportedFileTypeError,
    extract_document,
)
from app.rag.retrieve import retrieve_chunks, search_documents
from app.rag.store import (
    delete_document,
    get_document_by_hash,
    list_documents,
    save_document_and_chunks,
)


logger = logging.getLogger(__name__)


async def ingest_document_full(
    filename: str,
    content: bytes,
) -> tuple[DocumentInfo, bool]:
    """Ingest a document end-to-end, returning DocumentInfo and whether it was newly inserted.

    Args:
        filename: Original file name.
        content: Raw bytes of the uploaded file.

    Returns:
        Tuple of (DocumentInfo, is_new: bool).
    """
    content_hash = hashlib.sha256(content).hexdigest()

    try:
        # Idempotent fast-path: return existing document if hash matches
        existing = await get_document_by_hash(content_hash)
        if existing is not None:
            return existing, False

        # Extract text
        pages = await extract_document(filename, content)

        suffix = Path(filename).suffix.lower()
        page_count = 0 if suffix in (".txt", ".text") else len(pages)

        # Chunk text
        doc_id = str(uuid.uuid4())
        chunks = await chunk_pages(
            document_id=doc_id,
            pages=pages,
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )

        # Embed chunks
        chunk_texts = [c.text for c in chunks]
        embeddings = await embed_texts(chunk_texts, task_type="RETRIEVAL_DOCUMENT")

        # Store in database
        doc_info, is_new = await save_document_and_chunks(
            document_id=doc_id,
            filename=filename,
            content_hash=content_hash,
            pages=page_count,
            chunks=chunks,
            embeddings=embeddings,
        )

        return doc_info, is_new
    except (
        CorruptFileError,
        EmptyDocumentError,
        FileTooLargeError,
        ScannedPDFError,
        UnsupportedFileTypeError,
    ):
        raise
    except Exception:
        logger.exception("Document ingestion failed for '%s'.", filename)
        raise


async def ingest_document(filename: str, content: bytes) -> DocumentInfo:
    """Extract text, chunk, embed, and store a document. Returns metadata."""
    doc_info, _ = await ingest_document_full(filename, content)
    return doc_info


__all__ = [
    "CorruptFileError",
    "EmptyDocumentError",
    "ExtractionError",
    "FileTooLargeError",
    "ScannedPDFError",
    "UnsupportedFileTypeError",
    "answer_from_context",
    "chunk_pages",
    "delete_document",
    "embed_texts",
    "extract_document",
    "generate_answer",
    "ingest_document",
    "ingest_document_full",
    "list_documents",
    "retrieve_chunks",
    "search_documents",
]
