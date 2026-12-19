import type { ReactNode } from 'react';

export type StatDeltaTone = 'positive' | 'negative' | 'warning' | 'neutral';

const DELTA_LIGHT: Record<StatDeltaTone, string> = {
  positive: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  negative: 'bg-rose-50 text-rose-700 border-rose-200',
  warning: 'bg-amber-50 text-amber-800 border-amber-200',
  neutral: 'bg-surface-muted text-slate-600 border-line',
};

const DELTA_DARK: Record<StatDeltaTone, string> = {
  positive: 'bg-emerald-500/20 text-emerald-300 border-emerald-400/30',
  negative: 'bg-rose-500/20 text-rose-200 border-rose-400/30',
  warning: 'bg-amber-400/20 text-amber-200 border-amber-300/30',
  neutral: 'bg-white/10 text-slate-200 border-white/15',
};

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon?: ReactNode;
  delta?: string;
  deltaTone?: StatDeltaTone;
  footnote?: ReactNode;
  variant?: 'default' | 'hero' | 'highlight' | 'gold';
  badge?: ReactNode;
  className?: string;
}

export function StatCard({
  label,
  value,
  icon,
  delta,
  deltaTone = 'neutral',
  footnote,
  variant = 'default',
  badge,
  className = '',
}: StatCardProps) {
  const isHero = variant === 'hero';
  const isGold = variant === 'gold';
  const isHighlight = variant === 'highlight';

  return (
    <div
      className={`group flex flex-col justify-between rounded-2xl border p-5 transition-all duration-200 ${
        isHero
          ? 'vantage-navy-surface border-navy-800 text-white shadow-elevated hover:-translate-y-0.5'
          : isGold
            ? 'border-line bg-white text-navy-950 shadow-card hover:-translate-y-0.5 hover:border-teal-300 hover:shadow-card-hover'
            : isHighlight
              ? 'border-teal-200 bg-gradient-to-br from-white to-teal-50/70 text-navy-950 shadow-card hover:-translate-y-0.5 hover:shadow-card-hover'
              : 'border-line bg-white text-navy-950 shadow-card hover:-translate-y-0.5 hover:border-line-strong hover:shadow-card-hover'
      } ${className}`}
    >
      <div className="flex items-start justify-between gap-2">
        {icon ? (
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition-all duration-300 group-hover:-translate-y-0.5 group-hover:scale-105 group-hover:shadow-card-hover ${
              isHero
                ? 'border-teal-300/40 bg-teal-400/15 text-teal-300'
                : isGold || isHighlight
                  ? 'gold-pill-gradient border-teal-200 text-navy-950 shadow-gold'
                  : 'border-navy-900 bg-navy-950 text-white shadow-card'
            }`}
          >
            {icon}
          </div>
        ) : (
          <span
            className={`text-[11px] font-semibold uppercase tracking-[0.04em] ${
              isHero ? 'text-teal-300' : isHighlight ? 'text-teal-700' : 'text-slate-500'
            }`}
          >
            {label}
          </span>
        )}
        {badge}
      </div>

      <div className="mt-4">
        {icon && (
          <p
            className={`text-xs font-medium ${
              isHero ? 'text-slate-300' : 'text-slate-500'
            }`}
          >
            {label}
          </p>
        )}
        <div
          className={`tabular-nums mt-1 text-[26px] font-semibold leading-tight tracking-[-0.025em] sm:text-[28px] ${
            isHero ? 'text-white' : 'text-navy-950'
          }`}
        >
          {value}
        </div>
      </div>

      {(delta || footnote) && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {delta && (
            <span
              className={`tabular-nums inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                isHero ? DELTA_DARK[deltaTone] : DELTA_LIGHT[deltaTone]
              }`}
            >
              {delta}
            </span>
          )}
          {footnote && (
            <span className={`text-xs ${isHero ? 'text-slate-300' : 'text-slate-500'}`}>
              {footnote}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
