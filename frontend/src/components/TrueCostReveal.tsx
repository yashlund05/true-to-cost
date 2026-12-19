import { CornerDownRight, FileSearch, Lightbulb } from 'lucide-react';
import type { CaseDetailResponse, SourceRef } from '../types/api';
import { formatBps, formatINR, formatPP, formatPct } from '../utils/format';
import { Badge } from './Badge';
import { AnimatedNumber } from './ui/AnimatedNumber';
import { Card, CardBody, CardHeader } from './ui/Card';
import { InfoTooltip } from './ui/InfoTooltip';

interface TrueCostRevealProps {
  activeCase: CaseDetailResponse;
  onInspectEvidence: (ref: SourceRef, label: string) => void;
}

export function TrueCostReveal({ activeCase, onInspectEvidence }: TrueCostRevealProps) {
  const analysis = activeCase.analysis;
  const kfs = activeCase.extraction?.kfs;
  const stmt = activeCase.extraction?.statement;

  if (!analysis) return null;

  const principal = kfs?.principal_amount_inr ?? null;
  const disclosedNet = kfs?.net_disbursed_amount_inr ?? null;
  const actualNet = analysis.net_disbursed_inr ?? stmt?.disbursal_amount_inr ?? null;
  const upfrontFees = kfs?.upfront_fees ?? [];
  const disclosedFeeTotal = upfrontFees.reduce((sum, f) => sum + (f.amount_inr || 0), 0);
  const undisclosedTotal = analysis.total_undisclosed_charges_inr ?? 0;
  const flaggedTx = stmt?.transactions.filter((t) => t.is_suspicious_charge) ?? [];

  const disclosedEff = analysis.disclosed_apr_effective_pct ?? analysis.disclosed_apr_pct ?? null;
  const calculatedEff = analysis.apr_effective_pct ?? null;
  const gapPP =
    disclosedEff !== null && calculatedEff !== null ? calculatedEff - disclosedEff : null;
  const gapBps = analysis.apr_variance_bps ?? (gapPP !== null ? Math.round(gapPP * 100) : null);

  // Stacked principal waterfall bar denominator strictly from backend figures
  const barBase =
    principal !== null && principal > 0
      ? principal
      : (actualNet ?? 0) + disclosedFeeTotal + undisclosedTotal || 1;

  const disclosedNetPct = disclosedNet !== null ? Math.min(100, Math.max(0, (disclosedNet / barBase) * 100)) : 0;
  const disclosedFeePct = Math.min(100 - disclosedNetPct, Math.max(0, (disclosedFeeTotal / barBase) * 100));

  const actualNetPct = actualNet !== null ? Math.min(100, Math.max(0, (actualNet / barBase) * 100)) : 0;
  const actualDisclosedFeePct = Math.min(
    100 - actualNetPct,
    Math.max(0, (disclosedFeeTotal / barBase) * 100),
  );
  const undisclosedPct = Math.min(
    100 - actualNetPct - actualDisclosedFeePct,
    Math.max(0, (undisclosedTotal / barBase) * 100),
  );

  const hasPrincipalData = principal !== null && principal > 0 && actualNet !== null;

  return (
    <div className="space-y-5">
      {/* Row 1: Key Insight Card + Stacked Principal Reconciliation Bar (Ref 2 style) */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card className="flex flex-col justify-between lg:col-span-4" padded>
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-teal-200 bg-teal-50 text-teal-700">
                <Lightbulb className="h-5 w-5" />
              </div>
              {activeCase.synthetic_badge && (
                <Badge variant="amber" dot>
                  SYNTHETIC
                </Badge>
              )}
            </div>

            <h3 className="mt-4 text-lg font-semibold tracking-[-0.02em] text-navy-950">
              10-Second Key Insight
            </h3>

            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {gapPP !== null && gapPP > 0.1 ? (
                <>
                  Your actual effective APR is{' '}
                  <strong className="font-semibold text-rose-700">{formatPP(gapPP)}</strong> (
                  <strong className="font-mono text-rose-700">{formatBps(gapBps)}</strong>) higher
                  than what was disclosed in the KFS, driven by{' '}
                  <strong className="text-navy-950">{formatINR(undisclosedTotal)}</strong> in
                  additional deductions outside the KFS upfront fee schedule.
                </>
              ) : gapPP !== null ? (
                <>
                  Your calculated effective APR ({formatPct(calculatedEff)}) closely matches the
                  lender’s disclosed effective APR ({formatPct(disclosedEff)}).
                </>
              ) : (
                'Complete KFS and bank statement figures are needed to compute the full APR variance.'
              )}
            </p>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-3.5 text-[11px] text-slate-500">
            <span>Disclosed vs. Actual Effective APR</span>
            <InfoTooltip
              label="Effective APR"
              explanation="Annual Percentage Rate compounded monthly: ((1 + r_m)^12 - 1). It reflects the true yearly borrowing cost including upfront deductions from your net disbursal."
            />
          </div>
        </Card>

        <Card className="lg:col-span-8" padded>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="flex items-center gap-1.5 text-[15px] font-semibold text-navy-950">
                <span>Where Your Sanctioned Principal Went</span>
                <InfoTooltip
                  label="Net Disbursed Amount"
                  explanation="The actual rupees credited to your bank account after subtracting processing fees, insurance, documentation fees, and other upfront deductions."
                />
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Compares KFS-disclosed proceeds against actual bank disbursal and deductions.
              </p>
            </div>
            {principal !== null && (
              <div className="text-right">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                  Sanctioned Principal
                </p>
                <p className="text-lg font-semibold text-navy-950">
                  <AnimatedNumber value={principal} formatter={(v) => formatINR(v)} />
                </p>
              </div>
            )}
          </div>

          {!hasPrincipalData ? (
            <div className="mt-5 rounded-xl border border-dashed border-line-strong bg-surface-subtle p-5 text-xs text-slate-600">
              Sanctioned principal or actual net disbursal amount is missing from the extracted
              documents. Verify those fields on Step 2 (Reading & Verification) to render the
              proportional breakdown.
            </div>
          ) : (
            <div className="mt-6 space-y-5">
              {/* Bar 1: KFS Disclosed */}
              <div>
                <div className="mb-1.5 flex items-baseline justify-between gap-2 text-xs">
                  <span className="font-semibold text-navy-900">As Disclosed in KFS</span>
                  <span className="tabular-nums font-semibold text-navy-950">
                    {disclosedNet !== null ? formatINR(disclosedNet) : 'Not specified'}{' '}
                    <span className="font-normal text-slate-500">expected proceeds</span>
                  </span>
                </div>
                <div className="flex h-7 w-full overflow-hidden rounded-lg bg-surface-muted">
                  <div
                    className="h-full bg-navy-800 transition-all duration-700"
                    style={{ width: `${disclosedNetPct}%` }}
                    title={`KFS Net Disbursed: ${formatINR(disclosedNet)}`}
                  />
                  <div
                    className="h-full bg-teal-400 transition-all duration-700"
                    style={{ width: `${disclosedFeePct}%` }}
                    title={`Disclosed Upfront Fees: ${formatINR(disclosedFeeTotal)}`}
                  />
                </div>
              </div>

              {/* Bar 2: Actual Bank Disbursal */}
              <div>
                <div className="mb-1.5 flex items-baseline justify-between gap-2 text-xs">
                  <span className="font-semibold text-teal-800">Actual Bank Outcome</span>
                  <span className="tabular-nums font-semibold text-teal-900">
                    {formatINR(actualNet)}{' '}
                    <span className="font-normal text-slate-500">received</span>
                  </span>
                </div>
                <div className="flex h-7 w-full overflow-hidden rounded-lg bg-surface-muted">
                  <div
                    className="h-full bg-teal-600 transition-all duration-700"
                    style={{ width: `${actualNetPct}%` }}
                    title={`Actual Net Disbursed: ${formatINR(actualNet)}`}
                  />
                  <div
                    className="h-full bg-teal-300 transition-all duration-700"
                    style={{ width: `${actualDisclosedFeePct}%` }}
                    title={`Disclosed Upfront Fees: ${formatINR(disclosedFeeTotal)}`}
                  />
                  {undisclosedTotal > 0 && (
                    <div
                      className="h-full bg-rose-500 transition-all duration-700"
                      style={{ width: `${undisclosedPct}%` }}
                      title={`Undisclosed Deductions: ${formatINR(undisclosedTotal)}`}
                    />
                  )}
                </div>
              </div>

              {/* Legend + Highlighted Undisclosed Callout */}
              <div className="flex flex-col gap-3 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-wrap gap-x-4 gap-y-2 text-[11px] text-slate-600">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm bg-teal-600" />
                    Actual Net Disbursed
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm bg-teal-300" />
                    Disclosed Fees ({formatINR(disclosedFeeTotal)})
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" />
                    Undisclosed Charges ({formatINR(undisclosedTotal)})
                  </span>
                </div>

                {undisclosedTotal > 0 && (
                  <div className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-rose-900">
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-rose-700">
                        Extra Deducted
                      </p>
                      <p className="text-base font-semibold leading-tight text-rose-800">
                        <AnimatedNumber value={undisclosedTotal} formatter={(v) => formatINR(v)} />
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Row 2: Hierarchical Fee Reconciliation Ledger (Ref 1 style) */}
      <Card>
        <CardHeader
          title="Deduction & Fee Reconciliation Ledger"
          description="Every upfront deduction verified from KFS disclosures and flagged bank statement debits."
        />
        <CardBody className="p-0 sm:p-0">
          <div className="divide-y divide-line text-sm">
            {/* Group header */}
            <div className="flex items-center justify-between bg-surface-subtle px-5 py-3 text-xs font-semibold uppercase tracking-[0.04em] text-slate-600 sm:px-6">
              <span>Line Item</span>
              <span>Amount (INR)</span>
            </div>

            {/* Sanctioned Principal */}
            <div className="flex items-center justify-between px-5 py-3.5 sm:px-6">
              <span className="font-medium text-navy-950">Sanctioned Loan Principal</span>
              <span className="tabular-nums font-semibold text-navy-950">
                {principal !== null ? formatINR(principal) : 'Not extracted'}
              </span>
            </div>

            {/* Disclosed KFS Fees */}
            <div className="px-5 py-3.5 sm:px-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-navy-950">Disclosed Upfront Fees (KFS)</span>
                  <Badge variant="teal">{upfrontFees.length} item(s)</Badge>
                </div>
                <span className="tabular-nums font-semibold text-navy-950">
                  {disclosedFeeTotal > 0 ? `-${formatINR(disclosedFeeTotal)}` : '₹0'}
                </span>
              </div>
              {upfrontFees.length > 0 && (
                <div className="mt-2.5 space-y-2 pl-2 sm:pl-5">
                  {upfrontFees.map((fee, idx) => (
                    <div
                      key={idx}
                      className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600"
                    >
                      <div className="flex items-center gap-2">
                        <CornerDownRight className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                        <span>{fee.label}</span>
                        {fee.source_ref && (
                          <button
                            type="button"
                            onClick={() => onInspectEvidence(fee.source_ref!, fee.label)}
                            className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2 py-0.5 font-mono text-[10px] font-medium text-sky-800 hover:bg-sky-100"
                          >
                            <FileSearch className="h-2.5 w-2.5" />
                            p.{fee.source_ref.page ?? '?'}
                          </button>
                        )}
                      </div>
                      <span className="tabular-nums font-medium text-slate-800">
                        -{formatINR(fee.amount_inr)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Undisclosed / Flagged Deductions (Highlighted Box matching Ref 1) */}
            <div className="px-5 py-3.5 sm:px-6">
              <div className="rounded-xl border-2 border-rose-300 bg-rose-50/45 p-3.5 sm:p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-rose-950">
                      Additional / Undisclosed Deductions
                    </span>
                    <Badge variant="rose">Not in KFS</Badge>
                  </div>
                  <span className="tabular-nums font-semibold text-rose-700">
                    {undisclosedTotal > 0 ? `-${formatINR(undisclosedTotal)}` : '₹0'}
                  </span>
                </div>
                {flaggedTx.length > 0 ? (
                  <div className="mt-2.5 space-y-2 pl-1 sm:pl-4">
                    {flaggedTx.map((tx, idx) => (
                      <div
                        key={idx}
                        className="flex flex-wrap items-center justify-between gap-2 text-xs text-rose-900"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <CornerDownRight className="h-3.5 w-3.5 shrink-0 text-rose-400" />
                          <span>{tx.description}</span>
                          {tx.source_ref && (
                            <button
                              type="button"
                              onClick={() => onInspectEvidence(tx.source_ref!, tx.description)}
                              className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-white px-2 py-0.5 font-mono text-[10px] font-medium text-sky-800 hover:bg-sky-50"
                            >
                              <FileSearch className="h-2.5 w-2.5" />
                              p.{tx.source_ref.page ?? '?'}
                            </button>
                          )}
                        </div>
                        <span className="tabular-nums font-semibold text-rose-700">
                          -{formatINR(tx.debit_inr)}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="mt-1.5 text-xs text-rose-800">
                    {undisclosedTotal > 0
                      ? 'See R1–R7 findings below for the exact backend discrepancy items.'
                      : 'No undisclosed deductions flagged by the backend engine.'}
                  </p>
                )}
              </div>
            </div>

            {/* Total / Effective Net Proceeds */}
            <div className="flex items-center justify-between rounded-b-2xl bg-surface-subtle px-5 py-4 sm:px-6">
              <span className="font-semibold text-navy-950">Effective Net Proceeds Received</span>
              <span className="tabular-nums text-base font-semibold text-teal-800">
                <AnimatedNumber value={actualNet} formatter={(v) => formatINR(v)} />
              </span>
            </div>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
