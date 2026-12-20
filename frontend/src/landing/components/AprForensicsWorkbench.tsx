import { useMemo, useState } from 'react';
import { motion, AnimatePresence, useReducedMotion } from 'motion/react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  History,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Unlock,
} from 'lucide-react';
import {
  LOAN_CASE_PRESETS,
  type LoanCasePreset,
  type SourceRefDetail,
} from '../data/loanCases';
import { springGentle, springMorph, springSnappy } from '../lib/motion';
import { AuditDrawer, EvidenceDrawer } from './Drawers';
import { CountUp } from './react-bits/CountUp';
import { SpotlightCard } from './react-bits/SpotlightCard';

type DocTab = 'kfs' | 'bank' | 'app';
type WorkflowStep = 1 | 2 | 3 | 4;

function solveMonthlyIrr(netDisbursed: number, emi: number, months: number): number {
  if (netDisbursed <= 0 || emi <= 0 || months <= 0) return 0;
  let r = 0.02;
  for (let i = 0; i < 60; i++) {
    let f = -netDisbursed;
    let df = 0;
    for (let k = 1; k <= months; k++) {
      const denom = Math.pow(1 + r, k);
      f += emi / denom;
      df -= (k * emi) / (denom * (1 + r));
    }
    if (Math.abs(f) < 1e-10 || Math.abs(df) < 1e-14) break;
    r = Math.max(0.0001, r - f / df);
  }
  return r;
}

function formatInr(amount: number): string {
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

export function AprForensicsWorkbench() {
  const prefersReduced = useReducedMotion();
  const [selectedId, setSelectedId] = useState<string>(LOAN_CASE_PRESETS[0].id);
  const [step, setStep] = useState<WorkflowStep>(3);
  const [docTab, setDocTab] = useState<DocTab>('kfs');
  const [approvedIds, setApprovedIds] = useState<Record<string, boolean>>({});
  const [accuracyConfirmed, setAccuracyConfirmed] = useState(false);
  const [draftGenerated, setDraftGenerated] = useState(false);
  const [gateErrorBanner, setGateErrorBanner] = useState(false);

  const [customNetDisbursed, setCustomNetDisbursed] = useState<number | null>(null);
  const [customEmi, setCustomEmi] = useState<number | null>(null);
  const [staleAnalysis, setStaleAnalysis] = useState(false);

  const [activeEvidence, setActiveEvidence] = useState<SourceRefDetail | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);

  const activeCase: LoanCasePreset = useMemo(
    () => LOAN_CASE_PRESETS.find((c) => c.id === selectedId) ?? LOAN_CASE_PRESETS[0],
    [selectedId],
  );

  const netDisbursed = customNetDisbursed ?? activeCase.netDisbursedInr;
  const emi = customEmi ?? activeCase.emiInr;

  const { effectiveAprPct, nominalAprPct } = useMemo(() => {
    if (customNetDisbursed === null && customEmi === null) {
      return {
        effectiveAprPct: activeCase.effectiveAprPct,
        nominalAprPct: activeCase.nominalAprPct,
      };
    }
    const rm = solveMonthlyIrr(netDisbursed, emi, activeCase.tenureMonths);
    return {
      effectiveAprPct: (Math.pow(1 + rm, 12) - 1) * 100,
      nominalAprPct: 12 * rm * 100,
    };
  }, [activeCase, customNetDisbursed, customEmi, netDisbursed, emi]);

  const approvedCount = activeCase.findings.filter((f) => approvedIds[f.id]).length;
  const gateUnlocked = approvedCount > 0 && accuracyConfirmed && !staleAnalysis;
  const aprGapPp = effectiveAprPct - activeCase.disclosedAprPct;
  const activeDoc = activeCase.documents[docTab];

  const handleSelectCase = (id: string) => {
    setSelectedId(id);
    setCustomNetDisbursed(null);
    setCustomEmi(null);
    setStaleAnalysis(false);
    setDraftGenerated(false);
    setGateErrorBanner(false);
  };

  const toggleFinding = (id: string) => {
    setDraftGenerated(false);
    setGateErrorBanner(false);
    setApprovedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleTest403Gate = () => {
    if (!gateUnlocked) {
      setGateErrorBanner(true);
    } else {
      setGateErrorBanner(false);
      setDraftGenerated(true);
    }
  };

  return (
    <div id="workbench" className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div
          role="tablist"
          aria-label="Synthetic loan cases"
          className="inline-flex flex-wrap gap-1 rounded-lg border border-[#E2E7F0] bg-[#F4F6FA] p-1"
        >
          {LOAN_CASE_PRESETS.map((preset) => {
            const isActive = preset.id === activeCase.id;
            return (
              <button
                key={preset.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => handleSelectCase(preset.id)}
                className={`relative rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36] ${
                  isActive ? 'text-[#0B1B36]' : 'text-[#475569] hover:text-[#0B1B36]'
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="case-pill"
                    transition={prefersReduced ? { duration: 0 } : springMorph}
                    className="absolute inset-0 rounded-md border border-[#CBD3E1] bg-[#EEF1F6]"
                  />
                )}
                <span className="relative z-10">{preset.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-[#9E7932]/40 bg-[#9E7932]/10 px-2.5 py-1 text-[#9E7932]">
            <AlertTriangle className="h-3.5 w-3.5" strokeWidth={1.75} />
            DEMO FALLBACK · {activeCase.caseId}
          </span>
          <button
            type="button"
            onClick={() => setAuditOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD3E1] bg-[#FFFFFF] px-2.5 py-1 text-[#0B1B36] transition-colors hover:border-[#0B1B36] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
          >
            <History className="h-3.5 w-3.5 text-[#0B1B36]" strokeWidth={1.75} />
            Audit Trail ({activeCase.auditEvents.length})
          </button>
        </div>
      </div>

      {/* 4-Step Workflow Stepper */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {(
          [
            { id: 1, label: '1. Upload Docs' },
            { id: 2, label: '2. Reading & Edit' },
            { id: 3, label: '3. Findings & Maths' },
            { id: 4, label: '4. Approve & Draft' },
          ] as const
        ).map((item) => {
          const active = step === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setStep(item.id)}
              className={`relative flex items-center justify-between rounded-md border px-3 py-2 text-left font-mono text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36] ${
                active
                  ? 'border-[#0B1B36] text-[#0B1B36]'
                  : 'border-[#E2E7F0] bg-[#FFFFFF] text-[#475569] hover:border-[#CBD3E1] hover:text-[#0B1B36]'
              }`}
            >
              {active && (
                <motion.span
                  layoutId="workbench-step-pill"
                  transition={prefersReduced ? { duration: 0 } : springMorph}
                  className="absolute inset-0 rounded-[5px] bg-[#EEF1F6]"
                />
              )}
              <span className="relative z-10 font-medium">{item.label}</span>
              {item.id === 3 && staleAnalysis && (
                <span
                  title="Stale analysis — re-run IRR"
                  className="relative z-10 h-2 w-2 rounded-full bg-[#9E7932]"
                />
              )}
            </button>
          );
        })}
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        <SpotlightCard className="p-5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-[#64748B]">
            Disclosed KFS APR
          </div>
          <div className="mt-2 font-mono text-[28px] font-semibold tracking-[-0.025em] text-[#0B1B36]">
            <CountUp to={activeCase.disclosedAprPct} decimals={2} suffix="%" />
          </div>
          <div className="mt-1 text-xs text-[#475569]">{activeCase.lender}</div>
        </SpotlightCard>

        <SpotlightCard className="border-[#C94A29]/45 p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] uppercase tracking-wider text-[#C94A29]">
              True Effective APR
            </span>
            <span className="rounded border border-[#C94A29]/40 bg-[#C94A29]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#C94A29]">
              IRR tol=1e-10
            </span>
          </div>
          <div className="mt-2 font-mono text-[28px] font-semibold tracking-[-0.025em] text-[#C94A29]">
            <CountUp to={effectiveAprPct} decimals={2} suffix="%" />
          </div>
          <div className="mt-1 flex items-center gap-2 font-mono text-[11px] text-[#475569]">
            <span className="text-[#0B1B36]">nominal: {nominalAprPct.toFixed(2)}%</span>
            <span>·</span>
            <span className="text-[#C94A29]">+{aprGapPp.toFixed(2)} pp</span>
          </div>
        </SpotlightCard>

        <SpotlightCard className="p-5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-[#64748B]">
            Net Disbursed vs Sanction
          </div>
          <div className="mt-2 font-mono text-[28px] font-semibold tracking-[-0.025em] text-[#1C396B]">
            <CountUp to={netDisbursed} prefix="₹" />
          </div>
          <div className="mt-1 font-mono text-xs tabular-nums text-[#475569]">
            of {formatInr(activeCase.sanctionedInr)} · {activeCase.tenureMonths}M ×{' '}
            {formatInr(emi)}
          </div>
        </SpotlightCard>

        <SpotlightCard className="p-5">
          <div className="font-mono text-[11px] uppercase tracking-wider text-[#64748B]">
            RB-IOS 2026 Eligibility
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {activeCase.eligibility === 'ELIGIBLE' ? (
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[#1C396B]/50 bg-[#1C396B]/10 px-2 py-1 font-mono text-[11px] font-medium text-[#1C396B]">
                <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} />
                ELIGIBLE
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[#9E7932]/50 bg-[#9E7932]/10 px-2 py-1 font-mono text-[11px] font-medium text-[#9E7932]">
                <ShieldAlert className="h-3.5 w-3.5" strokeWidth={1.75} />
                NOT_YET_ELIGIBLE
              </span>
            )}
            <span
              className={`rounded px-2 py-1 font-mono text-[10px] ${
                activeCase.draftMode === 'READY_TO_FILE'
                  ? 'border border-[#1C396B]/40 text-[#1C396B]'
                  : 'border border-dashed border-[#9E7932]/50 text-[#9E7932]'
              }`}
            >
              {activeCase.draftMode}
            </span>
          </div>
          <div className="mt-2 font-mono text-[11px] text-[#475569]">
            Hidden gap:{' '}
            <span className="text-[#0B1B36]">
              {formatInr(activeCase.sanctionedInr - netDisbursed)}
            </span>
          </div>
        </SpotlightCard>
      </div>

      {/* Main Split Workspace */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Documents & Inline Extraction Editor */}
        <div className="flex flex-col justify-between rounded-lg border border-[#E2E7F0] bg-[#FFFFFF] p-5 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.05)] lg:col-span-5">
          <div>
          <div className="flex items-center justify-between border-b border-[#E2E7F0] pb-3">
            <div>
              <h3 className="font-display text-[15px] font-semibold tracking-[-0.015em] text-[#0B1B36]">
                {step === 2 ? 'Step 2 · Editable Extraction' : 'Extracted Evidence Provenance'}
              </h3>
              <p className="mt-0.5 text-xs text-[#475569]">
                {step === 2
                  ? 'Edit extracted values below to trigger live Stale Analysis & IRR re-solve.'
                  : 'Gemini reads raw artifacts; every number links to a SourceRef.'}
              </p>
            </div>
          </div>

          {step === 2 ? (
            <div className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="edit-net-disbursed"
                  className="block font-mono text-[11px] uppercase tracking-wider text-[#475569]"
                >
                  Net Disbursed Amount (₹)
                </label>
                <input
                  id="edit-net-disbursed"
                  type="number"
                  value={netDisbursed}
                  onChange={(e) => {
                    setCustomNetDisbursed(Number(e.target.value) || 0);
                    setStaleAnalysis(true);
                    setDraftGenerated(false);
                  }}
                  className="mt-1.5 w-full rounded-md border border-[#CBD3E1] bg-[#F4F6FA] px-3 py-2 font-mono text-sm tabular-nums text-[#0B1B36] focus:border-[#0B1B36] focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="edit-emi"
                  className="block font-mono text-[11px] uppercase tracking-wider text-[#475569]"
                >
                  Monthly EMI (₹ × {activeCase.tenureMonths} months)
                </label>
                <input
                  id="edit-emi"
                  type="number"
                  value={emi}
                  onChange={(e) => {
                    setCustomEmi(Number(e.target.value) || 0);
                    setStaleAnalysis(true);
                    setDraftGenerated(false);
                  }}
                  className="mt-1.5 w-full rounded-md border border-[#CBD3E1] bg-[#F4F6FA] px-3 py-2 font-mono text-sm tabular-nums text-[#0B1B36] focus:border-[#0B1B36] focus:outline-none"
                />
              </div>

              {staleAnalysis && (
                <div className="rounded-md border border-[#9E7932]/50 bg-[#9E7932]/10 p-3 font-mono text-xs text-[#9E7932]">
                  STALE ANALYSIS: Extraction edited. Re-run deterministic Python IRR before
                  drafting.
                </div>
              )}

              <button
                type="button"
                onClick={() => {
                  setStaleAnalysis(false);
                  setStep(3);
                }}
                className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#0B1B36] px-4 py-2 text-xs font-semibold text-[#F4F6FA] hover:bg-[#1C396B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
              >
                <RefreshCw className="h-3.5 w-3.5" strokeWidth={2} />
                Run Deterministic Python IRR
              </button>
            </div>
          ) : (
            <>
              <div className="mt-4 grid grid-cols-3 gap-1 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] p-1">
                {(
                  [
                    { id: 'kfs', label: 'KFS PDF', Icon: FileText },
                    { id: 'bank', label: 'Bank Stmt', Icon: FileSpreadsheet },
                    { id: 'app', label: 'App Screen', Icon: Smartphone },
                  ] as const
                ).map(({ id, label, Icon }) => {
                  const active = docTab === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setDocTab(id)}
                      className={`relative flex items-center justify-center gap-1.5 rounded px-2 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36] ${
                        active ? 'text-[#0B1B36]' : 'text-[#475569] hover:text-[#0B1B36]'
                      }`}
                    >
                      {active && (
                        <motion.span
                          layoutId="doc-tab-pill"
                          transition={prefersReduced ? { duration: 0 } : springMorph}
                          className="absolute inset-0 rounded border border-[#CBD3E1] bg-[#EEF1F6]"
                        />
                      )}
                      <Icon className="relative z-10 h-3.5 w-3.5" strokeWidth={1.75} />
                      <span className="relative z-10">{label}</span>
                    </button>
                  );
                })}
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={`${activeCase.id}-${docTab}`}
                  initial={prefersReduced ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={prefersReduced ? undefined : { opacity: 0, y: -4 }}
                  transition={springGentle}
                  className="mt-4 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] p-4"
                >
                  <div className="mb-3 flex items-center justify-between font-mono text-[11px] text-[#0B1B36]">
                    <span>{activeDoc.filename}</span>
                    <span className="text-[#64748B]">QUOTED INPUT</span>
                  </div>
                  <ul className="space-y-2.5">
                    {activeDoc.lines.map((line, idx) => (
                      <li
                        key={line}
                        className="flex items-start gap-2.5 border-l-2 border-[#E2E7F0] pl-3 font-mono text-xs leading-relaxed text-[#0B1B36]"
                      >
                        <span className="select-none text-[#64748B]">
                          {String(idx + 1).padStart(2, '0')}
                        </span>
                        <span className="tabular-nums">{line}</span>
                      </li>
                    ))}
                  </ul>
                </motion.div>
              </AnimatePresence>
            </>
          )}

          </div>

          <div className="mt-4 space-y-3 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] p-4 font-mono text-[11px] text-[#475569]">
            <div className="flex items-center justify-between border-b border-[#E2E7F0] pb-2 text-[#0B1B36]">
              <span className="font-semibold">DEDUCTION &amp; IRR WATERFALL</span>
              <span>ADR-004 · tol=1e-10</span>
            </div>
            <div className="space-y-1.5 tabular-nums">
              <div className="flex items-center justify-between">
                <span>Sanctioned principal</span>
                <span className="text-[#0B1B36]">{formatInr(activeCase.sanctionedInr)}</span>
              </div>
              <div className="flex items-center justify-between text-[#C94A29]">
                <span>Withheld upfront (fees + insurance)</span>
                <span>-{formatInr(Math.max(0, activeCase.sanctionedInr - netDisbursed))}</span>
              </div>
              <div className="flex items-center justify-between border-t border-[#E2E7F0] pt-1.5 font-medium text-[#1C396B]">
                <span>Net cash received (Month 0)</span>
                <span>{formatInr(netDisbursed)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>Total EMI outflow ({activeCase.tenureMonths} × {formatInr(emi)})</span>
                <span className="text-[#0B1B36]">{formatInr(emi * activeCase.tenureMonths)}</span>
              </div>
            </div>
            <div className="rounded border border-[#E2E7F0] bg-[#FFFFFF] px-2.5 py-2 text-[11px] text-[#0B1B36]">
              effective_apr = ((1 + r_m)^12 - 1) * 100 = <span className="font-semibold text-[#C94A29]">{effectiveAprPct.toFixed(2)}%</span>
            </div>
          </div>
        </div>

        {/* Right: Findings, SourceRef Drawer Triggers & 5-Condition HTTP 403 Gate */}
        <div className="rounded-lg border border-[#E2E7F0] bg-[#FFFFFF] p-5 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.05)] lg:col-span-7">
          <div className="flex flex-col gap-2 border-b border-[#E2E7F0] pb-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="font-display text-[15px] font-semibold tracking-[-0.015em] text-[#0B1B36]">
                Deterministic Findings &amp; Human Approval Gate
              </h3>
              <p className="mt-0.5 text-xs text-[#475569]">
                Click any finding to approve, or inspect its SourceRef bounding box.
              </p>
            </div>
            <div className="font-mono text-[11px] text-[#475569]">
              {approvedCount} / {activeCase.findings.length} APPROVED
            </div>
          </div>

          {gateErrorBanner && (
            <div className="mt-4 rounded-md border border-[#C94A29]/60 bg-[#C94A29]/15 p-3 font-mono text-xs text-[#C94A29]">
              HTTP 403 Forbidden · APPROVAL_REQUIRED: Approve at least 1 finding and confirm
              accuracy before POST /api/cases/{activeCase.caseId}/draft.
            </div>
          )}

          <div className="mt-4 space-y-3">
            {activeCase.findings.map((finding) => {
              const checked = Boolean(approvedIds[finding.id]);
              const sevColor =
                finding.severity === 'HIGH'
                  ? 'border-[#C94A29]/40 text-[#C94A29] bg-[#C94A29]/10'
                  : finding.severity === 'MEDIUM'
                    ? 'border-[#9E7932]/40 text-[#9E7932] bg-[#9E7932]/10'
                    : 'border-[#CBD3E1] text-[#0B1B36] bg-[#EEF1F6]';

              return (
                <div
                  key={finding.id}
                  className={`rounded-md border p-4 transition-colors ${
                    checked
                      ? 'border-[#0B1B36]/65 bg-[#EEF1F6]'
                      : 'border-[#E2E7F0] bg-[#F4F6FA] hover:border-[#CBD3E1]'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => toggleFinding(finding.id)}
                      className="inline-flex items-center gap-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
                    >
                      <span
                        className={`flex h-4 w-4 items-center justify-center rounded border ${
                          checked
                            ? 'border-[#0B1B36] bg-[#0B1B36] text-[#F4F6FA]'
                            : 'border-[#CBD3E1] bg-[#F4F6FA]'
                        }`}
                      >
                        {checked && <CheckCircle2 className="h-3 w-3" strokeWidth={2.5} />}
                      </span>
                      <span className="font-mono text-[11px] font-medium text-[#0B1B36]">
                        {finding.ruleId}
                      </span>
                    </button>

                    <div className="flex items-center gap-2 font-mono text-[10px]">
                      <span className={`rounded border px-1.5 py-0.5 ${sevColor}`}>
                        {finding.severity}
                      </span>
                      <span className="rounded border border-[#E2E7F0] bg-[#FFFFFF] px-1.5 py-0.5 text-[#475569]">
                        {finding.consentStatus}
                      </span>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => toggleFinding(finding.id)}
                    className="mt-2 block w-full text-left focus-visible:outline-none"
                  >
                    <div className="text-sm font-medium text-[#0B1B36]">{finding.title}</div>
                    <p className="mt-1 text-xs leading-relaxed text-[#475569]">
                      {finding.explanation}
                    </p>
                  </button>

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#E2E7F0] pt-2.5 font-mono text-[11px] tabular-nums">
                    <div className="flex flex-wrap items-center gap-4">
                      <span className="text-[#475569]">
                        Disclosed: <strong className="text-[#0B1B36]">{finding.disclosedValue}</strong>
                      </span>
                      <span className="text-[#475569]">
                        Actual: <strong className="text-[#C94A29]">{finding.actualValue}</strong>
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveEvidence(finding.sourceRef)}
                      className="inline-flex items-center gap-1 rounded border border-[#CBD3E1] bg-[#EEF1F6] px-2 py-0.5 text-[11px] text-[#0B1B36] transition-colors hover:border-[#0B1B36] hover:text-[#0B1B36] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36]"
                    >
                      <span>{finding.sourceRef.label}</span>
                      <ExternalLink className="h-3 w-3" strokeWidth={1.75} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          <label className="mt-4 flex cursor-pointer items-start gap-2.5 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] p-3 text-xs text-[#475569]">
            <input
              type="checkbox"
              checked={accuracyConfirmed}
              onChange={(e) => {
                setAccuracyConfirmed(e.target.checked);
                setGateErrorBanner(false);
                setDraftGenerated(false);
              }}
              className="mt-0.5 h-4 w-4 rounded border-[#CBD3E1] bg-[#F4F6FA] accent-[#0B1B36]"
            />
            <span>
              I confirm the extracted KFS, Bank Statement, and approval selections above are
              accurate before generating the RB-IOS complaint draft.
            </span>
          </label>

          {/* 403 Gate Action Footer */}
          <div className="mt-4 flex flex-col gap-3 rounded-md border border-[#E2E7F0] bg-[#F4F6FA] p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2.5">
              {gateUnlocked ? (
                <Unlock className="h-4 w-4 text-[#0B1B36]" strokeWidth={1.75} />
              ) : (
                <Lock className="h-4 w-4 text-[#C94A29]" strokeWidth={1.75} />
              )}
              <div>
                <div className="font-mono text-xs font-medium text-[#0B1B36]">
                  {gateUnlocked
                    ? `APPROVAL GATE UNLOCKED · ${activeCase.draftMode}`
                    : 'HTTP 403 APPROVAL_REQUIRED (ADR-007)'}
                </div>
                <div className="text-xs text-[#475569]">
                  {gateUnlocked
                    ? `${approvedCount} verified finding(s) bound to ${activeCase.analysisVersion}.`
                    : 'Approve ≥ 1 finding and tick confirmation above to unlock drafting.'}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {!gateUnlocked && (
                <button
                  type="button"
                  onClick={handleTest403Gate}
                  className="rounded-md border border-[#C94A29]/40 bg-[#C94A29]/10 px-3 py-2 font-mono text-[11px] font-medium text-[#C94A29] hover:bg-[#C94A29]/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C94A29]"
                >
                  Test 403 Gate
                </button>
              )}
              <motion.button
                type="button"
                disabled={!gateUnlocked}
                whileTap={gateUnlocked && !prefersReduced ? { scale: 0.98 } : undefined}
                transition={springSnappy}
                onClick={() => setDraftGenerated(true)}
                className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0B1B36] ${
                  gateUnlocked
                    ? 'bg-[#0B1B36] text-[#F4F6FA] hover:bg-[#1C396B]'
                    : 'cursor-not-allowed border border-[#E2E7F0] bg-[#FFFFFF] text-[#64748B]'
                }`}
              >
                <FileCheck2 className="h-4 w-4" strokeWidth={1.75} />
                {draftGenerated ? 'Draft Export Ready (PDF / DOCX)' : 'Generate RB-IOS Draft'}
              </motion.button>
            </div>
          </div>
        </div>
      </div>

      <EvidenceDrawer sourceRef={activeEvidence} onClose={() => setActiveEvidence(null)} />
      <AuditDrawer open={auditOpen} activeCase={activeCase} onClose={() => setAuditOpen(false)} />
    </div>
  );
}
