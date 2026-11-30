# AI Knowledge Assistant — Mobile Client

Clean, functional React Native mobile application built with **Expo SDK 58**, **Expo Router**, and **TypeScript** for the AI Knowledge Assistant system.

---

## 1. Stack & Architecture

- **Framework:** Expo (React Native `0.88.1`, Expo SDK `58.1.0`)
- **Navigation:** `expo-router` with native bottom tabs (`Chat`, `Documents`, `Tasks`)
- **Language:** TypeScript (`strict` mode with zero type errors)
- **Document Picker:** `expo-document-picker` for selecting PDF and TXT files
- **Design Philosophy:** Minimalist, dependency-light. No heavy UI kits, state management libraries, or animation engines. Pure React hooks and standard React Native components with clean styling.

---

## 2. Configuration & Environment Variables

All API configuration is managed dynamically through `mobile/app.config.ts` and environment variables.

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `EXPO_PUBLIC_API_BASE_URL` | Backend base URL | `http://10.0.2.2:10000` (Android Emulator) or hosted URL |
| `EXPO_PUBLIC_API_KEY` | Secret key sent in `X-API-Key` header | Matches `API_KEY` in root `.env` |

> **Security Note:** In Expo, all variables prefixed with `EXPO_PUBLIC_` are bundled directly into the client application JavaScript bundle at build time. For this take-home technical assignment, embedding the API URL and client key in the client bundle is explicitly acceptable. In a production consumer deployment, authentication tokens would be acquired through OAuth/session login.

---

## 3. Features & Screens

### 💬 Chat Tab (`/`)
- User & assistant chat bubbles with message history maintained across turns.
- **Source Chips:** Displays source references (document name, page number, and similarity score) with expandable inline snippet views.
- **Tool Execution Card:** Displays executed MCP tools (e.g. `get_current_datetime`, `create_task`) with tool name, arguments, status badge, and returned result. Includes a one-tap link to view created tasks in the Tasks tab.
- **Trace Accordion:** Expandable *"How I decided"* section showing the step-by-step reasoning trace from the agent loop.
- **Scenario Shortcuts:** Quick-access pills for Scenarios S1, S2, and S3 when the conversation is empty.

### 📄 Documents Tab (`/documents`)
- Ingest documents (`.pdf` or `.txt`) using native file picker.
- Multi-part file upload with `X-API-Key` header protection.
- Real-time upload progress and ingestion summary (`pages` and `chunk_count`).
- Document list showing file details, page counts, chunk totals, and UUIDs.
- Document deletion with confirmation dialog.

### 📋 Tasks Tab (`/tasks`)
- Displays all tasks recorded via MCP `create_task` tool execution.
- Shows title, due date badge, notes, and creation date.
- Pull-to-refresh and direct sync after task creation.

### 🔄 Resilient States & Server Wake-Up
- **Loading:** Activity indicators on all asynchronous actions.
- **Empty:** Contextual empty state prompts with actionable guidance.
- **Error with Retry:** User-friendly error cards with a one-tap "Retry" button.
- **Waking Up Server:** On network disconnection or HTTP 502/503/504 (common on Render free tier when instances sleep after 15 minutes of inactivity), the app displays a prominent status banner and automatically polls `GET /health` every 2.5 seconds for up to 60 seconds. Once healthy, it transparently retries the failed operation.

---

## 4. Building the Android APK with EAS

Build configuration is defined in `mobile/eas.json` using the `preview` profile with `buildType: apk`.

### Prerequisites:
1. Install EAS CLI globally:
   ```bash
   npm install -g eas-cli
   ```
2. Log into your Expo account:
   ```bash
   eas login
   ```

### Build Commands:
To generate an installable standalone Android APK:
```bash
cd mobile
eas build --platform android --profile preview
```

When the build finishes in EAS, EAS CLI will output a direct download link for the `.apk` file. Download and transfer the APK to any Android phone or install via ADB:
```bash
adb install ai-knowledge-assistant.apk
```

---

## 5. Local Development & Verification

### Install dependencies:
```bash
cd mobile
npm install
```

### Type Check:
```bash
npx tsc --noEmit
```
*Expected output: Zero errors.*

### Expo Doctor Check:
```bash
npx expo-doctor
```
*Expected output: 20/20 checks passed.*

### Start Dev Server / Export Bundle:
```bash
# Start local Metro bundler:
npm run start

# Test static bundle export:
npx expo export
```

---

## 6. Manual Test Checklist (Scenarios S1, S2, S3)

Follow this checklist on an Android device or emulator connected to the backend:

### Pre-requisites
1. Backend is running and reachable (`GET /health` returns `{"status":"ok"}`).
2. `EXPO_PUBLIC_API_BASE_URL` and `EXPO_PUBLIC_API_KEY` are configured in `mobile/.env`.

### Scenario S1: Document Question Answering (RAG)
- [ ] Go to **Documents** tab.
- [ ] Tap **+ Pick & Upload Document** and select `eval/sample_hr_policy.pdf` (or `sample_hr_policy.txt`).
- [ ] Verify upload progress is shown and ingestion succeeds with pages and chunks reported.
- [ ] Verify the document appears in the uploaded list.
- [ ] Switch to **Chat** tab.
- [ ] Tap the **S1** scenario pill or type: *"What is our company's annual leave policy?"*
- [ ] Verify:
  - Assistant responds citing the leave policy (20 working days).
  - Source chip appears with filename and page number.
  - Tapping the source chip expands the relevant policy snippet.
  - Expanding "How I decided" shows the RAG retrieval trace.

### Scenario S2: Date Resolution & Task Creation (MCP Tool)
- [ ] Switch to **Chat** tab.
- [ ] Tap the **S2** scenario pill or type: *"Create a task to review the annual leave policy tomorrow."*
- [ ] Verify:
  - Assistant calls `get_current_datetime` tool to resolve "tomorrow".
  - Assistant calls `create_task` tool with title and ISO due date.
  - Tool cards display both executions with green `success` badges.
  - Assistant confirms task creation in the answer bubble.
- [ ] Tap **View Tasks in Tasks Tab →** or switch to the **Tasks** tab.
- [ ] Verify the newly created task appears in the list with title and due date.

### Scenario S3: Direct Date/Time Query (MCP Tool)
- [ ] Switch to **Chat** tab.
- [ ] Tap the **S3** scenario pill or type: *"What is the current date and time?"*
- [ ] Verify:
  - Tool card shows execution of `get_current_datetime`.
  - Assistant replies with current date and time.
  - No source chips are displayed (since documents were not queried).

### Error & Edge States
- [ ] **Document Size Limit:** Attempt to upload a file > 10 MB. Verify clear rejection prompt.
- [ ] **Delete Document:** In Documents tab, tap Delete on a document. Confirm prompt appears and document is removed.
- [ ] **Waking Up Server:** Stop or pause the backend and trigger a message or refresh. Verify "Server Waking Up" banner appears with counter and retries `GET /health` for up to 60 seconds.

---

## 7. Verification Summary & Device Constraints

- **Verified Locally in Dev Environment:**
  - `npm install` clean resolution with locked dependencies.
  - TypeScript compilation (`npx tsc --noEmit`) passes with 0 errors.
  - `npx expo-doctor` passes with 20/20 checks.
  - Metro bundler export (`npx expo export`) builds cleanly.
  - Documents, Chat, Tasks, and Server Waking Up components fully wired and typed.
- **Requires Physical Device / EAS Build:**
  - `eas build --platform android --profile preview` (requires user's EAS credentials).
  - Native file picker intent on a physical Android OEM ROM.
  - Live APK touch interactions on a physical screen.
