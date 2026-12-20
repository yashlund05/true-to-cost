import { useState } from 'react';

interface CashFlowChartProps {
  netDisbursedInr: number;
  emiInr: number;
  tenureMonths: number;
}

export function CashFlowChart({
  netDisbursedInr,
  emiInr,
  tenureMonths,
}: CashFlowChartProps) {
  const [hoveredMonth, setHoveredMonth] = useState<number | null>(null);

  const shownMonths = Math.min(tenureMonths, 12);
  const maxVal = Math.max(netDisbursedInr, emiInr, 1);
  const totalRepaid = emiInr * tenureMonths;
  const totalCost = Math.max(0, totalRepaid - netDisbursedInr);
  const principalSharePct = Math.round((netDisbursedInr / Math.max(totalRepaid, 1)) * 100);
  const costSharePct = Math.max(0, 100 - principalSharePct);

  const activeLabel =
    hoveredMonth === null
      ? null
      : hoveredMonth === 0
        ? `M0 Inflow: +₹${netDisbursedInr.toLocaleString('en-IN')}`
        : `M${hoveredMonth} EMI: -₹${emiInr.toLocaleString('en-IN')} · Cumulative: ₹${(emiInr * hoveredMonth).toLocaleString('en-IN')}`;

  return (
    <div className="rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] p-5 shadow-[0_1px_3px_rgba(24,22,20,0.04)]">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[#CCC9C0] pb-3">
        <div>
          <h4 className="font-display text-sm font-semibold text-[#121211]">
            Monthly cash-flow schedule
          </h4>
          <p className="mt-0.5 text-xs text-[#4F4E4A]">
            {activeLabel ? (
              <span className="font-mono font-medium text-[#6E1423]">{activeLabel}</span>
            ) : (
              `Hover any bar to inspect Month 0 net inflow vs ${tenureMonths} monthly EMIs`
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-4 font-mono text-xs tabular-nums">
          <span className="text-[#184E59]">
            Inflow: +₹{netDisbursedInr.toLocaleString('en-IN')}
          </span>
          <span className="text-[#C94A29]">
            Total repaid: -₹{totalRepaid.toLocaleString('en-IN')}
          </span>
          <span className="font-semibold text-[#121211]">
            Net cost: ₹{totalCost.toLocaleString('en-IN')}
          </span>
        </div>
      </div>

      {/* Interactive Bar Schedule */}
      <div className="mt-4 flex h-40 items-end gap-2 border-b border-[#CCC9C0] pb-2 pt-4">
        <button
          type="button"
          onMouseEnter={() => setHoveredMonth(0)}
          onMouseLeave={() => setHoveredMonth(null)}
          onFocus={() => setHoveredMonth(0)}
          onBlur={() => setHoveredMonth(null)}
          className="group flex flex-1 flex-col items-center gap-1.5 focus:outline-none"
          aria-label={`Month 0 inflow ₹${netDisbursedInr.toLocaleString('en-IN')}`}
        >
          <span className="font-mono text-[9px] tabular-nums text-[#184E59] opacity-85 group-hover:opacity-100">
            +{(netDisbursedInr / 1000).toFixed(0)}k
          </span>
          <div
            className={`w-full rounded-t transition-all duration-150 ${
              hoveredMonth === 0 ? 'bg-[#113A42] ring-2 ring-[#184E59]/30' : 'bg-[#184E59]'
            }`}
            style={{ height: `${Math.max(24, Math.round((netDisbursedInr / maxVal) * 96))}px` }}
          />
          <span className="font-mono text-[10px] font-medium text-[#184E59]">M0</span>
        </button>

        {Array.from({ length: shownMonths }, (_, i) => {
          const m = i + 1;
          const isActive = hoveredMonth === m;
          const barHeight = Math.max(18, Math.round((emiInr / maxVal) * 96));
          return (
            <button
              type="button"
              key={m}
              onMouseEnter={() => setHoveredMonth(m)}
              onMouseLeave={() => setHoveredMonth(null)}
              onFocus={() => setHoveredMonth(m)}
              onBlur={() => setHoveredMonth(null)}
              className="group flex flex-1 flex-col items-center gap-1.5 focus:outline-none"
              aria-label={`Month ${m} EMI ₹${emiInr.toLocaleString('en-IN')}`}
            >
              <span
                className={`font-mono text-[9px] tabular-nums transition-opacity duration-150 ${
                  isActive ? 'text-[#C94A29] opacity-100' : 'text-[#706E68] opacity-0 group-hover:opacity-100'
                }`}
              >
                -{(emiInr / 1000).toFixed(1)}k
              </span>
              <div
                className={`w-full rounded-t border transition-all duration-150 ${
                  isActive
                    ? 'border-[#C94A29] bg-[#C94A29]/45'
                    : 'border-[#C94A29]/45 bg-[#C94A29]/22'
                }`}
                style={{ height: `${barHeight}px` }}
              />
              <span
                className={`font-mono text-[10px] ${
                  isActive ? 'font-semibold text-[#C94A29]' : 'text-[#706E68]'
                }`}
              >
                M{m}
              </span>
            </button>
          );
        })}
      </div>

      {/* Cost Anatomy Proportion Strip */}
      <div className="mt-4">
        <div className="mb-1.5 flex items-center justify-between font-mono text-[11px] tabular-nums">
          <span className="text-[#184E59]">
            Net cash received ({principalSharePct}%)
          </span>
          <span className="text-[#C94A29]">
            Total borrowing cost ({costSharePct}%)
          </span>
        </div>
        <div className="flex h-2 w-full overflow-hidden rounded-full bg-[#DFDDD6]">
          <div
            className="h-full bg-[#184E59] transition-all duration-300"
            style={{ width: `${principalSharePct}%` }}
          />
          <div
            className="h-full bg-[#C94A29] transition-all duration-300"
            style={{ width: `${costSharePct}%` }}
          />
        </div>
      </div>
    </div>
  );
}
