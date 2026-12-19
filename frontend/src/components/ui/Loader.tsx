interface LoaderProps {
  size?: 'xs' | 'sm' | 'md' | 'lg';
  tone?: 'gold' | 'navy' | 'light' | 'current';
  label?: string;
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<LoaderProps['size']>, string> = {
  xs: 'h-3.5 w-3.5 border-[1.75px]',
  sm: 'h-4 w-4 border-2',
  md: 'h-6 w-6 border-2',
  lg: 'h-9 w-9 border-[2.5px]',
};

const TONE_CLASSES: Record<NonNullable<LoaderProps['tone']>, string> = {
  gold: 'border-teal-200 border-t-teal-600',
  navy: 'border-slate-200 border-t-navy-950',
  light: 'border-white/30 border-t-white',
  current: 'border-current/25 border-t-current',
};

export function BrandSpinner({
  size = 'sm',
  tone = 'gold',
  label = 'Loading',
  className = '',
}: LoaderProps) {
  return (
    <span
      role="status"
      aria-label={label}
      className={`brand-spinner inline-block shrink-0 rounded-full ${SIZE_CLASSES[size]} ${TONE_CLASSES[tone]} ${className}`}
    />
  );
}

interface TopProgressBarProps {
  active: boolean;
}

/**
 * Minimal top-edge activity bar rendered strictly while real API operations are in flight.
 */
export function TopProgressBar({ active }: TopProgressBarProps) {
  if (!active) return null;

  return (
    <div
      role="progressbar"
      aria-label="Request in progress"
      aria-busy="true"
      className="no-print pointer-events-none fixed inset-x-0 top-0 z-50 h-[3px] overflow-hidden bg-navy-950/10"
    >
      <div className="gold-pill-gradient top-progress-indicator h-full w-1/3 rounded-full shadow-gold" />
    </div>
  );
}
