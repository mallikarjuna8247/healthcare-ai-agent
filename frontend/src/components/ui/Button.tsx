import { forwardRef, ButtonHTMLAttributes, ReactNode } from 'react';
import { cn } from '../../lib/utils';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'brand' | 'emerald' | 'amber' | 'ghost' | 'outline' | 'destructive';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  icon?: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'brand', size = 'md', loading, disabled, icon, children, ...props }, ref) => {
    const baseStyles = 'inline-flex items-center justify-center font-medium rounded-lg transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-slate-950 disabled:opacity-50 disabled:cursor-not-allowed';

    const variantStyles = {
      brand: 'bg-gradient-to-br from-brand-500 to-brand-600 text-white hover:brightness-105 active:brightness-95 focus:ring-brand-500 shadow-soft',
      emerald: 'bg-gradient-to-br from-emerald-500 to-emerald-600 text-white hover:brightness-105 active:brightness-95 focus:ring-emerald-500',
      amber: 'bg-gradient-to-br from-amber-500 to-amber-600 text-white hover:brightness-105 active:brightness-95 focus:ring-amber-500',
      ghost: 'bg-slate-800/50 text-slate-300 hover:bg-slate-700/50 hover:text-white focus:ring-slate-600',
      outline: 'border border-slate-600 text-slate-300 hover:bg-slate-800 hover:text-white focus:ring-slate-600',
      destructive: 'bg-gradient-to-br from-red-500 to-red-600 text-white hover:brightness-105 active:brightness-95 focus:ring-red-500',
    };

    const sizeStyles = {
      sm: 'px-3 py-1.5 text-sm gap-1.5',
      md: 'px-4 py-2 text-base gap-2',
      lg: 'px-6 py-3 text-lg gap-2.5',
    };

    return (
      <button
        ref={ref}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        disabled={disabled || loading}
        {...props}
      >
        {loading && (
          <svg
            className="animate-spin h-4 w-4"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            />
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            />
          </svg>
        )}
        {children}
      </button>
    );
  }
);

Button.displayName = 'Button';