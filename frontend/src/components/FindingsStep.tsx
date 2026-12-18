import { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  ChevronDown,
  ChevronUp,
  Cpu,
  FileSearch,
  RefreshCw,
} from 'lucide-react';
import type {
  CaseDetailResponse,
  ConsentStatus,
  FindingSeverity,
  SourceRef,
} from '../types/api';
import { formatBps, formatINR, formatPP, formatPct } from '../utils/format';
import { Badge, type BadgeVariant } from './Badge';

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

export function FindingsStep({
  activeCase,
  busy,
  onReanalyze,
  onInspectEvidence,
  onProceedToDraft,
}: FindingsStepProps) {
  const [showFullSchedule, setShowFullSchedule] = useState(false);

  const analysis = activeCase.analysis;
  if (!analysis) {
    return (
      <div className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-8 text-center">
        <Calculator className="mx-auto h-6 w-6 text-[#14B8A6]" />
        <h2 className="mt-3 text-base font-semibold text-[#F1F5F9]">No analysis yet</h2>
        <p className="mx-auto mt-1 max-w-md text-xs text-[#94A3B8]">
          Run deterministic Python analysis to compute effective APR, cash-flow IRR, and R1–R7
          findings.
        </p>
        <button
          type="button"
          disabled={busy}
          onClick={onReanalyze}
          className="mt-4 inline-flex items-center gap-2 rounded-md bg-[#14B8A6] px-4 py-2 text-xs font-semibold text-[#0B1220]"
        >
          Run Analysis
        </button>
      </div>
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
  const cashFlows = analysis.cash_flows_inr ?? [];
  const displayedFlows = showFullSchedule ? cashFlows : cashFlows.slice(0, 7);

  return (
    <div className="space-y-6">
      {analysis.stale && (
        <div className="flex flex-col gap-3 rounded-lg border border-[#F59E0B]/40 bg-[#F59E0B]/10 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 text-xs text-[#FBBF24]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">
                Analysis v{analysis.analysis_version} is stale
              </p>
              <p className="mt-0.5 text-[#FDE68A]">
                Extraction has changed since this calculation. Re-run analysis before approving
                findings or drafting.
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={onReanalyze}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[#F59E0B] px-3.5 py-2 text-xs font-semibold text-[#0B1220] hover:bg-[#D97706] disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Re-run Analysis
          </button>
        </div>
      )}

      {/* Primary Effective APR Comparison */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-[#94A3B8]">
            Disclosed Effective APR
          </p>
          <p className="tabular-nums mt-2 text-[28px] font-semibold leading-none tracking-[-0.025em] text-[#F1F5F9]">
            {formatPct(disclosedEffective)}
          </p>
          <p className="mt-2 text-[11px] text-[#64748B]">
            From KFS (effective annualised basis)
          </p>
        </div>

        <div className="rounded-lg border border-[#14B8A6]/40 bg-[#101A2E] p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11px] font-medium uppercase tracking-wide text-[#2DD4BF]">
              Calculated Effective APR
            </p>
            <Badge variant="teal">Primary</Badge>
          </div>
          <p className="tabular-nums mt-2 text-[28px] font-semibold leading-none tracking-[-0.025em] text-[#F1F5F9]">
            {formatPct(calculatedEffective)}
          </p>
          <p className="mt-2 font-mono text-[10px] text-[#94A3B8]">
            (1 + r_m)^12 - 1 · tol 1e-10
          </p>
        </div>

        <div
          className={`rounded-lg border bg-[#101A2E] p-5 ${
            gapPP !== null && gapPP > 0.1
              ? 'border-[#F43F5E]/45'
              : 'border-[#1E2D45]'
          }`}
        >
          <p className="text-[11px] font-medium uppercase tracking-wide text-[#94A3B8]">
            Effective APR Gap
          </p>
          <p
            className={`tabular-nums mt-2 text-[28px] font-semibold leading-none tracking-[-0.025em] ${
              gapPP !== null && gapPP > 0.1 ? 'text-[#FB7185]' : 'text-[#34D399]'
            }`}
          >
            {formatPP(gapPP)}
          </p>
          <p className="tabular-nums mt-2 text-xs text-[#94A3B8]">
            {formatBps(gapBps)} vs. KFS
          </p>
        </div>

        <div className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-[#94A3B8]">
            Undisclosed Charges
          </p>
          <p className="tabular-nums mt-2 text-[28px] font-semibold leading-none tracking-[-0.025em] text-[#FBBF24]">
            {formatINR(analysis.total_undisclosed_charges_inr)}
          </p>
          <p className="tabular-nums mt-2 text-[11px] text-[#94A3B8]">
            Net proceeds: {formatINR(analysis.net_disbursed_inr)}
          </p>
        </div>
      </section>

      {/* Separate Nominal Comparison Row (ADR-004) */}
      {(calculatedNominal !== null || disclosedNominal !== null) && (
        <section className="flex flex-col gap-3 rounded-lg border border-[#1E2D45] bg-[#101A2E]/70 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge variant="sky">Comparison Only — nominal</Badge>
            <span className="text-[#94A3B8]">
              Nominal APR (<code className="font-mono">12 × r_m</code>) is shown separately and
              never substituted for RBI-style effective APR.
            </span>
          </div>
          <div className="tabular-nums flex shrink-0 flex-wrap items-center gap-4 text-xs">
            <span className="text-[#94A3B8]">
              Disclosed nominal:{' '}
              <strong className="text-[#E2E8F0]">{formatPct(disclosedNominal)}</strong>
            </span>
            <span className="text-[#94A3B8]">
              Calculated nominal:{' '}
              <strong className="text-[#E2E8F0]">{formatPct(calculatedNominal)}</strong>
            </span>
            {nominalGapPP !== null && (
              <span className="text-[#94A3B8]">
                Gap nominal:{' '}
                <strong className="text-[#E2E8F0]">{formatPP(nominalGapPP)}</strong>
              </span>
            )}
          </div>
        </section>
      )}

      {/* Grounded Summary */}
      {analysis.ai_summary && (
        <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-4">
          <div className="mb-1.5 flex items-center gap-2 text-[11px] font-medium text-[#2DD4BF]">
            <Cpu className="h-3.5 w-3.5" />
            <span>Grounded Summary (After Python `compute_apr` Tool Call)</span>
          </div>
          <p className="text-[13px] leading-relaxed text-[#CBD5E1]">{analysis.ai_summary}</p>
        </section>
      )}

      {/* Findings List (R1-R7) */}
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E]">
        <div className="flex flex-col gap-2 border-b border-[#1E2D45] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
              Audit Findings (R1–R7) · Analysis v{analysis.analysis_version}
            </h2>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              {activeFindings.length} active finding{activeFindings.length === 1 ? '' : 's'}
              {supersededCount > 0 ? ` (${supersededCount} superseded hidden)` : ''}
            </p>
          </div>
          <button
            type="button"
            onClick={onProceedToDraft}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-[#14B8A6] px-4 py-2 text-xs font-semibold text-[#0B1220] hover:bg-[#0D9488] hover:text-[#F1F5F9]"
          >
            Proceed to Approve & Draft
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="divide-y divide-[#1E2D45]">
          {activeFindings.length === 0 ? (
            <div className="p-6 text-xs text-[#94A3B8]">
              No active discrepancy findings were triggered for this case.
            </div>
          ) : (
            activeFindings.map((finding) => (
              <article key={finding.finding_id} className="p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded border border-[#2D4263] bg-[#0B1220] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#F1F5F9]">
                        {finding.rule_id}
                      </span>
                      <Badge variant={severityVariant(finding.severity)}>
                        {finding.severity}
                      </Badge>
                      <Badge variant={consentVariant(finding.consent_status)}>
                        Consent: {finding.consent_status}
                      </Badge>
                      {finding.stale && <Badge variant="amber">STALE</Badge>}
                      {finding.approved && !finding.stale && (
                        <Badge variant="emerald">Approved</Badge>
                      )}
                    </div>
                    <h3 className="text-sm font-semibold text-[#F1F5F9]">{finding.title}</h3>
                  </div>

                  {finding.amount_impact_inr !== null &&
                    finding.amount_impact_inr !== undefined && (
                      <div className="shrink-0 sm:text-right">
                        <div className="text-[10px] uppercase tracking-wide text-[#64748B]">
                          Rupee Impact
                        </div>
                        <div className="tabular-nums text-base font-semibold text-[#F1F5F9]">
                          {formatINR(finding.amount_impact_inr)}
                        </div>
                      </div>
                    )}
                </div>

                <p className="mt-2.5 text-[13px] leading-relaxed text-[#CBD5E1]">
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
                      onClick={() => onInspectEvidence(ref, `${finding.rule_id}: ${finding.title}`)}
                      className="inline-flex items-center gap-1 rounded border border-[#38BDF8]/35 bg-[#38BDF8]/10 px-2 py-0.5 font-mono text-[10px] text-[#7DD3FC] transition-colors hover:bg-[#38BDF8]/20"
                    >
                      <FileSearch className="h-3 w-3" />
                      {ref.doc_type.toUpperCase()}
                      {ref.page ? ` p.${ref.page}` : ''}
                    </button>
                  ))}
                </div>
              </article>
            ))
          )}
        </div>
      </section>

      {/* Undisclosed Charge Breakdown from Statement */}
      {flaggedTx.length > 0 && (
        <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
          <h2 className="mb-3 text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
            Flagged Bank Statement Debits
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#1E2D45] text-[10px] uppercase tracking-wide text-[#64748B]">
                  <th className="py-2 pr-3 font-medium">Date</th>
                  <th className="py-2 px-3 font-medium">Description</th>
                  <th className="py-2 px-3 font-medium">Category</th>
                  <th className="py-2 px-3 text-right font-medium">Debit (INR)</th>
                  <th className="py-2 pl-3 text-right font-medium">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E2D45]/70">
                {flaggedTx.map((tx, idx) => (
                  <tr key={idx}>
                    <td className="tabular-nums whitespace-nowrap py-2.5 pr-3 text-[#94A3B8]">
                      {tx.tx_date}
                    </td>
                    <td className="py-2.5 px-3 text-[#F1F5F9]">{tx.description}</td>
                    <td className="py-2.5 px-3">
                      <Badge variant="slate">{tx.category ?? 'charge'}</Badge>
                    </td>
                    <td className="tabular-nums py-2.5 px-3 text-right font-semibold text-[#FB7185]">
                      {formatINR(tx.debit_inr)}
                    </td>
                    <td className="py-2.5 pl-3 text-right">
                      {tx.source_ref ? (
                        <button
                          type="button"
                          onClick={() => onInspectEvidence(tx.source_ref!, tx.description)}
                          className="font-mono text-[10px] text-[#38BDF8] hover:underline"
                        >
                          p.{tx.source_ref.page ?? '?'}
                        </button>
                      ) : (
                        <span className="text-[10px] text-[#64748B]">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Show the Maths: IRR Equation & Monthly Cash-Flow Table */}
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
        <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
              Show the Maths — IRR & Monthly Cash Flows
            </h2>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              Solved deterministically in Python via NPV = 0 root-finding.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant={analysis.solver_converged ? 'emerald' : 'rose'}>
              {analysis.solver_converged ? 'Converged' : 'Did Not Converge'}
            </Badge>
            <Badge variant="slate" className="tabular-nums">
              {analysis.solver_iterations} iterations
            </Badge>
          </div>
        </div>

        <div className="mb-4 rounded-md border border-[#1E2D45] bg-[#0B1220] p-4 font-mono text-xs text-[#E2E8F0]">
          <div className="text-[#94A3B8]">// Deterministic Monthly IRR Equation</div>
          <div className="mt-1 text-[#2DD4BF]">
            Σ (CF_t / (1 + r_m)^t) = 0, &nbsp; t = 0..{Math.max(0, cashFlows.length - 1)}
          </div>
          <div className="tabular-nums mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[11px] text-[#CBD5E1]">
            <span>
              r_m ={' '}
              {analysis.monthly_irr !== null && analysis.monthly_irr !== undefined
                ? analysis.monthly_irr.toFixed(10)
                : '—'}
            </span>
            <span>
              APR_eff = (1 + r_m)^12 - 1 ={' '}
              <strong className="text-[#2DD4BF]">{formatPct(calculatedEffective)}</strong>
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
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#1E2D45] text-[10px] uppercase tracking-wide text-[#64748B]">
                    <th className="py-2 pr-3 font-medium">Period (t)</th>
                    <th className="py-2 px-3 font-medium">Direction</th>
                    <th className="py-2 pl-3 text-right font-medium">Cash Flow (INR)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E2D45]/70">
                  {displayedFlows.map((cf, idx) => (
                    <tr key={idx}>
                      <td className="tabular-nums py-2 pr-3 font-mono text-[#94A3B8]">
                        t = {idx}
                      </td>
                      <td className="py-2 px-3">
                        <Badge variant={cf >= 0 ? 'emerald' : 'slate'}>
                          {cf >= 0 ? 'Net Disbursal Inflow' : 'EMI Outflow'}
                        </Badge>
                      </td>
                      <td
                        className={`tabular-nums py-2 pl-3 text-right font-medium ${
                          cf >= 0 ? 'text-[#34D399]' : 'text-[#E2E8F0]'
                        }`}
                      >
                        {formatINR(cf, true)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {cashFlows.length > 7 && (
              <button
                type="button"
                onClick={() => setShowFullSchedule((prev) => !prev)}
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-[#14B8A6] hover:underline"
              >
                {showFullSchedule ? (
                  <>
                    <ChevronUp className="h-3.5 w-3.5" />
                    Show compact schedule (first 7 rows)
                  </>
                ) : (
                  <>
                    <ChevronDown className="h-3.5 w-3.5" />
                    Show all {cashFlows.length} cash-flow periods
                  </>
                )}
              </button>
            )}
          </>
        )}
      </section>
    </div>
  );
}
