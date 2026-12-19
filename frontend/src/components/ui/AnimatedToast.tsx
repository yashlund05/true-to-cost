import { useEffect, useState } from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export type ToastKind = 'success' | 'error' | 'warning' | 'info';

const TOAST_STYLES: Record<ToastKind, { border: string; icon: typeof Info; iconClass: string; bar: string }> = {
  success: { border: 'border-emerald-200', icon: CheckCircle2, iconClass: 'text-emerald-600', bar: 'bg-emerald-500' },
  error: { border: 'border-rose-200', icon: AlertCircle, iconClass: 'text-rose-600', bar: 'bg-rose-500' },
  warning: { border: 'border-amber-200', icon: AlertTriangle, iconClass: 'text-amber-600', bar: 'bg-amber-500' },
  info: { border: 'border-sky-200', icon: Info, iconClass: 'text-sky-600', bar: 'bg-sky-500' },
};

export interface ToastItem {
  id: string;
  kind: ToastKind;
  title: string;
  detail?: string;
  durationMs?: number;
}

interface AnimatedToastProps {
  toast: ToastItem | null;
  onDismiss: () => void;
}

export function AnimatedToast({ toast, onDismiss }: AnimatedToastProps) {
  const [visibleId, setVisibleId] = useState<string | null>(null);

  useEffect(() => {
    if (!toast) {
      setVisibleId(null);
      return;
    }
    setVisibleId(toast.id);
    if (toast.durationMs === 0) return;
    const ms = toast.durationMs ?? (toast.kind === 'error' ? 7000 : 4500);
    const t = window.setTimeout(() => onDismiss(), ms);
    return () => window.clearTimeout(t);
  }, [toast, onDismiss]);

  if (!toast || visibleId !== toast.id) return null;

  const style = TOAST_STYLES[toast.kind];
  const Icon = style.icon;
  const durationMs = toast.durationMs ?? (toast.kind === 'error' ? 7000 : 4500);

  return (
    <div
      key={toast.id}
      role={toast.kind === 'error' ? 'alert' : 'status'}
      aria-live={toast.kind === 'error' ? 'assertive' : 'polite'}
      className={`toast-enter no-print fixed bottom-5 right-5 z-50 w-[min(360px,calc(100vw-2.5rem))] overflow-hidden rounded-2xl border bg-white shadow-elevated ${style.border}`}
    >
      <div className="flex items-start gap-3 px-4 py-3.5">
        <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${style.iconClass}`} />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-navy-950">{toast.title}</p>
          {toast.detail && (
            <p className="mt-0.5 break-words text-[11px] leading-relaxed text-slate-600">
              {toast.detail}
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded-md p-1 text-slate-400 hover:bg-surface-muted hover:text-navy-950"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
      {durationMs > 0 && (
        <div className="h-[2.5px] w-full bg-surface-muted">
          <div
            className={`toast-progress-bar h-full ${style.bar}`}
            style={{ animationDuration: `${durationMs}ms` }}
          />
        </div>
      )}
    </div>
  );
}
