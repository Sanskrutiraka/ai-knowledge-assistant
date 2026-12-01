# AI Knowledge Assistant

An intelligent, full-stack enterprise knowledge assistant designed for mobile. The system combines **Large Language Models (LLMs)**, **Retrieval-Augmented Generation (RAG)**, an **autonomous tool-calling agent**, a **Model Context Protocol (MCP)** server, and a **vector database (pgvector)** to enable interactive question-answering over enterprise documents and autonomous task management from an Android mobile application.

---

## Download Android APK & Live Backend

- **Android APK (EAS Preview Build):** [Download ai-knowledge-assistant.apk](https://expo.dev/artifacts/eas/xgrEgWkrJqzid03JDyhK0Z5SPOvYndY93cZwMBKbM9M.apk) *(EAS Build ID: `3f4ffc68-8090-4217-9a21-f78b755fd743` — pre-configured for the deployed Render backend)*
- **Deployed Backend API:** `https://ai-knowledge-assistant-z8qt.onrender.com` *(Free-tier instance; first request after idle sleep wakes up in ~30–50s, handled automatically by the app)*

> **Quick Install:** Download the `.apk` on your Android device, allow installing unknown apps if prompted, and open the app. You can also inspect or change the backend URL and API key anytime via the **Settings (gear icon)** in the top-right corner.

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph Mobile ["Mobile Client (Android App)"]
        UI["Expo / React Native UI\n(Documents, Chat, Tasks)"]
    end

    subgraph BackendHost ["Backend (FastAPI on Render / Docker)"]
        API["FastAPI Gateway\n(Auth, Routing, Lifespan)"]
        RAG["RAG Engine\n(pypdf, chunking, similarity retrieval)"]
        Agent["Autonomous Agent Loop\n(Decision trace, step control)"]
        MCPClient["MCP Client\n(Stdio transport)"]
    end

    subgraph MCPSubprocess ["MCP Server (Isolated Process)"]
        FastMCP["FastMCP Server\n(mcp_server/server.py)"]
        T1["get_current_datetime"]
        T2["create_task"]
    end

    subgraph External ["External Managed Services"]
        Gemini["Google Gemini API\n(Flash Chat & Embeddings)"]
        Supabase["Supabase PostgreSQL\n(pgvector HNSW index & tasks)"]
    end

    UI -- "HTTPS + X-API-Key" --> API
    API --> Agent
    Agent --> RAG
    Agent --> MCPClient
    MCPClient -- "stdio JSON-RPC" --> FastMCP
    FastMCP --> T1
    FastMCP --> T2
    T2 -- "asyncpg" --> Supabase
    RAG -- "Vector Embeddings" --> Gemini
    RAG -- "HNSW Cosine Search" --> Supabase
    Agent -- "Tool Calling & Answers" --> Gemini
```

### The 5 Core Technologies & How They Connect

1. **Expo / React Native (Mobile Frontend)**:
   A TypeScript cross-platform mobile client built on React Native and Expo Router (`Chat`, `Documents`, and `Tasks` tabs, plus a Settings modal). It supports PDF/TXT uploads (preserving original filenames on Android), formatted answers with deduplicated per-page `Source` chips and expandable snippets, clean `Tool Executed` cards for MCP actions, a collapsed `Agent workflow` trace toggle, and automatic 60s `/health` wake-up polling for free-tier cold starts. It communicates with the backend over HTTPS using an `X-API-Key` shared secret header.

2. **FastAPI & Autonomous Agent Loop (Backend Orchestration)**:
   A lightweight, asynchronous Python 3.11+ web service. Rather than relying on opaque multi-agent frameworks, it executes a transparent, hand-crafted tool-calling loop (capped at 4 steps) that dynamically discovers MCP tools and grounded retrieval tools, submits schemas to the LLM, parses function call outputs, executes them, and streams back structured responses containing grounded answers, sources, tool call results, and reasoning traces.

3. **Google Gemini (LLM & Embeddings)**:
   Powered by Google's official `google-genai` Python SDK. The primary model (`gemini-3.5-flash-lite`, with fallback to `gemini-3.8-flash`) acts as the reasoning engine for the agent and generates grounded answers strictly restricted to context. High-dimensional vector representations are generated via `gemini-embedding-2` using a 768-dimension projection.

4. **Model Context Protocol / MCP Server (FastMCP)**:
   An isolated server process (`mcp_server/server.py`) conforming to the open Model Context Protocol standard. Running as an asynchronous stdio subprocess managed by the backend, it exposes two deterministic tools: `get_current_datetime` (for resolving relative date terms such as "tomorrow" or "next Monday") and `create_task` (for persisting action items directly into PostgreSQL). The backend dynamically queries `list_tools` on startup to register schemas with Gemini.

5. **Supabase PostgreSQL with pgvector (Storage & Vector Index)**:
   A managed relational PostgreSQL database extended with `pgvector`. It stores document metadata, raw text chunks, and their 768-dimensional embeddings indexed with Hierarchical Navigable Small World (`HNSW`) cosine distance (`vector_cosine_ops`). It also holds the `tasks` table, ensuring document chunks and action items survive ephemeral backend container restarts.

---

## 3 Core Demo Scenarios

The system is engineered and verified to satisfy three end-to-end evaluation scenarios:

| Scenario | User Message | Agent Execution Route | Expected Result |
| :--- | :--- | :--- | :--- |
| **S1: Document RAG Search** | *"What is our company's annual leave policy?"* | **RAG Route** (`search_documents`) | Retrieves top matching chunks from uploaded HR policy (`eval/sample_hr_policy.pdf`). Answers concisely and displays deduplicated source chip (`sample_hr_policy.pdf · Page 2`) with expandable snippet. If not found, reports not found without hallucinating or showing misleading sources. |
| **S2: Multi-step Tool Calling** | *"Create a task to review the annual leave policy tomorrow."* | **Tool Route** (`get_current_datetime` $\rightarrow$ `create_task`) | Step 1: Calls `get_current_datetime` to determine the current system time and calculate tomorrow's ISO date.<br>Step 2: Calls `create_task` with title and due date. Confirms creation only after database insertion succeeds. |
| **S3: Direct Date/Time Tool** | *"What is the current date and time?"* | **Tool Route** (`get_current_datetime`) | Agent selects `get_current_datetime`, executes the MCP tool with the configured time zone (`Asia/Kolkata`), and formats a clear response for the user. |

---

## Prerequisites & Installation Links

Ensure the following tools are installed on your workstation:

- [Python 3.11+](https://www.python.org/downloads/) (Tested on 3.11 - 3.13)
- [Node.js 18+ & npm](https://nodejs.org/) (Recommended: Node 20 LTS)
- [Git](https://git-scm.com/downloads)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) *(Optional for local dev; required for local container testing)*
- [EAS CLI](https://docs.expo.dev/build/setup/) (`npm install -g eas-cli`) *(Required for cloud Android APK builds)*
- [Google AI Studio API Key](https://aistudio.google.com/app/apikey)
- [Supabase Project](https://supabase.com/) with pgvector enabled

---

## Environment Variables

### Backend Configuration (`.env`)

Copy `.env.example` to `.env` in the repository root:

| Variable | Description | Example / Default | Required |
| :--- | :--- | :--- | :--- |
| `API_KEY` | Shared secret header required on requests (`X-API-Key`) | `your-secure-secret-key` | **Yes** |
| `GEMINI_API_KEY` | Google AI Studio Gemini API key | `AIzaSy...` | **Yes** |
| `DATABASE_URL` | PostgreSQL connection string (Supabase) | `postgresql://postgres:pass@host:5432/postgres` | **Yes** |
| `LLM_MODEL` | Primary Gemini model for chat & reasoning | `gemini-3.5-flash-lite` | No (has default) |
| `LLM_FALLBACK_MODEL` | Fallback Gemini model on retryable errors | `gemini-3.8-flash` | No (has default) |
| `EMBEDDING_MODEL` | Gemini vector embedding model | `gemini-embedding-2` | No (has default) |
| `EMBEDDING_DIMENSION`| Vector dimensionality (pgvector HNSW compatible) | `768` | No (has default) |
| `MCP_SERVER_PATH` | Path to FastMCP server entry point | `mcp_server/server.py` | No (has default) |
| `CHUNK_SIZE` | Target character length per chunk | `1000` | No (has default) |
| `CHUNK_OVERLAP` | Character overlap between consecutive chunks | `200` | No (has default) |
| `SIMILARITY_THRESHOLD`| Cosine similarity floor (0.0 to 1.0) | `0.3` | No (has default) |
| `TOP_K` | Number of chunks to retrieve | `5` | No (has default) |
| `MAX_AGENT_STEPS` | Safety step limit for agent tool loop | `4` | No (has default) |
| `DEFAULT_TIMEZONE` | Time zone for datetime resolution | `Asia/Kolkata` | No (has default) |
| `LLM_TIMEOUT` | Seconds before timing out LLM calls | `30` | No (has default) |
| `EMBEDDING_TIMEOUT` | Seconds before timing out embedding calls | `10` | No (has default) |
| `DB_TIMEOUT` | Seconds before timing out database calls | `5` | No (has default) |
| `MCP_TIMEOUT` | Seconds before timing out MCP calls | `10` | No (has default) |
| `HOST` | Server host binding | `0.0.0.0` | No (has default) |
| `PORT` | Server listening port | `10000` | No (has default) |
| `LOG_LEVEL` | Logging verbosity (`info`, `debug`, `warning`) | `info` | No (has default) |
| `MAX_FILE_SIZE` | Maximum file upload size in bytes (10 MB) | `10485760` | No (has default) |

### Mobile Client Configuration (`mobile/.env`)

Copy `mobile/.env.example` to `mobile/.env`:

| Variable | Description | Recommended Value |
| :--- | :--- | :--- |
| `EXPO_PUBLIC_API_BASE_URL` | Base URL of the backend API | Local emulator: `http://10.0.2.2:8010`<br>Physical device: `http://<LAN_IP>:8010`<br>Cloud host: `https://ai-knowledge-assistant-z8qt.onrender.com` |
| `EXPO_PUBLIC_API_KEY` | Must match backend `API_KEY` | `your-secure-secret-key` |

> **Security Note:** In Expo, `EXPO_PUBLIC_*` values are compiled into the client JavaScript bundle at build time (acceptable for this take-home demo) and can also be updated on-device in the **Settings** modal.

---

## Local Setup & Run Guide

### Step 1: Run Environment & Model Health Checks

Verify your local environment, tooling versions, database reachability, and Gemini model/embedding availability:

```bash
# 1. Tooling, .env, Postgres, and Gemini chat check:
python scripts/check_env.py

# 2. Gemini model listing, chat completion, and 768-d embedding check:
python scripts/check_models.py
```
*(Verified: both scripts exit 0 when all required tools, dependencies, and secrets are present).*

### Step 2: Set Up Backend

```bash
# 1. Create and activate a Python virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 2. Install dependencies
pip install -r backend/requirements.txt

# 3. Apply database migrations to Supabase
python scripts/apply_sql.py

# 4. Start the backend server
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010 --reload
```
*(Verified: server starts and `GET http://127.0.0.1:8010/health` returns `{"status":"ok"}`).*

### Step 3: Set Up and Run Mobile App

```bash
# Navigate to mobile directory
cd mobile

# Install dependencies
npm install

# Start Expo development server
npx expo start
```
- Press **`a`** to open on a connected Android device or Android Studio emulator.
- Or scan the QR code with **Expo Go** on your physical phone (ensure phone and computer are on the same Wi-Fi network).

---

## Running the Tests

The backend test suite covers chunking boundaries, retrieval similarity thresholds, agent routing with fake LLM providers, and MCP tools:

```bash
# Activate your virtual environment and run pytest
python -m pytest backend/tests/ -v -m "not live"
```
*(Verified: 51 passed, 2 skipped offline; 53 passed with live `.env` credentials).*

To run the mobile TypeScript type check and Expo diagnostics:
```bash
cd mobile
npx tsc --noEmit
npx expo-doctor
```
*(Verified: `npx tsc --noEmit` exits 0 with 0 errors).*

To run the end-to-end smoke test (S1, S2, S3, auth, prompt injection, tasks, and cleanup) against a running local or deployed backend:
```bash
python scripts/smoke_test.py --base-url https://ai-knowledge-assistant-z8qt.onrender.com --api-key <YOUR_API_KEY> --timeout 60
```
*(Verified: `12/12` passed, `0` failed against both local uvicorn and deployed Render).*

---

## Deploying to Render

The backend is configured for 1-click deployment on Render's Docker runtime via `render.yaml`.

### Render Environment Variables Checklist

Render requires the following environment variables configured for the backend web service (as declared in `render.yaml`):

#### 1. Required Secrets (Enter in Render Dashboard):
| Environment Variable | Description | Source / Requirement |
| :--- | :--- | :--- |
| `API_KEY` | Shared API authorization secret | User secret (must match mobile `EXPO_PUBLIC_API_KEY`) |
| `GEMINI_API_KEY` | Google Gemini API Key | Google AI Studio |
| `DATABASE_URL` | PostgreSQL connection string | Supabase with pgvector enabled |

#### 2. Service Configuration & Defaults (Pre-configured in `render.yaml`):
| Environment Variable | Default Value in `render.yaml` | Description |
| :--- | :--- | :--- |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Primary LLM model for agent reasoning and chat |
| `LLM_FALLBACK_MODEL` | `gemini-3.8-flash` | Fallback LLM model for transient retry errors |
| `EMBEDDING_MODEL` | `gemini-embedding-2` | Embedding model for RAG vectorization |
| `EMBEDDING_DIMENSION` | `768` | Embedding dimensions matching vector database schema |
| `MCP_SERVER_PATH` | `mcp_server/server.py` | Isolated stdio MCP tool subprocess entry point |
| `CHUNK_SIZE` | `1000` | Target chunk size (chars) |
| `CHUNK_OVERLAP` | `200` | Overlap size between chunks (chars) |
| `SIMILARITY_THRESHOLD` | `0.3` | Minimum cosine similarity threshold |
| `TOP_K` | `5` | Maximum retrieved chunks passed to prompt |
| `MAX_AGENT_STEPS` | `4` | Agent loop step cap |
| `DEFAULT_TIMEZONE` | `Asia/Kolkata` | IANA timezone for datetime resolution |
| `LLM_TIMEOUT` | `30` | External call timeout (seconds) |
| `EMBEDDING_TIMEOUT` | `10` | Embedding API timeout (seconds) |
| `DB_TIMEOUT` | `5` | Database connection timeout (seconds) |
| `MCP_TIMEOUT` | `10` | MCP tool call timeout (seconds) |
| `HOST` | `0.0.0.0` | Host binding address |
| `PORT` | `10000` | Default listening port (Render automatically sets `$PORT`) |
| `LOG_LEVEL` | `info` | Structured logging verbosity |
| `MAX_FILE_SIZE` | `10485760` | Max file upload limit (10 MB in bytes) |

### Deployment Steps

1. Push your repository to GitHub.
2. Sign in to the [Render Dashboard](https://dashboard.render.com/).
3. Click **New +** $\rightarrow$ **Blueprint**.
4. Connect your GitHub repository. Render reads `render.yaml` automatically.
5. In the Render Dashboard, fill in the three secret environment variables:
   - `API_KEY`
   - `GEMINI_API_KEY`
   - `DATABASE_URL`
6. Click **Apply**. Render builds the `Dockerfile` and deploys the service.
7. Once deployed, test the health endpoint:
   ```bash
   curl https://<your-render-service>.onrender.com/health
   # Expected: {"status":"ok"}
   ```

---

## Building the Android APK (EAS Build)

To build a standalone installable Android APK without Android Studio:

1. Install EAS CLI and authenticate:
   ```bash
   npm install -g eas-cli
   eas login
   ```
2. Configure project if not already linked:
   ```bash
   cd mobile
   eas build:configure
   ```
3. Ensure `mobile/eas.json` contains the `preview` profile:
   ```json
   {
     "build": {
       "preview": {
         "distribution": "internal",
         "environment": "preview",
         "android": {
           "buildType": "apk"
         }
       }
     }
   }
   ```
4. Trigger the cloud APK build:
   ```bash
   eas build --platform android --profile preview
   ```
   *(EAS builds the `.apk` on Expo's cloud build servers and prints the direct download URL upon completion).*
5. Download the `.apk` file onto your Android device and tap to install (enable "Install unknown apps" if prompted).

---

## Known Limitations

- **Free-Tier Cold Starts**: Hosted instances on Render's free tier enter a sleep state after 15 minutes of inactivity. First requests after sleeping may experience a 30–50 second cold-start delay. The mobile app contains automated retry logic and displays a friendly *"Server is waking up..."* banner.
- **Scanned PDFs Unsupported**: Ingestion uses `pypdf` for fast text extraction. Scanned PDFs containing only images without text layers are detected and rejected with a clear `422` error explaining that OCR is not supported.
- **Ephemeral Container Disk**: Render containers run on an ephemeral filesystem. All uploaded files are extracted, chunked, and stored immediately in Supabase PostgreSQL (`documents` and `chunks` tables) so data survives container restarts.

---

## Troubleshooting

- **`503 Service Unavailable` on `/health/deps`**: Check that your Supabase instance is active and `GEMINI_API_KEY` is not rate-limited or disabled.
- **Android Emulator Network Failure (`Network request failed`)**: Android emulators cannot resolve `localhost` to the host machine. Use `http://10.0.2.2:8010` in `mobile/.env`.
- **Physical Phone Cannot Connect**: Ensure your PC and phone are on the exact same local Wi-Fi subnet. Set `EXPO_PUBLIC_API_BASE_URL=http://<YOUR_LAN_IP>:8010` and ensure your OS firewall allows inbound connections on port 8010.
- **`Docker daemon not running`**: Ensure Docker Desktop is launched and running in the background before invoking `docker build`.
