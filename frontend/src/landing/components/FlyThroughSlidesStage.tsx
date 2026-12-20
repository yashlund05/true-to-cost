import { useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { useGSAP } from '@gsap/react';
import { useLenis } from 'lenis/react';
import { Calculator, FileSpreadsheet, FileText, Lock, ShieldCheck, Smartphone } from 'lucide-react';
import { AfterimageSeamCompare } from './AfterimageSeamCompare';
import { Hero3DEvidenceStack } from './Hero3DEvidenceStack';
import { BlurText } from './react-bits/BlurText';

gsap.registerPlugin(ScrollTrigger, useGSAP);

const SLIDE_META = [
  { id: '01', label: 'Opening comparison', accent: '#0B1B36' },
  { id: '02', label: 'Gemini reads documents', accent: '#475569' },
  { id: '03', label: 'Python calculates APR', accent: '#C94A29' },
  { id: '04', label: 'You approve findings', accent: '#0B1B36' },
];

export function FlyThroughSlidesStage({
  onJumpToWorkbench,
}: {
  onJumpToWorkbench: () => void;
}) {
  const stageRef = useRef<HTMLElement>(null);
  const slidesRef = useRef<(HTMLDivElement | null)[]>([]);
  const stRef = useRef<ScrollTrigger | null>(null);
  const [activeSlide, setActiveSlide] = useState(0);
  const lenis = useLenis();

  useGSAP(
    () => {
      const mm = gsap.matchMedia();

      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const stage = stageRef.current;
        const slides = slidesRef.current.filter(Boolean) as HTMLDivElement[];
        if (!stage || slides.length !== 4) return;

        gsap.set(slides[0], { z: 0, scale: 1, opacity: 1, rotateX: 0, pointerEvents: 'auto' });
        for (let i = 1; i < slides.length; i++) {
          gsap.set(slides[i], {
            z: -420,
            scale: 0.84,
            opacity: 0,
            rotateX: 7,
            pointerEvents: 'none',
          });
        }

        const tl = gsap.timeline({
          scrollTrigger: {
            trigger: stage,
            start: 'top 58px',
            end: '+=2700',
            pin: true,
            scrub: 0.8,
            snap: {
              snapTo: [0, 0.333, 0.666, 1],
              duration: { min: 0.25, max: 0.55 },
              ease: 'power2.inOut',
            },
            onUpdate: (self) => {
              const p = self.progress;
              const idx = p < 0.17 ? 0 : p < 0.5 ? 1 : p < 0.83 ? 2 : 3;
              setActiveSlide((prev) => (prev === idx ? prev : idx));
            },
          },
        });

        stRef.current = tl.scrollTrigger ?? null;

        tl.to(
          slides[0],
          { z: 280, scale: 1.14, opacity: 0, rotateX: -5, pointerEvents: 'none', duration: 1, ease: 'power2.inOut' },
          0,
        )
          .to(
            slides[1],
            { z: 0, scale: 1, opacity: 1, rotateX: 0, pointerEvents: 'auto', duration: 1, ease: 'power2.inOut' },
            0.15,
          )
          .to(
            slides[1],
            { z: 280, scale: 1.14, opacity: 0, rotateX: -5, pointerEvents: 'none', duration: 1, ease: 'power2.inOut' },
            1.3,
          )
          .to(
            slides[2],
            { z: 0, scale: 1, opacity: 1, rotateX: 0, pointerEvents: 'auto', duration: 1, ease: 'power2.inOut' },
            1.45,
          )
          .to(
            slides[2],
            { z: 280, scale: 1.14, opacity: 0, rotateX: -5, pointerEvents: 'none', duration: 1, ease: 'power2.inOut' },
            2.6,
          )
          .to(
            slides[3],
            { z: 0, scale: 1, opacity: 1, rotateX: 0, pointerEvents: 'auto', duration: 1, ease: 'power2.inOut' },
            2.75,
          );
      });

      return () => mm.revert();
    },
    { scope: stageRef },
  );

  const jumpToSlide = (idx: number) => {
    const st = stRef.current;
    if (!st) return;
    const progressTargets = [0, 0.333, 0.666, 1];
    const targetY = st.start + (st.end - st.start) * progressTargets[idx];
    if (lenis) {
      lenis.scrollTo(targetY, { duration: 1.1 });
    } else {
      window.scrollTo({ top: targetY, behavior: 'smooth' });
    }
  };

  return (
    <section
      ref={stageRef}
      id="flythrough"
      className="relative z-10 border-b border-[#E2E7F0]"
    >
      <div className="perspective-1400 relative mx-auto flex min-h-[calc(100svh-58px)] max-w-7xl items-center px-4 py-8 sm:px-6 lg:pr-20">
        {/* Right-Side Slide Rail */}
        <nav
          aria-label="3D Fly-Through Slides"
          className="fixed right-4 top-1/2 z-30 hidden -translate-y-1/2 flex-col gap-2 rounded-lg border border-[#E2E7F0] bg-[#FFFFFF]/95 p-2 shadow-sm lg:flex"
        >
          {SLIDE_META.map((s, idx) => {
            const active = activeSlide === idx;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => jumpToSlide(idx)}
                title={s.label}
                className={`flex items-center gap-2 rounded px-2 py-1.5 text-left font-mono text-[10px] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36] ${
                  active ? 'bg-[#EEF1F6] font-semibold text-[#0B1B36]' : 'text-[#64748B] hover:text-[#0B1B36]'
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full transition-transform"
                  style={{
                    backgroundColor: active ? s.accent : '#CBD3E1',
                    transform: active ? 'scale(1.25)' : 'scale(1)',
                  }}
                />
                <span>{s.id}</span>
              </button>
            );
          })}
        </nav>

        <div className="preserve-3d relative h-[600px] w-full sm:h-[540px]">
          {/* SLIDE 1: Hero + Afterimage Seam Comparison */}
          <div
            ref={(el) => {
              slidesRef.current[0] = el;
            }}
            className="preserve-3d backface-hidden absolute inset-0 flex items-center"
          >
            <div className="grid w-full grid-cols-1 items-center gap-8 lg:grid-cols-12">
              <div className="lg:col-span-6">
                <h1 className="font-display text-3xl font-semibold tracking-[-0.03em] text-[#0B1B36] sm:text-5xl sm:leading-[1.06]">
                  <BlurText text="Compare what your lender disclosed against what you paid." />
                </h1>

                <p className="mt-4 max-w-xl text-sm leading-relaxed text-[#475569] sm:text-base">
                  True-To-Cost checks your Key Fact Statement against your bank credit and app
                  offer screenshot, calculates your effective APR in Python, and prepares an
                  RB-IOS complaint only after you approve each finding.
                </p>

                <div className="mt-6 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    onClick={onJumpToWorkbench}
                    className="rounded-md bg-[#0B1B36] px-5 py-2.5 text-xs font-semibold text-[#F4F6FA] transition-colors hover:bg-[#1C396B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
                  >
                    Audit loan KFS
                  </button>
                  <button
                    type="button"
                    onClick={() => jumpToSlide(1)}
                    className="rounded-md border border-[#CBD3E1] bg-[#FFFFFF] px-4 py-2.5 text-xs font-medium text-[#0B1B36] transition-colors hover:border-[#0B1B36] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
                  >
                    Inspect 3D pipeline
                  </button>
                </div>
              </div>

              <div className="lg:col-span-6">
                <AfterimageSeamCompare />
              </div>
            </div>
          </div>

          {/* SLIDE 2: Gemini Reads (with 3D Stack) */}
          <div
            ref={(el) => {
              slidesRef.current[1] = el;
            }}
            className="preserve-3d backface-hidden absolute inset-0 flex items-center"
          >
            <div className="grid w-full grid-cols-1 items-center gap-8 rounded-xl border border-[#E2E7F0] bg-[#FFFFFF] p-6 shadow-[0_18px_48px_rgba(24,22,20,0.08)] sm:p-8 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-7">
                <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#0B1B36] sm:text-3xl">
                  Gemini reads all three records and anchors every number
                </h2>
                <p className="text-sm leading-relaxed text-[#475569]">
                  Documents are treated as untrusted input. Each extracted fee, APR, and
                  disbursal amount keeps its page number and bounding box so you can verify it
                  against the source.
                </p>

                <div className="space-y-2.5 pt-2">
                  {[
                    {
                      Icon: FileText,
                      color: '#0B1B36',
                      file: 'KFS_ApexFin_2026_11.pdf',
                      fact: 'Disclosed 18.50% APR and ₹2,500 processing fee',
                    },
                    {
                      Icon: FileSpreadsheet,
                      color: '#0B1B36',
                      file: 'HDFC_Stmt_Nov2026.pdf',
                      fact: 'Credited ₹1,36,800 instead of ₹1,50,000 sanctioned',
                    },
                    {
                      Icon: Smartphone,
                      color: '#C94A29',
                      file: 'App_Offer_Screenshot.png',
                      fact: 'Pre-checked ₹6,400 Credit Shield insurance toggle',
                    },
                  ].map(({ Icon, color, file, fact }) => (
                    <div
                      key={file}
                      className="flex items-center justify-between gap-3 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] px-4 py-3"
                    >
                      <div className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 shrink-0" style={{ color }} strokeWidth={1.75} />
                        <span className="font-mono text-xs font-medium text-[#0B1B36]">{file}</span>
                      </div>
                      <span className="text-xs text-[#475569]">{fact}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-5">
                <Hero3DEvidenceStack />
              </div>
            </div>
          </div>

          {/* SLIDE 3: Python Calculates */}
          <div
            ref={(el) => {
              slidesRef.current[2] = el;
            }}
            className="preserve-3d backface-hidden absolute inset-0 flex items-center"
          >
            <div className="w-full rounded-xl border border-[#E2E7F0] bg-[#FFFFFF] p-6 shadow-[0_18px_48px_rgba(24,22,20,0.08)] sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2E7F0] pb-4">
                <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#0B1B36] sm:text-3xl">
                  Python computes your effective APR without AI guesswork
                </h2>
                <span className="inline-flex items-center gap-1.5 font-mono text-xs font-medium text-[#0B1B36]">
                  <Calculator className="h-4 w-4" strokeWidth={1.75} />
                  IRR tol=1e-10
                </span>
              </div>

              <div className="mt-6 grid grid-cols-1 gap-5 md:grid-cols-12">
                <div className="rounded-lg border border-[#E2E7F0] bg-[#F4F6FA] p-5 md:col-span-5">
                  <div className="text-xs text-[#475569]">Effective annualised APR</div>
                  <div className="mt-2 font-mono text-4xl font-semibold tabular-nums text-[#C94A29]">
                    37.84%
                  </div>
                  <div className="mt-2 flex items-center gap-3 font-mono text-xs">
                    <span className="text-[#475569]">nominal: 32.51%</span>
                    <span className="text-[#CBD3E1]">·</span>
                    <span className="text-[#0B1B36]">disclosed: 18.50%</span>
                  </div>
                  <div className="mt-4 rounded border border-[#E2E7F0] bg-[#FFFFFF] p-3 font-mono text-[11px] text-[#0B1B36]">
                    effective_apr = ((1 + r_m)^12 - 1) * 100
                  </div>
                </div>

                <div className="space-y-3 md:col-span-7">
                  {[
                    {
                      rule: 'R1 · APR mismatch',
                      delta: '+1,934 bps',
                      desc: '₹1,36,800 net disbursal repaid over 12 × ₹13,890 EMIs yields 2.71% monthly IRR.',
                    },
                    {
                      rule: 'R2 · Undisclosed deduction',
                      delta: '+₹6,400',
                      desc: 'Credit Shield insurance was deducted without an explicit borrower opt-in.',
                    },
                    {
                      rule: 'R4 · Marketing claim gap',
                      delta: '-₹10,700',
                      desc: 'App promised ₹1,47,500 disbursal while ₹1,36,800 reached your bank.',
                    },
                  ].map((r) => (
                    <div
                      key={r.rule}
                      className="flex flex-col justify-between gap-2 rounded-lg border border-[#E2E7F0] bg-[#F4F6FA] p-4 sm:flex-row sm:items-center"
                    >
                      <div>
                        <div className="font-mono text-xs font-semibold text-[#0B1B36]">
                          {r.rule}
                        </div>
                        <div className="mt-1 text-xs text-[#475569]">{r.desc}</div>
                      </div>
                      <span className="shrink-0 font-mono text-xs font-semibold tabular-nums text-[#C94A29]">
                        {r.delta}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* SLIDE 4: You Approve */}
          <div
            ref={(el) => {
              slidesRef.current[3] = el;
            }}
            className="preserve-3d backface-hidden absolute inset-0 flex items-center"
          >
            <div className="w-full rounded-xl border border-[#E2E7F0] bg-[#FFFFFF] p-6 shadow-[0_18px_48px_rgba(24,22,20,0.08)] sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2E7F0] pb-4">
                <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#0B1B36] sm:text-3xl">
                  Complaint drafting stays locked until you approve each finding
                </h2>
                <span className="inline-flex items-center gap-1.5 font-mono text-xs font-medium text-[#0B1B36]">
                  <ShieldCheck className="h-4 w-4" strokeWidth={1.75} />
                  HTTP 403 Gate
                </span>
              </div>

              <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="rounded-lg border border-[#E2E7F0] bg-[#F4F6FA] p-4">
                  <div className="flex items-center gap-2 font-mono text-xs font-medium text-[#C94A29]">
                    <Lock className="h-4 w-4" strokeWidth={1.75} />
                    <span>Zero unapproved drafts</span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-[#475569]">
                    Backend returns HTTP 403 if you have zero approvals, stale analysis, or
                    unverified finding IDs.
                  </p>
                </div>

                <div className="rounded-lg border border-[#E2E7F0] bg-[#F4F6FA] p-4">
                  <div className="flex items-center gap-2 font-mono text-xs font-medium text-[#0B1B36]">
                    <ShieldCheck className="h-4 w-4" strokeWidth={1.75} />
                    <span>RB-IOS 2026 check</span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-[#475569]">
                    Deterministic rules check the 30-day lender response window before marking a
                    draft READY_TO_FILE.
                  </p>
                </div>

                <div className="flex flex-col justify-between rounded-lg border border-[#0B1B36]/30 bg-[#EEF1F6] p-4">
                  <p className="text-xs leading-relaxed text-[#0B1B36]">
                    Try the interactive IRR calculator, inspect SourceRef quotes, and test the 403
                    gate below.
                  </p>
                  <button
                    type="button"
                    onClick={onJumpToWorkbench}
                    className="mt-4 w-full rounded-md bg-[#0B1B36] px-4 py-2 text-xs font-semibold text-[#F4F6FA] hover:bg-[#1C396B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
                  >
                    Open workbench
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
