# Architectural Decisions Log

All decisions are recorded here with reasoning and source URLs.
Format: **D<N>** – <title> | <date> | <decided by>

---

## D1 – google-genai SDK version | 2026-11-30 | Architect

**Decision:** Use `google-genai==3.6.1`.

**Rationale:** The unified `google-genai` SDK (`from google import genai`) is the official SDK for Gemini API access. Version 3.6.1 targets Gemini API v1, with full support for `client.models.generate_content()` (function calling via `types.GenerateContentConfig(tools=[...])`), and `client.models.embed_content()` with `types.EmbedContentConfig(output_dimensionality=768)`.

**Source:** https://ai.google.dev/gemini-api/docs/quickstart, https://pypi.org/project/google-genai/ (Verified 2026-11-30)

---

## D2 – Gemini chat model | 2026-11-30 | Architect

**Decision:** Default LLM_MODEL=`gemini-3.5-flash-lite` (with `gemini-3.8-flash` also fully supported and tested). Configurable via `LLM_MODEL` environment variable.

**Rationale:** Checked on 2026-11-30 at https://ai.google.dev/gemini-api/docs/deprecations and https://ai.google.dev/gemini-api/docs/models. `gemini-2.5-flash` has been officially deprecated on Google AI Studio / Gemini Developer API with automatic rerouting to `gemini-3.5-flash-lite` effective December 1, 2026. `gemini-3.5-flash-lite` is the current stable, fast, low-latency, free-tier supported chat model for new API keys with high rate limits and function calling support. For users wanting higher capacity, `gemini-3.8-flash` is also available on the free tier.

**Source:** https://ai.google.dev/gemini-api/docs/deprecations, https://ai.google.dev/gemini-api/docs/models (Checked 2026-11-30)

---

## D3 – Embedding model and dimensions | 2026-11-30 | Architect

**Decision:** Use `gemini-embedding-2` with `output_dimensionality=768`.

**Rationale:** Checked on 2026-11-30 at https://ai.google.dev/gemini-api/docs/embeddings and https://ai.google.dev/gemini-api/docs/deprecations. `gemini-embedding-001` is deprecated/restricted for new developers. The current supported embedding model is `gemini-embedding-2`. It natively outputs 3072 dimensions, but Matryoshka Representation Learning (MRL) allows truncating down to 768 dimensions via the `output_dimensionality=768` parameter in `types.EmbedContentConfig` without significant quality loss. This keeps vector dimensions strictly under PostgreSQL pgvector's HNSW index limit of 2,000 dimensions for standard `vector` columns (`vector(768)`). Furthermore, `gemini-embedding-2` handles task context via inline prompt prefixes (e.g. `"task: document retrieval | text: ..."` and `"task: search result | query: ..."`) rather than the legacy `task_type` parameter.

**Source:** https://ai.google.dev/gemini-api/docs/embeddings, https://blog.google/technology/ai/gemini-embedding-2/ (Checked 2026-11-30)

---

## D4 – pgvector HNSW dimension limit | 2026-11-30 | Architect

**Decision:** Use `vector(768)` column with an HNSW index using `vector_cosine_ops`.

**Rationale:** pgvector v0.7.0+ supports HNSW indexes on the standard `vector` type up to 2000 dimensions. Our 768-d vectors are well within this limit. No need for `halfvec`. Supabase includes pgvector and allows enabling the extension via `CREATE EXTENSION IF NOT EXISTS vector`. Cosine distance operator is `<=>` with index ops class `vector_cosine_ops`.

**Source:** https://supabase.com/docs/guides/ai/vector-columns, https://github.com/pgvector/pgvector (README – dimension limits)

---

## D5 – MCP Python SDK version | 2026-11-30 | Architect

**Decision:** Use `mcp==2.3.0`.

**Rationale:** The official Model Context Protocol Python SDK (`mcp`) version 2.3.0. Supports `FastMCP` server (`from mcp.server.fastmcp import FastMCP`), `StdioServerParameters` / `stdio_client` / `ClientSession` for the stdio client, and dynamic tool discovery via `session.list_tools()` and `session.call_tool()`.

**Source:** https://github.com/modelcontextprotocol/python-sdk, https://pypi.org/project/mcp/ (Verified 2026-11-30)

---

## D6 – EAS Build for Android APK | 2026-11-30 | Architect

**Decision:** Use `eas build --platform android --profile preview` with `eas.json` configured as `{"build":{"preview":{"distribution":"internal","android":{"buildType":"apk"}}}}`.

**Rationale:** This produces a directly installable `.apk` file (not `.aab`). The `preview` profile with `distribution: internal` and `buildType: apk` is the documented standard approach.

**Source:** https://docs.expo.dev/build/setup/, https://docs.expo.dev/build-reference/apk/

---

## D7 – Render Docker deployment | 2026-11-30 | Architect

**Decision:** Deploy as a Docker web service on Render free tier. The app must bind to `0.0.0.0:10000` (Render's required port). Include a `render.yaml` blueprint.

**Rationale:** Render routes HTTP traffic to port 10000. Free instances spin down after 15 minutes of inactivity with ~1 minute cold start, so the mobile app needs a retry/loading state. Filesystem is ephemeral, so all data must be in Supabase Postgres.

**Source:** https://docs.render.com/docker, https://docs.render.com/free

---

## D8 – No LangChain / LangGraph | 2026-11-30 | Architect

**Decision:** Hand-written agent loop with max 4 steps. No orchestration frameworks.

**Rationale:** Locked decision in brief §3. A simple loop is transparent, debuggable, and easy to explain in an interview. The loop sends user message + tool declarations to the LLM, checks for function calls, executes them, returns results, and repeats up to 4 iterations.

**Source:** PROJECT_BRIEF.md §3, §7

---

## D9 – API key protection | 2026-11-30 | Architect

**Decision:** Single shared secret in `X-API-Key` header. Validated in FastAPI middleware. Excluded from /health endpoint.

**Rationale:** Brief §3 specifies this. Simple, sufficient for a demo. The key comes from `API_KEY` environment variable.

**Source:** PROJECT_BRIEF.md §3

---

## D10 – SQL schema uses UUID primary keys | 2026-11-30 | Architect

**Decision:** Use `gen_random_uuid()` for document IDs, chunk IDs, and task IDs.

**Rationale:** UUIDs avoid sequential enumeration, work naturally with Supabase, and are safe for client-side display. `gen_random_uuid()` is built into PostgreSQL 13+ (which Supabase uses).

**Source:** PostgreSQL documentation, Supabase defaults

---

## D11 – Python version and key dependency pins | 2026-11-30 | Architect

**Decision:** Python 3.11+. All direct dependencies pinned to exact current stable versions in `backend/requirements.txt` for reproducibility.

**Packages (updated 2026-11-30):**
| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.165.0 | Web framework |
| uvicorn[standard] | 0.55.0 | ASGI server |
| pydantic | 2.14.4 | Data validation |
| pydantic-settings | 2.16.3 | Environment config |
| python-multipart | 0.0.34 | File upload support |
| google-genai | 3.6.1 | Gemini API SDK |
| mcp | 2.3.0 | MCP protocol SDK |
| asyncpg | 0.32.0 | Async Postgres driver |
| pgvector | 0.5.1 | pgvector Python support |
| pypdf | 7.2.0 | PDF text extraction |
| httpx | 0.29.0 | HTTP client (health checks) |
| pytest | 9.2.0 | Testing |
| pytest-asyncio | 1.5.0 | Async test support |

**Source:** PyPI (Verified 2026-11-30)

---

## D12 – Mobile App Architecture & Tab Structure | 2026-11-30 | Mobile Engineer

**Decision:**
1. Built with official Expo TypeScript template (`expo@~58.1.0`, `expo-router@~58.0.33`, React 19 / React Native 0.88).
2. Pure native tabs: Chat (`/`), Documents (`/documents`), and Tasks (`/tasks`) using `@expo/vector-icons/Ionicons`.
3. Configuration: `app.config.ts` reads `EXPO_PUBLIC_API_BASE_URL` and `EXPO_PUBLIC_API_KEY` into `extra` with fallback to `process.env`.
4. Automated 60-second `/health` polling on connection drop / cold boot for Render free tier sleep.
5. No heavy state/UI/animation libraries (pure React hooks and typed contracts).

**Rationale:** Fulfills brief §8 and role requirements. Minimal dependencies, strict TypeScript compliance, and native APK preview build readiness via `eas.json`.

**Source:** docs/PROJECT_BRIEF.md, docs/API_CONTRACT.md
