"""Health check endpoints."""

from fastapi import APIRouter

from app.contracts import DepsHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Basic liveness check — no dependencies required."""
    return HealthResponse(status="ok")


@router.get("/health/deps", response_model=DepsHealthResponse)
async def health_deps() -> DepsHealthResponse:
    """Check database, Gemini API, and MCP server connectivity."""
    # Stub: return all-ok. Real implementation will probe each dependency.
    return DepsHealthResponse(database="ok", gemini="ok", mcp="ok")
