import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Cpu,
  FileSearch,
  Loader2,
  RefreshCw,
  Save,
  Sparkles,
} from 'lucide-react';
import type {
  CaseDetailResponse,
  PatchExtractionPayload,
  SourceRef,
} from '../types/api';
import { docTypeLabel, formatBytes, formatINR } from '../utils/format';
import { Badge } from './Badge';

interface ReadingStepProps {
  activeCase: CaseDetailResponse;
  busy: boolean;
  onExtract: (forceReextract?: boolean) => Promise<void>;
  onSaveExtraction: (payload: PatchExtractionPayload) => Promise<void>;
  onAnalyze: () => Promise<void>;
  onInspectEvidence: (ref: SourceRef, label: string) => void;
}

export function ReadingStep({
  activeCase,
  busy,
  onExtract,
  onSaveExtraction,
  onAnalyze,
  onInspectEvidence,
}: ReadingStepProps) {
  const extraction = activeCase.extraction;
  const kfs = extraction?.kfs;
  const stmt = extraction?.statement;
  const shot = extraction?.screenshot;

  const [lenderName, setLenderName] = useState('');
  const [borrowerName, setBorrowerName] = useState('');
  const [principal, setPrincipal] = useState('');
  const [netDisbursed, setNetDisbursed] = useState('');
  const [tenureMonths, setTenureMonths] = useState('');
  const [interestRate, setInterestRate] = useState('');
  const [disclosedApr, setDisclosedApr] = useState('');
  const [emiAmount, setEmiAmount] = useState('');
  const [disbursalAmount, setDisbursalAmount] = useState('');
  const [disbursalDate, setDisbursalDate] = useState('');
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (!extraction) return;
    setLenderName(extraction.kfs.lender_name ?? '');
    setBorrowerName(extraction.kfs.borrower_name ?? '');
    setPrincipal(
      extraction.kfs.principal_amount_inr !== null &&
        extraction.kfs.principal_amount_inr !== undefined
        ? String(extraction.kfs.principal_amount_inr)
        : '',
    );
    setNetDisbursed(
      extraction.kfs.net_disbursed_amount_inr !== null &&
        extraction.kfs.net_disbursed_amount_inr !== undefined
        ? String(extraction.kfs.net_disbursed_amount_inr)
        : '',
    );
    setTenureMonths(
      extraction.kfs.tenure_months !== null && extraction.kfs.tenure_months !== undefined
        ? String(extraction.kfs.tenure_months)
        : '',
    );
    setInterestRate(
      extraction.kfs.interest_rate_pct !== null &&
        extraction.kfs.interest_rate_pct !== undefined
        ? String(extraction.kfs.interest_rate_pct)
        : '',
    );
    setDisclosedApr(
      extraction.kfs.disclosed_apr_pct !== null &&
        extraction.kfs.disclosed_apr_pct !== undefined
        ? String(extraction.kfs.disclosed_apr_pct)
        : '',
    );
    setEmiAmount(
      extraction.kfs.emi_amount_inr !== null && extraction.kfs.emi_amount_inr !== undefined
        ? String(extraction.kfs.emi_amount_inr)
        : '',
    );
    setDisbursalAmount(
      extraction.statement.disbursal_amount_inr !== null &&
        extraction.statement.disbursal_amount_inr !== undefined
        ? String(extraction.statement.disbursal_amount_inr)
        : '',
    );
    setDisbursalDate(extraction.statement.disbursal_date ?? '');
    setDirty(false);
  }, [extraction]);

  function toNum(v: string): number | undefined {
    const trimmed = v.trim();
    if (!trimmed) return undefined;
    const n = Number(trimmed);
    return Number.isFinite(n) ? n : undefined;
  }

  async function handleSave() {
    if (!extraction) return;
    await onSaveExtraction({
      expected_extraction_version: extraction.extraction_version,
      kfs: {
        lender_name: lenderName.trim() || null,
        borrower_name: borrowerName.trim() || null,
        principal_amount_inr: toNum(principal) ?? null,
        net_disbursed_amount_inr: toNum(netDisbursed) ?? null,
        tenure_months: toNum(tenureMonths) ?? null,
        interest_rate_pct: toNum(interestRate) ?? null,
        disclosed_apr_pct: toNum(disclosedApr) ?? null,
        emi_amount_inr: toNum(emiAmount) ?? null,
      },
      statement: {
        disbursal_amount_inr: toNum(disbursalAmount) ?? null,
        disbursal_date: disbursalDate.trim() || null,
      },
      user_confirmed: true,
    });
    setDirty(false);
  }

  if (!extraction) {
    return (
      <div className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-8 text-center">
        <Sparkles className="mx-auto h-6 w-6 text-[#14B8A6]" />
        <h2 className="mt-3 text-base font-semibold text-[#F1F5F9]">
          Documents ready for multimodal extraction
        </h2>
        <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-[#94A3B8]">
          {activeCase.documents.length} document{activeCase.documents.length === 1 ? '' : 's'}{' '}
          uploaded. Run extraction to pull KFS terms, statement debits, and app claims with
          SourceRef provenance.
        </p>
        <button
          type="button"
          disabled={busy || activeCase.documents.length === 0}
          onClick={() => onExtract(false)}
          className="mt-5 inline-flex items-center gap-2 rounded-md bg-[#14B8A6] px-5 py-2.5 text-xs font-semibold text-[#0B1220] hover:bg-[#0D9488] hover:text-[#F1F5F9] disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
          Run Extraction
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 rounded-lg border border-[#1E2D45] bg-[#101A2E] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="teal" className="tabular-nums">
            Extraction v{extraction.extraction_version}
          </Badge>
          {activeCase.mode === 'demo_fallback' && (
            <Badge variant="amber">DEMO FALLBACK (CACHED/SYNTHETIC)</Badge>
          )}
          <Badge variant="slate">
            <Cpu className="h-3 w-3 text-[#14B8A6]" />
            {activeCase.tool_call_traces.length} compute_apr call
            {activeCase.tool_call_traces.length === 1 ? '' : 's'}
          </Badge>
          {extraction.user_confirmed && <Badge variant="emerald">Reviewed</Badge>}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => onExtract(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#2D4263] bg-transparent px-3 py-1.5 text-xs font-medium text-[#CBD5E1] hover:bg-[#15223B] disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Re-extract
          </button>
          <button
            type="button"
            disabled={busy || dirty}
            onClick={onAnalyze}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#14B8A6] px-4 py-1.5 text-xs font-semibold text-[#0B1220] hover:bg-[#0D9488] hover:text-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-45"
          >
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ArrowRight className="h-3.5 w-3.5" />
            )}
            Run Deterministic Analysis
          </button>
        </div>
      </div>

      {activeCase.analysis?.stale && (
        <div className="flex items-start gap-2.5 rounded-lg border border-[#F59E0B]/40 bg-[#F59E0B]/10 p-3.5 text-xs text-[#FBBF24]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">Previous analysis is stale</p>
            <p className="mt-0.5 text-[#FDE68A]">
              Extraction was modified after Analysis v{activeCase.analysis.analysis_version}. Run
              Deterministic Analysis again to recompute APR, findings, and approvals.
            </p>
          </div>
        </div>
      )}

      {extraction.warnings.length > 0 && (
        <div className="rounded-lg border border-[#F59E0B]/30 bg-[#101A2E] p-3.5">
          <p className="text-xs font-semibold text-[#FBBF24]">Extraction Warnings</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[#CBD5E1]">
            {extraction.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {activeCase.documents.map((doc) => (
          <div
            key={doc.document_id}
            className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-3.5"
          >
            <div className="flex items-center justify-between gap-2">
              <Badge variant="sky">{doc.doc_type.toUpperCase()}</Badge>
              <span className="tabular-nums text-[10px] text-[#64748B]">
                {formatBytes(doc.size_bytes)}
              </span>
            </div>
            <p className="mt-2 truncate text-xs font-medium text-[#F1F5F9]">
              {doc.original_filename}
            </p>
            <p className="mt-0.5 text-[10px] text-[#94A3B8]">{docTypeLabel(doc.doc_type)}</p>
          </div>
        ))}
      </div>

      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
        <div className="mb-4 flex flex-col gap-2 border-b border-[#1E2D45] pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
              Editable Extracted Fields
            </h2>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              Verify or correct values before running Python APR calculations. Material edits
              increment <code className="font-mono text-[#CBD5E1]">extraction_version</code> and
              mark prior analyses stale.
            </p>
          </div>
          {dirty && (
            <Badge variant="amber">Unsaved edits — save before analyzing</Badge>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { id: 'lender', label: 'Lender Name', value: lenderName, set: setLenderName, type: 'text' },
            { id: 'borrower', label: 'Borrower Name', value: borrowerName, set: setBorrowerName, type: 'text' },
            { id: 'principal', label: 'Sanctioned Principal (INR)', value: principal, set: setPrincipal, type: 'number' },
            { id: 'net-disb', label: 'KFS Net Disbursed (INR)', value: netDisbursed, set: setNetDisbursed, type: 'number' },
            { id: 'tenure', label: 'Tenure (Months)', value: tenureMonths, set: setTenureMonths, type: 'number' },
            { id: 'rate', label: 'Stated Interest Rate (% p.a.)', value: interestRate, set: setInterestRate, type: 'number' },
            { id: 'disclosed-apr', label: 'KFS Disclosed APR (%)', value: disclosedApr, set: setDisclosedApr, type: 'number' },
            { id: 'emi', label: 'EMI Amount (INR)', value: emiAmount, set: setEmiAmount, type: 'number' },
            { id: 'stmt-disb', label: 'Bank Disbursal Credit (INR)', value: disbursalAmount, set: setDisbursalAmount, type: 'number' },
            { id: 'stmt-date', label: 'Bank Disbursal Date', value: disbursalDate, set: setDisbursalDate, type: 'date' },
          ].map((field) => (
            <div key={field.id}>
              <label
                htmlFor={field.id}
                className="mb-1 block text-[11px] font-medium text-[#94A3B8]"
              >
                {field.label}
              </label>
              <input
                id={field.id}
                type={field.type}
                step={field.type === 'number' ? 'any' : undefined}
                value={field.value}
                onChange={(e) => {
                  field.set(e.target.value);
                  setDirty(true);
                }}
                className={`w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-3 py-2 text-xs text-[#F1F5F9] focus:border-[#14B8A6] focus:outline-none ${
                  field.type === 'number' || field.type === 'date' ? 'tabular-nums' : ''
                }`}
              />
            </div>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#1E2D45] pt-4">
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#64748B]">
            {extraction.modified_fields.length > 0 && (
              <span>
                Modified: <span className="font-mono text-[#94A3B8]">{extraction.modified_fields.join(', ')}</span>
              </span>
            )}
          </div>
          <button
            type="button"
            disabled={busy || !dirty}
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#14B8A6]/50 bg-[#14B8A6]/15 px-4 py-2 text-xs font-semibold text-[#2DD4BF] hover:bg-[#14B8A6]/25 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" />
            Save Corrections (v{extraction.extraction_version + 1})
          </button>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#CBD5E1]">
              KFS Upfront Fees ({kfs?.upfront_fees.length ?? 0})
            </h3>
            {kfs?.source_refs?.[0] && (
              <button
                type="button"
                onClick={() => onInspectEvidence(kfs.source_refs[0], 'KFS Document Reference')}
                className="inline-flex items-center gap-1 text-[11px] text-[#38BDF8] hover:underline"
              >
                <FileSearch className="h-3 w-3" />
                SourceRef
              </button>
            )}
          </div>
          {kfs && kfs.upfront_fees.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#1E2D45] text-[10px] uppercase text-[#64748B]">
                    <th className="py-2 pr-2 font-medium">Fee Label</th>
                    <th className="py-2 px-2 font-medium">Timing</th>
                    <th className="py-2 pl-2 text-right font-medium">Amount</th>
                    <th className="py-2 pl-2 text-right font-medium">Proof</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E2D45]/70">
                  {kfs.upfront_fees.map((fee, idx) => (
                    <tr key={`${fee.label}-${idx}`}>
                      <td className="py-2 pr-2 text-[#E2E8F0]">{fee.label}</td>
                      <td className="py-2 px-2 text-[#94A3B8]">{fee.timing ?? '—'}</td>
                      <td className="tabular-nums py-2 pl-2 text-right font-medium text-[#F1F5F9]">
                        {formatINR(fee.amount_inr)}
                      </td>
                      <td className="py-2 pl-2 text-right">
                        {fee.source_ref ? (
                          <button
                            type="button"
                            onClick={() => onInspectEvidence(fee.source_ref!, fee.label)}
                            className="font-mono text-[10px] text-[#38BDF8] hover:underline"
                          >
                            p.{fee.source_ref.page ?? '?'}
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
          ) : (
            <p className="text-xs text-[#64748B]">No upfront fees extracted from KFS.</p>
          )}
        </section>

        <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#CBD5E1]">
              Extracted Marketing Claims ({shot?.claims.length ?? 0})
            </h3>
            {shot?.app_or_platform && (
              <Badge variant="slate">{shot.app_or_platform}</Badge>
            )}
          </div>
          {shot && shot.claims.length > 0 ? (
            <ul className="space-y-2.5">
              {shot.claims.map((claim, idx) => (
                <li
                  key={idx}
                  className="flex items-start justify-between gap-3 rounded border border-[#1E2D45] bg-[#0B1220] p-3"
                >
                  <div>
                    <p className="text-xs font-medium text-[#F1F5F9]">“{claim.claim_text}”</p>
                    <p className="mt-1 text-[10px] text-[#94A3B8]">
                      Category: {claim.claim_category}
                      {claim.timestamp_text ? ` · ${claim.timestamp_text}` : ''}
                    </p>
                  </div>
                  {claim.source_ref && (
                    <button
                      type="button"
                      onClick={() => onInspectEvidence(claim.source_ref!, claim.claim_text)}
                      className="shrink-0 font-mono text-[10px] text-[#38BDF8] hover:underline"
                    >
                      SourceRef
                    </button>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[#64748B]">
              No app screenshot claims extracted (optional document).
            </p>
          )}

          {stmt && stmt.transactions.length > 0 && (
            <div className="mt-4 border-t border-[#1E2D45] pt-3">
              <p className="text-[11px] font-medium text-[#94A3B8]">
                Statement Transactions Extracted:{' '}
                <span className="tabular-nums text-[#F1F5F9]">
                  {stmt.transactions.length}
                </span>
                {' · '}Flagged Debits:{' '}
                <span className="tabular-nums text-[#FB7185]">
                  {stmt.transactions.filter((t) => t.is_suspicious_charge).length}
                </span>
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
