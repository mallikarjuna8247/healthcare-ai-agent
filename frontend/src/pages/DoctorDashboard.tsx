import { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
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
  AlertTriangle,
  Calculator,
  Calendar,
  Heart,
  Pill,
  MoreHorizontal,
} from 'lucide-react';
import { api, type Appointment } from '../lib/api';

interface Patient {
  id: string;
  name: string;
  age: number;
  gender: string;
  mrn: string;
  last_visit: string;
  conditions: string[];
  primary_doctor: string;
  status: 'active' | 'inactive' | 'critical';
}

interface ClinicalNote {
  id: string;
  patient_id: string;
  patient_name: string;
  type: 'progress' | 'discharge' | 'consultation' | 'procedure';
  content: string;
  created_at: string;
  author: string;
}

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

export function DoctorDashboard() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<'overview' | 'patients' | 'notes' | 'literature' | 'tools'>('overview');
  const [patients, setPatients] = useState<Patient[]>([]);
  const [notes, setNotes] = useState<ClinicalNote[]>([]);
  const [literature, setLiterature] = useState<LiteratureResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [processingAppointmentId, setProcessingAppointmentId] = useState<string | null>(null);
  const [appointmentActionError, setAppointmentActionError] = useState<string | null>(null);  

  useEffect(() => {
    // Mock data
    const mockPatients: Patient[] = [
      {
        id: '1',
        name: 'Maria Rodriguez',
        age: 67,
        gender: 'Female',
        mrn: 'MRN-2024-001234',
        last_visit: '2025-11-28',
        conditions: ['Hypertension', 'Type 2 Diabetes', 'CKD Stage 3'],
        primary_doctor: 'Dr. Sarah Chen',
        status: 'active',
      },
      {
        id: '2',
        name: 'James Patterson',
        age: 54,
        gender: 'Male',
        mrn: 'MRN-2024-001235',
        last_visit: '2025-11-25',
        conditions: ['Atrial Fibrillation', 'Heart Failure'],
        primary_doctor: 'Dr. Sarah Chen',
        status: 'active',
      },
      {
        id: '3',
        name: 'Linda Thompson',
        age: 72,
        gender: 'Female',
        mrn: 'MRN-2024-001236',
        last_visit: '2025-11-20',
        conditions: ['COPD', 'Osteoarthritis'],
        primary_doctor: 'Dr. Sarah Chen',
        status: 'critical',
      },
    ];

    const mockNotes: ClinicalNote[] = [
      {
        id: '1',
        patient_id: '1',
        patient_name: 'Maria Rodriguez',
        type: 'progress',
        content: 'Patient presents for routine follow-up. BP 138/82, HR 72. HbA1c 7.2%. Continue current regimen. Adjust metformin to 1000mg BID. Follow up in 3 months.',
        created_at: '2025-11-28T10:30:00Z',
        author: 'Dr. Sarah Chen',
      },
      {
        id: '2',
        patient_id: '2',
        patient_name: 'James Patterson',
        type: 'progress',
        content: 'AF follow-up. Rhythm controlled on apixaban 5mg BID. Echo shows EF 45%. Continue current management. Cardiology follow-up in 6 weeks.',
        created_at: '2025-11-25T14:15:00Z',
        author: 'Dr. Sarah Chen',
      },
    ];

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

    setPatients(mockPatients);
    setNotes(mockNotes);
    setLiterature(mockLiterature);
    setLoading(false);
  }, []);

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

  const filteredPatients = patients.filter(
    (p) =>
      p.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      p.mrn.toLowerCase().includes(searchQuery.toLowerCase()) ||
      p.conditions.some((c) => c.toLowerCase().includes(searchQuery.toLowerCase()))
  );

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
          <Button variant="ghost" size="sm">Refresh</Button>
          <Button variant="emerald" icon={<Plus className="w-4 h-4" />}>New Note</Button>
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
                  <AlertTriangle className="w-6 h-6 text-red-400" />
                </div>
                <div>
                  <p className="text-sm text-slate-300">Critical Status</p>
                  <p className="text-brand-400 font-medium text-2xl">
                    {patients.filter((p) => p.status === 'critical').length}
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
                        <p className="text-sm text-slate-400">{note.type.charAt(0).toUpperCase() + note.type.slice(1)} Note • {formatRelativeTime(note.created_at)}</p>
                        <p className="text-sm text-slate-300 mt-1 line-clamp-2">{note.content}</p>
                      </div>
                      <span className={cn('status-chip', getStatusColor(note.type))}>{note.type}</span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Patients Needing Attention" subtitle="Critical & follow-up required" />
              <div className="space-y-3">
                {patients
                  .filter((p) => p.status === 'critical' || p.status === 'inactive')
                  .slice(0, 5)
                  .map((patient) => (
                    <div key={patient.id} className="glass-panel p-4 rounded-lg flex items-center justify-between">
                      <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-full bg-red-500/20 flex items-center justify-center text-red-400">
                          <Heart className="w-5 h-5" />
                        </div>
                        <div>
                          <p className="font-medium text-white">{patient.name}</p>
                          <p className="text-sm text-slate-400">{patient.age}y • {patient.conditions.slice(0, 2).join(', ')}</p>
                        </div>
                      </div>
                      <span className={cn('status-chip', getStatusColor(patient.status))}>{patient.status}</span>
                    </div>
                  ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      {activeTab === 'patients' && (
        <Card>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <CardHeader title="Patient Panel" subtitle={`${patients.length} patients`} />
            <div className="flex items-center gap-3">
              <Input
                placeholder="Search patients..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                icon={<Search className="w-5 h-5" />}
                className="w-64"
              />
              <Button variant="emerald" icon={<Plus className="w-4 h-4" />}>Add Patient</Button>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 text-sm uppercase tracking-wider">
                  <th className="pb-3 font-medium">Patient</th>
                  <th className="pb-3 font-medium">Age / Gender</th>
                  <th className="pb-3 font-medium">MRN</th>
                  <th className="pb-3 font-medium">Conditions</th>
                  <th className="pb-3 font-medium">Last Visit</th>
                  <th className="pb-3 font-medium">Status</th>
                  <th className="pb-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredPatients.map((patient) => (
                  <tr key={patient.id} className="border-b border-slate-800/50 hover:bg-slate-900/50">
                    <td className="py-4 font-medium text-white">{patient.name}</td>
                    <td className="py-4 text-slate-300">{patient.age}y / {patient.gender}</td>
                    <td className="py-4 text-slate-400 font-mono text-sm">{patient.mrn}</td>
                    <td className="py-4">
                      <div className="flex flex-wrap gap-1">
                        {patient.conditions.slice(0, 3).map((c) => (
                          <span key={c} className="px-2 py-0.5 text-xs bg-slate-800 rounded text-slate-300">{c}</span>
                        ))}
                        {patient.conditions.length > 3 && (
                          <span className="px-2 py-0.5 text-xs bg-slate-800 rounded text-slate-400">+{patient.conditions.length - 3} more</span>
                        )}
                      </div>
                    </td>
                    <td className="py-4 text-slate-400">{formatRelativeTime(patient.last_visit)}</td>
                    <td className="py-4">
                      <span className={cn('status-chip', getStatusColor(patient.status))}>
                        {patient.status.charAt(0).toUpperCase() + patient.status.slice(1)}
                      </span>
                    </td>
                    <td className="py-4">
                      <div className="flex items-center gap-2">
                        <Button variant="ghost" size="sm" icon={<FileText className="w-4 h-4" />} aria-label="View chart" />
                        <Button variant="ghost" size="sm" icon={<Pill className="w-4 h-4" />} aria-label="Medications" />
                        <Button variant="ghost" size="sm" icon={<MoreHorizontal className="w-4 h-4" />} aria-label="More" />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {filteredPatients.length === 0 && (
            <div className="text-center py-12 text-slate-400">
              <Search className="w-12 h-12 mx-auto mb-4 text-slate-600" />
              <p>No patients found matching "{searchQuery}"</p>
            </div>
          )}
        </Card>
      )}

      {activeTab === 'notes' && (
        <Card>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <CardHeader title="Clinical Notes" subtitle={`${notes.length} notes`} />
            <Button variant="emerald" icon={<Plus className="w-4 h-4" />}>New Note</Button>
          </div>
          <div className="space-y-3">
            {notes.map((note) => (
              <div key={note.id} className="glass-panel p-4 rounded-lg">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <span className={cn('status-chip', getStatusColor(note.type))}>{note.type}</span>
                      <span className="text-sm text-slate-400">{formatRelativeTime(note.created_at)}</span>
                      <span className="text-sm text-slate-500">by {note.author}</span>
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
    </div>
  );
}

