import { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { type LenisRef, ReactLenis, useLenis } from 'lenis/react';
import { motion, AnimatePresence, useReducedMotion } from 'motion/react';
import { ChevronDown, Scale } from 'lucide-react';
import { AprForensicsWorkbench } from './components/AprForensicsWorkbench';
import { CashFlowChart } from './components/CashFlowChart';
import { FlyThroughSlidesStage } from './components/FlyThroughSlidesStage';
import { WebGLFlyThroughCanvas } from './components/WebGLFlyThroughCanvas';
import { LOAN_CASE_PRESETS } from './data/loanCases';
import { springGentle, springSnappy } from './lib/motion';

gsap.registerPlugin(ScrollTrigger);

const FAQS = [
  {
    q: 'Why does Effective APR differ from the rate printed on my KFS?',
    a: 'Lenders often net processing fees, unconsented insurance bundles, or platform charges from your disbursal while still charging EMIs on the full sanctioned principal. Because you receive less cash upfront, your true Internal Rate of Return (IRR) jumps sharply.',
  },
  {
    q: 'Does the AI invent numbers or write unverified claims into the complaint?',
    a: 'No. Gemini only extracts text and bounding-box citations. All APR math runs in deterministic Python, and the 5-condition HTTP 403 gate ensures complaint letters cite only findings you explicitly reviewed and approved.',
  },
  {
    q: 'What is RB-IOS 2026 eligibility and why is it separate from drafting?',
    a: 'The Reserve Bank–Integrated Ombudsman Scheme requires specific maintainability conditions (such as waiting 30 days after an internal lender complaint). True-To-Cost evaluates eligibility deterministically and labels drafts READY_TO_FILE or PRELIMINARY_DRAFT.',
  },
];

function LenisScrollSync({ progressRef }: { progressRef: React.RefObject<HTMLDivElement> }) {
  useLenis(({ progress }) => {
    ScrollTrigger.update();
    if (progressRef.current) {
      progressRef.current.style.transform = `scaleX(${progress})`;
    }
  });
  return null;
}

function TrueToCostContent({
  progressRef,
}: {
  progressRef: React.RefObject<HTMLDivElement>;
}) {
  const lenis = useLenis();
  const prefersReduced = useReducedMotion();
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const sampleCase = LOAN_CASE_PRESETS[0];

  const scrollToTarget = (id: string) => {
    const el = document.getElementById(id);
    if (!el) return;
    if (lenis) {
      lenis.scrollTo(el, { offset: -64, duration: 1.2 });
    } else {
      el.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth' });
    }
  };

  return (
    <div className="relative min-h-screen text-[#121211]">
      <WebGLFlyThroughCanvas />

      <div className="relative z-10">
        {/* Sticky Header (56px, opaque Obsidian, 2-4 word actions) */}
        <header className="sticky top-0 z-40 border-b border-[#CCC9C0] bg-[#EAE9E4]">
          <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex shrink-0 items-center gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#B5B1A6] bg-[#FAF9F6] text-[#6E1423]">
                <Scale className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <span className="whitespace-nowrap font-display text-sm font-semibold tracking-[-0.015em] text-[#121211]">
                True-To-Cost
              </span>
            </div>

            <div className="flex shrink-0 items-center gap-4">
              <button
                type="button"
                onClick={() => scrollToTarget('flythrough')}
                className="hidden whitespace-nowrap text-xs text-[#4F4E4A] transition-colors hover:text-[#121211] sm:inline"
              >
                Pipeline
              </button>
              <button
                type="button"
                onClick={() => scrollToTarget('cashflow')}
                className="hidden whitespace-nowrap text-xs text-[#4F4E4A] transition-colors hover:text-[#121211] sm:inline"
              >
                Cash flow
              </button>
              <motion.button
                type="button"
                onClick={() => scrollToTarget('workbench')}
                whileTap={prefersReduced ? undefined : { scale: 0.98 }}
                transition={springSnappy}
                className="shrink-0 whitespace-nowrap rounded-md bg-[#6E1423] px-3.5 py-1.5 text-xs font-semibold text-[#EAE9E4] transition-colors hover:bg-[#510D18] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6E1423]"
              >
                Audit loan KFS
              </motion.button>
            </div>
          </div>
          <div className="h-[2px] w-full bg-[#FAF9F6]">
            <div
              ref={progressRef}
              className="h-full w-full origin-left bg-[#6E1423]"
              style={{ transform: 'scaleX(0)' }}
            />
          </div>
        </header>

        {/* Sections 1-4: Organized 3D Fly-Through & Afterimage Seam */}
        <FlyThroughSlidesStage onJumpToWorkbench={() => scrollToTarget('workbench')} />

        {/* Section 5: Scope & Cash-Flow Proof Chart */}
        <section id="cashflow" className="border-b border-[#CCC9C0] bg-[#EAE9E4]/95 py-12">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <div className="mb-6 max-w-2xl">
              <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#121211]">
                Why ₹13,200 withheld upfront doubles your borrowing cost
              </h2>
              <p className="mt-1.5 text-sm text-[#4F4E4A]">
                In the synthetic {sampleCase.label} case ({sampleCase.lender}, 12 months), you
                receive ₹1,36,800 in Month 0 and repay ₹1,66,680 across 12 EMIs.
              </p>
            </div>

            <CashFlowChart
              netDisbursedInr={sampleCase.netDisbursedInr}
              emiInr={sampleCase.emiInr}
              tenureMonths={sampleCase.tenureMonths}
            />
          </div>
        </section>

        {/* Section 6: Live Interactive Forensics Workbench */}
        <section className="border-b border-[#CCC9C0] bg-[#EAE9E4]/95 py-14">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <div className="mb-6">
              <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#121211]">
                Interactive APR and approval workbench
              </h2>
              <p className="mt-1 text-sm text-[#4F4E4A]">
                Switch synthetic cases, edit extracted values in Step 2, inspect SourceRef quotes,
                and test the HTTP 403 approval gate.
              </p>
            </div>

            <AprForensicsWorkbench />
          </div>
        </section>

        {/* Section 7: Alternative & Consequence Comparison */}
        <section className="border-b border-[#CCC9C0] bg-[#EAE9E4]/95 py-12">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <h2 className="font-display text-xl font-semibold tracking-[-0.02em] text-[#121211]">
              Compare alternative cases and filing limits
            </h2>
            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-[#121211]">
                    Salary Advance · 6 months
                  </span>
                  <span className="font-mono text-xs text-[#6E1423]">READY_TO_FILE</span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#4F4E4A]">
                  ₹40,950 credited against ₹45,000 sanctioned. Effective APR is 52.18% versus
                  24.00% disclosed—plus a missing cooling-off clause.
                </p>
              </div>
              <div className="rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-[#121211]">
                    MSME Working Capital · 24 months
                  </span>
                  <span className="font-mono text-xs text-[#9A5B13]">PRELIMINARY_DRAFT</span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#4F4E4A]">
                  Effective APR is 26.82% versus 16.00% disclosed, but 16 days remain in the
                  mandatory 30-day lender response window under RB-IOS 2026.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Section 8: Questions & Disclosures */}
        <section className="bg-[#EAE9E4]/95 py-12">
          <div className="mx-auto max-w-4xl px-4 sm:px-6">
            <h2 className="font-display mb-6 text-xl font-semibold tracking-[-0.02em] text-[#121211]">
              Common questions
            </h2>

            <div className="space-y-2.5">
              {FAQS.map((item, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <div
                    key={item.q}
                    className="rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] transition-colors hover:border-[#B5B1A6]"
                  >
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => setOpenFaq(isOpen ? null : idx)}
                      className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-medium text-[#121211] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6E1423]"
                    >
                      <span>{item.q}</span>
                      <ChevronDown
                        className={`h-4 w-4 shrink-0 text-[#4F4E4A] transition-transform duration-200 ${
                          isOpen ? 'rotate-180' : ''
                        }`}
                        strokeWidth={1.75}
                      />
                    </button>
                    <AnimatePresence initial={false}>
                      {isOpen && (
                        <motion.div
                          initial={prefersReduced ? false : { opacity: 0, y: -4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={prefersReduced ? undefined : { opacity: 0, y: -4 }}
                          transition={springGentle}
                          className="border-t border-[#CCC9C0] px-5 py-3.5 text-xs leading-relaxed text-[#4F4E4A]"
                        >
                          {item.a}
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Verbatim Mandatory Legal Disclaimer Footer */}
        <footer className="border-t border-[#CCC9C0] bg-[#EAE9E4] py-8">
          <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 text-xs text-[#706E68] sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <div className="font-mono text-[11px] text-[#4F4E4A]">
              True-To-Cost · Standalone UI/UX Prototype (separate from OneDrive\Desktop\loan)
            </div>
            <div>
              This application provides financial information and complaint-drafting assistance. It
              does not provide legal advice or guarantee a complaint&apos;s acceptance or outcome.
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}

export default function App() {
  const lenisRef = useRef<LenisRef>(null);
  const progressRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function update(time: number) {
      lenisRef.current?.lenis?.raf(time * 1000);
    }
    gsap.ticker.add(update);
    gsap.ticker.lagSmoothing(0);
    return () => gsap.ticker.remove(update);
  }, []);

  return (
    <ReactLenis root options={{ autoRaf: false, lerp: 0.1, smoothWheel: true }} ref={lenisRef}>
      <LenisScrollSync progressRef={progressRef} />
      <TrueToCostContent progressRef={progressRef} />
    </ReactLenis>
  );
}
