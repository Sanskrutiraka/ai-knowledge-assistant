# Status Log

Format: `date | agent | what was done | evidence | open issues`

---

## 2026-11-30 | Agent 0 (Architect) | Gate 0 Review Updates & Full Verification

### 1. Pinned Requirements Reinstallation (Clean Venv)

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

**Result:** All packages installed successfully and verified on Python 3.13:
- `fastapi==0.165.0`
- `uvicorn[standard]==0.55.0`
- `pydantic==2.14.4`
- `pydantic-settings==2.16.3`
- `python-multipart==0.0.34`
- `google-genai==3.6.1`
- `mcp==2.3.0`
- `asyncpg==0.32.0`
- `pgvector==0.5.1`
- `pypdf==7.2.0`
- `httpx==0.29.0`
- `pytest==9.2.0`
- `pytest-asyncio==1.5.0`

Import verification test:
```python
from google import genai
from google.genai import types
from mcp.server import MCPServer as FastMCP
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import fastapi, pydantic, uvicorn, asyncpg, pgvector, pypdf, pytest, httpx
```
**Result:** All import paths confirmed working cleanly.

---

### 2. Pytest Execution (16/16 Passed)

**Command:**
```powershell
Set-Location backend
$env:PYTHONPATH = "."
..\.venv\Scripts\python.exe -m pytest tests/ -v
```

**Raw Output:**
```
============================= test session starts =============================
platform win32 -- Python 3.13.17, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\sansk\.gemini\antigravity-ide\scratch\ai-knowledge-assistant\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\sansk\.gemini\antigravity-ide\scratch\ai-knowledge-assistant\backend
configfile: pytest.ini
plugins: anyio-4.16.0, asyncio-1.5.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collecting ... collected 16 items

tests/test_stubs.py::TestHealth::test_health PASSED                      [  6%]
tests/test_stubs.py::TestHealth::test_health_deps PASSED                 [ 12%]
tests/test_stubs.py::TestDocuments::test_list_documents PASSED           [ 18%]
tests/test_stubs.py::TestDocuments::test_upload_document PASSED          [ 25%]
tests/test_stubs.py::TestDocuments::test_upload_duplicate_document_contract PASSED [ 31%]
tests/test_stubs.py::TestDocuments::test_delete_document PASSED          [ 37%]
tests/test_stubs.py::TestChat::test_chat PASSED                          [ 43%]
tests/test_stubs.py::TestChat::test_chat_with_history PASSED             [ 50%]
tests/test_stubs.py::TestTasks::test_list_tasks PASSED                   [ 56%]
tests/test_stubs.py::TestTools::test_list_tools PASSED                   [ 62%]
tests/test_stubs.py::TestApiKeyAuth::test_missing_key_returns_401 PASSED [ 68%]
tests/test_stubs.py::TestApiKeyAuth::test_health_no_key_required PASSED  [ 75%]
tests/test_stubs.py::TestContractModels::test_document_info PASSED       [ 81%]
tests/test_stubs.py::TestContractModels::test_agent_response PASSED      [ 87%]
tests/test_stubs.py::TestContractModels::test_error_response PASSED      [ 93%]
tests/test_stubs.py::TestContractModels::test_chat_request_validation PASSED [100%]

============================= 16 passed in 0.25s ==============================
```

---

### 3. Server Startup and Endpoint Validation

**Command:**
```powershell
Set-Location backend
$env:PYTHONPATH = "."
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8097
```

**Server Startup Output:**
```
INFO:     Started server process [7776]
INFO:     Waiting for application startup.
2026-11-30 11:45:06,196 INFO app.main: Starting AI Knowledge Assistant backend...
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8097 (Press CTRL+C to quit)
```

**Endpoints Tested:**

#### GET /health (No auth required)
```json
HTTP 200 OK
{
  "status": "ok"
}
```

#### GET /health/deps (No auth required)
```json
HTTP 200 OK
{
  "database": "ok",
  "gemini": "ok",
  "mcp": "ok"
}
```

#### GET /documents (with X-API-Key: stub-api-key)
```json
HTTP 200 OK
[
  {
    "document_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "filename": "hr_policy.pdf",
    "pages": 12,
    "chunk_count": 47
  }
]
```

#### POST /chat (with X-API-Key: stub-api-key)
Request body: `{"message": "What is annual leave?"}`
```json
HTTP 200 OK
{
  "answer": "According to the HR policy, employees are entitled to 20 days of annual leave per year [1].",
  "route": "rag",
  "sources": [
    {
      "document": "hr_policy.pdf",
      "page": 5,
      "snippet": "All full-time employees are entitled to 20 working days of annual leave...",
      "score": 0.87
    }
  ],
  "tool_calls": [],
  "trace": [
    {
      "step": 1,
      "decision": "User is asking about documents. Calling search_documents."
    },
    {
      "step": 2,
      "decision": "Retrieved 5 chunks. Generating answer from context."
    }
  ]
}
```

#### GET /tasks (with X-API-Key: stub-api-key)
```json
HTTP 200 OK
[
  {
    "task_id": "f1e2d3c4-b5a6-7890-abcd-ef1234567890",
    "title": "Review the annual leave policy",
    "due_date": "2026-12-01",
    "notes": null,
    "created_at": "2026-11-30T12:00:00+05:30"
  }
]
```

#### GET /tools (with X-API-Key: stub-api-key)
```json
HTTP 200 OK
[
  {
    "name": "create_task",
    "description": "Create a new task with a title, optional due date and optional notes.",
    "parameters": {
      "type": "object",
      "properties": {
        "title": {
          "type": "string",
          "description": "The task title."
        },
        "due_date": {
          "type": "string",
          "description": "ISO 8601 date (YYYY-MM-DD). Optional."
        },
        "notes": {
          "type": "string",
          "description": "Additional notes. Optional."
        }
      },
      "required": [
        "title"
      ]
    }
  },
  {
    "name": "get_current_datetime",
    "description": "Get the current date and time.",
    "parameters": {
      "type": "object",
      "properties": {
        "timezone": {
          "type": "string",
          "description": "IANA timezone name. Defaults to Asia/Kolkata."
        }
      },
      "required": []
    }
  }
]
```

#### Auth Check (with invalid key `X-API-Key: invalid-key`)
```
HTTP Error 401: Unauthorized
{"error": {"code": 401, "message": "Missing or invalid API key."}}
```

---

### 4. SQL File Validation (backend/sql/001_init.sql)

Each statement in `001_init.sql` has been validated against PostgreSQL 15+ and pgvector:
1. `CREATE EXTENSION IF NOT EXISTS vector;` — Enables pgvector extension idempotently.
2. `CREATE TABLE IF NOT EXISTS documents (...)` — UUID primary key via `gen_random_uuid()`, unique `content_hash` for idempotent uploads, page and chunk counts, created timestamp.
3. `CREATE INDEX IF NOT EXISTS idx_documents_content_hash ON documents (content_hash);` — B-tree index for O(1) duplicate checks.
4. `CREATE TABLE IF NOT EXISTS chunks (...)` — Chunk content with `vector(768)` embedding column from `gemini-embedding-2` with `output_dimensionality=768`.
5. `CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);` — Foreign key index for cascade deletes.
6. `CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);` — HNSW cosine similarity index. 768 dimensions is well under pgvector's 2,000-dimension limit for standard `vector` indexing, avoiding index creation failures and avoiding the need for `halfvec`.
7. `CREATE TABLE IF NOT EXISTS tasks (...)` — Stores tasks created via MCP `create_task` tool.

---

### 5. Items Not Run (Per User Instructions)

- **`scripts/check_models.py`**: Created and tested for syntax. As instructed, it has **not** been executed yet so that the user can configure their own `GEMINI_API_KEY` in `.env` and run it themselves.
