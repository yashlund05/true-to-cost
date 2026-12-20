import { useRef } from 'react';
import gsap from 'gsap';
import { useGSAP } from '@gsap/react';
import { Calculator, FileSpreadsheet, FileText, ShieldAlert } from 'lucide-react';

gsap.registerPlugin(useGSAP);

export function Hero3DEvidenceStack() {
  const stageRef = useRef<HTMLDivElement>(null);
  const stackRef = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();

      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const stage = stageRef.current;
        const stack = stackRef.current;
        if (!stage || !stack) return;

        gsap.set(stack, { rotateX: 8, rotateY: -12, transformPerspective: 1400 });

        const rotXTo = gsap.quickTo(stack, 'rotateX', { duration: 0.55, ease: 'power3.out' });
        const rotYTo = gsap.quickTo(stack, 'rotateY', { duration: 0.55, ease: 'power3.out' });
        const xTo = gsap.quickTo(stack, 'x', { duration: 0.55, ease: 'power3.out' });
        const yTo = gsap.quickTo(stack, 'y', { duration: 0.55, ease: 'power3.out' });

        const onMove = (e: MouseEvent) => {
          const rect = stage.getBoundingClientRect();
          const nx = (e.clientX - rect.left) / rect.width - 0.5;
          const ny = (e.clientY - rect.top) / rect.height - 0.5;
          rotYTo(-12 + nx * 18);
          rotXTo(8 - ny * 14);
          xTo(nx * 14);
          yTo(ny * 10);
        };

        const onLeave = () => {
          rotXTo(8);
          rotYTo(-12);
          xTo(0);
          yTo(0);
        };

        stage.addEventListener('mousemove', onMove);
        stage.addEventListener('mouseleave', onLeave);

        return () => {
          stage.removeEventListener('mousemove', onMove);
          stage.removeEventListener('mouseleave', onLeave);
        };
      });

      return () => mm.revert();
    },
    { scope: stageRef },
  );

  return (
    <div
      ref={stageRef}
      className="perspective-1400 relative flex min-h-[370px] w-full items-center justify-center py-6 lg:min-h-[420px]"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-4 rounded-xl border border-[#CCC9C0] bg-[#DFDDD6]/55"
      />

      <div
        ref={stackRef}
        className="preserve-3d relative h-[280px] w-full max-w-[400px] will-change-transform"
      >
        {/* Layer 1 (Back): KFS PDF */}
        <div
          className="preserve-3d absolute inset-x-4 top-0 rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] p-4 shadow-[0_10px_24px_rgba(24,22,20,0.08)]"
          style={{ transform: 'translateZ(10px) translateY(-16px) translateX(-14px)' }}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-mono text-[11px] text-[#121211]">
              <FileText className="h-3.5 w-3.5 text-[#6E1423]" strokeWidth={1.75} />
              <span>KFS_ApexFin_2026.pdf</span>
            </div>
            <span className="rounded border border-[#CCC9C0] bg-[#EAE9E4] px-1.5 py-0.5 font-mono text-[10px] text-[#4F4E4A]">
              DISCLOSED
            </span>
          </div>
          <div className="mt-3 flex items-baseline justify-between border-t border-[#DFDDD6] pt-2.5 font-mono">
            <span className="text-xs text-[#4F4E4A]">KFS Stated APR</span>
            <span className="text-lg font-semibold tabular-nums text-[#121211]">18.50%</span>
          </div>
        </div>

        {/* Layer 2 (Middle): Bank Statement */}
        <div
          className="preserve-3d absolute inset-x-2 top-16 rounded-lg border border-[#B5B1A6] bg-[#FAF9F6] p-4 shadow-[0_14px_30px_rgba(24,22,20,0.1)]"
          style={{ transform: 'translateZ(50px) translateY(8px)' }}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-mono text-[11px] text-[#9A5B13]">
              <FileSpreadsheet className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span>HDFC_Stmt_Nov2026.pdf</span>
            </div>
            <span className="rounded border border-[#FDE68A] bg-[#FFFBEB] px-1.5 py-0.5 font-mono text-[10px] text-[#9A5B13]">
              -₹13,200 GAP
            </span>
          </div>
          <div className="mt-3 space-y-1.5 border-t border-[#DFDDD6] pt-2.5 font-mono text-xs tabular-nums">
            <div className="flex justify-between">
              <span className="text-[#4F4E4A]">Sanctioned Principal</span>
              <span className="text-[#121211]">₹1,50,000</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#4F4E4A]">Actual Bank Credit</span>
              <span className="font-semibold text-[#6E1423]">₹1,36,800</span>
            </div>
          </div>
        </div>

        {/* Layer 3 (Front): Python Deterministic IRR Verdict */}
        <div
          className="preserve-3d absolute inset-x-0 top-36 rounded-lg border border-[#C94A29]/45 bg-[#FAF9F6] p-4 shadow-[0_20px_42px_rgba(24,22,20,0.14)]"
          style={{ transform: 'translateZ(95px) translateY(16px) translateX(12px)' }}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-mono text-[11px] font-medium text-[#6E1423]">
              <Calculator className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span>PYTHON IRR ENGINE · ADR-004</span>
            </div>
            <span className="inline-flex items-center gap-1 rounded border border-[#FECACA] bg-[#FEF2F2] px-1.5 py-0.5 font-mono text-[10px] text-[#C94A29]">
              <ShieldAlert className="h-3 w-3" strokeWidth={1.75} />
              R1 +1,934 bps
            </span>
          </div>
          <div className="mt-3 flex items-baseline justify-between border-t border-[#DFDDD6] pt-3">
            <div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-[#4F4E4A]">
                True Effective APR
              </div>
              <div className="font-mono text-2xl font-semibold tabular-nums text-[#C94A29]">
                37.84%
              </div>
            </div>
            <div className="text-right font-mono text-[11px]">
              <div className="text-[#4F4E4A]">nominal: 32.51%</div>
              <div className="font-medium text-[#6E1423]">RB-IOS: ELIGIBLE</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
