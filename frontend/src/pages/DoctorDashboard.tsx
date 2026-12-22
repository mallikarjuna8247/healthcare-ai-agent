import { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input, Select, Textarea } from '../components/ui/Input';
import { Modal } from '../components/ui/Modal';
import { LoadingSkeleton } from '../components/ui/LoadingSpinner';
import { cn, formatRelativeTime, getStatusColor } from '../lib/utils';
import {
  Users,
  Search,
  Brain,
  Microscope,
  FileText,
  Plus,
  ChevronRight,
  Activity,
  Calculator,
  Calendar,
  Heart,
  Pill,
} from 'lucide-react';
import {
  api,
  type Appointment,
  type Patient,
  type PatientDetail,
  type ClinicalNote,
  type ClinicalNoteType,
} from '../lib/api';


interface LiteratureResult {
  id: string;
  title: string;
  authors: string[];
  journal: string;
  year: number;
  abstract: string;
  doi: string;
  specialty: string;
}

interface DoctorAssistantMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: unknown[];
}

export function DoctorDashboard() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<'overview' | 'patients' | 'notes' | 'literature' | 'tools'>('overview');
  const [patients, setPatients] = useState<Patient[]>([]);
  const [patientLoadError, setPatientLoadError] = useState<string | null>(null);
  const [selectedPatient, setSelectedPatient] = useState<PatientDetail | null>(null);
  const [patientDetailLoading, setPatientDetailLoading] = useState(false);
  const [patientDetailError, setPatientDetailError] = useState<string | null>(null);
  // Patient 360 workspace data
  const [patientNotes, setPatientNotes] = useState<ClinicalNote[]>([]);
  const [patientDocuments, setPatientDocuments] = useState<
    Awaited<ReturnType<typeof api.listDocuments>>
  >([]);
  const [patientRecordsLoading, setPatientRecordsLoading] = useState(false);
  const [patientNotesError, setPatientNotesError] = useState<string | null>(null);
  const [patientDocumentsError, setPatientDocumentsError] = useState<string | null>(null);
  // Patient-scoped doctor AI assistant
  const [assistantQuestion, setAssistantQuestion] = useState('');
  const [assistantMessages, setAssistantMessages] = useState<DoctorAssistantMessage[]>([]);
  const [assistantSending, setAssistantSending] = useState(false);
  const [assistantError, setAssistantError] = useState<string | null>(null);
  const [assistantConversationId, setAssistantConversationId] = useState<string | null>(null);
  const [notes, setNotes] = useState<ClinicalNote[]>([]);
  const [notesLoadError, setNotesLoadError] = useState<string | null>(null);
  const [isNoteModalOpen, setIsNoteModalOpen] = useState(false);
  const [isPatientModalOpen, setIsPatientModalOpen] = useState(false);
  const [newPatientName, setNewPatientName] = useState('');
  const [newPatientEmail, setNewPatientEmail] = useState('');
  const [newPatientPassword, setNewPatientPassword] = useState('');
  const [patientSaving, setPatientSaving] = useState(false);
  const [patientCreateError, setPatientCreateError] = useState<string | null>(null);
  const [patientCreateSuccess, setPatientCreateSuccess] = useState<string | null>(null);
  const [notePatientId, setNotePatientId] = useState('');
  const [noteType, setNoteType] = useState<ClinicalNoteType>('progress');
  const [noteContent, setNoteContent] = useState('');
  const [noteSaving, setNoteSaving] = useState(false);
  const [noteCreateError, setNoteCreateError] = useState<string | null>(null);
  const [literature, setLiterature] = useState<LiteratureResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [processingAppointmentId, setProcessingAppointmentId] = useState<string | null>(null);
  const [appointmentActionError, setAppointmentActionError] = useState<string | null>(null);  

  useEffect(() => {
    let isMounted = true;

    
    const mockLiterature: LiteratureResult[] = [
      {
        id: '1',
        title: '2024 ACC/AHA Guideline for the Management of Atrial Fibrillation',
        authors: ['Joglar JA', 'Chung MK', 'Armbruster AL'],
        journal: 'Circulation',
        year: 2024,
        abstract: 'Comprehensive guideline update for AF management including new anticoagulation recommendations, catheter ablation indications, and rhythm control strategies.',
        doi: '10.1161/CIR.0000000000001193',
        specialty: 'cardiology',
      },
      {
        id: '2',
        title: 'SGLT2 Inhibitors in Heart Failure with Preserved Ejection Fraction',
        authors: ['Anker SD', 'Butler J', 'Filippatos G'],
        journal: 'New England Journal of Medicine',
        year: 2024,
        abstract: 'Empagliflozin significantly reduced cardiovascular death or hospitalization for heart failure in patients with HFpEF.',
        doi: '10.1056/NEJMoa2300256',
        specialty: 'cardiology',
      },
    ];

    setLiterature(mockLiterature);

    const loadPatients = async () => {
      try {
        const data = await api.listPatients();

        if (isMounted) {
          setPatients(data);
          setPatientLoadError(null);
        }
      } catch (error) {
        console.error('Failed to load patients:', error);

        if (isMounted) {
          setPatientLoadError(
            error instanceof Error ? error.message : 'Failed to load patients.'
          );
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    
    loadPatients();
    void loadClinicalNotes();

    return () => {
      isMounted = false;
    };
  }, []);

  const loadClinicalNotes = async () => {
    try {
      setNotesLoadError(null);

      const data = await api.listClinicalNotes({ limit: 100 });

      setNotes(data);
    } catch (error) {
      console.error('Failed to load clinical notes:', error);

      setNotesLoadError(
        error instanceof Error
          ? error.message
          : 'Failed to load clinical notes.'
      );
    }
  };

  useEffect(() => {
    let isMounted = true;

    const loadAppointments = async () => {
      try {
        const data = await api.listAppointments({ status: 'pending' });

        if (isMounted) {
          setAppointments(data);
        }
      } catch (error) {
        console.error('Failed to load pending appointments:', error);
      }
    };

    loadAppointments();

    return () => {
      isMounted = false;
    };
  }, []);

  const handleAppointmentAction = async (
    appointmentId: string,
    status: 'confirmed' | 'cancelled'
  ) => {
    try {
      setProcessingAppointmentId(appointmentId);
      setAppointmentActionError(null);

      await api.updateAppointmentStatus(appointmentId, status);

      setAppointments((current) =>
        current.filter((appointment) => appointment.id !== appointmentId)
      );
    } catch (error) {
      console.error('Failed to update appointment status:', error);
      setAppointmentActionError(
        error instanceof Error ? error.message : 'Failed to update appointment.'
      );
    } finally {
      setProcessingAppointmentId(null);
    }
  };

  const handleViewPatient = async (patientId: string) => {
    setSelectedPatient(null);
    setPatientDetailError(null);

    setPatientNotes([]);
    setPatientDocuments([]);

    setPatientNotesError(null);
    setPatientDocumentsError(null);

    // Never carry a conversation from one patient into another patient's workspace.
    setAssistantQuestion('');
    setAssistantMessages([]);
    setAssistantError(null);
    setAssistantConversationId(null);

    setPatientDetailLoading(true);
    setPatientRecordsLoading(true);

    try {
      // Load patient profile and appointment history
      const patient = await api.getPatient(patientId);
      setSelectedPatient(patient);

      // Load patient-specific clinical notes and accessible documents
      const [notesResult, documentsResult] = await Promise.allSettled([
        api.listClinicalNotes({
          patient_id: patientId,
          limit: 100,
        }),
        api.listDocuments({
          limit: 100,
        }),
      ]);

      if (notesResult.status === 'fulfilled') {
        setPatientNotes(notesResult.value);
      } else {
        console.error('Failed to load patient notes:', notesResult.reason);
        setPatientNotesError('Unable to load clinical notes.');
      }

      if (documentsResult.status === 'fulfilled') {
        setPatientDocuments(
          documentsResult.value.filter(
            (document) => document.patient_id === patientId
          )
        );
      } else {
        console.error('Failed to load patient documents:', documentsResult.reason);
        setPatientDocumentsError('Unable to load medical documents.');
      }
    } catch (error) {
      console.error('Failed to load patient details:', error);

      setSelectedPatient(null);
      setPatientDetailError(
        'Unable to load patient details. Please try again.'
      );
    } finally {
      setPatientDetailLoading(false);
      setPatientRecordsLoading(false);
    }
  };

  const handleSendAssistantQuestion = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    if (!selectedPatient || !assistantQuestion.trim() || assistantSending) {
      return;
    }

    const question = assistantQuestion.trim();
    const userMessageId = `user-${Date.now()}`;
    const assistantMessageId = `assistant-${Date.now()}`;

    setAssistantQuestion('');
    setAssistantError(null);
    setAssistantSending(true);
    setAssistantMessages((current) => [
      ...current,
      { id: userMessageId, role: 'user', content: question },
      { id: assistantMessageId, role: 'assistant', content: '', citations: [] },
    ]);

    try {
      const chatRequest = {
        message: question,
        agent_type: 'doctor_assistant',
        patient_id: selectedPatient.id,
        conversation_id: assistantConversationId ?? undefined,
        stream: true,
        metadata: { patient_id: selectedPatient.id, source: 'doctor_patient_workspace' },
      };

      // patient_id is part of the backend ChatRequest contract for doctor_assistant.
      for await (const chunk of api.chatStream(
        chatRequest as Parameters<typeof api.chatStream>[0]
      )) {
        if (chunk.conversation_id) {
          setAssistantConversationId(chunk.conversation_id);
        }

        if (chunk.type === 'content' && chunk.content) {
          const contentPart = chunk.content;
          setAssistantMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? { ...message, content: message.content + contentPart }
                : message
            )
          );
        } else if (chunk.type === 'done') {
          const citations = Array.isArray(chunk.metadata?.citations)
            ? chunk.metadata.citations
            : [];

          setAssistantMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? { ...message, citations }
                : message
            )
          );
        } else if (chunk.type === 'error') {
          throw new Error(chunk.error || 'The assistant could not complete your request.');
        }
      }
    } catch (error) {
      console.error('Doctor patient assistant failed:', error);
      setAssistantError(
        error instanceof Error
          ? error.message
          : 'Unable to get a response. Please try again.'
      );
      setAssistantMessages((current) =>
        current.filter((message) => message.id !== assistantMessageId || message.content)
      );
    } finally {
      setAssistantSending(false);
    }
  };

  const handleCreatePatient = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const fullName = newPatientName.trim();
    const email = newPatientEmail.trim().toLowerCase();
    const password = newPatientPassword;

    if (!fullName || !email || !password) {
      setPatientCreateError('Please complete all patient fields.');
      return;
    }
    if (password.length < 8) {
      setPatientCreateError('Password must contain at least 8 characters.');
      return;
    }

    try {
      setPatientSaving(true);
      setPatientCreateError(null);
      setPatientCreateSuccess(null);

      const createdPatient = await api.createPatient({
        full_name: fullName,
        email,
        password,
      });

      setPatientCreateSuccess(
        `Patient account created for ${createdPatient.full_name || createdPatient.email}. ` +
        'The patient must now sign in and book an appointment with you. The patient will appear in your assigned patient list after the appointment is created.'
      );
      setNewPatientName('');
      setNewPatientEmail('');
      setNewPatientPassword('');
    } catch (error) {
      setPatientCreateError(
        error instanceof Error ? error.message : 'Failed to create patient account.'
      );
    } finally {
      setPatientSaving(false);
    }
  };

  const handleCreateClinicalNote = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    if (!notePatientId) {
      setNoteCreateError('Please select a patient.');
      return;
    }

    if (!noteContent.trim()) {
      setNoteCreateError('Please enter the clinical note.');
      return;
    }

    try {
      setNoteSaving(true);
      setNoteCreateError(null);

      await api.createClinicalNote({
        patient_id: notePatientId,
        note_type: noteType,
        content: noteContent.trim(),
      });

      await loadClinicalNotes();

      setIsNoteModalOpen(false);
      setNotePatientId('');
      setNoteType('progress');
      setNoteContent('');
    } catch (error) {
      console.error('Failed to create clinical note:', error);

      setNoteCreateError(
        error instanceof Error
          ? error.message
          : 'Failed to create clinical note.'
      );
    } finally {
      setNoteSaving(false);
    }
  };

  const handleRefresh = async () => {
    setPatientLoadError(null);
    setNotesLoadError(null);

    try {
      const [patientData] = await Promise.all([
        api.listPatients(),
        loadClinicalNotes(),
      ]);

      setPatients(patientData);
    } catch (error) {
      console.error('Failed to refresh dashboard:', error);

      setPatientLoadError(
        error instanceof Error
          ? error.message
          : 'Failed to refresh dashboard.'
      );
    }
  };

  const filteredPatients = patients.filter((patient) => {
    const query = searchQuery.toLowerCase();

    return (
      (patient.full_name ?? '').toLowerCase().includes(query) ||
      patient.email.toLowerCase().includes(query)
    );
  });

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity, count: null },
    { id: 'patients', label: 'Patients', icon: Users, count: patients.length },
    { id: 'notes', label: 'Clinical Notes', icon: FileText, count: notes.length },
    { id: 'literature', label: 'Literature', icon: Brain, count: literature.length },
    { id: 'tools', label: 'Clinical Tools', icon: Microscope, count: null },
  ];

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <LoadingSkeleton className="h-8 w-1/4 rounded" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[1, 2, 3].map((i) => <LoadingSkeleton key={i} className="h-24 rounded-xl" />)}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Clinical Dashboard</h1>
          <p className="text-slate-400 mt-1">Welcome back, Dr. {user?.full_name?.split(' ').pop() || 'Chen'}</p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={handleRefresh}>
            Refresh
          </Button>
          <Button
            variant="emerald"
            icon={<Plus className="w-4 h-4" />}
            onClick={() => {
              setNoteCreateError(null);
              setIsNoteModalOpen(true);
            }}
          >
            New Note
          </Button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="glass-panel rounded-xl p-1 flex flex-wrap gap-1" role="tablist">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as typeof activeTab)}
            className={cn(
              'flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-all',
              'focus:outline-none focus:ring-2 focus:ring-brand-500/50',
              activeTab === tab.id
                ? 'bg-brand-500/15 text-brand-400'
                : 'text-slate-400 hover:text-white hover:bg-slate-800/50'
            )}
            role="tab"
            aria-selected={activeTab === tab.id}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
            {tab.count !== null && (
              <span className="px-2 py-0.5 text-xs bg-slate-800 rounded-full">{tab.count}</span>
            )}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          {/* Stats Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <Card>
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-brand-500/20 flex items-center justify-center">
                  <Users className="w-6 h-6 text-brand-400" />
                </div>
                <div>
                  <p className="text-sm text-slate-300">My Patients</p>
                  <p className="text-brand-400 font-medium text-2xl">{patients.length}</p>
                </div>
              </div>
            </Card>
            <Card>
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center">
                  <Users className="w-6 h-6 text-emerald-400" />
                </div>
                <div>
                  <p className="text-sm text-slate-300">Active Accounts</p>
                  <p className="text-brand-400 font-medium text-2xl">
                    {patients.filter((patient) => patient.is_active).length}
                  </p>
                </div>
              </div>
            </Card>
            <Card>
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-emerald-500/20 flex items-center justify-center">
                  <FileText className="w-6 h-6 text-emerald-400" />
                </div>
                <div>
                  <p className="text-sm text-slate-300">Notes This Week</p>
                  <p className="text-brand-400 font-medium text-2xl">12</p>
                </div>
              </div>
            </Card>
            <Card>
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-amber-500/20 flex items-center justify-center">
                  <Calendar className="w-6 h-6 text-amber-400" />
                </div>
                <div>
                  <p className="text-sm text-slate-300">Upcoming Visits</p>
                  <p className="text-brand-400 font-medium text-2xl">8</p>
                </div>
              </div>
            </Card>
          </div>

          {/* Pending Appointments */}
          <Card>
            <CardHeader
              title="Pending Appointments"
              subtitle={`${appointments.length} appointments awaiting confirmation`}
            />

            {appointmentActionError && (
              <p className="text-sm text-red-400 py-2">
                {appointmentActionError}
              </p>
            )}

            {appointments.length === 0 ? (
              <p className="text-sm text-slate-400 py-4">
                No pending appointments found.
              </p>
            ) : (
              <div className="space-y-3">
                {appointments.map((appointment) => (
                  <div
                    key={appointment.id}
                    className="glass-panel p-4 rounded-lg"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <p className="font-medium text-white">
                          {appointment.patient_name || 'Patient'}
                        </p>

                        <p className="text-sm text-slate-400 mt-1">
                          {appointment.appointment_date} at{' '}
                          {appointment.appointment_time}
                        </p>

                        <p className="text-sm text-slate-300 mt-2">
                          {appointment.reason}
                        </p>
                      </div>

                      <div className="flex flex-col items-end gap-3">
                        <span
                          className={cn(
                            'status-chip',
                            getStatusColor(appointment.status)
                          )}
                        >
                          {appointment.status}
                        </span>

                        <div className="flex gap-2">
                          <button
                            type="button"
                            disabled={processingAppointmentId !== null}
                            onClick={() =>
                              handleAppointmentAction(appointment.id, 'confirmed')
                            }
                            className="px-3 py-1.5 text-sm rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50 disabled:cursor-not-allowed"
                          >
                            {processingAppointmentId === appointment.id
                              ? 'Processing...'
                              : 'Confirm'}
                          </button>

                          <button
                            type="button"
                            disabled={processingAppointmentId !== null}
                            onClick={() =>
                              handleAppointmentAction(appointment.id, 'cancelled')
                            }
                            className="px-3 py-1.5 text-sm rounded-lg bg-red-600 hover:bg-red-500 text-white disabled:opacity-50 disabled:cursor-not-allowed"
                          >
                            Reject
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Recent Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader title="Recent Clinical Notes" subtitle="Latest documentation" />
              <div className="space-y-3">
                {notes.slice(0, 5).map((note) => (
                  <div key={note.id} className="glass-panel p-4 rounded-lg">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1">
                        <p className="font-medium text-white">{note.patient_name}</p>
                        <p className="text-sm text-slate-400">{note.note_type.charAt(0).toUpperCase() + note.note_type.slice(1)} Note • {formatRelativeTime(note.created_at)}</p>
                        <p className="text-sm text-slate-300 mt-1 line-clamp-2">{note.content}</p>
                      </div>
                      <span className={cn('status-chip', getStatusColor(note.note_type))}>{note.note_type}</span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader
                title="Recently Registered Patients"
                subtitle="Latest patient accounts"
              />
              <div className="space-y-3">
                {patients.slice(0, 5).map((patient) => (
                  <div
                    key={patient.id}
                    className="glass-panel p-4 rounded-lg flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-white">
                        {patient.full_name || 'Unnamed patient'}
                      </p>
                      <p className="text-sm text-slate-400 truncate">
                        {patient.email}
                      </p>
                    </div>
                    <span
                      className={cn(
                        'status-chip',
                        getStatusColor(patient.is_active ? 'active' : 'inactive')
                      )}
                    >
                      {patient.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </div>
                ))}
                {patients.length === 0 && (
                  <p className="text-sm text-slate-400">
                    No patient accounts are currently available.
                  </p>
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {activeTab === 'patients' && (
        <>
          {patientDetailLoading && (
            <Card>
              <div className="py-12 text-center text-slate-400">
                <LoadingSkeleton className="h-6 w-48 mx-auto rounded" />
                <p className="mt-4">Loading patient details...</p>
              </div>
            </Card>
          )}

          {patientDetailError && (
            <Card>
              <div className="p-6">
                <p className="text-red-400 mb-4" role="alert">
                  {patientDetailError}
                </p>
                <Button
                  variant="emerald"
                  onClick={() => {
                    setSelectedPatient(null);
                    setPatientDetailError(null);
                  }}
                >
                  Back to Patients
                </Button>
              </div>
            </Card>
          )}

          {selectedPatient &&
            !patientDetailLoading &&
            !patientDetailError && (
              <>
                {/* Patient Profile and Appointment History */}
                <Card>
                  <div className="flex items-center justify-between mb-6">
                    <div>
                      <h2 className="text-xl font-semibold text-white">
                        Patient Details
                      </h2>
                      <p className="text-sm text-slate-400 mt-1">
                        Patient profile and appointment history
                      </p>
                    </div>

                    <Button
                      variant="emerald"
                      onClick={() => {
                        setSelectedPatient(null);
                        setPatientDetailError(null);
                        setPatientNotes([]);
                        setPatientDocuments([]);
                      }}
                    >
                      Back to Patients
                    </Button>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
                    <div className="glass-panel p-4 rounded-lg">
                      <p className="text-sm text-slate-400">Full Name</p>
                      <p className="text-white font-medium mt-1">
                        {selectedPatient.full_name || 'Unnamed patient'}
                      </p>
                    </div>

                    <div className="glass-panel p-4 rounded-lg">
                      <p className="text-sm text-slate-400">Email</p>
                      <p className="text-white font-medium mt-1">
                        {selectedPatient.email}
                      </p>
                    </div>

                    <div className="glass-panel p-4 rounded-lg">
                      <p className="text-sm text-slate-400">Account Status</p>
                      <p className="text-white font-medium mt-1">
                        {selectedPatient.is_active ? 'Active' : 'Inactive'}
                      </p>
                    </div>

                    <div className="glass-panel p-4 rounded-lg">
                      <p className="text-sm text-slate-400">Registered</p>
                      <p className="text-white font-medium mt-1">
                        {new Date(selectedPatient.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>

                  <h3 className="text-lg font-semibold text-white mb-4">
                    Appointment History
                  </h3>

                  {selectedPatient.appointments.length === 0 ? (
                    <p className="text-slate-400 py-6 text-center">
                      No appointments found for this patient.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-400 text-sm">
                            <th className="pb-3">Date</th>
                            <th className="pb-3">Time</th>
                            <th className="pb-3">Reason</th>
                            <th className="pb-3">Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {selectedPatient.appointments.map((appointment) => (
                            <tr
                              key={appointment.id}
                              className="border-b border-slate-800/50"
                            >
                              <td className="py-4 text-slate-300">
                                {new Date(
                                  `${appointment.appointment_date}T00:00:00`
                                ).toLocaleDateString()}
                              </td>
                              <td className="py-4 text-slate-300">
                                {appointment.appointment_time}
                              </td>
                              <td className="py-4 text-slate-300">
                                {appointment.reason}
                              </td>
                              <td className="py-4">
                                <span
                                  className={cn(
                                    'status-chip',
                                    getStatusColor(appointment.status)
                                  )}
                                >
                                  {appointment.status}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </Card>

                {/* Clinical Notes */}
                <Card>
                  <CardHeader
                    title="Clinical Notes"
                    subtitle={`${patientNotes.length} notes for ${selectedPatient.full_name}`}
                  />

                  {patientRecordsLoading ? (
                    <p className="text-slate-400 py-4">
                      Loading clinical notes...
                    </p>
                  ) : patientNotesError ? (
                    <p className="text-red-400 py-4" role="alert">
                      {patientNotesError}
                    </p>
                  ) : patientNotes.length === 0 ? (
                    <p className="text-slate-400 py-4">
                      No clinical notes found for this patient.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {patientNotes.map((note) => (
                        <div
                          key={note.id}
                          className="glass-panel p-4 rounded-lg"
                        >
                          <div className="flex flex-wrap justify-between gap-2">
                            <span className="text-white font-medium capitalize">
                              {note.note_type} Note
                            </span>
                            <span className="text-sm text-slate-400">
                              {new Date(note.created_at).toLocaleString()}
                            </span>
                          </div>
                          <p className="text-slate-300 text-sm mt-3 whitespace-pre-wrap">
                            {note.content}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                {/* Medical Documents */}
                <Card>
                  <CardHeader
                    title="Medical Documents"
                    subtitle={`${patientDocuments.length} documents for ${selectedPatient.full_name}`}
                  />

                  {patientRecordsLoading ? (
                    <p className="text-slate-400 py-4">
                      Loading medical documents...
                    </p>
                  ) : patientDocumentsError ? (
                    <p className="text-red-400 py-4" role="alert">
                      {patientDocumentsError}
                    </p>
                  ) : patientDocuments.length === 0 ? (
                    <p className="text-slate-400 py-4">
                      No medical documents found for this patient.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {patientDocuments.map((document) => (
                        <div
                          key={document.id}
                          className="glass-panel p-4 rounded-lg flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                        >
                          <div>
                            <p className="text-white font-medium">
                              {document.original_filename}
                            </p>
                            <p className="text-sm text-slate-400 mt-1">
                              Uploaded {new Date(document.created_at).toLocaleString()}
                            </p>
                            <p className="text-xs text-slate-500 mt-1">
                              {document.chunk_count} chunks · {document.embedded_count} embeddings
                            </p>
                          </div>

                          <span
                            className={cn(
                              'status-chip',
                              getStatusColor(document.status)
                            )}
                          >
                            {document.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                {/* Patient-specific AI Clinical Assistant */}
                <Card>
                  <div className="flex items-center gap-3 mb-2">
                    <div className="rounded-lg bg-emerald-500/10 p-2">
                      <Brain className="h-5 w-5 text-emerald-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-semibold text-white">
                        AI Clinical Assistant
                      </h3>
                      <p className="text-sm text-slate-400">
                        Ask questions about {selectedPatient.full_name || 'this patient'}'s authorized records
                      </p>
                    </div>
                  </div>

                  <p className="text-xs text-slate-500 mb-4">
                    Responses are AI-generated and should be reviewed by the treating clinician.
                    The assistant uses the selected patient's authorized records.
                  </p>

                  <div className="space-y-4 max-h-[28rem] overflow-y-auto mb-4">
                    {assistantMessages.length === 0 && (
                      <div className="rounded-lg border border-slate-800 bg-slate-900/40 p-5">
                        <p className="text-sm text-slate-300 font-medium mb-2">
                          Ask a patient-specific question
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {[
                            'Summarize this patient’s available medical records.',
                            'What vital signs are documented in the latest consultation?',
                            'Summarize the clinical notes and list the documented follow-ups.',
                          ].map((prompt) => (
                            <button
                              key={prompt}
                              type="button"
                              onClick={() => setAssistantQuestion(prompt)}
                              className="rounded-full border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:border-emerald-500 hover:text-white"
                            >
                              {prompt}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {assistantMessages.map((message) => (
                      <div
                        key={message.id}
                        className={`rounded-lg p-4 ${
                          message.role === 'user'
                            ? 'ml-8 bg-emerald-500/10 border border-emerald-500/20'
                            : 'mr-4 bg-slate-900/70 border border-slate-800'
                        }`}
                      >
                        <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">
                          {message.role === 'user' ? 'You' : 'AI Clinical Assistant'}
                        </p>
                        {message.content ? (
                          <p className="whitespace-pre-wrap text-sm leading-6 text-slate-200">
                            {message.content}
                          </p>
                        ) : message.role === 'assistant' && assistantSending ? (
                          <p className="text-sm text-slate-400 animate-pulse">
                            Reviewing authorized patient records...
                          </p>
                        ) : null}

                        {message.role === 'assistant' && message.citations && message.citations.length > 0 && (
                          <div className="mt-4 border-t border-slate-700 pt-3">
                            <p className="text-xs font-semibold text-slate-400 mb-2">
                              Sources
                            </p>
                            <ul className="space-y-2">
                              {message.citations.map((citation, index) => {
                                const item = citation as Record<string, unknown>;
                                const source = String(
                                  item.source || item.filename || item.document_id || `Source ${index + 1}`
                                );
                                const documentId = item.document_id ? String(item.document_id) : null;
                                const chunkId = item.chunk_id ? String(item.chunk_id) : null;
                                const score = typeof item.similarity_score === 'number'
                                  ? item.similarity_score
                                  : null;

                                return (
                                  <li key={`${documentId || source}-${chunkId || index}`} className="text-xs text-slate-400">
                                    <span className="text-slate-300">{source}</span>
                                    {documentId && (
                                      <span className="block text-slate-500 break-all">
                                        Document ID: {documentId}
                                      </span>
                                    )}
                                    {score !== null && (
                                      <span className="block text-slate-500">
                                        Match score: {score.toFixed(3)}
                                      </span>
                                    )}
                                  </li>
                                );
                              })}
                            </ul>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>

                  {assistantError && (
                    <p className="text-sm text-red-400 mb-3" role="alert">
                      {assistantError}
                    </p>
                  )}

                  <form onSubmit={handleSendAssistantQuestion} className="space-y-3">
                    <textarea
                      value={assistantQuestion}
                      onChange={(event) => setAssistantQuestion(event.target.value)}
                      placeholder="Ask about this patient's clinical notes, documents, or recorded observations..."
                      rows={3}
                      maxLength={10000}
                      disabled={assistantSending}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-white placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none disabled:opacity-60"
                    />
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-xs text-slate-500">
                        Patient context: {selectedPatient.full_name || selectedPatient.email}
                      </p>
                      <Button
                        type="submit"
                        variant="emerald"
                        disabled={assistantSending || !assistantQuestion.trim()}
                      >
                        {assistantSending ? 'Generating...' : 'Ask Assistant'}
                      </Button>
                    </div>
                  </form>
                </Card>
              </>
            )}

          {/* Patient Panel */}
          {!selectedPatient &&
            !patientDetailLoading &&
            !patientDetailError && (
              <Card>
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
                  <CardHeader
                    title="Patient Panel"
                    subtitle={`${patients.length} patients`}
                  />
                  <div className="flex items-center gap-3">
                    <Input
                      placeholder="Search patients..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      icon={<Search className="w-5 h-5" />}
                      className="w-64"
                    />
                    <Button
                      variant="emerald"
                      icon={<Plus className="w-4 h-4" />}
                      onClick={() => {
                        setPatientCreateError(null);
                        setPatientCreateSuccess(null);
                        setIsPatientModalOpen(true);
                      }}
                    >
                      Add Patient
                    </Button>
                  </div>
                </div>

                {patientLoadError && (
                  <p className="text-sm text-red-400 mb-4" role="alert">
                    {patientLoadError}
                  </p>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 text-sm uppercase tracking-wider">
                        <th className="pb-3 font-medium">Patient</th>
                        <th className="pb-3 font-medium">Email</th>
                        <th className="pb-3 font-medium">Registered</th>
                        <th className="pb-3 font-medium">Account Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredPatients.map((patient) => (
                        <tr
                          key={patient.id}
                          onClick={() => handleViewPatient(patient.id)}
                          className="border-b border-slate-800/50 hover:bg-slate-900/50 cursor-pointer"
                        >
                          <td className="py-4 font-medium text-white">
                            {patient.full_name || 'Unnamed patient'}
                          </td>
                          <td className="py-4 text-slate-300">
                            {patient.email}
                          </td>
                          <td className="py-4 text-slate-400">
                            {formatRelativeTime(patient.created_at)}
                          </td>
                          <td className="py-4">
                            <span
                              className={cn(
                                'status-chip',
                                getStatusColor(
                                  patient.is_active ? 'active' : 'inactive'
                                )
                              )}
                            >
                              {patient.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {filteredPatients.length === 0 && !patientLoadError && (
                  <div className="text-center py-12 text-slate-400">
                    <Search className="w-12 h-12 mx-auto mb-4 text-slate-600" />
                    <p>
                      {searchQuery
                        ? `No patients found matching "${searchQuery}".`
                        : 'No patients are currently assigned to you.'}
                    </p>
                  </div>
                )}
              </Card>
            )}
        </>
      )}
      {activeTab === 'notes' && (
        <Card>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <CardHeader title="Clinical Notes" subtitle={`${notes.length} notes`} />
            <Button
              variant="emerald"
              icon={<Plus className="w-4 h-4" />}
              onClick={() => {
                setNoteCreateError(null);
                setIsNoteModalOpen(true);
              }}
            >
              New Note
            </Button>
          </div>
          {notesLoadError && (
            <p className="text-sm text-red-400 mb-4" role="alert">
              {notesLoadError}
            </p>
          )}

          {notes.length === 0 && !notesLoadError && (
            <p className="text-center text-slate-400 py-8">
              No clinical notes available. Create your first clinical note.
            </p>
          )}

          <div className="space-y-3">
            {notes.map((note) => (
              <div key={note.id} className="glass-panel p-4 rounded-lg">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <span className={cn('status-chip', getStatusColor(note.note_type))}>{note.note_type}</span>
                      <span className="text-sm text-slate-400">{formatRelativeTime(note.created_at)}</span>
                      <span className="text-sm text-slate-500">by {note.doctor_name}</span>
                    </div>
                    <p className="font-medium text-white">{note.patient_name}</p>
                    <p className="text-slate-300 mt-1">{note.content}</p>
                  </div>
                  <Button variant="ghost" size="sm" icon={<ChevronRight className="w-4 h-4" />}>View</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {activeTab === 'literature' && (
        <div className="space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <CardHeader title="Literature Search" subtitle="Medical literature & guidelines" />
            <div className="flex items-center gap-3">
              <Input placeholder="Search PubMed, guidelines..." icon={<Search className="w-5 h-5" />} className="w-64" />
              <Button variant="brand" icon={<Brain className="w-4 h-4" />}>AI Search</Button>
            </div>
          </div>
          <Card>
            <div className="space-y-4">
              {literature.map((paper) => (
                <div key={paper.id} className="glass-panel p-4 rounded-lg">
                  <div className="flex items-start gap-4">
                    <div className="w-12 h-12 rounded-lg bg-brand-500/10 flex items-center justify-center flex-shrink-0">
                      <FileText className="w-6 h-6 text-brand-400" />
                    </div>
                    <div className="flex-1">
                      <p className="font-medium text-white">{paper.title}</p>
                      <p className="text-sm text-slate-400">{paper.authors.slice(0, 3).join(', ')}{paper.authors.length > 3 ? ' et al.' : ''}</p>
                      <p className="text-xs text-slate-500">{paper.journal} • {paper.year} • {paper.specialty}</p>
                      <p className="text-sm text-slate-300 mt-2 line-clamp-2">{paper.abstract}</p>
                      <div className="flex items-center gap-3 mt-3">
                        <span className="text-xs text-slate-400">DOI: {paper.doi}</span>
                        <Button variant="ghost" size="sm">Save</Button>
                        <Button variant="ghost" size="sm">Cite</Button>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'tools' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-brand-500/10 flex items-center justify-center mx-auto mb-4">
              <Brain className="w-8 h-8 text-brand-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Differential Diagnosis</h3>
            <p className="text-slate-400 text-sm mb-4">AI-assisted differential diagnosis based on symptoms, labs, and history</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-emerald-500/10 flex items-center justify-center mx-auto mb-4">
              <Pill className="w-8 h-8 text-emerald-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Drug Interactions</h3>
            <p className="text-slate-400 text-sm mb-4">Check medication interactions, contraindications, and dosing adjustments</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-amber-500/10 flex items-center justify-center mx-auto mb-4">
              <Calculator className="w-8 h-8 text-amber-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Clinical Calculators</h3>
            <p className="text-slate-400 text-sm mb-4">CHA2DS2-VASc, HEART Score, Wells Criteria, and more</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-indigo-500/10 flex items-center justify-center mx-auto mb-4">
              <Microscope className="w-8 h-8 text-indigo-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Lab Interpretation</h3>
            <p className="text-slate-400 text-sm mb-4">AI-powered lab value interpretation with clinical context</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-red-500/10 flex items-center justify-center mx-auto mb-4">
              <Heart className="w-8 h-8 text-red-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Risk Scores</h3>
            <p className="text-slate-400 text-sm mb-4">Cardiovascular, bleeding, thrombosis risk calculators</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
          <Card className="text-center p-8 hover:border-brand-500/50 transition-colors cursor-pointer">
            <div className="w-16 h-16 rounded-xl bg-purple-500/10 flex items-center justify-center mx-auto mb-4">
              <FileText className="w-8 h-8 text-purple-400" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Guideline Lookup</h3>
            <p className="text-slate-400 text-sm mb-4">Search ACC/AHA, ADA, KDIGO, and other clinical guidelines</p>
            <Button variant="outline">Open Tool</Button>
          </Card>
        </div>
      )}


      <Modal
        isOpen={isPatientModalOpen}
        onClose={() => {
          if (!patientSaving) {
            setIsPatientModalOpen(false);
            setPatientCreateError(null);
            setPatientCreateSuccess(null);
          }
        }}
        title="Create Patient Account"
        size="lg"
      >
        <form onSubmit={handleCreatePatient} className="space-y-5">
          <p className="text-sm text-slate-400">
            This creates a patient account in your organization. The patient must sign in and book an appointment with you before they appear in your assigned patient list or become eligible for clinical-record access.
          </p>
          {patientCreateError && (
            <p className="text-sm text-red-400" role="alert">{patientCreateError}</p>
          )}
          {patientCreateSuccess && (
            <p className="text-sm text-emerald-400" role="status">{patientCreateSuccess}</p>
          )}
          <Input
            label="Patient full name"
            placeholder="Alex Morgan"
            value={newPatientName}
            onChange={(event) => setNewPatientName(event.target.value)}
            required
          />
          <Input
            label="Email address"
            type="email"
            placeholder="patient.second.demo@healthcare-demo.org"
            value={newPatientEmail}
            onChange={(event) => setNewPatientEmail(event.target.value)}
            required
          />
          <Input
            label="Temporary password"
            type="password"
            placeholder="At least 8 characters"
            value={newPatientPassword}
            onChange={(event) => setNewPatientPassword(event.target.value)}
            required
          />
          <p className="text-xs text-slate-500">
            Share the temporary password securely with the patient. Do not send it in an ordinary email or chat.
          </p>
          <div className="flex justify-end gap-3">
            <Button
              type="button"
              variant="ghost"
              disabled={patientSaving}
              onClick={() => setIsPatientModalOpen(false)}
            >Cancel</Button>
            <Button
              type="submit"
              variant="emerald"
              loading={patientSaving}
              disabled={patientSaving}
            >Create Patient</Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={isNoteModalOpen}
        onClose={() => {
          if (!noteSaving) {
            setIsNoteModalOpen(false);
            setNoteCreateError(null);
          }
        }}
        title="Create Clinical Note"
        size="lg"
      >
        <form onSubmit={handleCreateClinicalNote} className="space-y-5">
          {noteCreateError && (
            <p className="text-sm text-red-400" role="alert">
              {noteCreateError}
            </p>
          )}

          <Select
            label="Select Patient"
            value={notePatientId}
            onChange={(event) => setNotePatientId(event.target.value)}
            options={[
              { value: '', label: 'Choose a patient' },
              ...patients.map((patient) => ({
                value: patient.id,
                label: patient.full_name || patient.email,
              })),
            ]}
          />

          <Select
            label="Note Type"
            value={noteType}
            onChange={(event) =>
              setNoteType(event.target.value as ClinicalNoteType)
            }
            options={[
              { value: 'progress', label: 'Progress Note' },
              { value: 'discharge', label: 'Discharge Note' },
              { value: 'consultation', label: 'Consultation Note' },
              { value: 'procedure', label: 'Procedure Note' },
            ]}
          />

          <Textarea
            label="Clinical Note"
            placeholder="Enter clinical observations, assessment, and plan..."
            value={noteContent}
            onChange={(event) => setNoteContent(event.target.value)}
            rows={7}
          />

          <div className="flex justify-end gap-3">
            <Button
              type="button"
              variant="ghost"
              disabled={noteSaving}
              onClick={() => setIsNoteModalOpen(false)}
            >
              Cancel
            </Button>

            <Button
              type="submit"
              variant="emerald"
              loading={noteSaving}
              disabled={noteSaving || patients.length === 0}
            >
              Save Clinical Note
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
