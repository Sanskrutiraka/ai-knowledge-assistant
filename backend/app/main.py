"""
FastAPI application entry point.

Registers all routers, the API-key middleware, and the lifespan
(database pool init/close). Stubs return contract-conformant data
so downstream agents can develop against a running server immediately.
"""

from __future__ import annotations

import hmac
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown hook for MCP client and database pool."""
    logger.info("Starting AI Knowledge Assistant backend...")
    from app import db as db_module

    try:
        await db_module.init_pool(settings.DATABASE_URL, timeout=float(settings.DB_TIMEOUT))
    except Exception:
        logger.exception("Could not initialize database pool at startup.")

    async with AsyncExitStack() as stack:
        from app.mcp_client import client as mcp_client
        try:
            await mcp_client.start_client(stack=stack)
        except Exception:
            logger.exception("Could not pre-start MCP client in lifespan.")

        yield

    await db_module.close_pool()
    logger.info("Backend shut down.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="AI Knowledge Assistant",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow everything in development; tighten for production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Global error handlers for consistent {error: {code, message}} response
# ---------------------------------------------------------------------------

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail and "message" in detail:
        return JSONResponse(status_code=exc.status_code, content={"error": detail})
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.status_code, "message": str(detail)}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return a clean validation error message without leaking server file paths."""
    parts = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", ()))
        msg = err.get("msg", "Invalid input")
        parts.append(f"{loc}: {msg}" if loc else msg)
    clean_message = "; ".join(parts) if parts else "Request validation failed."
    return JSONResponse(
        status_code=422,
        content={"error": {"code": 422, "message": clean_message}},
    )


# ---------------------------------------------------------------------------
# API-key middleware (skip /health endpoints and OpenAPI docs)
# ---------------------------------------------------------------------------

OPEN_PATHS = {"/health", "/health/deps", "/docs", "/openapi.json", "/redoc"}


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    if request.url.path not in OPEN_PATHS:
        provided = request.headers.get("X-API-Key", "")
        expected = settings.API_KEY
        if not hmac.compare_digest(provided, expected):
            return JSONResponse(
                status_code=401,
                content={"error": {"code": 401, "message": "Missing or invalid API key."}},
            )
    response = await call_next(request)
    return response


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

from app.api.health import router as health_router      # noqa: E402
from app.api.documents import router as documents_router  # noqa: E402
from app.api.chat import router as chat_router            # noqa: E402
from app.api.tasks import router as tasks_router          # noqa: E402
from app.api.tools import router as tools_router          # noqa: E402

app.include_router(health_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(tasks_router)
app.include_router(tools_router)
