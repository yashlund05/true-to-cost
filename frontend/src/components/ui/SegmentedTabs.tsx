import type { ReactNode } from 'react';

export interface SegmentedTabItem<T extends string> {
  id: T;
  label: string;
  count?: number;
  icon?: ReactNode;
  badge?: ReactNode;
}

interface SegmentedTabsProps<T extends string> {
  items: Array<SegmentedTabItem<T>>;
  activeId: T;
  onChange: (id: T) => void;
  variant?: 'pills' | 'underline';
  ariaLabel: string;
  className?: string;
}

export function SegmentedTabs<T extends string>({
  items,
  activeId,
  onChange,
  variant = 'pills',
  ariaLabel,
  className = '',
}: SegmentedTabsProps<T>) {
  if (variant === 'underline') {
    return (
      <div
        role="tablist"
        aria-label={ariaLabel}
        className={`flex gap-1 overflow-x-auto border-b border-line ${className}`}
      >
        {items.map((item) => {
          const active = item.id === activeId;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChange(item.id)}
              className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-xs font-medium transition-colors ${
                active
                  ? 'border-teal-600 text-navy-950'
                  : 'border-transparent text-slate-500 hover:border-line-strong hover:text-navy-900'
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.count !== undefined && (
                <span
                  className={`tabular-nums rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                    active ? 'bg-teal-50 text-teal-800' : 'bg-surface-muted text-slate-600'
                  }`}
                >
                  {item.count}
                </span>
              )}
              {item.badge}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={`inline-flex max-w-full items-center gap-1 overflow-x-auto rounded-full border border-line bg-surface-muted p-1 ${className}`}
    >
      {items.map((item) => {
        const active = item.id === activeId;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.id)}
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition-all duration-150 ${
              active
                ? 'bg-navy-900 text-white shadow-card'
                : 'text-slate-600 hover:bg-white/70 hover:text-navy-950'
            }`}
          >
            {item.icon}
            <span>{item.label}</span>
            {item.count !== undefined && (
              <span
                className={`tabular-nums rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                  active ? 'bg-white/15 text-teal-200' : 'bg-white text-slate-600'
                }`}
              >
                {item.count}
              </span>
            )}
            {item.badge}
          </button>
        );
      })}
    </div>
  );
}
