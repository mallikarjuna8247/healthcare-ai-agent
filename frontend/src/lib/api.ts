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
  DocumentStatusResponse,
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

// Appointments

export type AppointmentStatus =
  | 'pending'
  | 'confirmed'
  | 'completed'
  | 'cancelled';

export interface Appointment {
  id: string;
  patient_id: string;
  patient_name?: string | null;
  organization_id: string | null;
  doctor_id: string | null;
  appointment_date: string;
  appointment_time: string;
  reason: string;
  notes: string | null;
  status: AppointmentStatus;
  created_at: string;
  updated_at: string;
}

// Patients

export interface Patient {
  id: string;
  full_name: string | null;
  email: string;
  is_active: boolean;
  created_at: string;
}

export interface Doctor {
  id: string;
  full_name: string | null;
  email: string;
}

export interface PatientAppointment {
  id: string;
  appointment_date: string;
  appointment_time: string;
  reason: string;
  status: AppointmentStatus;
  created_at: string;
}

export interface PatientDetail extends Patient {
  appointments: PatientAppointment[];
}

// Clinical Notes

export type ClinicalNoteType =
  | 'progress'
  | 'discharge'
  | 'consultation'
  | 'procedure';

export interface ClinicalNote {
  id: string;
  patient_id: string;
  doctor_id: string;
  organization_id: string;
  patient_name: string;
  doctor_name: string;
  note_type: ClinicalNoteType;
  content: string;
  created_at: string;
}

export interface ClinicalNoteCreate {
  patient_id: string;
  note_type: ClinicalNoteType;
  content: string;
}

export interface AppointmentCreate {
  appointment_date: string;
  appointment_time: string;
  reason: string;
  notes?: string | null;
  doctor_id?: string | null;
}

export interface AppointmentUpdate {
  appointment_date?: string;
  appointment_time?: string;
  reason?: string;
  notes?: string | null;
}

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
  const headers = new Headers(options.headers);

  // Let the browser set the multipart boundary for FormData.
  if (options.body instanceof FormData) {
    headers.delete('Content-Type');
  } else if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  if (this.token) {
    headers.set('Authorization', `Bearer ${this.token}`);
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
    const error = await response.json().catch(() => ({
      detail: 'Request failed',
    }));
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

  async listDoctors(): Promise<Doctor[]> {
    return this.request<Doctor[]>('/doctors');
  }

  // Appointments

async listAppointments(params?: {
  skip?: number;
  limit?: number;
  status?: AppointmentStatus;
}): Promise<Appointment[]> {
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

  return this.request<Appointment[]>(`/appointments${query}`);
}

async getAppointment(id: string): Promise<Appointment> {
  return this.request<Appointment>(`/appointments/${id}`);
}

async createAppointment(
  data: AppointmentCreate
): Promise<Appointment> {
  return this.request<Appointment>('/appointments', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

async updateAppointment(
  id: string,
  data: AppointmentUpdate
): Promise<Appointment> {
  return this.request<Appointment>(`/appointments/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  });
}

async updateAppointmentStatus(
  id: string,
  status: AppointmentStatus
): Promise<Appointment> {
  return this.request<Appointment>(`/appointments/${id}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}

// Patients

async listPatients(): Promise<Patient[]> {
  return this.request<Patient[]>('/patients');
}

async createPatient(data: {
  full_name: string;
  email: string;
  password: string;
}): Promise<Patient> {
  return this.request<Patient>('/patients', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

async getPatient(id: string): Promise<PatientDetail> {
  return this.request<PatientDetail>(`/patients/${id}`);
}

// Clinical Notes

async listClinicalNotes(params?: {
  patient_id?: string;
  skip?: number;
  limit?: number;
}): Promise<ClinicalNote[]> {
  const searchParams = new URLSearchParams();

  if (params?.patient_id) {
    searchParams.set('patient_id', params.patient_id);
  }

  if (params?.skip !== undefined) {
    searchParams.set('skip', params.skip.toString());
  }

  if (params?.limit !== undefined) {
    searchParams.set('limit', params.limit.toString());
  }

  const query = searchParams.toString()
    ? `?${searchParams.toString()}`
    : '';

  return this.request<ClinicalNote[]>(`/clinical-notes${query}`);
}

async createClinicalNote(
  data: ClinicalNoteCreate
): Promise<ClinicalNote> {
  return this.request<ClinicalNote>('/clinical-notes', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

  
  // Documents
  async uploadDocument(file: File): Promise<Document> {
    const formData = new FormData();
    formData.append('file', file);

    return this.request<Document>('/documents/upload', {
      method: 'POST',
      body: formData,
    });
  }

  async listDocuments(params?: {
    skip?: number;
    limit?: number;
    status?: string;
  }): Promise<Document[]> {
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

    return this.request<Document[]>(`/documents${query}`);
  }

  async getDocument(id: string): Promise<Document> {
    return this.request<Document>(`/documents/${id}`);
  }

  async getDocumentStatus(id: string): Promise<DocumentStatusResponse> {
    return this.request<DocumentStatusResponse>(
      `/documents/${id}/status`
    );
  }

  async deleteDocument(id: string): Promise<void> {
    return this.request<void>(`/documents/${id}`, {
      method: 'DELETE',
    });
  }


  
}

export const api = new ApiClient();