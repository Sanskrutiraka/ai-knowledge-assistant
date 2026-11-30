"""
Typed Pydantic models and internal interface signatures for the AI Knowledge Assistant.

These models define every data boundary in the system: API responses, internal
function return types, and the shapes exchanged between modules. Other modules
import from here — this file imports from nothing in the project.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Document ingestion
# ---------------------------------------------------------------------------

class DocumentInfo(BaseModel):
    """Returned after a document is uploaded and ingested."""
    document_id: str = Field(..., description="UUID of the document.")
    filename: str = Field(..., description="Original filename.")
    pages: int = Field(..., ge=0, description="Number of pages (0 for TXT).")
    chunk_count: int = Field(..., ge=0, description="Number of chunks created.")


# ---------------------------------------------------------------------------
# RAG: chunks and retrieval
# ---------------------------------------------------------------------------

class Chunk(BaseModel):
    """A single text chunk from a document, before or after embedding."""
    chunk_id: str = Field(..., description="UUID of the chunk.")
    document_id: str = Field(..., description="UUID of the parent document.")
    page: int = Field(..., ge=0, description="Page number (0-based, 0 for TXT).")
    chunk_index: int = Field(..., ge=0, description="Index within the document.")
    text: str = Field(..., min_length=1, description="Chunk text content.")


class RetrievedChunk(BaseModel):
    """A chunk returned by similarity search, with its score."""
    chunk_id: str = Field(..., description="UUID of the chunk.")
    document_id: str = Field(..., description="UUID of the parent document.")
    document_name: str = Field(..., description="Original filename of the document.")
    page: int = Field(..., ge=0, description="Page number.")
    chunk_index: int = Field(..., ge=0, description="Index within the document.")
    text: str = Field(..., description="Chunk text content.")
    score: float = Field(..., ge=0.0, le=1.0, description="Cosine similarity score.")


class SourceRef(BaseModel):
    """A source reference shown to the user alongside an answer."""
    document: str = Field(..., description="Filename of the source document.")
    page: int = Field(..., ge=0, description="Page number.")
    snippet: str = Field(..., description="Relevant text snippet from the chunk.")
    score: float = Field(..., ge=0.0, le=1.0, description="Similarity score.")


class AnswerWithSources(BaseModel):
    """An LLM-generated answer grounded in retrieved chunks."""
    answer: str = Field(..., description="The generated answer text.")
    sources: list[SourceRef] = Field(default_factory=list, description="Source references.")


# ---------------------------------------------------------------------------
# MCP tools
# ---------------------------------------------------------------------------

class ToolSpec(BaseModel):
    """Schema of a single tool discovered from the MCP server."""
    name: str = Field(..., description="Tool name.")
    description: str = Field(..., description="Human-readable description.")
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="JSON Schema of the tool's input parameters.",
    )


class ToolCallRecord(BaseModel):
    """Record of a single tool invocation within an agent turn."""
    name: str = Field(..., description="Tool name that was called.")
    arguments: dict[str, Any] = Field(default_factory=dict, description="Arguments passed.")
    result: Any = Field(None, description="Tool execution result.")
    status: str = Field("success", description="'success' or 'error'.")


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class TraceStep(BaseModel):
    """One step in the agent's decision trace."""
    step: int = Field(..., ge=1, description="Step number.")
    decision: str = Field(..., description="What the agent decided and why.")


class AgentResponse(BaseModel):
    """Full response from the agent loop, returned to the API layer."""
    answer: str = Field(..., description="Final answer to the user.")
    route: str = Field(..., description="'rag', 'tool', or 'direct'.")
    sources: list[SourceRef] = Field(default_factory=list, description="RAG sources, if any.")
    tool_calls: list[ToolCallRecord] = Field(default_factory=list, description="Tools called.")
    trace: list[TraceStep] = Field(default_factory=list, description="Agent decision trace.")


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

class TaskOut(BaseModel):
    """A task stored in the database (created via the MCP create_task tool)."""
    task_id: str = Field(..., description="UUID of the task.")
    title: str = Field(..., description="Task title.")
    due_date: str | None = Field(None, description="ISO 8601 date (YYYY-MM-DD) or null.")
    notes: str | None = Field(None, description="Optional notes.")
    created_at: str = Field(..., description="ISO 8601 datetime of creation.")


# ---------------------------------------------------------------------------
# Chat request
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    """A single message in the conversation history."""
    role: str = Field(..., pattern="^(user|assistant)$", description="'user' or 'assistant'.")
    content: str = Field(..., min_length=1, description="Message content.")


class ChatRequest(BaseModel):
    """Request body for POST /chat."""
    message: str = Field(..., min_length=1, description="The user's question or instruction.")
    history: list[ChatMessage] = Field(default_factory=list, description="Previous conversation turns.")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    """Response for GET /health."""
    status: str = Field("ok")


class DepsHealthResponse(BaseModel):
    """Response for GET /health/deps."""
    database: str = Field("ok")
    gemini: str = Field("ok")
    mcp: str = Field("ok")


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------

class ErrorDetail(BaseModel):
    """Inner error object."""
    code: int = Field(..., description="HTTP status code.")
    message: str = Field(..., description="Human-readable error message.")


class ErrorResponse(BaseModel):
    """Standard error envelope used by all endpoints."""
    error: ErrorDetail


# ---------------------------------------------------------------------------
# Delete response
# ---------------------------------------------------------------------------

class DeleteResponse(BaseModel):
    """Response for DELETE /documents/{id}."""
    deleted: bool = Field(True)


# ---------------------------------------------------------------------------
# Internal interface signatures (for type-checking and documentation).
# Implementations live in their respective modules; these are the contracts.
# ---------------------------------------------------------------------------

async def ingest_document(filename: str, content: bytes) -> DocumentInfo:
    """Extract text, chunk, embed, and store a document. Returns metadata."""
    ...


async def search_documents(query: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Embed the query and retrieve the top-k most similar chunks."""
    ...


async def answer_from_context(question: str, chunks: list[RetrievedChunk]) -> AnswerWithSources:
    """Generate an answer grounded in the provided chunks."""
    ...


async def run_agent(message: str, history: list[ChatMessage]) -> AgentResponse:
    """Run the agent loop: route, call tools/RAG, and produce a final answer."""
    ...


async def mcp_list_tools() -> list[ToolSpec]:
    """List tools available on the MCP server."""
    ...


async def mcp_call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on the MCP server and return its result."""
    ...
