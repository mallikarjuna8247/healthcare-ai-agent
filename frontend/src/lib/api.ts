import type {
  User,
  Token,
  UserLogin,
  UserRegister,
  Conversation,
  Message,
  ChatRequest,
  ChatResponse,
  ChatStreamChunk,
  Document,
  HealthCheck,
  ReadinessCheck,
  SystemInfo,
  UploadUrlResponse,
  PaginatedResponse,
} from '../types';

const API_BASE = '/api/v1';

export type MedicationStatus =
  | 'active'
  | 'on_hold'
  | 'discontinued'
  | 'completed';

export interface Medication {
  id: string;
  patient_id: string;
  organization_id: string | null;
  prescribed_by_user_id: string | null;
  name: string;
  dosage: string;
  route: string | null;
  frequency: string;
  instructions: string | null;
  start_date: string;
  end_date: string | null;
  status: MedicationStatus;
  created_at: string;
  updated_at: string;
}

export interface MedicationCreate {
  name: string;
  dosage: string;
  route?: string | null;
  frequency: string;
  instructions?: string | null;
  start_date: string;
  end_date?: string | null;
  status?: MedicationStatus;
}

export type MedicationUpdate = Partial<MedicationCreate>;

class ApiClient {
  private token: string | null = null;
  private tokenExpiry: number = 0;

  constructor() {
    // Load token from localStorage on init
    if (typeof window !== 'undefined') {
      const stored = localStorage.getItem('hcai_token');
      const expiry = localStorage.getItem('hcai_token_expiry');
      if (stored && expiry && Date.now() < parseInt(expiry)) {
        this.token = stored;
        this.tokenExpiry = parseInt(expiry);
      }
    }
  }

  setToken(token: string, expiresIn: number) {
    this.token = token;
    this.tokenExpiry = Date.now() + expiresIn * 1000;
    if (typeof window !== 'undefined') {
      localStorage.setItem('hcai_token', token);
      localStorage.setItem('hcai_token_expiry', this.tokenExpiry.toString());
    }
  }

  clearToken() {
    this.token = null;
    this.tokenExpiry = 0;
    if (typeof window !== 'undefined') {
      localStorage.removeItem('hcai_token');
      localStorage.removeItem('hcai_token_expiry');
      localStorage.removeItem('hcai_user');
    }
  }

  isAuthenticated(): boolean {
    return !!this.token && Date.now() < this.tokenExpiry;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });

    if (response.status === 401) {
      this.clearToken();
      if (typeof window !== 'undefined') {
        window.location.href = '/login';
      }
      throw new Error('Unauthorized');
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    if (response.status === 204) {
      return {} as T;
    }

    return response.json();
  }

  // Auth
  async register(data: UserRegister): Promise<User> {
    return this.request<User>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async login(data: UserLogin): Promise<Token> {
    const token = await this.request<Token>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setToken(token.access_token, token.expires_in);
    return token;
  }

  async getMe(): Promise<User> {
    return this.request<User>('/auth/me');
  }

  async updateMe(data: Partial<UserRegister>): Promise<User> {
    return this.request<User>('/auth/me', {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  logout() {
    this.clearToken();
  }

  // System
  async healthCheck(): Promise<HealthCheck> {
    return this.request<HealthCheck>('/system/health');
  }

  async readinessCheck(): Promise<ReadinessCheck> {
    return this.request<ReadinessCheck>('/system/health/ready');
  }

  async systemInfo(): Promise<SystemInfo> {
    return this.request<SystemInfo>('/system/info');
  }

  // Conversations
  async listConversations(params?: {
    skip?: number;
    limit?: number;
    include_archived?: boolean;
  }): Promise<Conversation[]> {
    const searchParams = new URLSearchParams();
    if (params?.skip) searchParams.set('skip', params.skip.toString());
    if (params?.limit) searchParams.set('limit', params.limit.toString());
    if (params?.include_archived) searchParams.set('include_archived', 'true');
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<Conversation[]>(`/conversations${query}`);
  }

  async createConversation(data: {
    title?: string;
    agent_type?: string;
    metadata?: Record<string, unknown>;
  }): Promise<Conversation> {
    return this.request<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getConversation(id: string): Promise<Conversation> {
    return this.request<Conversation>(`/conversations/${id}`);
  }

  async updateConversation(
    id: string,
    data: { title?: string; agent_type?: string; is_archived?: boolean; metadata?: Record<string, unknown> }
  ): Promise<Conversation> {
    return this.request<Conversation>(`/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async deleteConversation(id: string): Promise<void> {
    return this.request<void>(`/conversations/${id}`, {
      method: 'DELETE',
    });
  }

  async listMessages(conversationId: string, params?: {
    skip?: number;
    limit?: number;
  }): Promise<Message[]> {
    const searchParams = new URLSearchParams();
    if (params?.skip) searchParams.set('skip', params.skip.toString());
    if (params?.limit) searchParams.set('limit', params.limit.toString());
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<Message[]>(`/conversations/${conversationId}/messages${query}`);
  }

  async createMessage(conversationId: string, data: {
    role: string;
    content: string;
    tool_calls?: unknown[];
    tool_call_id?: string;
    metadata?: Record<string, unknown>;
  }): Promise<Message> {
    return this.request<Message>(`/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Chat (non-streaming)
  async chat(request: ChatRequest): Promise<ChatResponse> {
    return this.request<ChatResponse>('/chat', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  // Chat Streaming (SSE)
  async *chatStream(request: ChatRequest): AsyncGenerator<ChatStreamChunk> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    };

    if (this.token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers,
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Stream failed' }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    if (!response.body) {
      throw new Error('No response body');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6).trim();
            if (data) {
              try {
                const chunk = JSON.parse(data) as ChatStreamChunk;
                yield chunk;
              } catch {
                // Ignore parse errors
              }
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  // Anonymous chat stream (no auth)
  async *chatStreamAnonymous(request: ChatRequest): AsyncGenerator<ChatStreamChunk> {
    const response = await fetch(`${API_BASE}/chat/stream/anonymous`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      throw new Error('Anonymous stream failed');
    }

    if (!response.body) {
      throw new Error('No response body');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6).trim();
            if (data) {
              try {
                const chunk = JSON.parse(data) as ChatStreamChunk;
                yield chunk;
              } catch {
                // Ignore parse errors
              }
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

    // Medications

  async listMedications(params?: {
    skip?: number;
    limit?: number;
    status?: MedicationStatus;
  }): Promise<Medication[]> {
    const searchParams = new URLSearchParams();

    if (params?.skip !== undefined) {
      searchParams.set('skip', params.skip.toString());
    }

    if (params?.limit !== undefined) {
      searchParams.set('limit', params.limit.toString());
    }

    if (params?.status) {
      searchParams.set('status', params.status);
    }

    const query = searchParams.toString()
      ? `?${searchParams.toString()}`
      : '';

    return this.request<Medication[]>(`/medications${query}`);
  }

  async createMedication(
    data: MedicationCreate
  ): Promise<Medication> {
    return this.request<Medication>('/medications', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateMedication(
    id: string,
    data: MedicationUpdate
  ): Promise<Medication> {
    return this.request<Medication>(`/medications/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async deleteMedication(id: string): Promise<void> {
    return this.request<void>(`/medications/${id}`, {
      method: 'DELETE',
    });
  }

  // Documents
  async getUploadUrl(filename: string, contentType: string): Promise<UploadUrlResponse> {
    return this.request<UploadUrlResponse>('/documents/upload-url', {
      method: 'POST',
      body: JSON.stringify({ filename, content_type: contentType }),
    });
  }

  async confirmUpload(documentId: string): Promise<Document> {
    return this.request<Document>(`/documents/${documentId}/upload`, {
      method: 'POST',
    });
  }

  async listDocuments(params?: {
    skip?: number;
    limit?: number;
    status?: string;
    document_type?: string;
  }): Promise<PaginatedResponse<Document>> {
    const searchParams = new URLSearchParams();
    if (params?.skip) searchParams.set('skip', params.skip.toString());
    if (params?.limit) searchParams.set('limit', params.limit.toString());
    if (params?.status) searchParams.set('status', params.status);
    if (params?.document_type) searchParams.set('document_type', params.document_type);
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<PaginatedResponse<Document>>(`/documents${query}`);
  }

  async getDocument(id: string): Promise<Document> {
    return this.request<Document>(`/documents/${id}`);
  }

  async getDocumentStatus(id: string): Promise<Document> {
    return this.request<Document>(`/documents/${id}/status`);
  }

  async deleteDocument(id: string): Promise<void> {
    return this.request<void>(`/documents/${id}`, {
      method: 'DELETE',
    });
  }
}

export const api = new ApiClient();