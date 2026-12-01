"""Store documents and chunks with pgvector embeddings in PostgreSQL.

Owned by Agent 1 (RAG).
Handles document metadata, chunk text, and pgvector embeddings using parameterised SQL only.
Ingestion is strictly idempotent based on SHA-256 content hash.
Deleting a document removes its chunks (via CASCADE foreign key).
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

import asyncpg

from app.config import settings
from app.contracts import Chunk, DocumentInfo
import app.db as db_module

logger = logging.getLogger(__name__)


async def get_db_pool() -> asyncpg.Pool:
    """Get initialized database pool, lazily initializing if not already done."""
    if db_module.pool is None:
        await db_module.init_pool(settings.DATABASE_URL, timeout=float(settings.DB_TIMEOUT))
    return await db_module.get_pool()


async def get_document_by_hash(
    content_hash: str,
    pool: asyncpg.Pool | None = None,
) -> DocumentInfo | None:
    """Find an existing document by its content hash.

    Args:
        content_hash: SHA-256 hex digest.
        pool: Optional pool (for testing).

    Returns:
        DocumentInfo if found, None otherwise.
    """
    p = pool or await get_db_pool()
    query = """
        SELECT id, filename, pages, chunk_count
        FROM documents
        WHERE content_hash = $1
        LIMIT 1;
    """
    row = await p.fetchrow(query, content_hash, timeout=float(settings.DB_TIMEOUT))
    if not row:
        return None

    return DocumentInfo(
        document_id=str(row["id"]),
        filename=row["filename"],
        pages=row["pages"],
        chunk_count=row["chunk_count"],
    )


async def save_document_and_chunks(
    document_id: str,
    filename: str,
    content_hash: str,
    pages: int,
    chunks: list[Chunk],
    embeddings: list[list[float]],
    pool: asyncpg.Pool | None = None,
) -> tuple[DocumentInfo, bool]:
    """Save document metadata and chunks idempotently.

    If a document with the same content_hash already exists, returns the existing
    DocumentInfo and False (indicating duplicate). Otherwise inserts document and chunks
    in a single transaction and returns the new DocumentInfo and True.

    Args:
        document_id: UUID string for the document.
        filename: Original file name.
        content_hash: SHA-256 hex digest.
        pages: Number of pages (0 for TXT).
        chunks: List of Chunk objects.
        embeddings: List of embedding vectors.
        pool: Optional pool (for testing).

    Returns:
        Tuple of (DocumentInfo, is_new: bool).
    """
    p = pool or await get_db_pool()

    # Check for existing document by hash first (idempotent ingestion)
    existing = await get_document_by_hash(content_hash, pool=p)
    if existing is not None:
        return existing, False

    doc_uuid = uuid.UUID(document_id)
    chunk_count = len(chunks)

    insert_doc_sql = """
        INSERT INTO documents (id, filename, content_hash, pages, chunk_count)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (content_hash) DO NOTHING
        RETURNING id, filename, pages, chunk_count;
    """

    insert_chunk_sql = """
        INSERT INTO chunks (id, document_id, page, chunk_index, text, embedding)
        VALUES ($1, $2, $3, $4, $5, $6::vector);
    """

    chunk_records = [
        (
            uuid.UUID(chunk.chunk_id),
            doc_uuid,
            chunk.page,
            chunk.chunk_index,
            chunk.text,
            emb,
        )
        for chunk, emb in zip(chunks, embeddings)
    ]

    async with p.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                insert_doc_sql,
                doc_uuid,
                filename,
                content_hash,
                pages,
                chunk_count,
                timeout=float(settings.DB_TIMEOUT),
            )

            if row is None:
                # Concurrent upload conflict on content_hash: fetch existing using same connection
                existing_row = await conn.fetchrow(
                    "SELECT id, filename, pages, chunk_count FROM documents WHERE content_hash = $1 LIMIT 1;",
                    content_hash,
                    timeout=float(settings.DB_TIMEOUT),
                )
                if existing_row:
                    return (
                        DocumentInfo(
                            document_id=str(existing_row["id"]),
                            filename=existing_row["filename"],
                            pages=existing_row["pages"],
                            chunk_count=existing_row["chunk_count"],
                        ),
                        False,
                    )
                raise RuntimeError("Failed to insert document and could not find duplicate.")

            if chunk_records:
                await conn.executemany(
                    insert_chunk_sql,
                    chunk_records,
                    timeout=float(settings.DB_TIMEOUT * 2),
                )

    return DocumentInfo(
        document_id=str(row["id"]),
        filename=row["filename"],
        pages=row["pages"],
        chunk_count=row["chunk_count"],
    ), True


async def store_chunks(
    chunks: list[Chunk],
    embeddings: list[list[float]],
    pool: asyncpg.Pool | None = None,
) -> int:
    """Insert chunks and their embedding vectors into the database.

    Args:
        chunks: List of Chunk objects.
        embeddings: Corresponding embedding vectors.
        pool: Optional pool (for testing).

    Returns:
        Number of rows inserted.
    """
    if not chunks:
        return 0

    p = pool or await get_db_pool()
    insert_chunk_sql = """
        INSERT INTO chunks (id, document_id, page, chunk_index, text, embedding)
        VALUES ($1, $2, $3, $4, $5, $6::vector);
    """

    records = [
        (
            uuid.UUID(c.chunk_id),
            uuid.UUID(c.document_id),
            c.page,
            c.chunk_index,
            c.text,
            emb,
        )
        for c, emb in zip(chunks, embeddings)
    ]

    async with p.acquire() as conn:
        await conn.executemany(
            insert_chunk_sql,
            records,
            timeout=float(settings.DB_TIMEOUT * 2),
        )

    return len(records)


async def list_documents(pool: asyncpg.Pool | None = None) -> list[DocumentInfo]:
    """List all stored documents ordered by creation time descending.

    Args:
        pool: Optional pool (for testing).

    Returns:
        List of DocumentInfo objects.
    """
    p = pool or await get_db_pool()
    query = """
        SELECT id, filename, pages, chunk_count
        FROM documents
        ORDER BY created_at DESC;
    """
    rows = await p.fetch(query, timeout=float(settings.DB_TIMEOUT))
    return [
        DocumentInfo(
            document_id=str(row["id"]),
            filename=row["filename"],
            pages=row["pages"],
            chunk_count=row["chunk_count"],
        )
        for row in rows
    ]


async def delete_document(
    document_id: str,
    pool: asyncpg.Pool | None = None,
) -> bool:
    """Delete a document and all its cascading chunks by ID.

    Args:
        document_id: UUID of document to delete.
        pool: Optional pool (for testing).

    Returns:
        True if document was found and deleted, False if not found.
    """
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        return False

    p = pool or await get_db_pool()
    query = "DELETE FROM documents WHERE id = $1 RETURNING id;"
    row = await p.fetchrow(query, doc_uuid, timeout=float(settings.DB_TIMEOUT))
    return row is not None
