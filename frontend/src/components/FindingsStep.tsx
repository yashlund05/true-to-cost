import { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  ChevronDown,
  ChevronUp,
  Cpu,
  FileSearch,
  IndianRupee,
  Megaphone,
  Percent,
  RefreshCw,
  Scale,
  TrendingUp,
} from 'lucide-react';
import type {
  CaseDetailResponse,
  ConsentStatus,
  EligibilityStatus,
  FindingSeverity,
  SourceRef,
} from '../types/api';
import { formatBps, formatINR, formatPP, formatPct } from '../utils/format';
import { Badge, type BadgeVariant } from './Badge';
import {
  AnimatedAccordion,
  AnimatedNumber,
  Button,
  Card,
  CardBody,
  CardHeader,
  DataTable,
  DataTableCell,
  DataTableContainer,
  DataTableHead,
  DataTableHeaderCell,
  DataTableRow,
  EmptyState,
  InfoTooltip,
  ParallaxHeroBg,
  ScrollReveal,
  StaggerItem,
  StatCard,
  Tilt3DCard,
} from './ui';
import { TrueCostReveal } from './TrueCostReveal';

interface FindingsStepProps {
  activeCase: CaseDetailResponse;
  busy: boolean;
  onReanalyze: () => Promise<void>;
  onInspectEvidence: (ref: SourceRef, label: string) => void;
  onProceedToDraft: () => void;
}

function consentVariant(status: ConsentStatus): BadgeVariant {
  switch (status) {
    case 'CONFIRMED':
      return 'emerald';
    case 'NOT_FOUND':
    case 'DISPUTED':
      return 'rose';
    case 'UNKNOWN':
    default:
      return 'amber';
  }
}

function severityVariant(severity: FindingSeverity): BadgeVariant {
  switch (severity) {
    case 'HIGH':
      return 'rose';
    case 'MEDIUM':
      return 'amber';
    case 'LOW':
      return 'sky';
    case 'INFO':
    default:
      return 'slate';
  }
}

function eligibilityVariant(status: EligibilityStatus): BadgeVariant {
  switch (status) {
    case 'ELIGIBLE':
      return 'emerald';
    case 'NOT_YET_ELIGIBLE':
      return 'amber';
    case 'INELIGIBLE':
      return 'rose';
    case 'NEEDS_MORE_INFORMATION':
    default:
      return 'sky';
  }
}

export function FindingsStep({
  activeCase,
  busy,
  onReanalyze,
  onInspectEvidence,
  onProceedToDraft,
}: FindingsStepProps) {
  const [showFullSchedule, setShowFullSchedule] = useState(false);
  const [expandedFindings, setExpandedFindings] = useState<Record<string, boolean>>({});

  const analysis = activeCase.analysis;
  if (!analysis) {
    return (
      <Card>
        <EmptyState
          icon={<Calculator className="h-6 w-6" />}
          title="No financial analysis yet"
          description="Run the deterministic Python APR solver to calculate effective APR, cash-flow IRR, undisclosed charges, and R1–R7 audit findings."
          action={
            <Button
              variant="primary"
              size="lg"
              pill
              loading={busy}
              onClick={() => void onReanalyze()}
            >
              Run Analysis
            </Button>
          }
        />
      </Card>
    );
  }

  const disclosedEffective =
    analysis.disclosed_apr_effective_pct ?? analysis.disclosed_apr_pct ?? null;
  const calculatedEffective = analysis.apr_effective_pct ?? null;
  const gapPP =
    disclosedEffective !== null && calculatedEffective !== null
      ? calculatedEffective - disclosedEffective
      : null;
  const gapBps =
    analysis.apr_variance_bps ?? (gapPP !== null ? Math.round(gapPP * 100) : null);

  const disclosedNominal = analysis.disclosed_apr_nominal_pct ?? null;
  const calculatedNominal = analysis.apr_nominal_pct ?? null;
  const nominalGapPP =
    disclosedNominal !== null && calculatedNominal !== null
      ? calculatedNominal - disclosedNominal
      : null;

  const activeFindings = activeCase.findings.filter(
    (f) => f.lifecycle_status !== 'SUPERSEDED',
  );
  const supersededCount = activeCase.findings.length - activeFindings.length;
  const flaggedTx =
    activeCase.extraction?.statement.transactions.filter((t) => t.is_suspicious_charge) ?? [];
  const claims = activeCase.extraction?.screenshot.claims ?? [];
  const upfrontFees = activeCase.extraction?.kfs.upfront_fees ?? [];
  const cashFlows = analysis.cash_flows_inr ?? [];
  const displayedFlows = showFullSchedule ? cashFlows : cashFlows.slice(0, 7);

  // Proportional bar scale for Disclosed vs Calculated Effective APR
  const maxApr = Math.max(disclosedEffective ?? 0, calculatedEffective ?? 0, 1);
  const disclosedWidth = disclosedEffective !== null ? Math.max(6, (disclosedEffective / maxApr) * 100) : 0;
  const calculatedWidth = calculatedEffective !== null ? Math.max(6, (calculatedEffective / maxApr) * 100) : 0;

  return (
    <div className="space-y-6">
      {analysis.stale && (
        <div className="flex flex-col gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 shadow-card sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 text-xs text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <p className="font-semibold">Analysis v{analysis.analysis_version} is stale</p>
              <p className="mt-0.5 text-amber-800">
                Extraction changed after this calculation. Re-run analysis before approving
                findings or generating drafts.
              </p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            pill
            loading={busy}
            onClick={() => void onReanalyze()}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            className="border-amber-400 bg-white text-amber-900 hover:bg-amber-100"
          >
            Re-run Analysis
          </Button>
        </div>
      )}

      {/* Signature Midnight-Navy & Gold Headline Comparison Banner with Parallax */}
      <section className="relative overflow-hidden rounded-3xl border border-navy-800 bg-navy-950 p-5 text-white shadow-elevated sm:p-6">
        <ParallaxHeroBg src="/images/hero-banner.jpg" className="opacity-65" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/82 to-[#0B1B36]/60" />
        <div className="relative flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-medium text-teal-100">
                Deterministic Python APR Result · tol 1e-10
              </span>
              {activeCase.synthetic_badge && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300/60 bg-amber-400/20 px-2.5 py-0.5 text-[11px] font-semibold text-amber-100">
                  {activeCase.synthetic_badge}
                </span>
              )}
            </div>
            <p className="text-xs text-teal-100/90">Effective APR Discrepancy vs. KFS</p>
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="tabular-nums text-3xl font-semibold tracking-[-0.03em] text-white sm:text-4xl">
                <AnimatedNumber value={gapPP} formatter={(v) => formatPP(v)} />
              </span>
              <span className="tabular-nums rounded-full bg-white/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-teal-100">
                <AnimatedNumber value={gapBps} formatter={(v) => formatBps(v)} />
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 border-t border-white/15 pt-4 md:border-l md:border-t-0 md:pl-6 md:pt-0">
            <div>
              <p className="text-[11px] text-teal-100/80">Undisclosed Charges</p>
              <p className="tabular-nums text-xl font-semibold text-white">
                <AnimatedNumber value={analysis.total_undisclosed_charges_inr} formatter={(v) => formatINR(v)} />
              </p>
            </div>
            <div>
              <p className="text-[11px] text-teal-100/80">Effective Net Proceeds</p>
              <p className="tabular-nums text-xl font-semibold text-white">
                <AnimatedNumber value={analysis.net_disbursed_inr} formatter={(v) => formatINR(v)} />
              </p>
            </div>
            <Button
              variant="outline"
              size="md"
              pill
              onClick={onProceedToDraft}
              rightIcon={<ArrowRight className="h-4 w-4" />}
              className="border-white bg-white text-navy-950 hover:bg-teal-50 hover:text-navy-950"
            >
              Approve & Draft
            </Button>
          </div>
        </div>
      </section>

      {/* Primary Effective APR KPI Grid */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          className="reveal-item reveal-delay-1"
          label="Disclosed Effective APR"
          value={<AnimatedNumber value={disclosedEffective} formatter={(v) => formatPct(v)} />}
          icon={<Percent className="h-4 w-4" />}
          badge={
            <InfoTooltip
              label="Disclosed Effective APR"
              explanation="The APR printed in your Key Facts Statement (KFS) on an effective annualised basis."
            />
          }
          footnote="From KFS (effective annualised)"
        />
        <Tilt3DCard className="reveal-item reveal-delay-2">
          <StatCard
            className="h-full"
            variant="highlight"
            label="Calculated Effective APR"
            value={<AnimatedNumber value={calculatedEffective} formatter={(v) => formatPct(v)} />}
            icon={<TrendingUp className="h-4 w-4" />}
            badge={<Badge variant="teal">Primary</Badge>}
            footnote="(1 + r_m)^12 - 1"
          />
        </Tilt3DCard>
        <StatCard
          className="reveal-item reveal-delay-3"
          label="Effective APR Gap"
          value={<AnimatedNumber value={gapPP} formatter={(v) => formatPP(v)} />}
          icon={<Calculator className="h-4 w-4" />}
          badge={
            <InfoTooltip
              label="Basis Points (bps)"
              explanation="1 percentage point (pp) equals 100 basis points (bps). For example, +4.64 pp is +464 bps."
            />
          }
          delta={formatBps(gapBps)}
          deltaTone={gapPP !== null && gapPP > 0.1 ? 'negative' : 'positive'}
          footnote="vs. lender KFS"
        />
        <StatCard
          className="reveal-item reveal-delay-4"
          label="Undisclosed Charges"
          value={<AnimatedNumber value={analysis.total_undisclosed_charges_inr} formatter={(v) => formatINR(v)} />}
          icon={<IndianRupee className="h-4 w-4" />}
          delta={flaggedTx.length > 0 ? `${flaggedTx.length} flagged debit(s)` : undefined}
          deltaTone="warning"
          footnote={`Net proceeds: ${formatINR(analysis.net_disbursed_inr)}`}
        />
      </section>

      {/* Signature True Cost Reveal: Stacked Principal Waterfall + Reconciliation Ledger */}
      <ScrollReveal>
        <TrueCostReveal activeCase={activeCase} onInspectEvidence={onInspectEvidence} />
      </ScrollReveal>

      {/* Visual APR Comparison Bar + Separate Nominal Strip (ADR-004) */}
      <Card padded>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold text-navy-950">
              Disclosed vs. Actual Effective APR Comparison
            </h2>
            <p className="text-xs text-slate-500">
              Primary RBI-style effective annualisation calculated deterministically from net
              disbursal cash flows.
            </p>
          </div>
          {gapPP !== null && (
            <Badge variant={gapPP > 0.1 ? 'rose' : 'emerald'} size="md">
              {gapPP > 0.1 ? `Higher by ${formatPP(gapPP)}` : 'Within disclosed range'}
            </Badge>
          )}
        </div>

        <div className="mt-5 space-y-4">
          <div>
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="font-medium text-slate-700">Disclosed Effective APR (KFS)</span>
              <span className="tabular-nums font-semibold text-navy-950">
                {formatPct(disclosedEffective)}
              </span>
            </div>
            <div className="h-4 w-full overflow-hidden rounded-full bg-surface-muted">
              <div
                className="h-full rounded-full bg-navy-700 transition-all duration-500"
                style={{ width: `${disclosedWidth}%` }}
              />
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="font-semibold text-teal-800">
                Calculated Effective APR (Actual Cash Flows)
              </span>
              <span className="tabular-nums font-semibold text-teal-800">
                {formatPct(calculatedEffective)}
              </span>
            </div>
            <div className="h-4 w-full overflow-hidden rounded-full bg-teal-50">
              <div
                className="h-full rounded-full bg-teal-600 transition-all duration-500"
                style={{ width: `${calculatedWidth}%` }}
              />
            </div>
          </div>
        </div>

        {(calculatedNominal !== null || disclosedNominal !== null) && (
          <div className="mt-5 flex flex-col gap-2 rounded-xl border border-sky-200 bg-sky-50/70 px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="sky">Comparison Only — nominal</Badge>
              <span className="text-sky-900">
                Nominal (<code className="font-mono">12 × r_m</code>) is never substituted for
                effective APR.
              </span>
            </div>
            <div className="tabular-nums flex flex-wrap gap-4 font-medium text-sky-950">
              <span>Disclosed nominal: {formatPct(disclosedNominal)}</span>
              <span>Calculated nominal: {formatPct(calculatedNominal)}</span>
              {nominalGapPP !== null && <span>Gap: {formatPP(nominalGapPP)}</span>}
            </div>
          </div>
        )}
      </Card>

      {/* AI Grounded Summary + RB-IOS Eligibility Snapshot */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {analysis.ai_summary && (
          <Card className="lg:col-span-7" padded>
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-teal-800">
              <Cpu className="h-4 w-4 text-teal-600" />
              <span>Grounded Summary (After Python `compute_apr` Tool Call)</span>
            </div>
            <p className="text-sm leading-relaxed text-slate-700">{analysis.ai_summary}</p>
          </Card>
        )}

        <Card
          variant="subtle"
          className={analysis.ai_summary ? 'lg:col-span-5' : 'lg:col-span-12'}
          padded
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <Scale className="h-4 w-4 text-navy-800" />
              <h3 className="text-sm font-semibold text-navy-950">RB-IOS 2026 Eligibility</h3>
            </div>
            <button
              type="button"
              onClick={onProceedToDraft}
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Edit context
            </button>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Badge variant={eligibilityVariant(analysis.eligibility.eligibility_status)} dot>
              {analysis.eligibility.eligibility_status}
            </Badge>
            <Badge
              variant={
                analysis.eligibility.draft_mode === 'READY_TO_FILE'
                  ? 'emerald'
                  : 'amber-dashed'
              }
            >
              {analysis.eligibility.draft_mode}
            </Badge>
          </div>
          <p className="mt-2.5 text-xs leading-relaxed text-slate-600">
            {analysis.eligibility.reason}
          </p>
        </Card>
      </div>

      {/* Marketing Claim Discrepancies vs Flagged Debits */}
      {(claims.length > 0 || flaggedTx.length > 0) && (
        <Card>
          <CardHeader
            title="Marketing Claims vs. Actual Bank Debits"
            description="Side-by-side comparison of extracted app promises against flagged statement charges."
          />
          <div className="grid grid-cols-1 divide-y divide-line lg:grid-cols-2 lg:divide-x lg:divide-y-0">
            <div className="p-5 sm:p-6">
              <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                <Megaphone className="h-3.5 w-3.5 text-amber-600" />
                App Screenshot Claims ({claims.length})
              </div>
              {claims.length === 0 ? (
                <p className="text-xs text-slate-500">No app screenshot claims extracted.</p>
              ) : (
                <ul className="space-y-2.5">
                  {claims.map((claim, idx) => (
                    <li
                      key={idx}
                      className="flex items-start justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/50 p-3.5"
                    >
                      <div>
                        <p className="text-sm font-medium text-navy-950">“{claim.claim_text}”</p>
                        <p className="mt-1 text-[11px] text-slate-600">{claim.claim_category}</p>
                      </div>
                      {claim.source_ref && (
                        <button
                          type="button"
                          onClick={() => onInspectEvidence(claim.source_ref!, claim.claim_text)}
                          className="shrink-0 rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 font-mono text-[10px] font-medium text-sky-800 hover:bg-sky-100"
                        >
                          Source
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="p-5 sm:p-6">
              <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                <IndianRupee className="h-3.5 w-3.5 text-rose-600" />
                Flagged Statement Debits ({flaggedTx.length})
              </div>
              {flaggedTx.length === 0 ? (
                <p className="text-xs text-slate-500">No suspicious debits flagged.</p>
              ) : (
                <ul className="space-y-2.5">
                  {flaggedTx.map((tx, idx) => (
                    <li
                      key={idx}
                      className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50/40 p-3.5"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-navy-950">{tx.description}</p>
                        <p className="tabular-nums mt-0.5 text-[11px] text-slate-600">
                          {tx.tx_date} · {tx.category ?? 'charge'}
                        </p>
                      </div>
                      <div className="flex shrink-0 flex-col items-end gap-1">
                        <span className="tabular-nums text-sm font-semibold text-rose-700">
                          {formatINR(tx.debit_inr)}
                        </span>
                        {tx.source_ref && (
                          <button
                            type="button"
                            onClick={() => onInspectEvidence(tx.source_ref!, tx.description)}
                            className="font-mono text-[10px] font-medium text-sky-700 hover:underline"
                          >
                            p.{tx.source_ref.page ?? '?'}
                          </button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </Card>
      )}

      {/* Audit Findings (R1–R7) */}
      <Card>
        <CardHeader
          title={`Audit Findings (R1–R7) · Analysis v${analysis.analysis_version}`}
          description={`${activeFindings.length} active finding${
            activeFindings.length === 1 ? '' : 's'
          }${supersededCount > 0 ? ` (${supersededCount} superseded hidden)` : ''}`}
          action={
            <Button
              variant="primary"
              size="sm"
              pill
              onClick={onProceedToDraft}
              rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Proceed to Borrower Approval
            </Button>
          }
        />

        <div className="divide-y divide-line">
          {activeFindings.length === 0 ? (
            <div className="p-6 text-xs text-slate-500">
              No active discrepancy findings were triggered for this case.
            </div>
          ) : (
            activeFindings.map((finding, idx) => (
              <StaggerItem key={finding.finding_id} index={idx} stepMs={55}>
              <article className="p-5 sm:px-6">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-md border border-navy-900 bg-navy-900 px-2 py-0.5 font-mono text-[11px] font-semibold text-white">
                        {finding.rule_id}
                      </span>
                      <Badge variant={severityVariant(finding.severity)}>
                        {finding.severity}
                      </Badge>
                      <Badge variant={consentVariant(finding.consent_status)} dot>
                        Consent: {finding.consent_status}
                      </Badge>
                      {finding.stale && <Badge variant="amber">STALE</Badge>}
                      {finding.approved && !finding.stale && (
                        <Badge variant="emerald">Approved</Badge>
                      )}
                    </div>
                    <h3 className="text-[15px] font-semibold text-navy-950">{finding.title}</h3>
                  </div>

                  {finding.amount_impact_inr !== null &&
                    finding.amount_impact_inr !== undefined && (
                      <div className="shrink-0 sm:text-right">
                        <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                          Rupee Impact
                        </div>
                        <div className="tabular-nums text-lg font-semibold text-navy-950">
                          {formatINR(finding.amount_impact_inr)}
                        </div>
                      </div>
                    )}
                </div>

                <p className="mt-2.5 text-[13px] leading-relaxed text-slate-600">
                  {finding.summary}
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {finding.regulatory_basis && (
                    <Badge variant="slate" className="font-mono text-[10px]">
                      Ref: {finding.regulatory_basis}
                    </Badge>
                  )}
                  {finding.source_refs.map((ref, idx) => (
                    <button
                      key={`${finding.finding_id}-ref-${idx}`}
                      type="button"
                      onClick={() =>
                        onInspectEvidence(ref, `${finding.rule_id}: ${finding.title}`)
                      }
                      className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2.5 font-mono text-[10px] font-medium text-sky-800 transition-colors hover:bg-sky-100"
                    >
                      <FileSearch className="h-3 w-3" />
                      {ref.doc_type.toUpperCase()}
                      {ref.page ? ` p.${ref.page}` : ''}
                    </button>
                  ))}
                  {finding.source_refs.length > 0 && (
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedFindings((prev) => ({
                          ...prev,
                          [finding.finding_id]: !prev[finding.finding_id],
                        }))
                      }
                      aria-expanded={Boolean(expandedFindings[finding.finding_id])}
                      className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-line bg-surface-subtle px-2.5 text-[11px] font-medium text-slate-700 hover:border-line-strong hover:text-navy-950"
                    >
                      {expandedFindings[finding.finding_id] ? (
                        <>
                          <ChevronUp className="h-3.5 w-3.5" />
                          Hide evidence quotes
                        </>
                      ) : (
                        <>
                          <ChevronDown className="h-3.5 w-3.5" />
                          Expand evidence ({finding.source_refs.length})
                        </>
                      )}
                    </button>
                  )}
                </div>

                {finding.source_refs.length > 0 && (
                  <AnimatedAccordion open={Boolean(expandedFindings[finding.finding_id])}>
                    <div className="mt-3 space-y-2 rounded-xl border border-line bg-surface-subtle p-3.5">
                      {finding.source_refs.map((ref, idx) => (
                        <div
                          key={`${finding.finding_id}-quote-${idx}`}
                          className="flex flex-col gap-1 border-b border-line pb-2 last:border-b-0 last:pb-0"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                            <span className="font-mono font-semibold text-navy-900">
                              {ref.doc_type.toUpperCase()} · {ref.document_id}
                              {ref.page ? ` · p.${ref.page}` : ''}
                            </span>
                            {ref.confidence !== null && ref.confidence !== undefined && (
                              <span className="tabular-nums text-slate-500">
                                Confidence: {Math.round(ref.confidence * 100)}%
                              </span>
                            )}
                          </div>
                          {ref.quote ? (
                            <blockquote className="border-l-2 border-teal-500 pl-2.5 text-xs italic text-slate-700">
                              “{ref.quote}”
                            </blockquote>
                          ) : (
                            <p className="text-[11px] text-slate-500">
                              No verbatim quotation recorded for this reference.
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </AnimatedAccordion>
                )}
              </article>
              </StaggerItem>
            ))
          )}
        </div>
      </Card>

      {/* Upfront Fee Breakdown Table (from KFS) */}
      {upfrontFees.length > 0 && (
        <Card>
          <CardHeader
            title="Disclosed KFS Upfront Fee Breakdown"
            description="Compare lender-disclosed upfront deductions against bank statement debits above."
          />
          <DataTableContainer>
            <DataTable>
              <DataTableHead>
                <DataTableHeaderCell>Fee Label</DataTableHeaderCell>
                <DataTableHeaderCell>Timing</DataTableHeaderCell>
                <DataTableHeaderCell className="text-right">Amount (INR)</DataTableHeaderCell>
                <DataTableHeaderCell className="text-right">Source</DataTableHeaderCell>
              </DataTableHead>
              <tbody>
                {upfrontFees.map((fee, idx) => (
                  <DataTableRow key={idx}>
                    <DataTableCell className="font-medium text-navy-950">{fee.label}</DataTableCell>
                    <DataTableCell className="text-slate-500">{fee.timing ?? '—'}</DataTableCell>
                    <DataTableCell className="tabular-nums text-right font-semibold text-navy-950">
                      {formatINR(fee.amount_inr)}
                    </DataTableCell>
                    <DataTableCell className="text-right">
                      {fee.source_ref ? (
                        <button
                          type="button"
                          onClick={() => onInspectEvidence(fee.source_ref!, fee.label)}
                          className="font-mono text-[11px] font-medium text-sky-700 hover:underline"
                        >
                          p.{fee.source_ref.page ?? '?'}
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </DataTableCell>
                  </DataTableRow>
                ))}
              </tbody>
            </DataTable>
          </DataTableContainer>
        </Card>
      )}

      {/* Show the Maths: IRR Equation & Monthly Cash-Flow Schedule */}
      <Card>
        <CardHeader
          title="Show the Maths — IRR & Monthly Cash Flows"
          description="Solved deterministically in Python via NPV = 0 root-finding."
          action={
            <div className="flex flex-wrap gap-2">
              <Badge variant={analysis.solver_converged ? 'emerald' : 'rose'} dot>
                {analysis.solver_converged ? 'Converged' : 'Did Not Converge'}
              </Badge>
              <Badge variant="slate" className="tabular-nums">
                {analysis.solver_iterations} iterations
              </Badge>
            </div>
          }
        />
        <CardBody className="space-y-4">
          <div className="rounded-xl border border-navy-800 bg-navy-950 p-4 font-mono text-xs text-slate-200">
            <div className="text-slate-400">// Deterministic Monthly IRR Equation</div>
            <div className="mt-1 text-teal-300">
              Σ (CF_t / (1 + r_m)^t) = 0, &nbsp; t = 0..{Math.max(0, cashFlows.length - 1)}
            </div>
            <div className="tabular-nums mt-2.5 flex flex-wrap gap-x-6 gap-y-1 text-[11px] text-slate-300">
              <span>
                r_m ={' '}
                {analysis.monthly_irr !== null && analysis.monthly_irr !== undefined
                  ? analysis.monthly_irr.toFixed(10)
                  : '—'}
              </span>
              <span>
                APR_eff = (1 + r_m)^12 - 1 ={' '}
                <strong className="text-teal-300">{formatPct(calculatedEffective)}</strong>
              </span>
              {calculatedNominal !== null && (
                <span>
                  APR_nom (nominal) = 12 × r_m = {formatPct(calculatedNominal)}
                </span>
              )}
            </div>
          </div>

          {cashFlows.length > 0 && (
            <>
              <div className="overflow-hidden rounded-xl border border-line">
                <DataTableContainer>
                  <DataTable>
                    <DataTableHead>
                      <DataTableHeaderCell>Period (t)</DataTableHeaderCell>
                      <DataTableHeaderCell>Direction</DataTableHeaderCell>
                      <DataTableHeaderCell className="text-right">
                        Cash Flow (INR)
                      </DataTableHeaderCell>
                    </DataTableHead>
                    <tbody>
                      {displayedFlows.map((cf, idx) => (
                        <DataTableRow key={idx}>
                          <DataTableCell className="tabular-nums font-mono text-xs text-slate-600">
                            t = {idx}
                          </DataTableCell>
                          <DataTableCell>
                            <Badge variant={cf >= 0 ? 'emerald' : 'slate'}>
                              {cf >= 0 ? 'Net Disbursal Inflow' : 'EMI Outflow'}
                            </Badge>
                          </DataTableCell>
                          <DataTableCell
                            className={`tabular-nums text-right font-semibold ${
                              cf >= 0 ? 'text-emerald-700' : 'text-navy-950'
                            }`}
                          >
                            {formatINR(cf, true)}
                          </DataTableCell>
                        </DataTableRow>
                      ))}
                    </tbody>
                  </DataTable>
                </DataTableContainer>
              </div>
              {cashFlows.length > 7 && (
                <button
                  type="button"
                  onClick={() => setShowFullSchedule((prev) => !prev)}
                  className="inline-flex min-h-[34px] items-center gap-1.5 text-xs font-semibold text-teal-700 hover:underline"
                >
                  {showFullSchedule ? (
                    <>
                      <ChevronUp className="h-4 w-4" />
                      Show compact schedule (first 7 rows)
                    </>
                  ) : (
                    <>
                      <ChevronDown className="h-4 w-4" />
                      Show all {cashFlows.length} cash-flow periods
                    </>
                  )}
                </button>
              )}
            </>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
