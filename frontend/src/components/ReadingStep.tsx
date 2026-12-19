import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileSearch,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Pencil,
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
import {
  Button,
  Card,
  CardBody,
  CardFooter,
  CardHeader,
  DataTable,
  DataTableCell,
  DataTableContainer,
  DataTableHead,
  DataTableHeaderCell,
  DataTableRow,
  EmptyState,
  FormField,
  Input,
  SegmentedTabs,
} from './ui';

interface ReadingStepProps {
  activeCase: CaseDetailResponse;
  busy: boolean;
  onExtract: (forceReextract?: boolean) => Promise<void>;
  onSaveExtraction: (payload: PatchExtractionPayload) => Promise<void>;
  onAnalyze: () => Promise<void>;
  onInspectEvidence: (ref: SourceRef, label: string) => void;
}

type ReviewTab = 'kfs' | 'statement' | 'claims';
type TxFilter = 'all' | 'flagged';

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

  const [activeTab, setActiveTab] = useState<ReviewTab>('kfs');
  const [txFilter, setTxFilter] = useState<TxFilter>('all');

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

  function isModified(fieldPath: string): boolean {
    return Boolean(extraction?.modified_fields.includes(fieldPath));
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
      <Card>
        <EmptyState
          icon={<Sparkles className="h-6 w-6" />}
          title="Documents ready for multimodal extraction"
          description={`${activeCase.documents.length} document${
            activeCase.documents.length === 1 ? '' : 's'
          } uploaded. Run extraction to pull KFS terms, bank statement debits, and app marketing claims with SourceRef citations.`}
          action={
            <Button
              variant="primary"
              size="lg"
              pill
              loading={busy}
              disabled={activeCase.documents.length === 0}
              onClick={() => void onExtract(false)}
              leftIcon={<Sparkles className="h-4 w-4" />}
            >
              Run Extraction
            </Button>
          }
        />
      </Card>
    );
  }

  const transactions = stmt?.transactions ?? [];
  const flaggedCount = transactions.filter((t) => t.is_suspicious_charge).length;
  const visibleTransactions =
    txFilter === 'flagged' ? transactions.filter((t) => t.is_suspicious_charge) : transactions;

  const kfsEditableFields = [
    { id: 'lender', path: 'kfs.lender_name', label: 'Lender Name', value: lenderName, set: setLenderName, type: 'text' },
    { id: 'borrower', path: 'kfs.borrower_name', label: 'Borrower Name', value: borrowerName, set: setBorrowerName, type: 'text' },
    { id: 'principal', path: 'kfs.principal_amount_inr', label: 'Sanctioned Principal (INR)', value: principal, set: setPrincipal, type: 'number' },
    { id: 'net-disb', path: 'kfs.net_disbursed_amount_inr', label: 'KFS Net Disbursed (INR)', value: netDisbursed, set: setNetDisbursed, type: 'number' },
    { id: 'tenure', path: 'kfs.tenure_months', label: 'Tenure (Months)', value: tenureMonths, set: setTenureMonths, type: 'number' },
    { id: 'rate', path: 'kfs.interest_rate_pct', label: 'Stated Interest Rate (% p.a.)', value: interestRate, set: setInterestRate, type: 'number' },
    { id: 'disclosed-apr', path: 'kfs.disclosed_apr_pct', label: 'KFS Disclosed APR (%)', value: disclosedApr, set: setDisclosedApr, type: 'number' },
    { id: 'emi', path: 'kfs.emi_amount_inr', label: 'EMI Amount (INR)', value: emiAmount, set: setEmiAmount, type: 'number' },
  ];

  const pipelineSteps = [
    { label: 'Documents Uploaded', done: activeCase.documents.length > 0 },
    { label: 'Gemini Reading', done: true },
    { label: 'Borrower Review', done: extraction.user_confirmed || extraction.modified_fields.length > 0 },
    { label: 'Python APR Engine', done: Boolean(activeCase.analysis) && !activeCase.analysis?.stale },
  ];

  return (
    <div className="space-y-6">
      {/* 4-Stage Pipeline Card */}
      <Card padded>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {pipelineSteps.map((st, idx) => (
            <div
              key={st.label}
              className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 ${
                st.done
                  ? 'border-emerald-200 bg-emerald-50/50 text-emerald-900'
                  : 'border-line bg-surface-subtle text-slate-600'
              }`}
            >
              {st.done ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              ) : (
                <span className="tabular-nums flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-line-strong bg-white text-[10px] font-semibold text-slate-500">
                  {idx + 1}
                </span>
              )}
              <span className="truncate text-xs font-semibold">{st.label}</span>
            </div>
          ))}
        </div>

        <div className="mt-4 flex flex-col gap-3 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="teal" size="md" className="tabular-nums">
              Extraction v{extraction.extraction_version}
            </Badge>
            {activeCase.mode === 'demo_fallback' && (
              <Badge variant="amber" size="md" dot>
                DEMO FALLBACK (SYNTHETIC)
              </Badge>
            )}
            <Badge variant="slate" size="md">
              <Cpu className="h-3.5 w-3.5 text-teal-600" />
              {activeCase.tool_call_traces.length} compute_apr call
              {activeCase.tool_call_traces.length === 1 ? '' : 's'}
            </Badge>
            {extraction.modified_fields.length > 0 && (
              <Badge variant="navy" size="md">
                <Pencil className="h-3 w-3 text-teal-300" />
                {extraction.modified_fields.length} borrower-corrected
              </Badge>
            )}
            {extraction.user_confirmed && (
              <Badge variant="emerald" size="md" dot>
                Reviewed
              </Badge>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              pill
              disabled={busy}
              onClick={() => void onExtract(true)}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Re-extract
            </Button>
            <Button
              variant="primary"
              size="sm"
              pill
              loading={busy}
              disabled={dirty}
              onClick={() => void onAnalyze()}
              rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Run Deterministic Analysis
            </Button>
          </div>
        </div>
      </Card>

      {activeCase.analysis?.stale && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 shadow-card">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Previous analysis is stale</p>
            <p className="mt-0.5 text-amber-800">
              Extraction was modified after Analysis v{activeCase.analysis.analysis_version}. Run{' '}
              <strong>Deterministic Analysis</strong> again to recompute effective APR, findings,
              and approvals.
            </p>
          </div>
        </div>
      )}

      {extraction.warnings.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
          <p className="text-xs font-semibold text-amber-900">Extraction Warnings</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-800">
            {extraction.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Uploaded Document Chips */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {activeCase.documents.map((doc) => (
          <Card key={doc.document_id} className="flex items-center justify-between gap-3 p-4">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <Badge variant="sky">{doc.doc_type.toUpperCase()}</Badge>
                <span className="tabular-nums font-mono text-[10px] text-slate-500">
                  {formatBytes(doc.size_bytes)}
                </span>
              </div>
              <p className="mt-1.5 truncate text-xs font-semibold text-navy-950">
                {doc.original_filename}
              </p>
              <p className="text-[11px] text-slate-500">{docTypeLabel(doc.doc_type)}</p>
            </div>
          </Card>
        ))}
      </div>

      {/* Main Tabbed Extraction Review */}
      <Card>
        <CardHeader
          title="Extracted Evidence Review"
          description={
            <>
              Fields marked{' '}
              <span className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold text-teal-800">
                Corrected
              </span>{' '}
              were edited by you. Unmarked fields come directly from extraction.
            </>
          }
          action={
            <SegmentedTabs<ReviewTab>
              ariaLabel="Extraction review sections"
              activeId={activeTab}
              onChange={setActiveTab}
              items={[
                {
                  id: 'kfs',
                  label: 'KFS & Terms',
                  count: kfs?.upfront_fees.length ?? 0,
                  icon: <FileText className="h-3.5 w-3.5" />,
                },
                {
                  id: 'statement',
                  label: 'Bank Statement',
                  count: transactions.length,
                  icon: <FileSpreadsheet className="h-3.5 w-3.5" />,
                },
                {
                  id: 'claims',
                  label: 'App Claims',
                  count: shot?.claims.length ?? 0,
                  icon: <ImageIcon className="h-3.5 w-3.5" />,
                },
              ]}
            />
          }
        />

        <CardBody key={activeTab} className="tab-panel-enter space-y-6">
          {activeTab === 'kfs' && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {kfsEditableFields.map((field) => {
                  const corrected = isModified(field.path);
                  return (
                    <div
                      key={field.id}
                      className={`rounded-xl border p-3 transition-colors ${
                        corrected
                          ? 'border-teal-300 bg-teal-50/40'
                          : 'border-line bg-surface-subtle/60'
                      }`}
                    >
                      <div className="mb-1.5 flex items-center justify-between gap-2">
                        <label
                          htmlFor={field.id}
                          className="truncate text-[11px] font-semibold text-slate-700"
                        >
                          {field.label}
                        </label>
                        {corrected ? (
                          <Badge variant="teal">Corrected</Badge>
                        ) : (
                          <span className="text-[10px] text-slate-400">Extracted</span>
                        )}
                      </div>
                      <Input
                        id={field.id}
                        type={field.type}
                        step={field.type === 'number' ? 'any' : undefined}
                        value={field.value}
                        onChange={(e) => {
                          field.set(e.target.value);
                          setDirty(true);
                        }}
                        className={field.type === 'number' ? 'tabular-nums' : ''}
                      />
                    </div>
                  );
                })}
              </div>

              {/* Additional read-only KFS metadata */}
              {kfs && (
                <div className="grid grid-cols-2 gap-3 rounded-xl border border-line bg-surface-subtle p-4 text-xs sm:grid-cols-3 lg:grid-cols-6">
                  {[
                    { label: 'Loan Account', value: kfs.loan_account_masked ?? '—', mono: true },
                    { label: 'Interest Type', value: kfs.interest_type ?? '—' },
                    { label: 'First EMI Date', value: kfs.first_emi_date ?? '—', mono: true },
                    {
                      label: 'Cooling-Off',
                      value:
                        kfs.cooling_off_days !== null && kfs.cooling_off_days !== undefined
                          ? `${kfs.cooling_off_days} days`
                          : '—',
                    },
                    { label: 'Grievance Officer', value: kfs.grievance_officer ?? '—' },
                    { label: 'Nodal Officer', value: kfs.nodal_officer ?? '—' },
                  ].map((meta) => (
                    <div key={meta.label} className="min-w-0">
                      <dt className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                        {meta.label}
                      </dt>
                      <dd
                        className={`mt-1 truncate font-medium text-navy-950 ${
                          meta.mono ? 'tabular-nums font-mono text-[11px]' : ''
                        }`}
                      >
                        {meta.value}
                      </dd>
                    </div>
                  ))}
                </div>
              )}

              {/* KFS Upfront Fees Table */}
              <div>
                <div className="mb-2.5 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-navy-950">
                    KFS Upfront Fees ({kfs?.upfront_fees.length ?? 0})
                  </h3>
                  {kfs?.source_refs?.[0] && (
                    <button
                      type="button"
                      onClick={() => onInspectEvidence(kfs.source_refs[0], 'KFS Document Reference')}
                      className="inline-flex min-h-[32px] items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-3 text-[11px] font-medium text-sky-800 hover:bg-sky-100"
                    >
                      <FileSearch className="h-3.5 w-3.5" />
                      Inspect KFS Source
                    </button>
                  )}
                </div>

                {kfs && kfs.upfront_fees.length > 0 ? (
                  <div className="overflow-hidden rounded-xl border border-line">
                    <DataTableContainer>
                      <DataTable>
                        <DataTableHead>
                          <DataTableHeaderCell>Fee Label</DataTableHeaderCell>
                          <DataTableHeaderCell>Payable To</DataTableHeaderCell>
                          <DataTableHeaderCell>Timing</DataTableHeaderCell>
                          <DataTableHeaderCell className="text-right">Amount</DataTableHeaderCell>
                          <DataTableHeaderCell className="text-right">Evidence</DataTableHeaderCell>
                        </DataTableHead>
                        <tbody>
                          {kfs.upfront_fees.map((fee, idx) => (
                            <DataTableRow key={`${fee.label}-${idx}`}>
                              <DataTableCell className="font-medium text-navy-950">
                                {fee.label}
                              </DataTableCell>
                              <DataTableCell className="text-slate-500">
                                {fee.payable_to ?? '—'}
                              </DataTableCell>
                              <DataTableCell className="text-slate-500">
                                {fee.timing ?? '—'}
                              </DataTableCell>
                              <DataTableCell className="tabular-nums text-right font-semibold text-navy-950">
                                {formatINR(fee.amount_inr)}
                              </DataTableCell>
                              <DataTableCell className="text-right">
                                {fee.source_ref ? (
                                  <button
                                    type="button"
                                    onClick={() => onInspectEvidence(fee.source_ref!, fee.label)}
                                    className="inline-flex min-h-[30px] items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2.5 font-mono text-[11px] font-medium text-sky-800 hover:bg-sky-100"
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
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No upfront fees extracted from KFS.</p>
                )}
              </div>
            </>
          )}

          {activeTab === 'statement' && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div
                  className={`rounded-xl border p-3 ${
                    isModified('statement.disbursal_amount_inr')
                      ? 'border-teal-300 bg-teal-50/40'
                      : 'border-line bg-surface-subtle/60'
                  }`}
                >
                  <FormField
                    label="Bank Disbursal Credit (INR)"
                    htmlFor="stmt-disb"
                    helperText={
                      isModified('statement.disbursal_amount_inr')
                        ? 'Borrower-corrected value'
                        : 'Extracted from statement'
                    }
                  >
                    <Input
                      id="stmt-disb"
                      type="number"
                      step="any"
                      value={disbursalAmount}
                      onChange={(e) => {
                        setDisbursalAmount(e.target.value);
                        setDirty(true);
                      }}
                      className="tabular-nums"
                    />
                  </FormField>
                </div>

                <div
                  className={`rounded-xl border p-3 ${
                    isModified('statement.disbursal_date')
                      ? 'border-teal-300 bg-teal-50/40'
                      : 'border-line bg-surface-subtle/60'
                  }`}
                >
                  <FormField
                    label="Bank Disbursal Date"
                    htmlFor="stmt-date"
                    helperText={
                      isModified('statement.disbursal_date')
                        ? 'Borrower-corrected value'
                        : 'Extracted from statement'
                    }
                  >
                    <Input
                      id="stmt-date"
                      type="date"
                      value={disbursalDate}
                      onChange={(e) => {
                        setDisbursalDate(e.target.value);
                        setDirty(true);
                      }}
                      className="tabular-nums"
                    />
                  </FormField>
                </div>

                <div className="rounded-xl border border-line bg-surface-subtle p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Bank & Account
                  </p>
                  <p className="mt-1.5 text-sm font-semibold text-navy-950">
                    {stmt?.bank_name ?? '—'}
                  </p>
                  <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                    {stmt?.account_id_masked ?? 'Masked ID not extracted'}
                  </p>
                </div>

                <div className="rounded-xl border border-line bg-surface-subtle p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Extracted Debits
                  </p>
                  <p className="tabular-nums mt-1.5 text-sm font-semibold text-navy-950">
                    {transactions.length} transactions
                  </p>
                  <p className="tabular-nums mt-0.5 text-[11px] font-medium text-rose-700">
                    {flaggedCount} flagged charge{flaggedCount === 1 ? '' : 's'}
                  </p>
                </div>
              </div>

              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-navy-950">Statement Transactions</h3>
                  <SegmentedTabs<TxFilter>
                    ariaLabel="Filter statement transactions"
                    activeId={txFilter}
                    onChange={setTxFilter}
                    items={[
                      { id: 'all', label: 'All', count: transactions.length },
                      { id: 'flagged', label: 'Flagged', count: flaggedCount },
                    ]}
                  />
                </div>

                {visibleTransactions.length === 0 ? (
                  <p className="text-xs text-slate-500">No transactions match this filter.</p>
                ) : (
                  <div className="overflow-hidden rounded-xl border border-line">
                    <DataTableContainer>
                      <DataTable>
                        <DataTableHead>
                          <DataTableHeaderCell>Date</DataTableHeaderCell>
                          <DataTableHeaderCell>Description</DataTableHeaderCell>
                          <DataTableHeaderCell>Category</DataTableHeaderCell>
                          <DataTableHeaderCell className="text-right">Debit</DataTableHeaderCell>
                          <DataTableHeaderCell className="text-right">Credit</DataTableHeaderCell>
                          <DataTableHeaderCell className="text-right">Evidence</DataTableHeaderCell>
                        </DataTableHead>
                        <tbody>
                          {visibleTransactions.map((tx, idx) => (
                            <DataTableRow
                              key={idx}
                              className={tx.is_suspicious_charge ? 'bg-rose-50/40' : undefined}
                            >
                              <DataTableCell className="tabular-nums whitespace-nowrap font-mono text-xs text-slate-600">
                                {tx.tx_date}
                              </DataTableCell>
                              <DataTableCell className="font-medium text-navy-950">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span>{tx.description}</span>
                                  {tx.is_suspicious_charge && (
                                    <Badge variant="rose">Flagged</Badge>
                                  )}
                                </div>
                              </DataTableCell>
                              <DataTableCell>
                                <Badge variant="slate">{tx.category ?? 'other'}</Badge>
                              </DataTableCell>
                              <DataTableCell className="tabular-nums text-right font-semibold text-rose-700">
                                {tx.debit_inr > 0 ? formatINR(tx.debit_inr) : '—'}
                              </DataTableCell>
                              <DataTableCell className="tabular-nums text-right font-semibold text-emerald-700">
                                {tx.credit_inr > 0 ? formatINR(tx.credit_inr) : '—'}
                              </DataTableCell>
                              <DataTableCell className="text-right">
                                {tx.source_ref ? (
                                  <button
                                    type="button"
                                    onClick={() => onInspectEvidence(tx.source_ref!, tx.description)}
                                    className="inline-flex min-h-[30px] items-center rounded-full border border-sky-200 bg-sky-50 px-2.5 font-mono text-[11px] font-medium text-sky-800 hover:bg-sky-100"
                                  >
                                    p.{tx.source_ref.page ?? '?'}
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
                  </div>
                )}
              </div>
            </>
          )}

          {activeTab === 'claims' && (
            <div>
              {shot && shot.claims.length > 0 ? (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {shot.claims.map((claim, idx) => {
                    const conf =
                      claim.source_ref?.confidence !== null &&
                      claim.source_ref?.confidence !== undefined
                        ? Math.round(claim.source_ref.confidence * 100)
                        : null;
                    return (
                      <div
                        key={idx}
                        className="flex flex-col justify-between gap-3 rounded-2xl border border-line bg-surface-subtle p-4"
                      >
                        <div>
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Badge variant="navy">{claim.claim_category}</Badge>
                            {shot.app_or_platform && (
                              <span className="text-[11px] font-medium text-slate-500">
                                {shot.app_or_platform}
                              </span>
                            )}
                          </div>
                          <blockquote className="mt-3 border-l-2 border-teal-600 pl-3 text-sm font-medium text-navy-950">
                            “{claim.claim_text}”
                          </blockquote>
                          {claim.timestamp_text && (
                            <p className="mt-2 text-[11px] text-slate-500">
                              Timestamp: {claim.timestamp_text}
                            </p>
                          )}
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
                          {conf !== null ? (
                            <span className="tabular-nums text-[11px] font-medium text-slate-600">
                              Confidence: <strong>{conf}%</strong>
                            </span>
                          ) : (
                            <span className="text-[11px] text-slate-400">
                              Confidence not provided
                            </span>
                          )}
                          {claim.source_ref && (
                            <button
                              type="button"
                              onClick={() => onInspectEvidence(claim.source_ref!, claim.claim_text)}
                              className="inline-flex min-h-[30px] items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2.5 font-mono text-[11px] font-medium text-sky-800 hover:bg-sky-100"
                            >
                              <FileSearch className="h-3 w-3" />
                              SourceRef
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  No loan app screenshot claims extracted (optional document).
                </p>
              )}
            </div>
          )}
        </CardBody>

        <CardFooter>
          <div className="min-w-0 text-xs text-slate-600">
            {dirty ? (
              <Badge variant="amber" dot>
                Unsaved edits — save before running analysis
              </Badge>
            ) : extraction.modified_fields.length > 0 ? (
              <span className="truncate font-mono text-[11px] text-slate-500">
                Modified: {extraction.modified_fields.join(', ')}
              </span>
            ) : (
              <span>No manual overrides recorded yet.</span>
            )}
          </div>
          <Button
            variant="secondary"
            size="md"
            pill
            disabled={busy || !dirty}
            onClick={() => void handleSave()}
            leftIcon={<Save className="h-3.5 w-3.5" />}
          >
            Save Corrections (v{extraction.extraction_version + 1})
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
