"""Document upload, list, and delete endpoints (stub implementation)."""

from __future__ import annotations

from fastapi import APIRouter, UploadFile, File

from app.contracts import DeleteResponse, DocumentInfo, ErrorResponse

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "",
    response_model=DocumentInfo,
    status_code=201,
    responses={
        200: {"model": DocumentInfo, "description": "Duplicate document (idempotent, returns existing document)"},
        201: {"model": DocumentInfo, "description": "Newly uploaded and ingested document"},
    },
)
async def upload_document(file: UploadFile = File(...)) -> DocumentInfo:
    """Upload a PDF or TXT document for ingestion.

    Returns 201 on new ingestion, or 200 with existing document info if duplicate content hash exists.
    Stub: returns fixed sample data matching the API contract.
    Agent 1 (RAG) will replace this with real extraction, chunking, and embedding.
    """
    return DocumentInfo(
        document_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        filename=file.filename or "unknown.txt",
        pages=12,
        chunk_count=47,
    )


@router.get("", response_model=list[DocumentInfo])
async def list_documents() -> list[DocumentInfo]:
    """List all uploaded documents.

    Stub: returns a single sample document.
    """
    return [
        DocumentInfo(
            document_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
            filename="hr_policy.pdf",
            pages=12,
            chunk_count=47,
        )
    ]


@router.delete(
    "/{document_id}",
    response_model=DeleteResponse,
    responses={404: {"model": ErrorResponse}},
)
async def delete_document(document_id: str) -> DeleteResponse:
    """Delete a document and all its chunks.

    Stub: always returns success.
    """
    return DeleteResponse(deleted=True)
