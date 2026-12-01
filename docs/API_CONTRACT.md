# API Contract

Base URL: `https://<host>/` (configurable via `API_BASE_URL` on the mobile client).
All requests except `/health` require `X-API-Key: <secret>` header.
All request/response bodies are `application/json` unless noted.

---

## Error Shape (all endpoints)

Every error returns this shape. The HTTP status code matches `error.code`.

```json
{
  "error": {
    "code": 422,
    "message": "Human-readable description of the problem."
  }
}
```

| Status | When |
|--------|------|
| 400 | Bad request (malformed JSON, missing fields) |
| 401 | Missing or invalid API key |
| 404 | Resource not found |
| 413 | File too large (> 10 MB) |
| 415 | Unsupported file type (not PDF or TXT) |
| 422 | Validation error (Pydantic) |
| 500 | Internal server error |
| 503 | Dependency unavailable (database, Gemini, MCP) |

---

## GET /health

No authentication required.

**Response 200:**
```json
{
  "status": "ok"
}
```

---

## GET /health/deps

No authentication required.

**Response 200:**
```json
{
  "database": "ok",
  "gemini": "ok",
  "mcp": "ok"
}
```

**Response 503** (partial failure):
```json
{
  "database": "ok",
  "gemini": "error: timeout after 5s",
  "mcp": "ok"
}
```

---

## POST /documents

Upload a PDF or TXT file for ingestion.

**Request:** `multipart/form-data` with field `file` (the uploaded document).

**Constraints:**
- Max file size: 10 MB (returns 413 if exceeded).
- Allowed MIME types: `application/pdf`, `text/plain` (returns 415 otherwise).
- Idempotent: re-uploading the same file content (by SHA-256 hash) returns the existing document.

**Response 201 (Created):**
```json
{
  "document_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "filename": "hr_policy.pdf",
  "pages": 12,
  "chunk_count": 47
}
```

**Response 200 (Duplicate / Idempotent):**
If the document content has already been ingested (matching SHA-256 hash), returns `200 OK` with the existing document's information:
```json
{
  "document_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "filename": "hr_policy.pdf",
  "pages": 12,
  "chunk_count": 47
}
```

---

## GET /documents

List all uploaded documents.

**Response 200:**
```json
[
  {
    "document_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "filename": "hr_policy.pdf",
    "pages": 12,
    "chunk_count": 47
  }
]
```

Returns `[]` when no documents exist.

---

## DELETE /documents/{document_id}

Delete a document and all its chunks.

**Path parameter:** `document_id` (UUID).

**Response 200:**
```json
{
  "deleted": true
}
```

**Response 404:**
```json
{
  "error": {
    "code": 404,
    "message": "Document not found."
  }
}
```

---

## POST /chat

Send a message to the AI agent. The agent decides whether to search documents (RAG), call MCP tools, or answer directly.

**Request:**
```json
{
  "message": "What is our company's annual leave policy?",
  "history": [
    {"role": "user", "content": "Hello"},
    {"role": "assistant", "content": "Hi! How can I help you?"}
  ]
}
```

`history` is optional (defaults to `[]`). Each entry has `role` ("user" or "assistant") and `content` (string).

**Response 200 (RAG route):**
```json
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
    {"step": 1, "decision": "User is asking about documents. Calling search_documents."},
    {"step": 2, "decision": "Retrieved 5 chunks. Generating answer from context."}
  ]
}
```

**Response 200 (tool route – S2 scenario):**
```json
{
  "answer": "I've created a task 'Review the annual leave policy' due on 2026-12-01.",
  "route": "tool",
  "sources": [],
  "tool_calls": [
    {
      "name": "get_current_datetime",
      "arguments": {"timezone": "Asia/Kolkata"},
      "result": {"iso": "2026-11-30T12:00:00+05:30", "human": "Sunday, 30 November 2026 at 12:00 PM IST"},
      "status": "success"
    },
    {
      "name": "create_task",
      "arguments": {"title": "Review the annual leave policy", "due_date": "2026-12-01"},
      "result": {"task_id": "f1e2d3c4-b5a6-7890-abcd-ef1234567890", "title": "Review the annual leave policy", "due_date": "2026-12-01", "notes": null, "created_at": "2026-11-30T12:00:00+05:30"},
      "status": "success"
    }
  ],
  "trace": [
    {"step": 1, "decision": "User wants to create a task with a relative date. Calling get_current_datetime."},
    {"step": 2, "decision": "Current date is 2026-11-30. 'Tomorrow' is 2026-12-01. Calling create_task."},
    {"step": 3, "decision": "Task created successfully. Generating confirmation."}
  ]
}
```

**Response 200 (direct route):**
```json
{
  "answer": "The current date and time is Sunday, 30 November 2026 at 12:00 PM IST.",
  "route": "tool",
  "sources": [],
  "tool_calls": [
    {
      "name": "get_current_datetime",
      "arguments": {"timezone": "Asia/Kolkata"},
      "result": {"iso": "2026-11-30T12:00:00+05:30", "human": "Sunday, 30 November 2026 at 12:00 PM IST"},
      "status": "success"
    }
  ],
  "trace": [
    {"step": 1, "decision": "User is asking for the current date/time. Calling get_current_datetime."},
    {"step": 2, "decision": "Got the time. Generating response."}
  ]
}
```

---

## GET /tasks

List tasks created via the MCP tool, ordered newest first.

**Query parameters:**
- `limit` (integer, optional, default `100`, range `1..500`): maximum number of tasks to return.
- `offset` (integer, optional, default `0`, `>= 0`): number of tasks to skip.

**Response 200:**
```json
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

Returns `[]` when no tasks exist.

---

## GET /tools

List tools discovered from the MCP server (dynamic, never hard-coded).

**Response 200:**
```json
[
  {
    "name": "create_task",
    "description": "Create a new task with a title, optional due date and optional notes.",
    "parameters": {
      "type": "object",
      "properties": {
        "title": {"type": "string", "description": "The task title."},
        "due_date": {"type": "string", "description": "ISO 8601 date (YYYY-MM-DD). Optional."},
        "notes": {"type": "string", "description": "Additional notes. Optional."}
      },
      "required": ["title"]
    }
  },
  {
    "name": "get_current_datetime",
    "description": "Get the current date and time.",
    "parameters": {
      "type": "object",
      "properties": {
        "timezone": {"type": "string", "description": "IANA timezone name. Defaults to Asia/Kolkata."}
      },
      "required": []
    }
  }
]
```

---

## Notes for implementers

1. **Content-Type:** All JSON endpoints return `Content-Type: application/json`.
2. **CORS:** Backend should allow the mobile app's origin (configurable, default `*` for development).
3. **Timeouts:** All external calls (Gemini, database, MCP) must have timeouts (default 30s for LLM, 10s for embeddings, 5s for database, 10s for MCP tools).
4. **File uploads:** Use `python-multipart` for `multipart/form-data` parsing in FastAPI.
5. **History format:** The `history` array uses the same `role`/`content` shape that the Gemini API expects, minimizing translation.
