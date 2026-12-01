"""
Configuration loaded from environment variables with validation.

Usage:
    from app.config import settings
    print(settings.GEMINI_API_KEY)

All variables must be present in the environment (or .env file for local dev).
Missing or invalid required variables raise a clear error at startup, naming the variable.
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- API ---
    API_KEY: str = Field(
        ...,
        description="Shared secret for X-API-Key header authentication.",
    )

    # --- Gemini ---
    GEMINI_API_KEY: str = Field(
        ...,
        description="Google AI Studio API key for Gemini.",
    )
    LLM_MODEL: str = Field(
        "gemini-3.5-flash-lite",
        description="Gemini chat model name (e.g. gemini-3.5-flash-lite, gemini-3.8-flash).",
    )
    LLM_FALLBACK_MODEL: str = Field(
        "gemini-3.8-flash",
        description="Fallback Gemini chat model name if primary fails with retryable error.",
    )
    EMBEDDING_MODEL: str = Field(
        "gemini-embedding-2",
        description="Gemini embedding model name.",
    )
    EMBEDDING_DIMENSION: int = Field(
        768,
        ge=1,
        le=2000,
        description="Output dimensionality for embeddings (768 matches vector(768) column and HNSW limit).",
    )
    EMBEDDING_BATCH_SIZE: int = Field(
        32,
        ge=1,
        le=100,
        description="Maximum number of texts per Gemini embedding API batch.",
    )

    # --- Database (Supabase Postgres) ---
    DATABASE_URL: str = Field(
        ...,
        description="PostgreSQL connection string (postgresql://user:pass@host:port/db).",
    )

    # --- MCP Server ---
    MCP_SERVER_PATH: str = Field(
        "mcp_server/server.py",
        description="Path to the MCP server script (relative to project root).",
    )

    # --- RAG ---
    CHUNK_SIZE: int = Field(
        1000,
        ge=100,
        le=5000,
        description="Target chunk size in characters.",
    )
    CHUNK_OVERLAP: int = Field(
        200,
        ge=0,
        le=1000,
        description="Overlap between consecutive chunks in characters.",
    )
    SIMILARITY_THRESHOLD: float = Field(
        0.3,
        ge=0.0,
        le=1.0,
        description="Minimum similarity score to include a chunk in results.",
    )
    TOP_K: int = Field(
        5,
        ge=1,
        le=20,
        description="Number of chunks to retrieve.",
    )

    # --- Agent ---
    MAX_AGENT_STEPS: int = Field(
        4,
        ge=1,
        le=10,
        description="Maximum tool-calling iterations per agent request.",
    )
    DEFAULT_TIMEZONE: str = Field(
        "Asia/Kolkata",
        description="Default timezone for date/time resolution.",
    )

    # --- Timeouts (seconds) ---
    LLM_TIMEOUT: int = Field(30, ge=1, le=300, description="Timeout for LLM calls.")
    EMBEDDING_TIMEOUT: int = Field(10, ge=1, le=300, description="Timeout for embedding calls.")
    DB_TIMEOUT: int = Field(5, ge=1, le=120, description="Timeout for database calls.")
    MCP_TIMEOUT: int = Field(10, ge=1, le=120, description="Timeout for MCP tool calls.")

    # --- Server ---
    HOST: str = Field("0.0.0.0", description="Server bind host.")
    PORT: int = Field(10000, ge=1, le=65535, description="Server bind port (Render requires 10000).")
    LOG_LEVEL: str = Field("info", description="Logging level.")

    # --- Upload ---
    MAX_FILE_SIZE: int = Field(
        10 * 1024 * 1024,
        ge=1024,
        description="Maximum upload file size in bytes (10 MB).",
    )

    @field_validator("API_KEY", "GEMINI_API_KEY", "LLM_MODEL", "EMBEDDING_MODEL")
    @classmethod
    def validate_non_empty_str(cls, v: str, info) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"{info.field_name} must be a non-empty string.")
        return v.strip()

    @field_validator("EMBEDDING_DIMENSION")
    @classmethod
    def validate_embedding_dimension(cls, v: int) -> int:
        if v != 768:
            raise ValueError(
                f"EMBEDDING_DIMENSION must be 768 to match the database vector(768) schema (got {v})."
            )
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        cleaned = v.strip() if isinstance(v, str) else ""
        if not cleaned:
            raise ValueError("DATABASE_URL must be a non-empty PostgreSQL connection URL.")
        if not cleaned.startswith(("postgresql://", "postgres://")):
            raise ValueError(
                f"DATABASE_URL must start with 'postgresql://' or 'postgres://', got: {cleaned[:20]}..."
            )
        parsed = urlparse(cleaned)
        if not parsed.hostname:
            raise ValueError("DATABASE_URL is missing a valid database hostname.")
        return cleaned

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }


def load_settings() -> Settings:
    """Instantiate Settings, failing loudly with exact missing/invalid variable names."""
    try:
        return Settings()  # type: ignore[call-arg]
    except ValidationError as exc:
        issues = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", ())) or "unknown"
            msg = err.get("msg", "invalid value")
            issues.append(f"{loc} ({msg})")
        detail = "; ".join(issues)
        message = f"Startup configuration error — missing or invalid variable(s): {detail}"
        logger.critical(message)
        raise RuntimeError(message) from exc


# Singleton instance – import this everywhere.
settings = load_settings()
