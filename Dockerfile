# ==============================================================================
# Production Dockerfile for AI Knowledge Assistant Backend
# ==============================================================================
# - Python 3.11+ slim base
# - Pinned dependencies installed without cache
# - Non-root execution for security (appuser, UID 10001)
# - Listens dynamically on $PORT (defaults to 10000 for Render)
# - Includes mcp_server/ directory (started as stdio subprocess by backend)
# - Built-in HEALTHCHECK probing GET /health
# ==============================================================================

FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=10000 \
    PYTHONPATH=/app/backend:/app

WORKDIR /app

# Install curl for container HEALTHCHECK
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# Install pinned Python dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend application code and MCP server code
COPY backend/ /app/backend/
COPY mcp_server/ /app/mcp_server/

# Create a non-privileged user and transfer ownership
RUN useradd --create-home --shell /bin/bash --uid 10001 appuser && \
    chown -R appuser:appuser /app

USER appuser

# Expose port (metadata, Render maps automatically via $PORT)
EXPOSE 10000

# Docker healthcheck against unauthenticated /health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# Start uvicorn dynamically bound to $PORT and 0.0.0.0
# Using shell form to allow environment variable expansion ($PORT)
CMD sh -c "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"
