import { useRef, useState } from 'react';
import { FileSpreadsheet, FileText } from 'lucide-react';

export function AfterimageSeamCompare() {
  const [splitPct, setSplitPct] = useState(50);
  const [dragging, setDragging] = useState(false);
  const stageRef = useRef<HTMLDivElement>(null);

  const updateFromClientX = (clientX: number) => {
    const el = stageRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const pct = Math.round(((clientX - rect.left) / rect.width) * 100);
    setSplitPct(Math.max(8, Math.min(92, pct)));
  };

  return (
    <div className="rounded-xl border border-[#CCC9C0] bg-[#FAF9F6] p-5 shadow-[0_12px_36px_rgba(24,22,20,0.08)]">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-xs text-[#4F4E4A]">
        <span>Drag across the card or slide the seam to compare</span>
        <span className="font-mono font-medium tabular-nums text-[#6E1423]">
          {splitPct}% / {100 - splitPct}%
        </span>
      </div>

      <div
        ref={stageRef}
        onPointerDown={(e) => {
          setDragging(true);
          e.currentTarget.setPointerCapture(e.pointerId);
          updateFromClientX(e.clientX);
        }}
        onPointerMove={(e) => {
          if (dragging) updateFromClientX(e.clientX);
        }}
        onPointerUp={() => setDragging(false)}
        onPointerCancel={() => setDragging(false)}
        className="relative h-[260px] w-full cursor-ew-resize select-none overflow-hidden rounded-lg border border-[#CCC9C0] bg-[#EAE9E4]"
      >
        {/* RIGHT / UNDER LAYER: Actual Bank Credit */}
        <div className="absolute inset-0 flex flex-col justify-between bg-[#FDF6F5] p-5">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-2 font-mono text-xs font-medium text-[#C94A29]">
              <FileSpreadsheet className="h-4 w-4" strokeWidth={1.75} />
              Bank statement reality
            </span>
            <span className="font-mono text-xs text-[#C94A29]">Actual credit</span>
          </div>

          <div className="grid grid-cols-2 gap-8 border-y border-[#F3D8D5] py-4 font-mono tabular-nums">
            <div className="pr-2">
              <div className="text-xs text-[#4F4E4A]">Effective APR</div>
              <div className="mt-1 text-3xl font-semibold text-[#C94A29]">37.84%</div>
              <div className="mt-1 text-[11px] text-[#4F4E4A]">nominal: 32.51%</div>
            </div>
            <div className="pl-2">
              <div className="text-xs text-[#4F4E4A]">Net cash credited</div>
              <div className="mt-1 text-3xl font-semibold text-[#184E59]">₹1,36,800</div>
              <div className="mt-1 text-[11px] text-[#C94A29]">-₹13,200 withheld</div>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-[#4F4E4A]">
            <span>Includes ₹6,400 unconsented insurance + ₹4,300 fees</span>
            <span className="font-mono font-medium text-[#C94A29]">+19.34 pp gap</span>
          </div>
        </div>

        {/* LEFT / CLIPPED OVERLAY: Disclosed KFS */}
        <div
          className="absolute inset-0 flex flex-col justify-between bg-[#FAF9F6] p-5"
          style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-2 font-mono text-xs font-medium text-[#121211]">
              <FileText className="h-4 w-4 text-[#6E1423]" strokeWidth={1.75} />
              Key Fact Statement
            </span>
            <span className="font-mono text-xs text-[#706E68]">Lender disclosure</span>
          </div>

          <div className="grid grid-cols-2 gap-8 border-y border-[#CCC9C0] py-4 font-mono tabular-nums">
            <div className="pr-2">
              <div className="text-xs text-[#4F4E4A]">Disclosed APR</div>
              <div className="mt-1 text-3xl font-semibold text-[#121211]">18.50%</div>
              <div className="mt-1 text-[11px] text-[#706E68]">12 monthly EMIs</div>
            </div>
            <div className="pl-2">
              <div className="text-xs text-[#4F4E4A]">Sanctioned principal</div>
              <div className="mt-1 text-3xl font-semibold text-[#121211]">₹1,50,000</div>
              <div className="mt-1 text-[11px] text-[#706E68]">₹2,500 stated fee</div>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-[#4F4E4A]">
            <span>Stated on pre-sanction summary</span>
            <span className="font-mono text-[#121211]">0 hidden charges</span>
          </div>
        </div>

        {/* Vertical Seam Line */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 z-20 w-[2px] bg-[#6E1423]"
          style={{ left: `${splitPct}%` }}
        >
          <div className="absolute left-1/2 top-1/2 flex h-7 w-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-[#6E1423] bg-[#FAF9F6] font-mono text-[10px] text-[#6E1423] shadow-sm transition-transform duration-150">
            ↔
          </div>
        </div>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <span className="font-mono text-[11px] text-[#4F4E4A]">KFS</span>
        <input
          type="range"
          min={8}
          max={92}
          value={splitPct}
          aria-label="Slide comparison seam between disclosed KFS and bank credit"
          onChange={(e) => setSplitPct(Number(e.target.value))}
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-[#DFDDD6] accent-[#6E1423]"
        />
        <span className="font-mono text-[11px] text-[#C94A29]">Bank</span>
      </div>
    </div>
  );
}
