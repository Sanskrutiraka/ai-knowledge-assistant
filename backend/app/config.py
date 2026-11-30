"""
Configuration loaded from environment variables with validation.

Usage:
    from app.config import settings
    print(settings.GEMINI_API_KEY)

All variables must be present in the environment (or .env file for local dev).
Missing required variables raise a clear error at startup, not at first use.
"""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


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
        description="Output dimensionality for embeddings (768 fits within pgvector 2000-d HNSW limit).",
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
    LLM_TIMEOUT: int = Field(30, description="Timeout for LLM calls.")
    EMBEDDING_TIMEOUT: int = Field(10, description="Timeout for embedding calls.")
    DB_TIMEOUT: int = Field(5, description="Timeout for database calls.")
    MCP_TIMEOUT: int = Field(10, description="Timeout for MCP tool calls.")

    # --- Server ---
    HOST: str = Field("0.0.0.0", description="Server bind host.")
    PORT: int = Field(10000, description="Server bind port (Render requires 10000).")
    LOG_LEVEL: str = Field("info", description="Logging level.")

    # --- Upload ---
    MAX_FILE_SIZE: int = Field(
        10 * 1024 * 1024,
        description="Maximum upload file size in bytes (10 MB).",
    )

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not v.startswith(("postgresql://", "postgres://")):
            raise ValueError(
                f"DATABASE_URL must start with 'postgresql://' or 'postgres://', got: {v[:20]}..."
            )
        return v

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }


# Singleton instance – import this everywhere.
settings = Settings()  # type: ignore[call-arg]
