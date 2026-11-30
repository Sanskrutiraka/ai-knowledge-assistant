"""Shared test fixtures for the backend test suite."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client() -> TestClient:
    """Create a TestClient for the FastAPI app with a valid API key header."""
    from app.main import app

    c = TestClient(app)
    c.headers.update({"X-API-Key": "stub-api-key"})
    return c
