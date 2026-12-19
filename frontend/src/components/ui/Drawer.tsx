import { useEffect, useRef, useState, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { MOTION_DURATION } from '../../lib/motion';

interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  maxWidthClass?: string;
  ariaLabel: string;
  children: ReactNode;
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  icon,
  maxWidthClass = 'max-w-lg',
  ariaLabel,
  children,
}: DrawerProps) {
  const [rendered, setRendered] = useState(open);
  const [closing, setClosing] = useState(false);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (open) {
      setRendered(true);
      setClosing(false);
      return;
    }
    if (!rendered) return;
    setClosing(true);
    const timer = window.setTimeout(() => {
      setRendered(false);
      setClosing(false);
    }, MOTION_DURATION.exit);
    return () => window.clearTimeout(timer);
  }, [open, rendered]);

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeBtnRef.current?.focus();

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);

    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
      previousFocusRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!rendered) return null;

  return (
    <div
      className={`${
        closing ? 'modal-backdrop-exit' : 'modal-backdrop-enter'
      } no-print fixed inset-0 z-50 flex justify-end bg-navy-950/45 backdrop-blur-[2px]`}
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={ariaLabel}
    >
      <div
        className={`${
          closing ? 'drawer-panel-exit' : 'drawer-panel-enter'
        } flex h-full w-full flex-col border-l border-line bg-surface-canvas shadow-elevated ${maxWidthClass}`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-navy-800 bg-navy-950 px-5 py-4 text-white">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              {icon}
              <h2 className="truncate text-[15px] font-semibold tracking-[-0.015em]">{title}</h2>
            </div>
            {subtitle && (
              <div className="mt-1 truncate font-mono text-[11px] text-slate-300">{subtitle}</div>
            )}
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label={`Close ${ariaLabel}`}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-navy-700 bg-navy-900 text-slate-300 hover:border-teal-400 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex min-h-0 flex-1 flex-col">{children}</div>
      </div>
    </div>
  );
}
