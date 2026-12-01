import { Platform } from 'react-native';
import * as FileSystem from 'expo-file-system/legacy';
import { getAppConfigAsync } from '../constants/Config';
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
const REQUEST_TIMEOUT_MS = 45000;

function checkConfiguredUrl(apiBaseUrl: string): void {
  if (!apiBaseUrl || apiBaseUrl.trim() === '') {
    throw new ApiError(
      'No API Base URL is configured. Please tap Settings (gear icon) to set your server URL.',
      400
    );
  }
}

/**
 * Checks backend health at /health (no auth required).
 */
export async function getHealth(timeoutMs = 4000): Promise<HealthResponse> {
  const { apiBaseUrl } = await getAppConfigAsync();
  checkConfiguredUrl(apiBaseUrl);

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
    // If no URL is set or settings error, do NOT poll wakeup
    const errorStr = String(initialErr).toLowerCase();
    if (
      errorStr.includes('no api base url') ||
      errorStr.includes('settings (gear icon)') ||
      (initialErr instanceof ApiError && initialErr.code === 400 && errorStr.includes('settings'))
    ) {
      throw initialErr;
    }

    const isNetworkOrSpinupError =
      initialErr instanceof TypeError || // fetch network failure
      (initialErr as any)?.name === 'AbortError' ||
      (initialErr instanceof ApiError && [502, 503, 504].includes(initialErr.code)) ||
      errorStr.includes('network') ||
      errorStr.includes('failed to fetch');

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
  const { apiBaseUrl, apiKey } = await getAppConfigAsync();
  checkConfiguredUrl(apiBaseUrl);

  const url = `${apiBaseUrl}${endpoint}`;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(apiKey ? { 'X-API-Key': apiKey } : {}),
    ...(options.headers as Record<string, string>),
  };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
      signal: options.signal ?? controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }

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
 * Uses FileSystem.uploadAsync on Native to avoid FormData issues on modern Expo/React Native.
 */
export async function uploadDocument(
  fileUri: string,
  filename: string,
  mimeType: string,
  fileBlob?: Blob
): Promise<DocumentInfo> {
  const { apiBaseUrl, apiKey } = await getAppConfigAsync();
  checkConfiguredUrl(apiBaseUrl);

  const url = `${apiBaseUrl}/documents`;

  if (Platform.OS === 'web') {
    const formData = new FormData();
    if (fileBlob) {
      formData.append('file', fileBlob, filename);
    } else {
      const res = await fetch(fileUri);
      const blob = await res.blob();
      formData.append('file', blob, filename);
    }

    const headers: Record<string, string> = {};
    if (apiKey) {
      headers['X-API-Key'] = apiKey;
    }

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: formData,
    });

    const isJson = (response.headers.get('content-type') || '').includes('application/json');
    const data = isJson ? await response.json() : null;

    if (!response.ok) {
      const errorMsg = data?.error?.message || `Upload failed with status ${response.status}`;
      throw new ApiError(errorMsg, response.status);
    }

    return data as DocumentInfo;
  } else {
    // Native (Android / iOS): Copy to cache with original filename so multipart preserves it
    const headers: Record<string, string> = {};
    if (apiKey) {
      headers['X-API-Key'] = apiKey;
    }

    const safeName = filename.replace(/[^a-zA-Z0-9._-]/g, '_') || 'document.pdf';
    let uploadUri = fileUri;
    let tempUri: string | null = null;
    if (FileSystem.cacheDirectory && !fileUri.endsWith(`/${safeName}`)) {
      tempUri = `${FileSystem.cacheDirectory}${Date.now()}-${safeName}`;
      try {
        await FileSystem.copyAsync({ from: fileUri, to: tempUri });
        uploadUri = tempUri;
      } catch {
        tempUri = null;
        uploadUri = fileUri;
      }
    }

    let uploadResult: FileSystem.FileSystemUploadResult;
    try {
      uploadResult = await FileSystem.uploadAsync(url, uploadUri, {
        httpMethod: 'POST',
        uploadType: FileSystem.FileSystemUploadType.MULTIPART,
        fieldName: 'file',
        mimeType: mimeType || (filename.toLowerCase().endsWith('.txt') ? 'text/plain' : 'application/pdf'),
        headers,
      });
    } finally {
      if (tempUri) {
        FileSystem.deleteAsync(tempUri, { idempotent: true }).catch(() => {});
      }
    }

    const status = uploadResult.status;
    let responseData: any = null;
    try {
      responseData = JSON.parse(uploadResult.body);
    } catch {
      responseData = uploadResult.body;
    }

    // 200 (Duplicate / Idempotent) and 201 (Created) both indicate success
    if (status >= 200 && status < 300) {
      return responseData as DocumentInfo;
    }

    let errorMsg = `Upload failed with status ${status}`;
    if (responseData?.error?.message) {
      errorMsg = responseData.error.message;
    } else if (typeof responseData === 'string' && responseData.length > 0) {
      errorMsg = responseData;
    }
    throw new ApiError(errorMsg, status);
  }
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
