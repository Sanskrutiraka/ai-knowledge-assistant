"""Document upload, list, and delete endpoints.

Owned by Agent 1 (RAG).
Implements the contract specified in docs/API_CONTRACT.md:
- POST /documents: Upload PDF or TXT, max size limit (413), type check (415),
  idempotent ingestion (201 Created for new, 200 OK for duplicate).
- GET /documents: List all documents.
- DELETE /documents/{id}: Delete document and its cascading chunks, 404 if not found.
"""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any

import asyncpg
from fastapi import APIRouter, File, Response, UploadFile
from fastapi.responses import JSONResponse

from app.config import settings
from app.contracts import DeleteResponse, DocumentInfo, ErrorResponse
from app.rag import (
    CorruptFileError,
    EmptyDocumentError,
    FileTooLargeError,
    ScannedPDFError,
    UnsupportedFileTypeError,
    ingest_document_full,
)
import app.rag.store as store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".text"}
ALLOWED_MIME_TYPES = {"application/pdf", "text/plain", "application/octet-stream"}

_SECRET_URL_RE = re.compile(r"postgres(?:ql)?://[^\s'\"]+", re.IGNORECASE)


def _error_response(status_code: int, message: str) -> JSONResponse:
    """Return a contract-conformant JSON error response."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": status_code, "message": message}},
    )


def _classify_and_format_error(action: str, exc: Exception) -> tuple[int, str]:
    """Classify an unexpected exception into a safe HTTP status code and short message."""
    is_upstream = isinstance(
        exc,
        (asyncpg.PostgresError, OSError, asyncio.TimeoutError, TimeoutError, RuntimeError),
    )
    status_code = 502 if is_upstream else 500
    raw = _SECRET_URL_RE.sub("[redacted-db-url]", str(exc)).strip()
    detail = raw[:200] if raw else type(exc).__name__
    return status_code, f"{action} failed ({type(exc).__name__}): {detail}"


@router.post(
    "",
    response_model=DocumentInfo,
    status_code=201,
    responses={
        200: {"model": DocumentInfo, "description": "Duplicate document (idempotent, returns existing document)"},
        201: {"model": DocumentInfo, "description": "Newly uploaded and ingested document"},
        413: {"model": ErrorResponse, "description": "File too large (> 10 MB)"},
        415: {"model": ErrorResponse, "description": "Unsupported file type"},
        422: {"model": ErrorResponse, "description": "Empty, scanned, or corrupt document"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
        502: {"model": ErrorResponse, "description": "Upstream database or embedding error"},
    },
)
async def upload_document(
    response: Response,
    file: UploadFile = File(...),
) -> Any:
    """Upload a PDF or TXT document for ingestion.

    Returns 201 on new ingestion, or 200 with existing document info if duplicate content hash exists.
    Returns 413 if file exceeds size limit, 415 if unsupported file type, 422 if empty/scanned/corrupt,
    and 502/500 if embedding or database persistence fails.
    """
    filename = file.filename or "unknown.txt"
    suffix = Path(filename).suffix.lower()

    # Validate file type by extension and content_type
    content_type = (file.content_type or "").lower()
    if suffix not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_MIME_TYPES:
        return _error_response(
            415,
            f"Unsupported file type '{suffix or content_type}'. Only PDF and TXT files are supported.",
        )

    # Read file content
    content = await file.read()

    # Validate file size
    max_size = settings.MAX_FILE_SIZE
    if len(content) > max_size:
        return _error_response(
            413,
            f"File size ({len(content)} bytes) exceeds {max_size} byte limit.",
        )

    # Ingest document
    try:
        doc_info, is_new = await ingest_document_full(filename=filename, content=content)
    except FileTooLargeError as exc:
        return _error_response(413, str(exc))
    except UnsupportedFileTypeError as exc:
        return _error_response(415, str(exc))
    except (ScannedPDFError, EmptyDocumentError, CorruptFileError) as exc:
        return _error_response(422, str(exc))
    except Exception as exc:
        logger.exception("Document upload/ingestion failed for '%s'.", filename)
        status_code, message = _classify_and_format_error("Document ingestion", exc)
        return _error_response(status_code, message)

    response.status_code = 201 if is_new else 200
    return doc_info


@router.get(
    "",
    response_model=list[DocumentInfo],
    responses={
        500: {"model": ErrorResponse, "description": "Internal server error"},
        502: {"model": ErrorResponse, "description": "Database error"},
    },
)
async def list_documents() -> Any:
    """List all uploaded documents."""
    try:
        return await store.list_documents()
    except Exception as exc:
        logger.exception("Failed to list documents.")
        status_code, message = _classify_and_format_error("Listing documents", exc)
        return _error_response(status_code, message)


@router.delete(
    "/{document_id}",
    response_model=DeleteResponse,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse, "description": "Internal server error"},
        502: {"model": ErrorResponse, "description": "Database error"},
    },
)
async def delete_document(document_id: str) -> Any:
    """Delete a document and all its chunks."""
    try:
        deleted = await store.delete_document(document_id)
        if not deleted:
            return _error_response(404, "Document not found.")
        return DeleteResponse(deleted=True)
    except Exception as exc:
        logger.exception("Failed to delete document '%s'.", document_id)
        status_code, message = _classify_and_format_error("Deleting document", exc)
        return _error_response(status_code, message)
