
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CalendarDays,
  Plus,
  Search,
  RefreshCw,
  X,
  Clock,
  UserRound,
} from 'lucide-react';

import {
  api,
  type Appointment,
  type AppointmentCreate,
  type AppointmentStatus,
  type Doctor,
} from '../lib/api';

const statusLabels: Record<AppointmentStatus, string> = {
  pending: 'Pending',
  confirmed: 'Confirmed',
  completed: 'Completed',
  cancelled: 'Cancelled',
};

const statusClasses: Record<AppointmentStatus, string> = {
  pending: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
  confirmed: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
  completed: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
  cancelled: 'bg-red-500/10 text-red-400 border-red-500/20',
};

function getLocalDate() {
  const date = new Date();
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

const initialForm: AppointmentCreate = {
  appointment_date: getLocalDate(),
  appointment_time: '10:00',
  reason: '',
  notes: '',
};

function formatDate(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function formatTime(value: string) {
  const [hours, minutes] = value.split(':');
  const date = new Date();
  date.setHours(Number(hours), Number(minutes), 0, 0);

  return date.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function AppointmentsPage() {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [doctorsLoading, setDoctorsLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<AppointmentCreate>(initialForm);

  const loadAppointments = useCallback(async () => {
    setLoading(true);
    setError('');

    try {
      const data = await api.listAppointments({ limit: 100 });
      setAppointments(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load appointments.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAppointments();
  }, [loadAppointments]);

  const filteredAppointments = useMemo(() => {
    return appointments.filter((appointment) => {
      const matchesSearch =
        appointment.reason.toLowerCase().includes(search.toLowerCase()) ||
        appointment.id.toLowerCase().includes(search.toLowerCase());

      const matchesStatus =
        statusFilter === 'all' ||
        appointment.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [appointments, search, statusFilter]);

  const pendingCount = appointments.filter(
    (item) => item.status === 'pending'
  ).length;

  const confirmedCount = appointments.filter(
    (item) => item.status === 'confirmed'
  ).length;

  const completedCount = appointments.filter(
    (item) => item.status === 'completed'
  ).length;

  async function openCreateForm() {
    setForm({
      ...initialForm,
      appointment_date: getLocalDate(),
      doctor_id: '',
    });

    setError('');
    setSuccess('');
    setShowForm(true);
    setDoctorsLoading(true);

    try {
      const data = await api.listDoctors();
      setDoctors(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load doctors.'
      );
    } finally {
      setDoctorsLoading(false);
    }
  }

  function closeForm() {
    setShowForm(false);
    setForm(initialForm);
  }

  function updateField(
    field: keyof AppointmentCreate,
    value: string
  ) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  async function handleSubmit(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setSaving(true);
    setError('');
    setSuccess('');

    const payload: AppointmentCreate = {
      appointment_date: form.appointment_date,
      appointment_time: form.appointment_time,
      reason: form.reason.trim(),
      notes: form.notes?.trim() || null,
      doctor_id: form.doctor_id || null,
    };

    try {
      await api.createAppointment(payload);

      setSuccess('Appointment booked successfully.');
      closeForm();
      await loadAppointments();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to book appointment.'
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleCancel(appointment: Appointment) {
    const confirmed = window.confirm(
      'Are you sure you want to cancel this appointment?'
    );

    if (!confirmed) return;

    setCancellingId(appointment.id);
    setError('');
    setSuccess('');

    try {
      await api.updateAppointmentStatus(
        appointment.id,
        'cancelled'
      );

      setSuccess('Appointment cancelled successfully.');
      await loadAppointments();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to cancel appointment.'
      );
    } finally {
      setCancellingId(null);
    }
  }

  return (
    <div className="min-h-full bg-slate-950 p-6 text-white">
      {/* Page header */}
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">My Appointments</h1>
          <p className="mt-2 text-slate-400">
            Book and manage your healthcare appointments.
          </p>
        </div>

        <div className="flex gap-3">
          <button
            onClick={() => void loadAppointments()}
            disabled={loading}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-3 text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw size={18} />
            Refresh
          </button>

          <button
            onClick={() => void openCreateForm()}
            className="flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-3 font-semibold text-white hover:bg-sky-600"
          >
            <Plus size={18} />
            Book Appointment
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="mb-5 rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-red-300">
          {error}
        </div>
      )}

      {success && (
        <div className="mb-5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-emerald-300">
          {success}
        </div>
      )}

      {/* Summary cards */}
      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryCard
          title="Total Appointments"
          value={appointments.length}
          icon={<CalendarDays size={22} />}
        />

        <SummaryCard
          title="Pending"
          value={pendingCount}
          icon={<Clock size={22} />}
        />

        <SummaryCard
          title="Confirmed"
          value={confirmedCount}
          icon={<CalendarDays size={22} />}
        />

        <SummaryCard
          title="Completed"
          value={completedCount}
          icon={<UserRound size={22} />}
        />
      </div>

      {/* Appointment form */}
      {showForm && (
        <div className="mb-8 rounded-xl border border-slate-800 bg-slate-900 p-6">
          <div className="mb-6 flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold">
                Book an Appointment
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                Select your preferred date and time.
              </p>
            </div>

            <button
              onClick={closeForm}
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
              aria-label="Close form"
            >
              <X size={20} />
            </button>
          </div>

          <div className="md:col-span-2">
            <FormField label="Select Doctor">
              <select
                value={form.doctor_id ?? ''}
                onChange={(e) =>
                  updateField('doctor_id', e.target.value)
                }
                disabled={doctorsLoading}
                className="form-input"
              >
                <option value="">
                  {doctorsLoading
                    ? 'Loading doctors...'
                    : 'No doctor selected'}
                </option>

                {doctors.map((doctor) => (
                  <option key={doctor.id} value={doctor.id}>
                    {doctor.full_name || doctor.email}
                  </option>
                ))}
              </select>

              <p className="mt-2 text-xs text-slate-400">
                You can select a doctor now or leave this unassigned
                for hospital administration.
              </p>
            </FormField>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <FormField label="Appointment Date">
                <input
                  type="date"
                  required
                  min={getLocalDate()}
                  value={form.appointment_date}
                  onChange={(e) =>
                    updateField('appointment_date', e.target.value)
                  }
                  className="form-input"
                />
              </FormField>

              <FormField label="Appointment Time">
                <input
                  type="time"
                  required
                  value={form.appointment_time}
                  onChange={(e) =>
                    updateField('appointment_time', e.target.value)
                  }
                  className="form-input"
                />
              </FormField>

              <div className="md:col-span-2">
                <FormField label="Reason for Appointment">
                  <input
                    required
                    maxLength={500}
                    value={form.reason}
                    onChange={(e) =>
                      updateField('reason', e.target.value)
                    }
                    placeholder="e.g. General consultation"
                    className="form-input"
                  />
                </FormField>
              </div>

              <div className="md:col-span-2">
                <FormField label="Additional Notes">
                  <textarea
                    rows={3}
                    value={form.notes ?? ''}
                    onChange={(e) =>
                      updateField('notes', e.target.value)
                    }
                    placeholder="Optional notes for the appointment"
                    className="form-input"
                  />
                </FormField>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                onClick={closeForm}
                className="rounded-lg border border-slate-700 px-5 py-2.5 text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>

              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-sky-500 px-5 py-2.5 font-semibold hover:bg-sky-600 disabled:opacity-50"
              >
                {saving ? 'Booking...' : 'Book Appointment'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Search and filters */}
      <div className="mb-5 flex flex-col gap-4 sm:flex-row">
        <div className="relative flex-1">
          <Search
            size={18}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />

          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by reason or appointment ID..."
            className="form-input pl-10"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="form-input sm:w-52"
        >
          <option value="all">All statuses</option>
          {Object.entries(statusLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {/* Appointment list */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
        <div className="border-b border-slate-800 px-6 py-5">
          <h2 className="text-lg font-semibold">
            Appointment Records
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            {filteredAppointments.length} records found
          </p>
        </div>

        {loading ? (
          <div className="p-12 text-center text-slate-400">
            Loading appointments...
          </div>
        ) : filteredAppointments.length === 0 ? (
          <div className="p-12 text-center">
            <CalendarDays
              size={40}
              className="mx-auto mb-4 text-slate-600"
            />
            <h3 className="text-lg font-semibold">
              No appointments found
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Book an appointment or change your search filters.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {filteredAppointments.map((appointment) => (
              <div
                key={appointment.id}
                className="flex flex-col justify-between gap-5 p-6 transition hover:bg-slate-800/40 md:flex-row md:items-center"
              >
                <div className="flex items-start gap-4">
                  <div className="rounded-xl bg-sky-500/10 p-3 text-sky-400">
                    <CalendarDays size={24} />
                  </div>

                  <div>
                    <h3 className="text-lg font-semibold">
                      {appointment.reason}
                    </h3>

                    <p className="mt-2 text-sm text-slate-300">
                      {formatDate(appointment.appointment_date)}
                      {' · '}
                      {formatTime(appointment.appointment_time)}
                    </p>

                    <p className="mt-1 text-sm text-slate-400">
                      Doctor:{' '}
                      {doctors.find(
                        (doctor) => doctor.id === appointment.doctor_id
                      )?.full_name ||
                        (appointment.doctor_id
                          ? 'Assigned doctor'
                          : 'Not assigned')}
                    </p>

                    {appointment.notes && (
                      <p className="mt-2 text-sm text-slate-400">
                        {appointment.notes}
                      </p>
                    )}

                    <p className="mt-2 text-xs text-slate-500">
                      Appointment ID: {appointment.id}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-md border px-3 py-1 text-xs font-semibold ${
                      statusClasses[appointment.status]
                    }`}
                  >
                    {statusLabels[appointment.status]}
                  </span>

                  {(appointment.status === 'pending' ||
                    appointment.status === 'confirmed') && (
                    <button
                      onClick={() => void handleCancel(appointment)}
                      disabled={cancellingId === appointment.id}
                      className="rounded-lg border border-red-500/30 px-3 py-2 text-sm text-red-400 hover:bg-red-500/10 disabled:opacity-50"
                    >
                      {cancellingId === appointment.id
                        ? 'Cancelling...'
                        : 'Cancel'}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <p className="mt-5 text-xs text-slate-500">
        Appointment availability and confirmation are subject to your
        healthcare provider's scheduling process.
      </p>
    </div>
  );
}

function SummaryCard({
  title,
  value,
  icon,
}: {
  title: string;
  value: number;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <div className="mb-4 inline-flex rounded-lg bg-sky-500/10 p-3 text-sky-400">
        {icon}
      </div>
      <p className="text-sm text-slate-400">{title}</p>
      <p className="mt-1 text-3xl font-bold">{value}</p>
    </div>
  );
}

function FormField({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-2 block text-sm font-medium text-slate-300">
        {label}
      </span>
      {children}
    </label>
  );
}
