import { useState, type ButtonHTMLAttributes, type MouseEvent, type ReactNode } from 'react';
import { BrandSpinner } from './Loader';

export type ButtonVariant = 'primary' | 'navy' | 'secondary' | 'outline' | 'danger' | 'ghost';
export type ButtonSize = 'sm' | 'md' | 'lg';

const VARIANT_STYLES: Record<ButtonVariant, string> = {
  primary:
    'bg-teal-600 text-white border border-teal-600 hover:bg-teal-700 hover:border-teal-700 shadow-card hover:shadow-card-hover',
  navy:
    'bg-navy-900 text-white border border-navy-900 hover:bg-navy-800 hover:border-navy-800 shadow-card hover:shadow-card-hover',
  secondary:
    'bg-teal-50 text-teal-800 border border-teal-200 hover:bg-teal-100 hover:border-teal-300',
  outline:
    'bg-white text-slate-700 border border-line-strong hover:bg-surface-subtle hover:text-navy-950 hover:border-slate-400',
  danger:
    'bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 hover:border-rose-300',
  ghost:
    'bg-transparent text-slate-600 border border-transparent hover:bg-surface-muted hover:text-navy-950',
};

const SIZE_STYLES: Record<ButtonSize, string> = {
  sm: 'min-h-[34px] px-3 py-1.5 text-xs gap-1.5',
  md: 'min-h-[40px] px-4 py-2 text-[13px] font-semibold gap-2',
  lg: 'min-h-[44px] px-5 py-2.5 text-sm font-semibold gap-2',
};

interface Ripple {
  id: number;
  x: number;
  y: number;
  size: number;
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  pill?: boolean;
  loading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

export function Button({
  variant = 'primary',
  size = 'md',
  pill = false,
  loading = false,
  leftIcon,
  rightIcon,
  disabled,
  className = '',
  children,
  type = 'button',
  onClick,
  ...rest
}: ButtonProps) {
  const [ripples, setRipples] = useState<Ripple[]>([]);

  function handleClick(e: MouseEvent<HTMLButtonElement>) {
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!reduced && !disabled && !loading) {
      const rect = e.currentTarget.getBoundingClientRect();
      const sizePx = Math.max(rect.width, rect.height);
      const id = Date.now() + Math.random();
      setRipples((prev) => [
        ...prev.slice(-2),
        { id, x: e.clientX - rect.left, y: e.clientY - rect.top, size: sizePx },
      ]);
      window.setTimeout(() => {
        setRipples((prev) => prev.filter((r) => r.id !== id));
      }, 540);
    }
    onClick?.(e);
  }

  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      onClick={handleClick}
      className={`relative inline-flex shrink-0 items-center justify-center overflow-hidden font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-55 ${
        pill ? 'rounded-full' : 'rounded-xl'
      } ${VARIANT_STYLES[variant]} ${SIZE_STYLES[size]} ${className}`}
      {...rest}
    >
      {/* Origin-aware subtle click ripples */}
      {ripples.map((r) => (
        <span
          key={r.id}
          aria-hidden="true"
          className="ripple-wave"
          style={{ left: r.x, top: r.y, width: r.size, height: r.size }}
        />
      ))}

      {/* Keep original layout dimensions intact during loading (zero layout shift) */}
      <span
        className={`relative z-10 inline-flex items-center justify-center ${
          loading ? 'invisible' : 'visible'
        }`}
        style={{ gap: 'inherit' }}
      >
        {leftIcon}
        <span>{children}</span>
        {rightIcon}
      </span>

      {loading && (
        <span className="absolute inset-0 z-10 flex items-center justify-center">
          <BrandSpinner size={size === 'lg' ? 'sm' : 'xs'} tone="current" label="Processing" />
        </span>
      )}
    </button>
  );
}
