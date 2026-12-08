import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Card, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { LoadingSkeleton } from '../components/ui/LoadingSpinner';
import { cn, formatRelativeTime, getStatusColor } from '../lib/utils';
import {
  Heart,
  Pill,
  Calendar,
  AlertTriangle,
  Lightbulb,
  FileText,
  ChevronRight,
  Bot,
  Activity,
  CheckCircle,
  Clock,
} from 'lucide-react';

interface Medication {
  id: string;
  name: string;
  dosage: string;
  frequency: string;
  time: string;
  status: 'active' | 'refill_needed';
  prescribed_by: string;
  specialty: string;
  last_filled: string;
  remaining: number;
}

interface Appointment {
  id: string;
  type: string;
  title: string;
  doctor: string;
  specialty: string;
  date: string;
  time: string;
  status: 'scheduled' | 'completed' | 'cancelled';
}

interface Surgery {
  id: string;
  name: string;
  date: string;
  status: 'scheduled' | 'completed' | 'planned';
  surgeon: string;
}

interface HealthAlert {
  id: string;
  type: 'alert' | 'recommendation' | 'care_plan';
  title: string;
  message: string;
  timestamp: string;
}

export function PatientDashboard() {
  const { user } = useAuth();
  const [medications, setMedications] = useState<Medication[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [surgeries, setSurgeries] = useState<Surgery[]>([]);
  const [alerts, setAlerts] = useState<HealthAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [refillModalOpen, setRefillModalOpen] = useState(false);
  const [selectedMedication, setSelectedMedication] = useState<Medication | null>(null);
  const [refillLoading, setRefillLoading] = useState(false);

  // Mock data - in production, fetch from API
  useEffect(() => {
    const mockData = {
      medications: [
        {
          id: '1',
          name: 'Lisinopril',
          dosage: '10mg',
          frequency: 'Once daily',
          time: 'Morning',
          status: 'active' as const,
          prescribed_by: 'Dr. Sarah Chen',
          specialty: 'Cardiology',
          last_filled: '2025-11-10',
          remaining: 30,
        },
        {
          id: '2',
          name: 'Metformin',
          dosage: '500mg',
          frequency: 'Twice daily',
          time: 'With meals',
          status: 'refill_needed' as const,
          prescribed_by: 'Dr. Sarah Chen',
          specialty: 'Cardiology',
          last_filled: '2025-10-10',
          remaining: 0,
        },
      ],
      appointments: [
        {
          id: '1',
          type: 'followup',
          title: 'Cardiology Follow-up',
          doctor: 'Dr. Sarah Chen',
          specialty: 'Cardiology',
          date: '2025-12-10',
          time: '09:00',
          status: 'scheduled' as const,
        },
        {
          id: '2',
          type: 'lab',
          title: 'Blood Work Review',
          doctor: 'Dr. Michael Torres',
          specialty: 'Internal Medicine',
          date: '2025-12-12',
          time: '10:30',
          status: 'scheduled' as const,
        },
      ],
      surgeries: [
        {
          id: '1',
          name: 'Knee Arthroscopy',
          date: '2025-12-15',
          status: 'scheduled' as const,
          surgeon: 'Dr. James Wilson',
        },
        {
          id: '2',
          name: 'Appendectomy',
          date: '2023-03-10',
          status: 'completed' as const,
          surgeon: 'Dr. Robert Kim',
        },
      ],
      alerts: [
        {
          id: '1',
          type: 'alert' as const,
          title: 'Blood Pressure Trend',
          message: 'Your blood pressure trend shows a slight increase over the past week. Consider a follow-up check.',
          timestamp: '2025-12-05T10:00:00Z',
        },
        {
          id: '2',
          type: 'recommendation' as const,
          title: 'Follow-up Recommendation',
          message: 'Consider a follow-up check with your primary care physician within 7 days.',
          timestamp: '2025-12-05T10:00:00Z',
        },
        {
          id: '3',
          type: 'care_plan' as const,
          title: 'Care Plan Update',
          message: 'Daily medication adherence, weekly check-in with AI agent, scheduled follow-up in 7 days.',
          timestamp: '2025-12-05T10:00:00Z',
        },
      ],
    };

    setMedications(mockData.medications);
    setAppointments(mockData.appointments);
    setSurgeries(mockData.surgeries);
    setAlerts(mockData.alerts);
    setLoading(false);
  }, []);

  const handleRefillRequest = (medication: Medication) => {
    setSelectedMedication(medication);
    setRefillModalOpen(true);
  };

  const handleSubmitRefill = async () => {
    if (!selectedMedication) return;
    setRefillLoading(true);
    // Simulate API call
    await new Promise((resolve) => setTimeout(resolve, 1500));
    setRefillLoading(false);
    setRefillModalOpen(false);
    // Update medication status
    setMedications((prev) =>
      prev.map((m) =>
        m.id === selectedMedication?.id ? { ...m, status: 'active' as const, remaining: 30 } : m
      )
    );
    setSelectedMedication(null);
  };

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map((i) => (
            <LoadingSkeleton key={i} className="h-24 rounded-xl" />
          ))}
        </div>
        <LoadingSkeleton className="h-64 rounded-xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Good {new Date().getHours() < 12 ? 'Morning' : new Date().getHours() < 17 ? 'Afternoon' : 'Evening'}, {user?.full_name?.split(' ')[0] || 'there'}</h1>
          <p className="text-slate-400 mt-1">Here's your health overview for today</p>
        </div>
        <Link to="/chat" className="btn-brand px-6 py-3 flex items-center gap-2">
          <Bot className="w-5 h-5" />
          <span>Ask AI Health Agent</span>
        </Link>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Health Status */}
        <Card>
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-full bg-emerald-500/20 flex items-center justify-center">
              <Heart className="w-6 h-6 text-emerald-500" />
            </div>
            <div>
              <p className="text-sm text-slate-300">Overall Health</p>
              <p className="text-brand-400 font-medium text-lg">Good</p>
            </div>
          </div>
        </Card>

        {/* Active Medications */}
        <Card>
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-full bg-brand-500/20 flex items-center justify-center">
              <Pill className="w-6 h-6 text-brand-400" />
            </div>
            <div>
              <p className="text-sm text-slate-300">Active Medications</p>
              <p className="text-brand-400 font-medium text-lg">
                {medications.filter((m) => m.status === 'active').length} / {medications.length}
              </p>
            </div>
          </div>
        </Card>

        {/* Upcoming Appointments */}
        <Card>
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-full bg-amber-500/20 flex items-center justify-center">
              <Calendar className="w-6 h-6 text-amber-400" />
            </div>
            <div>
              <p className="text-sm text-slate-300">Upcoming Appointments</p>
              <p className="text-brand-400 font-medium text-lg">{appointments.filter((a) => a.status === 'scheduled').length}</p>
            </div>
          </div>
        </Card>

        {/* Planned Surgeries */}
        <Card>
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-full bg-indigo-500/20 flex items-center justify-center">
              <Activity className="w-6 h-6 text-indigo-400" />
            </div>
            <div>
              <p className="text-sm text-slate-300">Planned Surgeries</p>
              <p className="text-brand-400 font-medium text-lg">{surgeries.filter((s) => s.status === 'scheduled' || s.status === 'planned').length}</p>
            </div>
          </div>
        </Card>
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column - Medications & Appointments */}
        <div className="lg:col-span-2 space-y-6">
          {/* Medications */}
          <Card>
            <CardHeader
              title="Active Medications"
              subtitle={`${medications.length} prescription${medications.length !== 1 ? 's' : ''}`}
              action={
                <Link to="/medications" className="text-sm text-brand-400 hover:text-brand-300 flex items-center gap-1">
                  View all <ChevronRight className="w-4 h-4" />
                </Link>
              }
            />
            <div className="space-y-3">
              {medications.map((med) => (
                <div
                  key={med.id}
                  className="flex items-center justify-between p-4 glass-panel rounded-lg"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-10 h-10 rounded-full bg-brand-500/20 flex items-center justify-center text-brand-400">
                      <Pill className="w-5 h-5" />
                    </div>
                    <div>
                      <p className="font-medium text-white">{med.name} {med.dosage}</p>
                      <p className="text-sm text-slate-400">
                        {med.frequency} • {med.time} • Dr. {med.prescribed_by} ({med.specialty})
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={cn('status-chip', getStatusColor(med.status))}>
                      {med.status === 'active' ? 'Active' : 'Refill Needed'}
                    </span>
                    {med.status === 'refill_needed' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRefillRequest(med)}
                        className="text-emerald-400 hover:text-emerald-300"
                      >
                        Request Refill
                      </Button>
                    )}
                    {med.status === 'active' && (
                      <span className="text-xs text-slate-400">{med.remaining} tablets left</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {/* Appointments */}
          <Card>
            <CardHeader
              title="Upcoming Appointments"
              subtitle={`${appointments.filter((a) => a.status === 'scheduled').length} scheduled`}
              action={
                <Link to="/appointments" className="text-sm text-brand-400 hover:text-brand-300 flex items-center gap-1">
                  View all <ChevronRight className="w-4 h-4" />
                </Link>
              }
            />
            <div className="space-y-3">
              {appointments
                .filter((a) => a.status === 'scheduled')
                .map((apt) => (
                  <div key={apt.id} className="glass-panel p-4 rounded-lg">
                    <div className="flex items-center gap-4">
                      <div className={cn('w-10 h-10 rounded-full flex items-center justify-center', apt.type === 'lab' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-brand-500/20 text-brand-400')}>
                        {apt.type === 'lab' ? <Activity className="w-5 h-5" /> : <Calendar className="w-5 h-5" />}
                      </div>
                      <div className="flex-1">
                        <p className="font-medium text-white">{apt.title}</p>
                        <p className="text-sm text-slate-400">
                          {formatRelativeTime(apt.date)} at {apt.time} • Dr. {apt.doctor} ({apt.specialty})
                        </p>
                      </div>
                      <span className={cn('status-chip', getStatusColor(apt.status))}>{apt.status}</span>
                    </div>
                  </div>
                ))}
              {appointments.filter((a) => a.status === 'scheduled').length === 0 && (
                <p className="text-slate-400 text-center py-4">No upcoming appointments</p>
              )}
            </div>
          </Card>

          {/* Surgeries */}
          <Card>
            <CardHeader
              title="Planned & Past Surgeries"
              subtitle={`${surgeries.length} total`}
            />
            <div className="space-y-3">
              {surgeries.map((surg) => (
                <div
                  key={surg.id}
                  className="flex items-center gap-4 p-4 glass-panel rounded-lg border-b border-slate-800 last:border-0"
                >
                  <div className={cn('w-10 h-10 rounded-full flex items-center justify-center', surg.status === 'completed' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-amber-500/20 text-amber-400')}>
                    {surg.status === 'completed' ? <CheckCircle className="w-5 h-5" /> : <Clock className="w-5 h-5" />}
                  </div>
                  <div className="flex-1">
                    <p className="font-medium text-white">{surg.name}</p>
                    <p className="text-sm text-slate-400">
                      {surg.status === 'completed' ? 'Completed' : 'Planned'} • {formatRelativeTime(surg.date)} • Dr. {surg.surgeon}
                    </p>
                  </div>
                  <span className={cn('status-chip', getStatusColor(surg.status))}>
                    {surg.status.charAt(0).toUpperCase() + surg.status.slice(1)}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>

        {/* Right Column - AI Agent & Alerts */}
        <div className="space-y-6">
          {/* AI Health Agent Card */}
          <Card variant="ai-agent">
            <div className="ai-agent-header">
              <div className="ai-agent-icon">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-brand-400">AI Health Agent</h4>
                <p className="text-xs text-slate-400">Active • Personalized health insights</p>
              </div>
            </div>
            <div className="space-y-4">
              {alerts.map((alert) => {
                const iconMap = {
                  alert: AlertTriangle,
                  recommendation: Lightbulb,
                  care_plan: FileText,
                };
                const Icon = iconMap[alert.type];
                const borderColorMap = {
                  alert: 'border-red-500',
                  recommendation: 'border-amber-500',
                  care_plan: 'border-brand-500',
                };
                return (
                  <div
                    key={alert.id}
                    className={cn('glass-panel p-4 rounded-lg border-l-4', borderColorMap[alert.type])}
                  >
                    <div className="flex items-start gap-3">
                      <Icon className="w-5 h-5 mt-0.5 flex-shrink-0 text-brand-400" />
                      <div>
                        <p className="text-xs text-brand-400 font-bold uppercase mb-1">
                          {alert.type === 'alert' ? '🚨 Alert' : alert.type === 'recommendation' ? '💡 Recommendation' : '📋 Care Plan'}
                        </p>
                        <p className="text-sm text-white">{alert.message}</p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
            <Link to="/chat" className="mt-4 block text-center btn-brand px-4 py-2 rounded-lg">
              Chat with AI Agent
            </Link>
          </Card>

          {/* Quick Actions */}
          <Card>
            <CardHeader title="Quick Actions" />
            <div className="grid grid-cols-2 gap-3">
              <Link to="/chat" className="glass-panel p-4 rounded-lg text-center hover:border-brand-500/50 transition-colors">
                <Bot className="w-6 h-6 text-brand-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-white">Ask AI Agent</p>
              </Link>
              <Link to="/appointments" className="glass-panel p-4 rounded-lg text-center hover:border-brand-500/50 transition-colors">
                <Calendar className="w-6 h-6 text-emerald-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-white">Book Appointment</p>
              </Link>
              <Link to="/medications" className="glass-panel p-4 rounded-lg text-center hover:border-brand-500/50 transition-colors">
                <Pill className="w-6 h-6 text-amber-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-white">Manage Meds</p>
              </Link>
              <Link to="/records" className="glass-panel p-4 rounded-lg text-center hover:border-brand-500/50 transition-colors">
                <FileText className="w-6 h-6 text-indigo-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-white">View Records</p>
              </Link>
            </div>
          </Card>
        </div>
      </div>

      {/* Refill Modal */}
      <Modal
        isOpen={refillModalOpen}
        onClose={() => {
          setRefillModalOpen(false);
          setSelectedMedication(null);
        }}
        title="Request Medication Refill"
        size="md"
      >
        {selectedMedication && (
          <div className="space-y-4">
            <div className="p-4 glass-panel rounded-lg">
              <p className="text-sm font-medium text-white mb-1">{selectedMedication.name} {selectedMedication.dosage}</p>
              <p className="text-xs text-slate-400">Prescribed by: Dr. {selectedMedication.prescribed_by} • {selectedMedication.specialty}</p>
              <p className="text-xs text-slate-400">Last filled: {formatRelativeTime(selectedMedication.last_filled)} • Remaining: {selectedMedication.remaining} tablets</p>
            </div>
            <div className="space-y-4">
              <div>
                <label className="block text-xs text-slate-400 uppercase tracking-tighter mb-1">Preferred Pharmacy</label>
                <select className="w-full glass-input rounded-lg px-3 py-2 text-sm focus:border-brand-500">
                  <option>CVS Pharmacy — Main St</option>
                  <option>Walgreens — 5th Avenue</option>
                  <option>Local Community Pharmacy</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-400 uppercase tracking-tighter mb-1">Notes for Doctor</label>
                <textarea rows={3} className="w-full glass-input rounded-lg px-3 py-2 text-sm focus:border-brand-500" placeholder="Any additional information..." />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-4 border-t border-slate-800">
              <Button variant="ghost" onClick={() => setRefillModalOpen(false)}>Cancel</Button>
              <Button variant="emerald" onClick={handleSubmitRefill} loading={refillLoading}>
                Submit Request
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}