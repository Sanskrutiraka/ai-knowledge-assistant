"""
FastAPI application entry point.

Registers all routers, the API-key middleware, and the lifespan
(database pool init/close). Stubs return contract-conformant data
so downstream agents can develop against a running server immediately.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Config is imported lazily inside lifespan to allow running without
# a real .env (stubs don't need the database).  For a full run, the
# settings singleton validates on import.

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown hook for the database pool."""
    logger.info("Starting AI Knowledge Assistant backend...")
    # In stub mode we skip DB init so the app can start without Postgres.
    # Agents that implement db.py will uncomment the pool init here.
    # from app.config import settings
    # from app.db import init_pool, close_pool
    # await init_pool(settings.DATABASE_URL)
    yield
    # await close_pool()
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
# API-key middleware (skip /health endpoints and OpenAPI docs)
# ---------------------------------------------------------------------------

OPEN_PATHS = {"/health", "/health/deps", "/docs", "/openapi.json", "/redoc"}


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    if request.url.path not in OPEN_PATHS:
        # In stub mode, accept a dummy key so curl tests pass easily.
        expected = "stub-api-key"
        provided = request.headers.get("X-API-Key", "")
        if provided != expected:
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
