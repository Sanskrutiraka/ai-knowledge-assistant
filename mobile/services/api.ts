import { Platform } from 'react-native';
import { getAppConfig } from '../constants/Config';
import {
  AgentResponse,
  ChatMessage,
  DeleteDocumentResponse,
  DocumentInfo,
  HealthResponse,
  TaskItem,
  ToolDefinition,
  WakeupState,
} from '../types/api';

export class ApiError extends Error {
  code: number;
  constructor(message: string, code: number) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
  }
}

const WAKEUP_TIMEOUT_SECONDS = 60;
const POLL_INTERVAL_MS = 2500;

/**
 * Checks backend health at /health (no auth required).
 */
export async function getHealth(timeoutMs = 4000): Promise<HealthResponse> {
  const { apiBaseUrl } = getAppConfig();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${apiBaseUrl}/health`, {
      method: 'GET',
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) {
      throw new ApiError(`Health check failed with status ${res.status}`, res.status);
    }
    return (await res.json()) as HealthResponse;
  } catch (err: unknown) {
    clearTimeout(timer);
    throw err;
  }
}

/**
 * Polls /health for up to maxSeconds (default 60s) to handle server spin-up on Render free tier.
 */
export async function pollServerWakeup(
  onProgress?: (secondsElapsed: number) => void,
  maxSeconds = WAKEUP_TIMEOUT_SECONDS
): Promise<boolean> {
  const start = Date.now();

  while ((Date.now() - start) / 1000 < maxSeconds) {
    const elapsed = Math.round((Date.now() - start) / 1000);
    onProgress?.(elapsed);

    try {
      const health = await getHealth(3000);
      if (health && health.status === 'ok') {
        return true;
      }
    } catch {
      // Continue polling until timeout
    }

    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
  }

  return false;
}

/**
 * Wrapper that executes an API operation.
 * If a network error or 502/503/504 occurs, it initiates the 60s wakeup poll
 * and retries the operation once the server is alive.
 */
export async function executeWithWakeupRetry<T>(
  requestFn: () => Promise<T>,
  onWakeupChange?: (state: WakeupState) => void
): Promise<T> {
  try {
    return await requestFn();
  } catch (initialErr: unknown) {
    const isNetworkOrSpinupError =
      initialErr instanceof TypeError || // fetch network failure
      (initialErr as any)?.name === 'AbortError' ||
      (initialErr instanceof ApiError && [502, 503, 504].includes(initialErr.code)) ||
      String(initialErr).toLowerCase().includes('network') ||
      String(initialErr).toLowerCase().includes('failed to fetch');

    if (!isNetworkOrSpinupError) {
      throw initialErr;
    }

    // Enter waking up state
    onWakeupChange?.({
      isWaking: true,
      secondsElapsed: 0,
      message: 'Waking up the server... Free hosting may take up to 60s to spin up.',
    });

    const isAwake = await pollServerWakeup((seconds) => {
      onWakeupChange?.({
        isWaking: true,
        secondsElapsed: seconds,
        message: `Waking up the server (${seconds}s / ${WAKEUP_TIMEOUT_SECONDS}s)...`,
      });
    });

    if (isAwake) {
      onWakeupChange?.({
        isWaking: false,
        secondsElapsed: 0,
        message: 'Server is awake! Resuming request...',
      });
      // Retry the original request
      return await requestFn();
    }

    onWakeupChange?.({
      isWaking: false,
      secondsElapsed: WAKEUP_TIMEOUT_SECONDS,
      message: 'Server failed to respond within 60 seconds.',
    });

    throw new ApiError(
      'Server did not wake up within 60 seconds. Please check that the backend is running and the API URL is reachable.',
      503
    );
  }
}

/**
 * Generic JSON request helper with standard headers and error parsing.
 */
async function requestJson<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const { apiBaseUrl, apiKey } = getAppConfig();
  const url = `${apiBaseUrl}${endpoint}`;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(apiKey ? { 'X-API-Key': apiKey } : {}),
    ...(options.headers as Record<string, string>),
  };

  const response = await fetch(url, {
    ...options,
    headers,
  });

  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');

  if (!response.ok) {
    let errorMessage = `HTTP error ${response.status}`;
    if (isJson) {
      try {
        const errorBody = await response.json();
        if (errorBody?.error?.message) {
          errorMessage = errorBody.error.message;
        } else if (typeof errorBody === 'string') {
          errorMessage = errorBody;
        }
      } catch {
        // Fallback to HTTP error
      }
    } else {
      const text = await response.text();
      if (text) errorMessage = text;
    }
    throw new ApiError(errorMessage, response.status);
  }

  if (isJson) {
    return (await response.json()) as T;
  }
  return {} as T;
}

/**
 * GET /documents - List all ingested documents
 */
export async function listDocuments(): Promise<DocumentInfo[]> {
  return requestJson<DocumentInfo[]>('/documents', { method: 'GET' });
}

/**
 * POST /documents - Upload a PDF or TXT document (multipart/form-data)
 */
export async function uploadDocument(
  fileUri: string,
  filename: string,
  mimeType: string,
  fileBlob?: Blob
): Promise<DocumentInfo> {
  const { apiBaseUrl, apiKey } = getAppConfig();
  const url = `${apiBaseUrl}/documents`;

  const formData = new FormData();

  if (Platform.OS === 'web') {
    if (fileBlob) {
      formData.append('file', fileBlob, filename);
    } else {
      // Fetch local blob uri on web
      const res = await fetch(fileUri);
      const blob = await res.blob();
      formData.append('file', blob, filename);
    }
  } else {
    // React Native native file object
    formData.append('file', {
      uri: fileUri,
      name: filename,
      type: mimeType || (filename.endsWith('.txt') ? 'text/plain' : 'application/pdf'),
    } as any);
  }

  const headers: Record<string, string> = {};
  if (apiKey) {
    headers['X-API-Key'] = apiKey;
  }
  // Note: Do not set Content-Type header so fetch adds boundary automatically

  const response = await fetch(url, {
    method: 'POST',
    headers,
    body: formData,
  });

  if (!response.ok) {
    let errorMsg = `Upload failed with status ${response.status}`;
    try {
      const errorJson = await response.json();
      if (errorJson?.error?.message) {
        errorMsg = errorJson.error.message;
      }
    } catch {
      // Ignore json parse error
    }
    throw new ApiError(errorMsg, response.status);
  }

  return (await response.json()) as DocumentInfo;
}

/**
 * DELETE /documents/{id} - Delete a document
 */
export async function deleteDocument(documentId: string): Promise<DeleteDocumentResponse> {
  return requestJson<DeleteDocumentResponse>(`/documents/${encodeURIComponent(documentId)}`, {
    method: 'DELETE',
  });
}

/**
 * POST /chat - Chat with RAG and MCP tools
 */
export async function sendChat(
  message: string,
  history: ChatMessage[] = []
): Promise<AgentResponse> {
  return requestJson<AgentResponse>('/chat', {
    method: 'POST',
    body: JSON.stringify({
      message,
      history,
    }),
  });
}

/**
 * GET /tasks - List tasks
 */
export async function listTasks(): Promise<TaskItem[]> {
  return requestJson<TaskItem[]>('/tasks', { method: 'GET' });
}

/**
 * GET /tools - List discovered MCP tools
 */
export async function listTools(): Promise<ToolDefinition[]> {
  return requestJson<ToolDefinition[]>('/tools', { method: 'GET' });
}
