
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Pill,
  Plus,
  Search,
  Pencil,
  Trash2,
  X,
  RefreshCw,
  CalendarDays,
} from 'lucide-react';

import {
  api,
  type Medication,
  type MedicationCreate,
  type MedicationStatus,
} from '../lib/api';

const statusLabels: Record<MedicationStatus, string> = {
  active: 'Active',
  on_hold: 'On Hold',
  discontinued: 'Discontinued',
  completed: 'Completed',
};

const initialForm: MedicationCreate = {
  name: '',
  dosage: '',
  route: '',
  frequency: '',
  instructions: '',
  start_date: new Date().toISOString().slice(0, 10),
  end_date: null,
  status: 'active',
};

export function MedicationsPage() {
  const [medications, setMedications] = useState<Medication[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showForm, setShowForm] = useState(false);
  const [editingMedication, setEditingMedication] =
    useState<Medication | null>(null);
  const [form, setForm] = useState<MedicationCreate>(initialForm);

  const loadMedications = useCallback(async () => {
    setLoading(true);
    setError('');

    try {
      const data = await api.listMedications({ limit: 100 });
      setMedications(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load medications.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMedications();
  }, [loadMedications]);

  const filteredMedications = useMemo(() => {
    return medications.filter((medication) => {
      const matchesSearch =
        medication.name.toLowerCase().includes(search.toLowerCase()) ||
        medication.dosage.toLowerCase().includes(search.toLowerCase());

      const matchesStatus =
        statusFilter === 'all' || medication.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [medications, search, statusFilter]);

  const activeCount = medications.filter(
    (item) => item.status === 'active'
  ).length;

  function openCreateForm() {
    setEditingMedication(null);
    setForm({
      ...initialForm,
      start_date: new Date().toISOString().slice(0, 10),
    });
    setError('');
    setSuccess('');
    setShowForm(true);
  }

  function openEditForm(medication: Medication) {
    setEditingMedication(medication);

    setForm({
      name: medication.name,
      dosage: medication.dosage,
      route: medication.route ?? '',
      frequency: medication.frequency,
      instructions: medication.instructions ?? '',
      start_date: medication.start_date,
      end_date: medication.end_date,
      status: medication.status,
    });

    setError('');
    setSuccess('');
    setShowForm(true);
  }

  function closeForm() {
    setShowForm(false);
    setEditingMedication(null);
    setForm(initialForm);
  }

  function updateField(
    field: keyof MedicationCreate,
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

    if (form.end_date && form.end_date < form.start_date) {
      setError('End date cannot be before start date.');
      setSaving(false);
      return;
    }

    const payload: MedicationCreate = {
      ...form,
      name: form.name.trim(),
      dosage: form.dosage.trim(),
      route: form.route?.trim() || null,
      frequency: form.frequency.trim(),
      instructions: form.instructions?.trim() || null,
      end_date: form.end_date || null,
    };

    try {
      if (editingMedication) {
        await api.updateMedication(editingMedication.id, payload);
        setSuccess('Medication updated successfully.');
      } else {
        await api.createMedication(payload);
        setSuccess('Medication added successfully.');
      }

      closeForm();
      await loadMedications();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to save medication.'
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(medication: Medication) {
    const confirmed = window.confirm(
      `Are you sure you want to delete ${medication.name}?`
    );

    if (!confirmed) return;

    setError('');
    setSuccess('');

    try {
      await api.deleteMedication(medication.id);
      setSuccess('Medication deleted successfully.');
      await loadMedications();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to delete medication.'
      );
    }
  }

  const statusClass: Record<MedicationStatus, string> = {
    active: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
    on_hold: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
    discontinued: 'bg-red-500/10 text-red-400 border-red-500/20',
    completed: 'bg-slate-500/10 text-slate-400 border-slate-500/20',
  };

  return (
    <div className="min-h-full bg-slate-950 p-6 text-white">
      {/* Page header */}
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">My Medications</h1>
          <p className="mt-2 text-slate-400">
            Manage and track your medication records.
          </p>
        </div>

        <div className="flex gap-3">
          <button
            onClick={() => void loadMedications()}
            disabled={loading}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-3 text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw size={18} />
            Refresh
          </button>

          <button
            onClick={openCreateForm}
            className="flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-3 font-semibold text-white hover:bg-sky-600"
          >
            <Plus size={18} />
            Add Medication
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
      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <SummaryCard
          title="Total Medications"
          value={medications.length}
          icon={<Pill size={22} />}
        />

        <SummaryCard
          title="Active Medications"
          value={activeCount}
          icon={<CalendarDays size={22} />}
        />

        <SummaryCard
          title="Other Statuses"
          value={medications.length - activeCount}
          icon={<RefreshCw size={22} />}
        />
      </div>

      {/* Medication form */}
      {showForm && (
        <div className="mb-8 rounded-xl border border-slate-800 bg-slate-900 p-6">
          <div className="mb-6 flex items-center justify-between">
            <h2 className="text-xl font-semibold">
              {editingMedication ? 'Edit Medication' : 'Add Medication'}
            </h2>

            <button
              onClick={closeForm}
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
              aria-label="Close form"
            >
              <X size={20} />
            </button>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <FormField label="Medication Name">
                <input
                  required
                  maxLength={255}
                  value={form.name}
                  onChange={(e) => updateField('name', e.target.value)}
                  placeholder="e.g. Paracetamol"
                  className="form-input"
                />
              </FormField>

              <FormField label="Dosage">
                <input
                  required
                  maxLength={100}
                  value={form.dosage}
                  onChange={(e) => updateField('dosage', e.target.value)}
                  placeholder="e.g. 500 mg"
                  className="form-input"
                />
              </FormField>

              <FormField label="Route">
                <select
                  value={form.route ?? ''}
                  onChange={(e) => updateField('route', e.target.value)}
                  className="form-input"
                >
                  <option value="">Select route</option>
                  <option value="Oral">Oral</option>
                  <option value="Topical">Topical</option>
                  <option value="Intravenous">Intravenous</option>
                  <option value="Intramuscular">Intramuscular</option>
                  <option value="Inhalation">Inhalation</option>
                  <option value="Other">Other</option>
                </select>
              </FormField>

              <FormField label="Frequency">
                <input
                  required
                  maxLength={255}
                  value={form.frequency}
                  onChange={(e) => updateField('frequency', e.target.value)}
                  placeholder="e.g. Once daily"
                  className="form-input"
                />
              </FormField>

              <FormField label="Start Date">
                <input
                  type="date"
                  required
                  value={form.start_date}
                  onChange={(e) => updateField('start_date', e.target.value)}
                  className="form-input"
                />
              </FormField>

              <FormField label="End Date">
                <input
                  type="date"
                  value={form.end_date ?? ''}
                  onChange={(e) => updateField('end_date', e.target.value)}
                  className="form-input"
                />
              </FormField>

              <FormField label="Status">
                <select
                  value={form.status ?? 'active'}
                  onChange={(e) =>
                    updateField('status', e.target.value)
                  }
                  className="form-input"
                >
                  {Object.entries(statusLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </FormField>

              <FormField label="Instructions">
                <input
                  value={form.instructions ?? ''}
                  onChange={(e) =>
                    updateField('instructions', e.target.value)
                  }
                  placeholder="Additional instructions"
                  className="form-input"
                />
              </FormField>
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
                {saving
                  ? 'Saving...'
                  : editingMedication
                    ? 'Update Medication'
                    : 'Save Medication'}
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
            placeholder="Search medications..."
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

      {/* Medication list */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
        <div className="border-b border-slate-800 px-6 py-5">
          <h2 className="text-lg font-semibold">Medication Records</h2>
          <p className="mt-1 text-sm text-slate-400">
            {filteredMedications.length} records found
          </p>
        </div>

        {loading ? (
          <div className="p-12 text-center text-slate-400">
            Loading medications...
          </div>
        ) : filteredMedications.length === 0 ? (
          <div className="p-12 text-center">
            <Pill size={40} className="mx-auto mb-4 text-slate-600" />
            <h3 className="text-lg font-semibold">
              No medications found
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Add a medication record or change your search filters.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {filteredMedications.map((medication) => (
              <div
                key={medication.id}
                className="flex flex-col justify-between gap-5 p-6 transition hover:bg-slate-800/40 md:flex-row md:items-center"
              >
                <div className="flex items-start gap-4">
                  <div className="rounded-xl bg-sky-500/10 p-3 text-sky-400">
                    <Pill size={24} />
                  </div>

                  <div>
                    <h3 className="text-lg font-semibold">
                      {medication.name}
                    </h3>

                    <p className="mt-1 text-sm text-slate-300">
                      {medication.dosage} · {medication.frequency}
                    </p>

                    <p className="mt-1 text-sm text-slate-400">
                      Route: {medication.route || 'Not specified'}
                    </p>

                    <p className="mt-2 text-xs text-slate-500">
                      Start: {medication.start_date}
                      {medication.end_date
                        ? ` · End: ${medication.end_date}`
                        : ''}
                    </p>

                    {medication.instructions && (
                      <p className="mt-2 text-sm text-slate-400">
                        {medication.instructions}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-md border px-3 py-1 text-xs font-semibold ${
                      statusClass[medication.status]
                    }`}
                  >
                    {statusLabels[medication.status]}
                  </span>

                  <button
                    onClick={() => openEditForm(medication)}
                    title="Edit medication"
                    className="rounded-lg p-2 text-sky-400 hover:bg-sky-500/10"
                  >
                    <Pencil size={18} />
                  </button>

                  <button
                    onClick={() => void handleDelete(medication)}
                    title="Delete medication"
                    className="rounded-lg p-2 text-red-400 hover:bg-red-500/10"
                  >
                    <Trash2 size={18} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <p className="mt-5 text-xs text-slate-500">
        Medication records are for personal tracking. Confirm prescriptions
        and dosage instructions with your qualified healthcare professional.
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
