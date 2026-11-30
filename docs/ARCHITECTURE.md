# Architecture

## Component Diagram

```mermaid
graph TD
    subgraph "Mobile App (Expo / React Native)"
        UI["UI Layer<br/>Documents Tab | Chat Tab"]
    end

    subgraph "Backend (FastAPI on Render)"
        API["API Layer<br/>health / documents / chat / tasks / tools"]
        AUTH["Middleware<br/>X-API-Key auth"]
        RAG["RAG Pipeline<br/>extract → chunk → embed → store → retrieve → answer"]
        AGENT["Agent Loop<br/>tool-calling loop, max 4 steps"]
        MCPC["MCP Client<br/>stdio transport"]
        CFG["Config<br/>pydantic-settings"]
    end

    subgraph "MCP Server (subprocess)"
        MCPS["FastMCP Server<br/>create_task | get_current_datetime"]
    end

    subgraph "External Services"
        GEMINI["Gemini API<br/>gemini-3.5-flash-lite (LLM)<br/>gemini-embedding-2 (embeddings, 768-d)"]
        SUPA["Supabase Postgres<br/>pgvector (HNSW, 768-d)<br/>documents / chunks / tasks"]
    end

    UI -->|"HTTPS + X-API-Key"| AUTH
    AUTH --> API
    API -->|"POST /documents"| RAG
    API -->|"POST /chat"| AGENT
    API -->|"GET /tasks"| SUPA
    API -->|"GET /tools"| MCPC

    RAG -->|"embed_content()"| GEMINI
    RAG -->|"INSERT / SELECT"| SUPA
    AGENT -->|"generate_content()"| GEMINI
    AGENT -->|"search_documents()"| RAG
    AGENT -->|"call_tool()"| MCPC

    MCPC -->|"stdio"| MCPS
    MCPS -->|"SQL"| SUPA
```

## Sequence Diagram — Scenario S2

> "Create a task to review the annual leave policy tomorrow."

```mermaid
sequenceDiagram
    participant U as Mobile App
    participant A as API (FastAPI)
    participant AG as Agent Loop
    participant LLM as Gemini LLM
    participant MCP as MCP Client
    participant S as MCP Server
    participant DB as Supabase Postgres

    U->>A: POST /chat {message, history}
    A->>AG: run_agent(message, history)

    Note over AG: Step 1 — route decision
    AG->>LLM: generate_content(message + tool_declarations)
    LLM-->>AG: function_call: get_current_datetime({timezone: "Asia/Kolkata"})

    Note over AG: Step 2 — resolve "tomorrow"
    AG->>MCP: call_tool("get_current_datetime", {timezone: "Asia/Kolkata"})
    MCP->>S: stdio call
    S-->>MCP: {iso: "2026-11-30T...", human: "Sunday, 30 Nov..."}
    MCP-->>AG: datetime result

    AG->>LLM: generate_content(tool_result + context)
    LLM-->>AG: function_call: create_task({title: "Review...", due_date: "2026-12-01"})

    Note over AG: Step 3 — create the task
    AG->>MCP: call_tool("create_task", {title, due_date})
    MCP->>S: stdio call
    S->>DB: INSERT INTO tasks
    DB-->>S: task row
    S-->>MCP: {task_id, title, due_date, ...}
    MCP-->>AG: task result

    AG->>LLM: generate_content(tool_result + context)
    LLM-->>AG: final text: "I've created a task..."

    Note over AG: Step 4 — build response
    AG-->>A: AgentResponse{answer, route: "tool", tool_calls: [...], trace: [...]}
    A-->>U: 200 JSON response
```

## Key Design Principles

1. **Contracts first**: Every data boundary is a Pydantic model in `contracts.py`. API routers, internal functions, and tests all share the same types.
2. **Stubs are runnable**: Every router returns contract-conformant stub data so agents can develop and test against a live server from day one.
3. **No hard-coded tool schemas**: The agent loop discovers MCP tools via `list_tools()` and converts them to Gemini function declarations at runtime.
4. **Idempotent ingestion**: Documents are identified by content SHA-256. Re-uploading the same file is a no-op.
5. **Separation of concerns**: RAG pipeline, agent loop, MCP client, and API layer are independent modules connected only through contracts.

## Directory Structure

```
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app, middleware, routers
│   │   ├── config.py         # pydantic-settings env loading
│   │   ├── contracts.py      # All Pydantic models + interface signatures
│   │   ├── db.py             # asyncpg connection pool
│   │   ├── api/              # Route handlers (health, documents, chat, tasks, tools)
│   │   ├── rag/              # RAG pipeline (extract, chunk, embed, store, retrieve, answer)
│   │   ├── agent/            # Agent loop + prompt templates
│   │   └── mcp_client/       # MCP stdio client
│   ├── sql/
│   │   └── 001_init.sql      # Database schema
│   ├── tests/                # pytest test suite
│   └── requirements.txt      # Pinned Python dependencies
├── mcp_server/
│   └── server.py             # FastMCP server (create_task, get_current_datetime)
├── mobile/                   # Expo (React Native) app
├── docs/                     # Architecture, contract, decisions, status
├── eval/                     # Sample data and evaluation questions
├── scripts/                  # Utility scripts (apply_sql, check_env, smoke_test)
├── .env.example              # Template for environment variables
├── .gitignore
├── Dockerfile
└── render.yaml
```

## Inspecting the MCP Server with the Official MCP Inspector

The FastMCP server in `mcp_server/server.py` can be tested and inspected using the official Model Context Protocol Inspector (`@modelcontextprotocol/inspector`):

1. **Prerequisites**: Ensure Node.js (with `npx`) and the Python virtual environment are available.
2. **Launch command**:
   ```bash
   npx @modelcontextprotocol/inspector python mcp_server/server.py
   ```
   Or on Windows pointing to the project virtual environment:
   ```powershell
   npx @modelcontextprotocol/inspector .\.venv\Scripts\python.exe mcp_server/server.py
   ```
3. **Usage in Inspector UI**:
   - Open the web interface URL displayed in your terminal (typically `http://localhost:5173` or similar).
   - In the **Tools** tab, verify that `create_task` and `get_current_datetime` appear.
   - Test `get_current_datetime` with argument `{"timezone": "Asia/Kolkata"}`.
   - Test `create_task` with arguments `{"title": "Review Annual Leave Policy", "due_date": "2026-12-01"}`.

