import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(date: string | Date): string {
  return new Date(date).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatDateTime(date: string | Date): string {
  return new Date(date).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelativeTime(date: string | Date): string {
  const now = new Date();
  const then = new Date(date);
  const diffMs = now.getTime() - then.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return formatDate(date);
}

export function getRoleColor(role: string): string {
  switch (role) {
    case 'patient':
      return 'text-emerald-400 bg-emerald-500/10';
    case 'doctor':
      return 'text-brand-400 bg-brand-500/10';
    case 'hospital_admin':
      return 'text-amber-400 bg-amber-500/10';
    case 'system_admin':
      return 'text-red-400 bg-red-500/10';
    default:
      return 'text-slate-400 bg-slate-500/10';
  }
}

export function getStatusColor(status: string): string {
  switch (status.toLowerCase()) {
    case 'active':
    case 'completed':
    case 'normal':
      return 'status-normal';
    case 'scheduled':
    case 'pending':
    case 'processing':
      return 'status-pending';
    case 'warning':
    case 'caution':
      return 'status-warning';
    case 'critical':
    case 'failed':
    case 'error':
      return 'status-critical';
    default:
      return 'status-normal';
  }
}

export function truncate(str: string, length: number): string {
  if (str.length <= length) return str;
  return str.slice(0, length) + '...';
}

export function generateId(): string {
  return Math.random().toString(36).substring(2, 15);
}