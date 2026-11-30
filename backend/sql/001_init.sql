-- 001_init.sql
-- Initial schema for the AI Knowledge Assistant.
-- Run against a Supabase Postgres instance (or any PostgreSQL 15+ with pgvector).
--
-- This script is idempotent: safe to run multiple times.

-- Enable the pgvector extension (Supabase pre-installs it; this is a no-op there).
CREATE EXTENSION IF NOT EXISTS vector;

-- -------------------------------------------------------------------------
-- documents: metadata for each uploaded file
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename        TEXT        NOT NULL,
    content_hash    TEXT        NOT NULL UNIQUE,  -- SHA-256 hex digest for idempotent ingestion
    pages           INTEGER     NOT NULL DEFAULT 0,
    chunk_count     INTEGER     NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index for quick lookups by content hash (idempotency check).
CREATE INDEX IF NOT EXISTS idx_documents_content_hash ON documents (content_hash);

-- -------------------------------------------------------------------------
-- chunks: text segments with their embedding vectors
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     UUID        NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page            INTEGER     NOT NULL DEFAULT 0,
    chunk_index     INTEGER     NOT NULL DEFAULT 0,
    text            TEXT        NOT NULL,
    embedding       vector(768),  -- 768-d from gemini-embedding-2 with output_dimensionality=768 (under 2000 HNSW limit)
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Foreign key index for cascading deletes and document-scoped queries.
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);

-- HNSW index for fast approximate nearest-neighbour search using cosine distance.
-- pgvector supports HNSW on vector columns up to 2000 dimensions; 768 is well within limit.
-- Operator class: vector_cosine_ops  (cosine distance operator: <=>).
-- m=16 and ef_construction=64 are good defaults for moderate dataset sizes.
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON chunks
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- -------------------------------------------------------------------------
-- tasks: tasks created via the MCP create_task tool
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tasks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title           TEXT        NOT NULL,
    due_date        DATE,                -- optional
    notes           TEXT,                -- optional
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
