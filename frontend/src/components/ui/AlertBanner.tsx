import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export type AlertKind = 'error' | 'success' | 'warning' | 'info';

const ALERT_STYLES: Record<AlertKind, { container: string; icon: typeof Info; iconClass: string }> = {
  error: {
    container: 'border-rose-200 bg-rose-50 text-rose-900',
    icon: AlertCircle,
    iconClass: 'text-rose-600',
  },
  success: {
    container: 'border-emerald-200 bg-emerald-50 text-emerald-900',
    icon: CheckCircle2,
    iconClass: 'text-emerald-600',
  },
  warning: {
    container: 'border-amber-200 bg-amber-50 text-amber-900',
    icon: AlertTriangle,
    iconClass: 'text-amber-600',
  },
  info: {
    container: 'border-sky-200 bg-sky-50 text-sky-900',
    icon: Info,
    iconClass: 'text-sky-600',
  },
};

interface AlertBannerProps {
  kind: AlertKind;
  title: string;
  detail: string;
  onDismiss?: () => void;
  className?: string;
}

export function AlertBanner({ kind, title, detail, onDismiss, className = '' }: AlertBannerProps) {
  const style = ALERT_STYLES[kind];
  const Icon = style.icon;

  return (
    <div
      role={kind === 'error' ? 'alert' : 'status'}
      aria-live={kind === 'error' ? 'assertive' : 'polite'}
      className={`alert-enter no-print flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs shadow-card ${style.container} ${className}`}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${style.iconClass}`} />
        <div className="min-w-0">
          <p className="font-semibold">{title}</p>
          <p className="mt-0.5 break-words opacity-90">{detail}</p>
        </div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded-lg p-1 opacity-60 transition-opacity hover:bg-black/5 hover:opacity-100"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}
