import { useState, useEffect } from 'react';
import { Card, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { LoadingSkeleton } from '../components/ui/LoadingSpinner';
import { cn, formatRelativeTime, getStatusColor } from '../lib/utils';
import {
  Building2,
  Users,
  FileText,
  Settings,
  Plus,
  Search,
  ChevronRight,
  Activity,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  UserPlus,
  UserMinus,
  Bell,
  DollarSign,
  Heart,
} from 'lucide-react';

interface StaffMember {
  id: string;
  name: string;
  role: string;
  department: string;
  email: string;
  phone: string;
  status: 'active' | 'on_leave' | 'inactive';
  hire_date: string;
}

interface Report {
  id: string;
  name: string;
  type: string;
  generated_at: string;
  generated_by: string;
  status: 'ready' | 'generating' | 'failed';
  size: string;
}

interface Metric {
  label: string;
  value: string | number;
  change: number;
  trend: 'up' | 'down' | 'neutral';
  icon: React.ReactNode;
  color: string;
}

export function AdminDashboard() {
  const [activeTab, setActiveTab] = useState<'overview' | 'staff' | 'reports' | 'settings'>('overview');
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  const [metrics] = useState<Metric[]>([
    {
      label: 'Total Staff',
      value: 247,
      change: 5.2,
      trend: 'up',
      icon: <Users className="w-6 h-6" />,
      color: 'bg-brand-500/20 text-brand-400',
    },
    {
      label: 'Bed Occupancy',
      value: '78%',
      change: -2.1,
      trend: 'down',
      icon: <Heart className="w-6 h-6" />,
      color: 'bg-red-500/20 text-red-400',
    },
    {
      label: 'Monthly Revenue',
      value: '$2.4M',
      change: 12.5,
      trend: 'up',
      icon: <DollarSign className="w-6 h-6" />,
      color: 'bg-emerald-500/20 text-emerald-400',
    },
    {
      label: 'Patient Satisfaction',
      value: '4.7/5.0',
      change: 0.3,
      trend: 'up',
      icon: <TrendingUp className="w-6 h-6" />,
      color: 'bg-amber-500/20 text-amber-400',
    },
  ]);

  useEffect(() => {
    const mockStaff: StaffMember[] = [
      { id: '1', name: 'Dr. Sarah Chen', role: 'Cardiologist', department: 'Cardiology', email: 's.chen@hospital.com', phone: '(555) 123-4567', status: 'active', hire_date: '2020-03-15' },
      { id: '2', name: 'Dr. Michael Torres', role: 'Internist', department: 'Internal Medicine', email: 'm.torres@hospital.com', phone: '(555) 123-4568', status: 'active', hire_date: '2019-07-22' },
      { id: '3', name: 'RN Jessica Park', role: 'Charge Nurse', department: 'ICU', email: 'j.park@hospital.com', phone: '(555) 123-4569', status: 'active', hire_date: '2021-01-10' },
      { id: '4', name: 'Dr. James Wilson', role: 'Orthopedic Surgeon', department: 'Orthopedics', email: 'j.wilson@hospital.com', phone: '(555) 123-4570', status: 'on_leave', hire_date: '2018-11-05' },
      { id: '5', name: 'RN Maria Santos', role: 'Nurse Practitioner', department: 'Emergency', email: 'm.santos@hospital.com', phone: '(555) 123-4571', status: 'active', hire_date: '2022-02-28' },
    ];

    const mockReports: Report[] = [
      { id: '1', name: 'Monthly Operations Report', type: 'Operations', generated_at: '2025-12-01', generated_by: 'System', status: 'ready', size: '2.4 MB' },
      { id: '2', name: 'Staff Utilization Report', type: 'HR', generated_at: '2025-11-28', generated_by: 'Admin User', status: 'ready', size: '1.8 MB' },
      { id: '3', name: 'Financial Summary Q4', type: 'Finance', generated_at: '2025-11-25', generated_by: 'Finance Team', status: 'ready', size: '3.2 MB' },
      { id: '4', name: 'Patient Outcomes Report', type: 'Clinical', generated_at: '2025-11-20', generated_by: 'Quality Dept', status: 'generating', size: '-' },
      { id: '5', name: 'Compliance Audit Log', type: 'Compliance', generated_at: '2025-11-15', generated_by: 'Compliance', status: 'ready', size: '5.1 MB' },
    ];

    setStaff(mockStaff);
    setReports(mockReports);
    setLoading(false);
  }, []);

  const filteredStaff = staff.filter(
    (s) =>
      s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.role.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.department.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.email.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'staff', label: 'Staff Management', icon: Users, count: staff.length },
    { id: 'reports', label: 'Reports', icon: FileText, count: reports.length },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <LoadingSkeleton className="h-8 w-1/4 rounded" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map((i) => <LoadingSkeleton key={i} className="h-24 rounded-xl" />)}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Hospital Administration</h1>
          <p className="text-slate-400 mt-1">Operational dashboard and management tools</p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" icon={<Bell className="w-4 h-4" />}>Notifications</Button>
          <Button variant="emerald" icon={<Plus className="w-4 h-4" />}>Add Staff</Button>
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
            {tab.count !== undefined && (
              <span className="px-2 py-0.5 text-xs bg-slate-800 rounded-full">{tab.count}</span>
            )}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          {/* Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {metrics.map((metric) => (
              <Card key={metric.label}>
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-sm text-slate-300">{metric.label}</p>
                    <p className="text-2xl font-bold text-white mt-1">{metric.value}</p>
                    <div className="flex items-center gap-1 mt-2">
                      <span className={cn('text-sm font-medium', metric.trend === 'up' ? 'text-emerald-400' : metric.trend === 'down' ? 'text-red-400' : 'text-slate-400')}>
                        {metric.trend === 'up' ? <TrendingUp className="w-4 h-4" /> : metric.trend === 'down' ? <TrendingDown className="w-4 h-4" /> : <span />}
                        {Math.abs(metric.change)}%
                      </span>
                      <span className="text-xs text-slate-400">vs last month</span>
                    </div>
                  </div>
                  <div className={cn('w-12 h-12 rounded-xl flex items-center justify-center', metric.color)}>
                    {metric.icon}
                  </div>
                </div>
              </Card>
            ))}
          </div>

          {/* Charts / Quick Stats */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader title="Department Staffing" subtitle="Current headcount by department" />
              <div className="space-y-4">
                {[
                  { name: 'Cardiology', count: 28, target: 32 },
                  { name: 'Internal Medicine', count: 45, target: 50 },
                  { name: 'Emergency', count: 38, target: 42 },
                  { name: 'ICU', count: 32, target: 35 },
                  { name: 'Orthopedics', count: 18, target: 22 },
                  { name: 'Pediatrics', count: 24, target: 28 },
                ].map((dept) => (
                  <div key={dept.name} className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-brand-500/10 flex items-center justify-center">
                        <Building2 className="w-4 h-4 text-brand-400" />
                      </div>
                      <span className="text-sm font-medium text-white">{dept.name}</span>
                    </div>
                    <div className="flex items-center gap-4">
                      <div className="w-32 h-2 bg-slate-800 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-brand-500 rounded-full transition-all"
                          style={{ width: `${(dept.count / dept.target) * 100}%` }}
                        />
                      </div>
                      <span className="text-sm text-slate-300 font-mono">{dept.count}/{dept.target}</span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Recent Activity" subtitle="System-wide events" />
              <div className="space-y-3">
                {[
                  { type: 'staff', message: 'Dr. Sarah Chen added to Cardiology', time: '2 hours ago', icon: UserPlus, color: 'text-emerald-400 bg-emerald-500/10' },
                  { type: 'report', message: 'Monthly Operations Report generated', time: '4 hours ago', icon: FileText, color: 'text-brand-400 bg-brand-500/10' },
                  { type: 'alert', message: 'ICU bed occupancy at 92%', time: '6 hours ago', icon: AlertTriangle, color: 'text-red-400 bg-red-500/10' },
                  { type: 'staff', message: 'RN Jessica Park scheduled for ICU', time: '8 hours ago', icon: UserPlus, color: 'text-emerald-400 bg-emerald-500/10' },
                  { type: 'report', message: 'Financial Summary Q4 ready for review', time: '1 day ago', icon: FileText, color: 'text-brand-400 bg-brand-500/10' },
                ].map((activity, i) => (
                  <div key={i} className="flex items-center gap-3 p-3 glass-panel rounded-lg">
                    <div className={cn('w-8 h-8 rounded-lg flex items-center justify-center', activity.color)}>
                      <activity.icon className="w-4 h-4" />
                    </div>
                    <div className="flex-1">
                      <p className="text-sm text-white">{activity.message}</p>
                      <p className="text-xs text-slate-400">{activity.time}</p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      {activeTab === 'staff' && (
        <Card>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <CardHeader title="Staff Directory" subtitle={`${staff.length} team members`} />
            <div className="flex items-center gap-3">
              <Input placeholder="Search staff..." value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} icon={<Search className="w-5 h-5" />} className="w-64" />
              <Button variant="emerald" icon={<UserPlus className="w-4 h-4" />}>Add Staff</Button>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 text-sm uppercase tracking-wider">
                  <th className="pb-3 font-medium">Name</th>
                  <th className="pb-3 font-medium">Role</th>
                  <th className="pb-3 font-medium">Department</th>
                  <th className="pb-3 font-medium">Contact</th>
                  <th className="pb-3 font-medium">Status</th>
                  <th className="pb-3 font-medium">Hire Date</th>
                  <th className="pb-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredStaff.map((member) => (
                  <tr key={member.id} className="border-b border-slate-800/50 hover:bg-slate-900/50">
                    <td className="py-4 font-medium text-white">{member.name}</td>
                    <td className="py-4 text-slate-300">{member.role}</td>
                    <td className="py-4">
                      <span className="px-2 py-0.5 text-xs bg-slate-800 rounded text-slate-300">{member.department}</span>
                    </td>
                    <td className="py-4 text-slate-400 text-sm">{member.email}</td>
                    <td className="py-4">
                      <span className={cn('status-chip', getStatusColor(member.status))}>
                        {member.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="py-4 text-slate-400">{formatRelativeTime(member.hire_date)}</td>
                    <td className="py-4">
                      <div className="flex items-center gap-2">
                        <Button variant="ghost" size="sm" icon={<ChevronRight className="w-4 h-4" />} aria-label="View profile" />
                        <Button variant="ghost" size="sm" icon={<Settings className="w-4 h-4" />} aria-label="Edit" />
                        {member.status === 'active' && (
                          <Button variant="ghost" size="sm" icon={<UserMinus className="w-4 h-4" />} aria-label="Deactivate" />
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {filteredStaff.length === 0 && (
            <div className="text-center py-12 text-slate-400">
              <Users className="w-12 h-12 mx-auto mb-4 text-slate-600" />
              <p>No staff found matching "{searchQuery}"</p>
            </div>
          )}
        </Card>
      )}

      {activeTab === 'reports' && (
        <div className="space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <CardHeader title="Reports & Analytics" subtitle={`${reports.length} reports available`} />
            <Button variant="emerald" icon={<Plus className="w-4 h-4" />}>Generate Report</Button>
          </div>
          <Card>
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-sm uppercase tracking-wider">
                    <th className="pb-3 font-medium">Report Name</th>
                    <th className="pb-3 font-medium">Type</th>
                    <th className="pb-3 font-medium">Generated</th>
                    <th className="pb-3 font-medium">By</th>
                    <th className="pb-3 font-medium">Status</th>
                    <th className="pb-3 font-medium">Size</th>
                    <th className="pb-3 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((report) => (
                    <tr key={report.id} className="border-b border-slate-800/50 hover:bg-slate-900/50">
                      <td className="py-4 font-medium text-white">{report.name}</td>
                      <td className="py-4 text-slate-300">{report.type}</td>
                      <td className="py-4 text-slate-400">{formatRelativeTime(report.generated_at)}</td>
                      <td className="py-4 text-slate-400">{report.generated_by}</td>
                      <td className="py-4">
                        <span className={cn('status-chip', getStatusColor(report.status))}>{report.status}</span>
                      </td>
                      <td className="py-4 text-slate-400">{report.size}</td>
                      <td className="py-4">
                        <div className="flex items-center gap-2">
                          {report.status === 'ready' && <Button variant="ghost" size="sm" icon={<ChevronRight className="w-4 h-4" />}>Download</Button>}
                          <Button variant="ghost" size="sm" icon={<FileText className="w-4 h-4" />}>View</Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'settings' && (
        <div className="space-y-6 max-w-3xl">
          <Card>
            <CardHeader title="Hospital Settings" subtitle="Configure system-wide settings" />
            <div className="space-y-6">
              <div>
                <h4 className="font-medium text-white mb-4">General</h4>
                <div className="space-y-4">
                  <Input label="Hospital Name" defaultValue="City General Hospital" />
                  <Input label="Address" defaultValue="123 Medical Center Dr, City, State 12345" />
                  <Input label="Phone" defaultValue="(555) 123-4000" type="tel" />
                  <Input label="Email" defaultValue="admin@citygeneral.com" type="email" />
                </div>
              </div>
              <div className="pt-6 border-t border-slate-800">
                <h4 className="font-medium text-white mb-4">Departments</h4>
                <div className="space-y-4">
                  {['Cardiology', 'Internal Medicine', 'Emergency', 'ICU', 'Orthopedics', 'Pediatrics'].map((dept) => (
                    <div key={dept} className="flex items-center justify-between p-3 glass-panel rounded-lg">
                      <span className="text-white">{dept}</span>
                      <Button variant="ghost" size="sm">Edit</Button>
                    </div>
                  ))}
                  <Button variant="outline" icon={<Plus className="w-4 h-4" />}>Add Department</Button>
                </div>
              </div>
              <div className="pt-6 border-t border-slate-800">
                <h4 className="font-medium text-white mb-4">Integrations</h4>
                <div className="space-y-4">
                  {[
                    { name: 'EHR System (Epic)', status: 'connected', color: 'text-emerald-400' },
                    { name: 'Lab System (Cerner)', status: 'connected', color: 'text-emerald-400' },
                    { name: 'PACS (Radiology)', status: 'connected', color: 'text-emerald-400' },
                    { name: 'Pharmacy System', status: 'disconnected', color: 'text-red-400' },
                    { name: 'Telehealth Platform', status: 'pending', color: 'text-amber-400' },
                  ].map((integration) => (
                    <div key={integration.name} className="flex items-center justify-between p-3 glass-panel rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className={cn('w-2 h-2 rounded-full', integration.status === 'connected' ? 'bg-emerald-400' : integration.status === 'pending' ? 'bg-amber-400' : 'bg-red-400')} />
                        <span className="text-white">{integration.name}</span>
                      </div>
                      <span className={cn('text-sm font-medium', integration.color)}>{integration.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}