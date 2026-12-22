export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: UserRole;
  organization_id: string | null;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
}

export type UserRole = 'patient' | 'doctor' | 'hospital_admin' | 'system_admin';

export interface Token {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface UserLogin {
  email: string;
  password: string;
}

export interface UserRegister {
  email: string;
  password: string;
  full_name: string;
  role: UserRole;
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string | null;
  agent_type: string | null;
  metadata: Record<string, unknown>;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  user_id: string | null;
  role: MessageRole;
  content: string;
  tool_calls: Array<{ name: string; args: Record<string, unknown> }> | null;
  tool_call_id: string | null;
  metadata: Record<string, unknown>;
  token_count: number | null;
  model_used: string | null;
  created_at: string;
}

export type MessageRole = 'user' | 'assistant' | 'system' | 'tool';

export interface ToolCall {
  name: string;
  args: Record<string, unknown>;
  id?: string;
}

export interface ChatRequest {
  message: string;
  conversation_id?: string;
  conversationId?: string;
  agent_type?: string;
  agentType?: string;
  metadata?: Record<string, unknown>;
  stream?: boolean;
}

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  content: string;
  role: 'assistant';
  token_count: number;
  model_used: string | null;
}

export interface ChatStreamChunk {
  type: 'metadata' | 'content' | 'tool_call' | 'tool_result' | 'error' | 'done';
  content?: string;
  conversation_id: string;
  message_id: string;
  tool_calls?: Array<{ name: string; args: Record<string, unknown> }>;
  tool_call_id?: string;
  tool_name?: string;
  tool_args?: Record<string, unknown>;
  tool_result?: unknown;
  error?: string;
  metadata?: Record<string, unknown>;
}

export interface Citation {
  source: string;
  document_id?: string;
  chunk_id?: string;
  similarity_score?: number;
  specialty?: string;
}

export interface Document {
  id: string;
  uploaded_by_user_id: string;
  organization_id: string | null;
  patient_id: string | null;
  filename: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  status: DocumentStatus;
  document_type: string | null;
  specialty: string | null;
  language: string;
  page_count: number | null;
  chunk_count: number;
  embedded_count: number;
  error_message: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export type DocumentStatus =
  | 'uploaded'
  | 'processing'
  | 'chunked'
  | 'embedded'
  | 'completed'
  | 'failed';

export interface HealthCheck {
  status: 'ok' | 'error';
  service: string;
}

export interface ReadinessCheck {
  status: 'ready' | 'not_ready';
  api: string;
  database: string;
}

export interface SystemInfo {
  application: string;
  environment: string;
  agent_framework: string;
  llm_provider: string;
  embedding_model: string;
  embedding_dimensions: number;
}

export interface DocumentStatusResponse {
  id: string;
  status: DocumentStatus;
  chunk_count: number;
  embedded_count: number;
  error_message: string | null;
  progress: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}