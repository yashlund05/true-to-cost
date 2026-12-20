import { useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { useGSAP } from '@gsap/react';
import { Calculator, FileSearch, ShieldCheck } from 'lucide-react';

gsap.registerPlugin(ScrollTrigger, useGSAP);

const STAGES = [
  {
    num: '01',
    title: 'Gemini Reads Untrusted Artifacts',
    subtitle: 'Multimodal extraction with SourceRef provenance',
    detail:
      'KFS PDFs, skewed bank statements, and app screenshots are parsed into structured JSON. Every number carries a page and bounding-box citation—never hallucinated.',
    metric: '3 Artifacts · 100% Quoted',
    accent: '#38BDF8',
    Icon: FileSearch,
  },
  {
    num: '02',
    title: 'Deterministic Python Calculates APR',
    subtitle: 'IRR solver (tol=1e-10) & R1–R7 rule engine',
    detail:
      'Pure Python solves monthly IRR on actual net cash credited and annualises Effective APR ((1 + r_m)^12 - 1), labelling nominal APR separately.',
    metric: '18.50% -> 37.84% (+19.34 pp)',
    accent: '#14B8A6',
    Icon: Calculator,
  },
  {
    num: '03',
    title: 'You Approve Before Drafting',
    subtitle: '5-Condition HTTP 403 Gate + SHA-256 Audit',
    detail:
      'Complaint drafting is locked behind HTTP 403 APPROVAL_REQUIRED until you review and approve findings. Exports cite only verified facts for RB-IOS 2026.',
    metric: 'HTTP 403 -> READY_TO_FILE',
    accent: '#10B981',
    Icon: ShieldCheck,
  },
];

/**
 * Pinned & scrubbed 3D GSAP ScrollTrigger stage synced with Lenis.
 * Explodes 3D cards in Z/Y space as the user scrolls through the 3 stages.
 */
export function Pinned3DScrollStage() {
  const sectionRef = useRef<HTMLElement>(null);
  const cardsRef = useRef<(HTMLDivElement | null)[]>([]);
  const progressBarRef = useRef<HTMLDivElement>(null);
  const [activeStage, setActiveStage] = useState(0);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();

      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const section = sectionRef.current;
        if (!section) return;

        const cards = cardsRef.current.filter(Boolean) as HTMLDivElement[];
        if (cards.length !== 3) return;

        // Set initial 3D stacked angles
        gsap.set(cards[0], { rotateY: -6, rotateX: 4, z: 0, opacity: 1 });
        gsap.set(cards[1], { rotateY: 6, rotateX: 8, y: 40, opacity: 0.45, scale: 0.94 });
        gsap.set(cards[2], { rotateY: -8, rotateX: 10, y: 80, opacity: 0.3, scale: 0.9 });

        const tl = gsap.timeline({
          scrollTrigger: {
            trigger: section,
            start: 'top 72px',
            end: '+=1300',
            pin: true,
            scrub: 0.75,
            onUpdate: (self) => {
              const p = self.progress;
              if (progressBarRef.current) {
                progressBarRef.current.style.transform = `scaleX(${p})`;
              }
              const idx = p < 0.34 ? 0 : p < 0.68 ? 1 : 2;
              setActiveStage((prev) => (prev === idx ? prev : idx));
            },
          },
        });

        // Transition Stage 1 -> Stage 2 in 3D space
        tl.to(cards[0], { rotateY: 8, rotateX: -4, y: -12, scale: 0.96, opacity: 0.72, duration: 1 }, 0)
          .to(cards[1], { rotateY: 0, rotateX: 0, y: 0, scale: 1.02, opacity: 1, duration: 1 }, 0)
          .to(cards[2], { y: 32, opacity: 0.5, scale: 0.95, duration: 1 }, 0)
          // Transition Stage 2 -> Stage 3 in 3D space
          .to(cards[1], { rotateY: -6, rotateX: -3, scale: 0.97, opacity: 0.78, duration: 1 }, 1)
          .to(cards[2], { rotateY: 0, rotateX: 0, y: 0, scale: 1.03, opacity: 1, duration: 1 }, 1)
          .to(cards[0], { rotateY: 0, rotateX: 0, y: 0, scale: 1, opacity: 0.9, duration: 1 }, 1.2)
          .to(cards[1], { rotateY: 0, rotateX: 0, scale: 1, opacity: 0.95, duration: 1 }, 1.2)
          .to(cards[2], { scale: 1, duration: 0.6 }, 1.6);
      });

      return () => mm.revert();
    },
    { scope: sectionRef },
  );

  return (
    <section
      ref={sectionRef}
      id="architecture"
      className="border-b border-[#1E2D45] bg-[#0D1628]/45 py-12 lg:py-16"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="font-mono text-[11px] uppercase tracking-wider text-[#14B8A6]">
              GSAP 3D Scroll Choreography · Stage {STAGES[activeStage].num} / 03
            </div>
            <h2 className="font-display mt-1 text-2xl font-semibold tracking-[-0.025em] text-[#F1F5F9] sm:text-3xl">
              Separation of Responsibilities
            </h2>
          </div>

          <div className="w-full max-w-xs">
            <div className="mb-1.5 flex justify-between font-mono text-[10px] text-[#94A3B8]">
              <span>SCROLL PROGRESS</span>
              <span className="text-[#14B8A6]">{STAGES[activeStage].subtitle}</span>
            </div>
            <div className="h-1 w-full overflow-hidden rounded-full bg-[#1E2D45]">
              <div
                ref={progressBarRef}
                className="h-full w-full origin-left bg-[#14B8A6]"
                style={{ transform: 'scaleX(0)' }}
              />
            </div>
          </div>
        </div>

        {/* 3D Perspective Grid */}
        <div className="perspective-1400 mt-8 grid grid-cols-1 gap-5 md:grid-cols-3">
          {STAGES.map((stage, idx) => {
            const Icon = stage.Icon;
            const isCurrent = activeStage === idx;
            return (
              <div
                key={stage.num}
                ref={(el) => {
                  cardsRef.current[idx] = el;
                }}
                className={`preserve-3d will-change-transform rounded-lg border p-6 transition-colors duration-200 ${
                  isCurrent
                    ? 'border-[#14B8A6]/70 bg-[#15223B] shadow-[0_20px_44px_rgba(0,0,0,0.5),inset_0_1px_0_0_rgba(255,255,255,0.08)]'
                    : 'border-[#1E2D45] bg-[#101A2E] shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span
                    className="font-mono text-xs font-semibold"
                    style={{ color: stage.accent }}
                  >
                    GATE {stage.num}
                  </span>
                  <span className="rounded border border-[#1E2D45] bg-[#0B1220] px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
                    {stage.metric}
                  </span>
                </div>

                <div className="mt-5 flex h-10 w-10 items-center justify-center rounded-md border border-[#2D4263] bg-[#0B1220]">
                  <Icon className="h-5 w-5" style={{ color: stage.accent }} strokeWidth={1.75} />
                </div>

                <h3 className="font-display mt-4 text-lg font-semibold tracking-[-0.015em] text-[#F1F5F9]">
                  {stage.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-[#94A3B8]">{stage.detail}</p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
