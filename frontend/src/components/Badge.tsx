import type { ReactNode } from 'react';

export type BadgeVariant =
  | 'teal'
  | 'navy'
  | 'emerald'
  | 'amber'
  | 'rose'
  | 'sky'
  | 'slate'
  | 'amber-dashed';

export type BadgeSize = 'sm' | 'md';

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  teal: 'border-teal-200 bg-teal-50 text-teal-800',
  navy: 'border-navy-900 bg-navy-900 text-white',
  emerald: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  amber: 'border-amber-200 bg-amber-50 text-amber-900',
  'amber-dashed': 'border-dashed border-amber-400 bg-amber-50 text-amber-900',
  rose: 'border-rose-200 bg-rose-50 text-rose-800',
  sky: 'border-sky-200 bg-sky-50 text-sky-800',
  slate: 'border-line bg-surface-muted text-slate-700',
};

const DOT_CLASSES: Record<BadgeVariant, string> = {
  teal: 'bg-teal-500',
  navy: 'bg-teal-400',
  emerald: 'bg-emerald-500',
  amber: 'bg-amber-500',
  'amber-dashed': 'bg-amber-500',
  rose: 'bg-rose-500',
  sky: 'bg-sky-500',
  slate: 'bg-slate-400',
};

const SIZE_CLASSES: Record<BadgeSize, string> = {
  sm: 'px-2 py-0.5 text-[11px] leading-4 gap-1.5',
  md: 'px-2.5 py-1 text-xs leading-4 gap-1.5',
};

interface BadgeProps {
  variant?: BadgeVariant;
  size?: BadgeSize;
  dot?: boolean;
  className?: string;
  children: ReactNode;
}

export function Badge({
  variant = 'slate',
  size = 'sm',
  dot = false,
  className = '',
  children,
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border font-medium tracking-[0.01em] ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
    >
      {dot && <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOT_CLASSES[variant]}`} />}
      {children}
    </span>
  );
}
