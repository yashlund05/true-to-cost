import { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { type LenisRef, ReactLenis, useLenis } from 'lenis/react';
import { motion, AnimatePresence, useReducedMotion } from 'motion/react';
import { ArrowRight, ChevronDown, LayoutDashboard, Scale } from 'lucide-react';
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
  onSeeDashboard,
}: {
  progressRef: React.RefObject<HTMLDivElement>;
  onSeeDashboard: () => void;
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
    <div className="relative min-h-screen text-[#0B1B36]">
      <WebGLFlyThroughCanvas />

      <div className="relative z-10">
        {/* Sticky Header (56px, opaque crisp surface, Navy + Champagne Gold) */}
        <header className="sticky top-0 z-40 border-b border-[#E2E7F0] bg-[#FFFFFF]/95 backdrop-blur-md">
          <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex shrink-0 items-center gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#C8A45D]/40 bg-[#0B1B36] text-[#C8A45D]">
                <Scale className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <span className="whitespace-nowrap font-display text-sm font-semibold tracking-[-0.015em] text-[#0B1B36]">
                True-To-Cost
              </span>
            </div>

            <div className="flex shrink-0 items-center gap-4">
              <button
                type="button"
                onClick={() => scrollToTarget('flythrough')}
                className="hidden whitespace-nowrap text-xs font-medium text-[#475569] transition-colors hover:text-[#0B1B36] sm:inline"
              >
                Pipeline
              </button>
              <button
                type="button"
                onClick={() => scrollToTarget('cashflow')}
                className="hidden whitespace-nowrap text-xs font-medium text-[#475569] transition-colors hover:text-[#0B1B36] sm:inline"
              >
                Cash flow
              </button>
              <button
                type="button"
                onClick={() => scrollToTarget('workbench')}
                className="hidden whitespace-nowrap text-xs font-medium text-[#475569] transition-colors hover:text-[#0B1B36] sm:inline"
              >
                Workbench
              </button>
              <motion.button
                type="button"
                onClick={onSeeDashboard}
                whileTap={prefersReduced ? undefined : { scale: 0.98 }}
                transition={springSnappy}
                className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border border-[#C8A45D]/40 bg-[#0B1B36] px-3.5 py-1.5 text-xs font-semibold text-[#FFFFFF] shadow-sm transition-colors hover:bg-[#1C396B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C8A45D]"
              >
                <LayoutDashboard className="h-3.5 w-3.5 text-[#C8A45D]" strokeWidth={1.9} />
                <span>See Dashboard</span>
                <ArrowRight className="h-3.5 w-3.5 text-[#C8A45D]" strokeWidth={1.9} />
              </motion.button>
            </div>
          </div>
          <div className="h-[2px] w-full bg-[#EEF1F6]">
            <div
              ref={progressRef}
              className="h-full w-full origin-left bg-[#C8A45D]"
              style={{ transform: 'scaleX(0)' }}
            />
          </div>
        </header>

        {/* Sections 1-4: Organized 3D Fly-Through & Afterimage Seam */}
        <FlyThroughSlidesStage onJumpToWorkbench={() => scrollToTarget('workbench')} />

        {/* Section 5: Scope & Cash-Flow Proof Chart */}
        <section id="cashflow" className="border-b border-[#E2E7F0] bg-[#F4F6FA]/95 py-12">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <div className="mb-6 max-w-2xl">
              <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#0B1B36]">
                Why ₹13,200 withheld upfront doubles your borrowing cost
              </h2>
              <p className="mt-1.5 text-sm text-[#475569]">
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
        <section className="border-b border-[#E2E7F0] bg-[#F4F6FA]/95 py-14">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <div className="mb-6">
              <h2 className="font-display text-2xl font-semibold tracking-[-0.02em] text-[#0B1B36]">
                Interactive APR and approval workbench
              </h2>
              <p className="mt-1 text-sm text-[#475569]">
                Switch synthetic cases, edit extracted values in Step 2, inspect SourceRef quotes,
                and test the HTTP 403 approval gate.
              </p>
            </div>

            <AprForensicsWorkbench />
          </div>
        </section>

        {/* Section 7: Alternative & Consequence Comparison */}
        <section className="border-b border-[#E2E7F0] bg-[#F4F6FA]/95 py-12">
          <div className="mx-auto max-w-7xl px-4 sm:px-6">
            <h2 className="font-display text-xl font-semibold tracking-[-0.02em] text-[#0B1B36]">
              Compare alternative cases and filing limits
            </h2>
            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border border-[#E2E7F0] bg-[#FFFFFF] p-5 shadow-card">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-[#0B1B36]">
                    Salary Advance · 6 months
                  </span>
                  <span className="font-mono text-xs font-semibold text-[#0B1B36]">READY_TO_FILE</span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#475569]">
                  ₹40,950 credited against ₹45,000 sanctioned. Effective APR is 52.18% versus
                  24.00% disclosed—plus a missing cooling-off clause.
                </p>
              </div>
              <div className="rounded-lg border border-[#E2E7F0] bg-[#FFFFFF] p-5 shadow-card">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-[#0B1B36]">
                    MSME Working Capital · 24 months
                  </span>
                  <span className="font-mono text-xs font-semibold text-[#9E7932]">PRELIMINARY_DRAFT</span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#475569]">
                  Effective APR is 26.82% versus 16.00% disclosed, but 16 days remain in the
                  mandatory 30-day lender response window under RB-IOS 2026.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Section 8: Questions & Disclosures */}
        <section className="bg-[#F4F6FA]/95 py-12">
          <div className="mx-auto max-w-4xl px-4 sm:px-6">
            <h2 className="font-display mb-6 text-xl font-semibold tracking-[-0.02em] text-[#0B1B36]">
              Common questions
            </h2>

            <div className="space-y-2.5">
              {FAQS.map((item, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <div
                    key={item.q}
                    className="rounded-lg border border-[#E2E7F0] bg-[#FFFFFF] transition-colors hover:border-[#CBD3E1]"
                  >
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => setOpenFaq(isOpen ? null : idx)}
                      className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-medium text-[#0B1B36] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C8A45D]"
                    >
                      <span>{item.q}</span>
                      <ChevronDown
                        className={`h-4 w-4 shrink-0 text-[#475569] transition-transform duration-200 ${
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
                          className="border-t border-[#E2E7F0] px-5 py-3.5 text-xs leading-relaxed text-[#475569]"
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
        <footer className="border-t border-[#E2E7F0] bg-[#FFFFFF] py-8">
          <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 text-xs text-[#64748B] sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <div className="font-mono text-[11px] text-[#475569]">
              True-To-Cost · Loan Transparency &amp; Grievance Drafting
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

export function LandingPage({ onSeeDashboard }: { onSeeDashboard: () => void }) {
  const lenisRef = useRef<LenisRef>(null);
  const progressRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function update(time: number) {
      lenisRef.current?.lenis?.raf(time * 1000);
    }
    gsap.ticker.add(update);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(update);
      ScrollTrigger.getAll().forEach((trigger) => trigger.kill());
    };
  }, []);

  return (
    <ReactLenis root options={{ autoRaf: false, lerp: 0.1, smoothWheel: true }} ref={lenisRef}>
      <LenisScrollSync progressRef={progressRef} />
      <TrueToCostContent progressRef={progressRef} onSeeDashboard={onSeeDashboard} />
    </ReactLenis>
  );
}
