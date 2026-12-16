import { Outlet, NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { cn } from '../lib/utils';
import { useState } from 'react';
import {
  LayoutDashboard,
  Stethoscope,
  Users,
  Settings,
  LogOut,
  Activity,
  Bot,
  FileText,
  Pill,
  Calendar,
  Brain,
  Microscope,
  Building2,
  Bell,
  ChevronLeft,
  ChevronRight,
  Menu,
} from 'lucide-react';

const navigation = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard, roles: ['patient'] },
  { name: 'AI Health Agent', href: '/chat', icon: Bot, roles: ['patient'] },
  { name: 'Medications', href: '/medications', icon: Pill, roles: ['patient'] },
  { name: 'Appointments', href: '/appointments', icon: Calendar, roles: ['patient'] },
  { name: 'Health Records', href: '/dashboard#records', icon: FileText, roles: ['patient'] },
  { name: 'Clinical Dashboard', href: '/doctor', icon: Stethoscope, roles: ['doctor', 'system_admin'] },
  { name: 'Patient Search', href: '/doctor/patients', icon: Users, roles: ['doctor', 'system_admin'] },
  { name: 'Clinical Tools', href: '/doctor/tools', icon: Microscope, roles: ['doctor', 'system_admin'] },
  { name: 'Literature Search', href: '/doctor/literature', icon: Brain, roles: ['doctor', 'system_admin'] },
  { name: 'Admin Dashboard', href: '/admin', icon: Building2, roles: ['hospital_admin', 'system_admin'] },
  { name: 'Staff Management', href: '/admin/staff', icon: Users, roles: ['hospital_admin', 'system_admin'] },
  { name: 'Reports', href: '/admin/reports', icon: FileText, roles: ['hospital_admin', 'system_admin'] },
  { name: 'Settings', href: '/settings', icon: Settings, roles: ['patient', 'doctor', 'hospital_admin', 'system_admin'] },
];

export function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const filteredNav = navigation.filter((item) =>
    item.roles.includes(user?.role || '')
  );

  return (
    <div className="h-screen overflow-hidden bg-slate-950 flex">
      {/* Sidebar */}
      <aside
        className={cn(
          'fixed z-40 h-screen bg-slate-950 border-r border-slate-800 transition-all duration-300 flex flex-col',
          sidebarOpen ? 'w-64' : 'w-20',
          mobileMenuOpen && 'md:hidden'
        )}
        aria-label="Main navigation"
      >
        {/* Logo */}
        <div className={cn('h-16 flex items-center justify-between px-4 border-b border-slate-800', !sidebarOpen && 'justify-center')}>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-600 to-brand-900 flex items-center justify-center shadow-lg shadow-brand-500/30 flex-shrink-0">
              <Activity className="w-6 h-6 text-white" />
            </div>
            {sidebarOpen && (
              <div className="overflow-hidden">
                <h1 className="text-lg font-bold text-white truncate">Healthcare AI</h1>
                <p className="text-xs text-slate-400 truncate">Intelligent Assistant</p>
              </div>
            )}
          </div>
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors flex-shrink-0 ml-2"
            aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
            aria-expanded={sidebarOpen}
          >
            {sidebarOpen ? <ChevronLeft className="w-5 h-5" /> : <ChevronRight className="w-5 h-5" />}
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" role="navigation" aria-label="Main">
          {filteredNav.map((item) => {
            const isActive = location.pathname.startsWith(item.href) && item.href !== '/dashboard';
            const isDashboardActive = location.pathname === '/dashboard' && item.href === '/dashboard';
            const isChatActive = location.pathname.startsWith('/chat') && item.href === '/chat';

            return (
              <NavLink
                key={item.name}
                to={item.href}
                className={({ isActive: active }) =>
                  cn(
                    'sidebar-link',
                    (active || isDashboardActive || isChatActive) && 'sidebar-link-active',
                    !sidebarOpen && 'justify-center px-2'
                  )
                }
                title={sidebarOpen ? undefined : item.name}
                aria-current={(isActive || isDashboardActive || isChatActive) ? 'page' : undefined}
              >
                <item.icon className="w-5 h-5 flex-shrink-0" aria-hidden="true" />
                {sidebarOpen && <span className="truncate">{item.name}</span>}
              </NavLink>
            );
          })}
        </nav>

        {/* User Section */}
        <div className={cn('p-3 border-t border-slate-800', !sidebarOpen && 'px-2')}>
          <div className="flex items-center gap-3">
            <div className="avatar-sm flex-shrink-0">
              {user?.full_name?.charAt(0).toUpperCase() || user?.email?.charAt(0).toUpperCase() || 'U'}
            </div>
            {sidebarOpen && (
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-white truncate">{user?.full_name || 'User'}</p>
                <p className="text-xs text-slate-400 truncate capitalize">{user?.role?.replace('_', ' ')}</p>
              </div>
            )}
            {sidebarOpen && (
              <button
                onClick={logout}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors flex-shrink-0"
                title="Logout"
                aria-label="Logout"
              >
                <LogOut className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Mobile Menu Overlay */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Main Content */}
      <div className={cn('flex-1 flex flex-col min-w-0 min-h-0 transition-all duration-300', sidebarOpen ? 'ml-64' : 'ml-20')}>
        {/* Top Bar */}
        <header className="h-16 border-b border-slate-800 bg-slate-950/80 backdrop-blur-md flex items-center justify-between px-6 z-20">
          <div className="flex items-center gap-4">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="text-xl font-bold text-white hidden sm:block">
              {filteredNav.find((n) => location.pathname.startsWith(n.href) && n.href !== '/dashboard')?.name ||
                (location.pathname === '/dashboard' ? 'Dashboard' : 'Healthcare AI')}
            </h1>
          </div>

          <div className="flex items-center gap-3">
            {/* Notifications */}
            <button className="relative p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors">
              <Bell className="w-5 h-5" />
              <span className="absolute top-1 right-1 w-2 h-2 bg-red-500 rounded-full" />
            </button>

            {/* User Menu */}
            <div className="relative">
              <button
                className="flex items-center gap-2 p-1.5 rounded-lg hover:bg-slate-800 transition-colors"
                aria-label="User menu"
              >
                <div className="avatar-sm">
                  {user?.full_name?.charAt(0).toUpperCase() || user?.email?.charAt(0).toUpperCase() || 'U'}
                </div>
                <span className="hidden md:block text-sm font-medium text-white">{user?.full_name || 'User'}</span>
              </button>
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 min-h-0 p-6 md:p-8 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}