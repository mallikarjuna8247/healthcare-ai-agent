import { ReactNode } from 'react';
import { cn } from '../../lib/utils';

interface CardProps {
  children: ReactNode;
  className?: string;
  header?: ReactNode;
  footer?: ReactNode;
  variant?: 'default' | 'ai-agent';
}

export function Card({ children, className, header, footer, variant = 'default' }: CardProps) {
  return (
    <div className={cn('glass-panel rounded-xl', variant === 'ai-agent' && 'ai-agent-card', className)}>
      {header && (
        <div className="card-header">
          {header}
        </div>
      )}
      <div className={cn(header ? '' : 'p-6')}>
        {children}
      </div>
      {footer && (
        <div className="mt-4 pt-4 border-t border-slate-800 flex items-center justify-end gap-2">
          {footer}
        </div>
      )}
    </div>
  );
}

interface CardHeaderProps {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}

export function CardHeader({ title, subtitle, action }: CardHeaderProps) {
  return (
    <div className="flex items-start justify-between">
      <div>
        <h3 className="card-title">{title}</h3>
        {subtitle && <p className="text-sm text-slate-400 mt-0.5">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}