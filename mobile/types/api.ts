export interface ApiErrorDetail {
  code: number;
  message: string;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
}

export interface DocumentInfo {
  document_id: string;
  filename: string;
  pages: number;
  chunk_count: number;
}

export interface DeleteDocumentResponse {
  deleted: boolean;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface Source {
  document: string;
  page: number;
  snippet: string;
  score: number;
}

export interface ToolCall {
  name: string;
  arguments: Record<string, unknown>;
  result: unknown;
  status: 'success' | 'error';
}

export interface TraceStep {
  step: number;
  decision: string;
}

export interface AgentResponse {
  answer: string;
  route: 'rag' | 'tool' | 'direct';
  sources: Source[];
  tool_calls: ToolCall[];
  trace: TraceStep[];
}

export interface ChatEntry {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  timestamp: string;
  responseMeta?: {
    route: 'rag' | 'tool' | 'direct';
    sources: Source[];
    tool_calls: ToolCall[];
    trace: TraceStep[];
  };
}

export interface TaskItem {
  task_id: string;
  title: string;
  due_date: string | null;
  notes: string | null;
  created_at: string;
}

export interface ToolDefinition {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
}

export interface HealthResponse {
  status: string;
}

export interface WakeupState {
  isWaking: boolean;
  secondsElapsed: number;
  message: string;
}
