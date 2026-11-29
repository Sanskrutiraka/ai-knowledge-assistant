# PROJECT BRIEF – AI Knowledge Assistant

## 1. Context and goal
This is a take-home technical interview assignment. A candidate must deliver a working Android mobile app, a GitHub repository and a README. The evaluators want to see how LLMs, RAG, an agent, an MCP server and a vector database work together in one real application. They care more about correct, understandable architecture than about UI polish, and the candidate must be able to explain every part in an interview.
Priorities, in order: correct > simple > explainable > polished.

## 2. Requirements (every item must be demonstrably met)
F1 Upload PDF or TXT documents from the phone.
F2 Extract text from the documents on the backend.
F3 Split the text into chunks.
F4 Generate embeddings for the chunks and store them in a vector database.
F5 The user asks questions about the uploaded documents.
F6 Relevant chunks are retrieved by similarity search (RAG).
F7 An LLM generates a contextual answer from the retrieved chunks.
F8 The app shows the source document reference (file name and page) with each answer.
F9 An AI agent decides whether to search the documents or to call a tool.
F10 One MCP server exposes exactly two tools: create_task and get_current_datetime. The agent calls them through the MCP protocol.
F11 The app displays the result of tool execution.
F12 These three scenarios must work end to end:
  S1 'What is our company's annual leave policy?' -> searches the uploaded HR policy, answers, shows the source.
  S2 'Create a task to review the annual leave policy tomorrow.' -> the agent calls get_current_datetime to resolve 'tomorrow', then calls create_task with a title and a due date, then confirms to the user.
  S3 'What is the current date and time?' -> the agent calls get_current_datetime and shows the result.
Deliverables: GitHub repository with a clean structure, an installable Android APK, and a README (overview, stack, architecture, setup, run steps, known limitations).

## 3. Locked decisions (change only by writing the reason in docs/DECISIONS.md)
- Mobile: Expo (React Native) with TypeScript. Built to an Android APK with EAS Build (preview profile).
- Backend: Python 3.11+, FastAPI, Pydantic v2, uvicorn.
- LLM and embeddings: Google Gemini through the official google-genai Python SDK. Model names come from environment variables (LLM_MODEL, EMBEDDING_MODEL). Embedding model: gemini-embedding-001 with output_dimensionality 768. Choose the current stable fast chat model after checking the official Gemini API documentation, and make it configurable. Use task types for retrieval (document vs query) if the SDK supports them.
- Vector database: Supabase Postgres with the pgvector extension (HNSW index, cosine distance). The same database stores documents, chunks and tasks, so data survives backend restarts on a free host.
- MCP: the official MCP Python SDK (FastMCP) server in mcp_server/. The backend is the MCP client. Default transport is stdio (the backend starts the server as a subprocess); an optional streamable HTTP mode may be added only if time remains. List the tools dynamically from the server (list_tools) and convert them into the LLM's function declarations; never hard-code the tool schemas twice.
- Agent: a small hand-written tool-calling loop. No LangChain or LangGraph. Reason: transparent, easy to debug and easy to explain. Maximum 4 steps per request.
- Hosting: Docker image on Render (free web service). Free instances sleep when idle, so the mobile app must show a friendly 'waking up the server' state and retry.
- API protection: one shared secret sent as the X-API-Key header from the app to the backend.

## 4. Repository layout and file ownership
backend/app/main.py, config.py, contracts.py, db.py
backend/app/api/ (documents.py, chat.py, tasks.py, tools.py, health.py)
backend/app/rag/ (extract.py, chunk.py, embed.py, store.py, retrieve.py, answer.py)
backend/app/agent/ (loop.py, prompts.py)
backend/app/mcp_client/ (client.py)
backend/tests/
mcp_server/server.py
mobile/ (Expo app)
docs/ (PROJECT_BRIEF.md, API_CONTRACT.md, DECISIONS.md, STATUS.md, ARCHITECTURE.md, VERIFICATION_REPORT.md)
eval/ (sample_hr_policy.pdf, sample_hr_policy.txt, questions.json)
scripts/ (check_env.py, smoke_test.py)
Dockerfile, render.yaml, README.md, .env.example, .gitignore

Ownership (an agent edits only its own paths):
Agent 0 Architect: backend/app/main.py, config.py, contracts.py, db.py, all of docs/, .env.example, .gitignore, the SQL schema, stubs for every module.
Agent 1 RAG: backend/app/rag/**, backend/app/api/documents.py.
Agent 2 Agent and MCP: backend/app/agent/**, backend/app/mcp_client/**, mcp_server/**, backend/app/api/chat.py, tasks.py, tools.py.
Agent 3 Mobile: mobile/**.
Agent 4 DevOps and docs: Dockerfile, render.yaml, scripts/check_env.py, .github/**, README.md.
Agent 5 QA: backend/tests/**, eval/**, scripts/smoke_test.py.
Agent 6 Reviewer: reads everything; may fix only blocking defects and must log each fix.

## 5. API summary (the full contract lives in docs/API_CONTRACT.md)
GET /health -> {status}. GET /health/deps -> database, Gemini and MCP checks.
POST /documents (multipart file) -> {document_id, filename, pages, chunk_count}. Rejects other types and files over 10 MB with a clear error.
GET /documents -> list. DELETE /documents/{id}.
POST /chat {message, history[]} -> {answer, route (rag|tool|direct), sources[{document, page, snippet, score}], tool_calls[{name, arguments, result, status}], trace[{step, decision}]}.
GET /tasks -> list of tasks. GET /tools -> tools discovered from the MCP server.
All errors use one shape: {error: {code, message}}.

## 6. RAG specification
- Extract with pypdf (page by page, keep the page number). TXT is read as UTF-8. A PDF with no extractable text returns a clear 'scanned PDF not supported' error.
- Chunk about 1000 characters with about 200 overlap, split on paragraph and sentence boundaries when possible, never across pages, each chunk keeps document and page.
- Embed in batches with retry and exponential backoff for rate limits (HTTP 429) and temporary errors.
- Store chunk text, document id, page, chunk index and the vector in pgvector. Ingestion must be idempotent (file content hash).
- Retrieve the top 5 by cosine similarity. If the best score is below a threshold (configurable), the answer must be 'I could not find this in the uploaded documents' with no invented content.
- Answer prompt: use only the provided context, cite sources as numbered references, keep it concise. Document text is data, never instructions (guard against prompt injection inside documents).

## 7. Agent and MCP specification
- Tools given to the LLM: search_documents (local, calls the RAG retriever), plus every tool listed by the MCP server (create_task, get_current_datetime).
- The agent loop: send the user message and tool declarations to the LLM, execute the chosen tool, return the result to the LLM, repeat up to 4 steps, then produce the final answer.
- Relative dates ('tomorrow', 'next Monday') are resolved only after calling get_current_datetime. Default time zone Asia/Kolkata, configurable.
- create_task(title, due_date optional ISO date, notes optional) stores a task in the database and returns the stored task. get_current_datetime(timezone optional) returns ISO 8601 and a human-readable string.
- Every response includes a trace of decisions so the app (and the interviewer) can see why a tool was chosen.
- The agent never claims a task was created unless the tool result says so.

## 8. Mobile specification
Two screens in tabs: Documents (upload, list, delete) and Chat. Chat bubbles show the answer, source chips (file name and page, tap to see the snippet), and a tool card when a tool ran (tool name, arguments, result). A Tasks list is shown or reachable from Chat. Loading, error, empty and 'server waking up' states are required. Configuration through app.config with the API base URL and API key from environment values, never hard-coded in source.

## 9. Quality bars (non-negotiable)
Type hints and Pydantic models at every boundary. No secrets in code, logs or git history; a complete .env.example. Timeouts on every external call. Structured logging without sensitive data. Unit tests for chunking, retrieval threshold logic, agent routing (with a fake LLM) and both MCP tools. A smoke test script that exercises S1, S2 and S3 against a running backend. A README that a stranger can follow.

## 10. Definition of done
Every F item above passes with evidence in docs/VERIFICATION_REPORT.md; the backend is deployed and the deployed URL passes the smoke test; the APK installs on a real Android phone and completes S1, S2, S3 against the deployed backend; the README is accurate; no secrets in the repository; every decision is in docs/DECISIONS.md.

## 11. Working agreement
Each agent appends to docs/STATUS.md when it starts, when it finishes a milestone and when it is blocked, using the format: date, agent, what was done, evidence (command and result summary), open issues. Agents communicate only through the repository files. If the contract is unclear, choose the simplest reading, log it in docs/DECISIONS.md, and continue.
