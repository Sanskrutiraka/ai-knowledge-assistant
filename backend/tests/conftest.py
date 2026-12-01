"""Shared test fixtures for the backend test suite."""

from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app.config import settings

# A valid dummy API key for test suites
DUMMY_API_KEY = "test-api-key-12345"


@pytest.fixture(autouse=True)
def override_settings_api_key(monkeypatch):
    """Ensure settings.API_KEY matches DUMMY_API_KEY in tests."""
    monkeypatch.setattr(settings, "API_KEY", DUMMY_API_KEY)


@pytest.fixture(autouse=True)
async def reset_db_pool_between_tests():
    """Close and clear any asyncpg pool created on a test's function-scoped event loop."""
    yield
    if db_module.pool is not None:
        try:
            await db_module.close_pool()
        except Exception:
            db_module.pool = None


@pytest.fixture()
def client() -> TestClient:
    """Create a TestClient for the FastAPI app with a valid API key header."""
    from app.main import app

    c = TestClient(app)
    c.headers.update({"X-API-Key": DUMMY_API_KEY})
    return c
