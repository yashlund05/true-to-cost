import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileWarning,
  Loader2,
  Lock,
  Printer,
  Scale,
  ShieldAlert,
} from 'lucide-react';
import {
  type ApplicableTimelineSource,
  type CaseDetailResponse,
  type DraftType,
  type EligibilityStatus,
  type GrievanceContext,
  MANDATORY_LEGAL_DISCLAIMER,
  type PatchExtractionPayload,
  type REResponseStatus,
} from '../types/api';
import { downloadTextFile, formatDateTime, formatINR } from '../utils/format';
import { Badge, type BadgeVariant } from './Badge';

interface DraftStepProps {
  activeCase: CaseDetailResponse;
  busy: boolean;
  onSaveGrievanceAndReanalyze: (payload: PatchExtractionPayload) => Promise<void>;
  onSubmitApprovals: (payload: {
    approved_finding_ids: string[];
    rejected_finding_ids: string[];
    confirmed_accuracy: boolean;
    borrower_name?: string;
  }) => Promise<void>;
  onGenerateDraft: (draftType: DraftType, findingIds: string[]) => Promise<void>;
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

export function DraftStep({
  activeCase,
  busy,
  onSaveGrievanceAndReanalyze,
  onSubmitApprovals,
  onGenerateDraft,
}: DraftStepProps) {
  const analysis = activeCase.analysis;
  const extraction = activeCase.extraction;
  const activeFindings = useMemo(
    () => activeCase.findings.filter((f) => f.lifecycle_status !== 'SUPERSEDED' && !f.stale),
    [activeCase.findings],
  );

  // Per-finding selection state
  const [decisions, setDecisions] = useState<Record<string, 'approve' | 'reject'>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [confirmedAccuracy, setConfirmedAccuracy] = useState(false);
  const [borrowerName, setBorrowerName] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [activeDraftTab, setActiveDraftTab] = useState<DraftType>('bank_grievance');

  // 15-field GrievanceContext state
  const [gc, setGc] = useState<GrievanceContext>({
    approached_re_first: null,
    initial_grievance_date: null,
    applicable_timeline_source: 'DEFAULT_30D',
    applicable_wait_days: 30,
    re_response_status: null,
    re_last_communication_date: null,
    borrower_satisfied: null,
    evaluation_date: null,
    within_limitation_act: null,
    pending_or_decided_elsewhere: null,
    filed_by_advocate: null,
    subject_exclusion_flagged: null,
    addressed_directly_to_ombudsman: null,
    has_mandatory_details: null,
    pre_july_2026_legacy_filing: false,
  });

  useEffect(() => {
    const initial: Record<string, 'approve' | 'reject'> = {};
    for (const f of activeFindings) {
      if (activeCase.approval && !activeCase.approval.stale) {
        if (activeCase.approval.approved_finding_ids.includes(f.finding_id)) {
          initial[f.finding_id] = 'approve';
        } else if (activeCase.approval.rejected_finding_ids.includes(f.finding_id)) {
          initial[f.finding_id] = 'reject';
        }
      }
    }
    setDecisions(initial);
    setConfirmedAccuracy(Boolean(activeCase.approval && !activeCase.approval.stale));
    setBorrowerName(
      activeCase.approval?.borrower_name ?? extraction?.kfs.borrower_name ?? '',
    );
  }, [activeFindings, activeCase.approval, extraction?.kfs.borrower_name]);

  useEffect(() => {
    if (extraction?.grievance_context) {
      setGc({
        ...extraction.grievance_context,
        applicable_timeline_source:
          extraction.grievance_context.applicable_timeline_source ?? 'DEFAULT_30D',
        applicable_wait_days: extraction.grievance_context.applicable_wait_days ?? 30,
        pre_july_2026_legacy_filing:
          extraction.grievance_context.pre_july_2026_legacy_filing ?? false,
      });
    }
  }, [extraction?.grievance_context]);

  const selectedApprovedIds = activeFindings
    .filter((f) => decisions[f.finding_id] === 'approve')
    .map((f) => f.finding_id);
  const selectedRejectedIds = activeFindings
    .filter((f) => decisions[f.finding_id] === 'reject')
    .map((f) => f.finding_id);

  const hasValidApproval = Boolean(
    activeCase.approval &&
      !activeCase.approval.stale &&
      analysis &&
      !analysis.stale &&
      activeCase.approval.analysis_version === analysis.analysis_version &&
      activeCase.approval.approved_finding_ids.length > 0 &&
      activeCase.approval.confirmed_accuracy,
  );

  const draftLockReason = !analysis
    ? 'Run analysis first.'
    : analysis.stale
      ? 'Analysis is stale after extraction edit. Re-run analysis first.'
      : !hasValidApproval
        ? 'Approve at least one finding and submit explicit borrower approval to unlock drafting (HTTP 403 enforced server-side).'
        : null;

  const latestBankDraft = [...activeCase.drafts]
    .reverse()
    .find((d) => d.draft_type === 'bank_grievance');
  const latestRbiDraft = [...activeCase.drafts]
    .reverse()
    .find((d) => d.draft_type === 'rbi_ombudsman');
  const activeDraft = activeDraftTab === 'bank_grievance' ? latestBankDraft : latestRbiDraft;

  function parseTriBool(value: string): boolean | null {
    if (value === 'true') return true;
    if (value === 'false') return false;
    return null;
  }

  function toTriValue(value: boolean | null | undefined): string {
    if (value === true) return 'true';
    if (value === false) return 'false';
    return '';
  }

  async function handleSaveApproval() {
    await onSubmitApprovals({
      approved_finding_ids: selectedApprovedIds,
      rejected_finding_ids: selectedRejectedIds,
      confirmed_accuracy: confirmedAccuracy,
      borrower_name: borrowerName.trim() || undefined,
    });
  }

  async function handleCopyDraft(text: string, id: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 2000);
    } catch {
      // Clipboard blocked in some non-HTTPS environments
    }
  }

  async function handleEvaluateEligibility() {
    if (!extraction) return;
    await onSaveGrievanceAndReanalyze({
      expected_extraction_version: extraction.extraction_version,
      grievance_context: gc,
    });
  }

  const eligibility = analysis?.eligibility;

  return (
    <div className="space-y-6">
      {/* Section 1: Explicit Approval Gate */}
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
        <div className="mb-4 flex flex-col gap-2 border-b border-[#1E2D45] pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
                1. Explicit Borrower Approval Gate
              </h2>
              {hasValidApproval ? (
                <Badge variant="emerald">Approval Recorded</Badge>
              ) : (
                <Badge variant="rose">
                  <Lock className="h-3 w-3" />
                  Drafting Locked (HTTP 403)
                </Badge>
              )}
            </div>
            <p className="mt-1 text-xs text-[#94A3B8]">
              Select which findings to include or exclude. The backend rejects{' '}
              <code className="font-mono">POST /api/cases/{'{id}'}/draft</code> with HTTP 403
              without persisted approval for the active analysis version.
            </p>
          </div>
          {activeCase.approval && (
            <span className="tabular-nums font-mono text-[10px] text-[#94A3B8]">
              {activeCase.approval.approval_id} · v{activeCase.approval.analysis_version}
              {activeCase.approval.stale ? ' (STALE)' : ''}
            </span>
          )}
        </div>

        <div className="space-y-3">
          {activeFindings.length === 0 ? (
            <p className="text-xs text-[#94A3B8]">
              No active non-stale findings available for approval.
            </p>
          ) : (
            activeFindings.map((f) => {
              const choice = decisions[f.finding_id];
              return (
                <div
                  key={f.finding_id}
                  className={`rounded-lg border p-4 transition-colors ${
                    choice === 'approve'
                      ? 'border-[#10B981]/45 bg-[#10B981]/5'
                      : choice === 'reject'
                        ? 'border-[#F43F5E]/35 bg-[#F43F5E]/5'
                        : 'border-[#1E2D45] bg-[#0B1220]'
                  }`}
                >
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] font-semibold text-[#F1F5F9]">
                          {f.rule_id}
                        </span>
                        <span className="text-xs font-semibold text-[#F1F5F9]">{f.title}</span>
                        {f.amount_impact_inr !== null && f.amount_impact_inr !== undefined && (
                          <span className="tabular-nums font-mono text-xs text-[#FBBF24]">
                            {formatINR(f.amount_impact_inr)}
                          </span>
                        )}
                      </div>
                      <p className="text-xs leading-relaxed text-[#94A3B8]">{f.summary}</p>
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setDecisions((prev) => ({ ...prev, [f.finding_id]: 'approve' }))
                        }
                        className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                          choice === 'approve'
                            ? 'border-[#10B981] bg-[#10B981] text-[#0B1220]'
                            : 'border-[#2D4263] bg-[#101A2E] text-[#CBD5E1] hover:border-[#10B981]/60'
                        }`}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setDecisions((prev) => ({ ...prev, [f.finding_id]: 'reject' }))
                        }
                        className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                          choice === 'reject'
                            ? 'border-[#F43F5E] bg-[#F43F5E] text-[#F1F5F9]'
                            : 'border-[#2D4263] bg-[#101A2E] text-[#CBD5E1] hover:border-[#F43F5E]/60'
                        }`}
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                  <div className="mt-2.5">
                    <input
                      type="text"
                      value={notes[f.finding_id] ?? ''}
                      onChange={(e) =>
                        setNotes((prev) => ({ ...prev, [f.finding_id]: e.target.value }))
                      }
                      placeholder="Optional personal note for your review (not sent as a legal claim)"
                      className="w-full rounded border border-[#1E2D45] bg-[#101A2E] px-2.5 py-1.5 text-[11px] text-[#E2E8F0] placeholder-[#64748B] focus:border-[#14B8A6] focus:outline-none"
                    />
                  </div>
                </div>
              );
            })
          )}
        </div>

        <div className="mt-5 flex flex-col gap-4 border-t border-[#1E2D45] pt-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="borrower-sig-name"
                className="mb-1 block text-[11px] font-medium text-[#94A3B8]"
              >
                Borrower Name (for Letter Signature)
              </label>
              <input
                id="borrower-sig-name"
                type="text"
                value={borrowerName}
                onChange={(e) => setBorrowerName(e.target.value)}
                placeholder="Your display name"
                className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-3 py-2 text-xs text-[#F1F5F9] focus:border-[#14B8A6] focus:outline-none"
              />
            </div>

            <label className="flex cursor-pointer items-start gap-2.5 rounded-md border border-[#1E2D45] bg-[#0B1220] p-3 text-xs text-[#CBD5E1]">
              <input
                type="checkbox"
                checked={confirmedAccuracy}
                onChange={(e) => setConfirmedAccuracy(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#14B8A6]"
              />
              <span>
                I have reviewed the selected findings and extracted figures and approve them
                for inclusion in my complaint draft.
              </span>
            </label>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="tabular-nums text-xs text-[#94A3B8]">
              Selected:{' '}
              <strong className="text-[#34D399]">{selectedApprovedIds.length} approved</strong>
              {' · '}
              <strong className="text-[#FB7185]">{selectedRejectedIds.length} rejected</strong>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {!hasValidApproval && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    onGenerateDraft(
                      'bank_grievance',
                      selectedApprovedIds.length > 0
                        ? selectedApprovedIds
                        : activeFindings.slice(0, 1).map((f) => f.finding_id),
                    )
                  }
                  className="inline-flex items-center gap-1.5 rounded-md border border-[#F43F5E]/40 bg-[#F43F5E]/10 px-3 py-2 text-xs font-medium text-[#FB7185] hover:bg-[#F43F5E]/20 disabled:opacity-50"
                  title="Sends a live request to verify backend HTTP 403 enforcement"
                >
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Verify Backend 403 Gate
                </button>
              )}

              <button
                type="button"
                disabled={
                  busy || selectedApprovedIds.length === 0 || !confirmedAccuracy || Boolean(analysis?.stale)
                }
                onClick={handleSaveApproval}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#14B8A6] px-4 py-2 text-xs font-semibold text-[#0B1220] hover:bg-[#0D9488] hover:text-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-40"
              >
                {busy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                )}
                Approve Selected Findings
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Section 2: RB-IOS 2026 Deterministic Maintainability Form & Outcome */}
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
        <div className="mb-4 flex flex-col gap-3 border-b border-[#1E2D45] pb-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
              2. RB-IOS 2026 Maintainability Check (Deterministic Python)
            </h2>
            <p className="mt-1 text-xs text-[#94A3B8]">
              Eligibility is computed solely by deterministic rules in Python — never by Gemini.
              Saving updates re-evaluates deadlines and increments extraction version.
            </p>
          </div>
          {eligibility && (
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={eligibilityVariant(eligibility.eligibility_status)}>
                {eligibility.eligibility_status}
              </Badge>
              <Badge
                variant={
                  eligibility.draft_mode === 'READY_TO_FILE' ? 'emerald' : 'amber-dashed'
                }
              >
                {eligibility.draft_mode === 'READY_TO_FILE'
                  ? 'READY_TO_FILE'
                  : 'PRELIMINARY_DRAFT'}
              </Badge>
            </div>
          )}
        </div>

        {eligibility && (
          <div className="mb-5 rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-medium text-[#2DD4BF]">
                {eligibility.rule_applied}
              </span>
              <div className="tabular-nums flex flex-wrap gap-4 text-[11px] text-[#94A3B8]">
                {eligibility.relevant_dates.wait_expiry_date && (
                  <span>
                    Wait expiry:{' '}
                    <strong className="text-[#E2E8F0]">
                      {eligibility.relevant_dates.wait_expiry_date}
                    </strong>
                  </span>
                )}
                {eligibility.relevant_dates.filing_deadline_date && (
                  <span>
                    90d deadline:{' '}
                    <strong className="text-[#E2E8F0]">
                      {eligibility.relevant_dates.filing_deadline_date}
                    </strong>
                  </span>
                )}
              </div>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#CBD5E1]">{eligibility.reason}</p>
            {eligibility.supporting_evidence.length > 0 && (
              <p className="mt-2 font-mono text-[10px] text-[#64748B]">
                Evidence inputs: {eligibility.supporting_evidence.join(', ')}
              </p>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Approached RE First?
            </label>
            <select
              value={toTriValue(gc.approached_re_first)}
              onChange={(e) =>
                setGc((p) => ({ ...p, approached_re_first: parseTriBool(e.target.value) }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown / Select</option>
              <option value="true">Yes — Written complaint lodged</option>
              <option value="false">No — Not yet lodged</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Initial Grievance Date
            </label>
            <input
              type="date"
              value={gc.initial_grievance_date ?? ''}
              onChange={(e) =>
                setGc((p) => ({ ...p, initial_grievance_date: e.target.value || null }))
              }
              className="tabular-nums w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Applicable Timeline Source
            </label>
            <select
              value={gc.applicable_timeline_source}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  applicable_timeline_source: e.target.value as ApplicableTimelineSource,
                }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="DEFAULT_30D">Default 30 Days</option>
              <option value="RBI_GUIDELINE">RBI Guideline</option>
              <option value="NPCI_GUIDELINE">NPCI Guideline</option>
              <option value="CARD_NETWORK">Card Network</option>
              <option value="UNKNOWN">Unknown</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Applicable Wait Days (min 30)
            </label>
            <input
              type="number"
              min={30}
              value={gc.applicable_wait_days ?? 30}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  applicable_wait_days: e.target.value ? Number(e.target.value) : 30,
                }))
              }
              className="tabular-nums w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              RE Response Status
            </label>
            <select
              value={gc.re_response_status ?? ''}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  re_response_status: (e.target.value || null) as REResponseStatus | null,
                }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown / Select</option>
              <option value="NONE">No Reply (NONE)</option>
              <option value="INTERIM">Interim Acknowledgement</option>
              <option value="REPLY_RECEIVED">Final Reply Received</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Last RE Communication Date
            </label>
            <input
              type="date"
              value={gc.re_last_communication_date ?? ''}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  re_last_communication_date: e.target.value || null,
                }))
              }
              className="tabular-nums w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Borrower Satisfied with Reply?
            </label>
            <select
              value={toTriValue(gc.borrower_satisfied)}
              onChange={(e) =>
                setGc((p) => ({ ...p, borrower_satisfied: parseTriBool(e.target.value) }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown / N/A</option>
              <option value="false">No — Dissatisfied</option>
              <option value="true">Yes — Satisfied</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Evaluation Reference Date
            </label>
            <input
              type="date"
              value={gc.evaluation_date ?? ''}
              onChange={(e) =>
                setGc((p) => ({ ...p, evaluation_date: e.target.value || null }))
              }
              className="tabular-nums w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Within Limitation Act, 1963?
            </label>
            <select
              value={toTriValue(gc.within_limitation_act)}
              onChange={(e) =>
                setGc((p) => ({ ...p, within_limitation_act: parseTriBool(e.target.value) }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="true">Yes</option>
              <option value="false">No</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Pending / Decided Elsewhere?
            </label>
            <select
              value={toTriValue(gc.pending_or_decided_elsewhere)}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  pending_or_decided_elsewhere: parseTriBool(e.target.value),
                }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="false">No</option>
              <option value="true">Yes — Excluded forum</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Filed by Non-Aggrieved Advocate?
            </label>
            <select
              value={toTriValue(gc.filed_by_advocate)}
              onChange={(e) =>
                setGc((p) => ({ ...p, filed_by_advocate: parseTriBool(e.target.value) }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="false">No</option>
              <option value="true">Yes</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Subject Exclusion Flagged?
            </label>
            <select
              value={toTriValue(gc.subject_exclusion_flagged)}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  subject_exclusion_flagged: parseTriBool(e.target.value),
                }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="false">No</option>
              <option value="true">Yes</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Addressed Directly to Ombudsman?
            </label>
            <select
              value={toTriValue(gc.addressed_directly_to_ombudsman)}
              onChange={(e) =>
                setGc((p) => ({
                  ...p,
                  addressed_directly_to_ombudsman: parseTriBool(e.target.value),
                }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="true">Yes — Direct</option>
              <option value="false">No — CC / Endorsed only</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[#94A3B8]">
              Has Mandatory Complaint Details?
            </label>
            <select
              value={toTriValue(gc.has_mandatory_details)}
              onChange={(e) =>
                setGc((p) => ({ ...p, has_mandatory_details: parseTriBool(e.target.value) }))
              }
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-2.5 py-2 text-xs text-[#F1F5F9]"
            >
              <option value="">Unknown</option>
              <option value="true">Yes</option>
              <option value="false">No — Missing details</option>
            </select>
          </div>

          <label className="flex items-center gap-2 rounded-md border border-[#1E2D45] bg-[#0B1220] px-3 py-2 text-xs text-[#CBD5E1]">
            <input
              type="checkbox"
              checked={gc.pre_july_2026_legacy_filing}
              onChange={(e) =>
                setGc((p) => ({ ...p, pre_july_2026_legacy_filing: e.target.checked }))
              }
              className="h-4 w-4 accent-[#F59E0B]"
            />
            <span>Pre-July 1, 2026 legacy filing (RB-IOS 2021)</span>
          </label>
        </div>

        <div className="mt-4 flex justify-end border-t border-[#1E2D45] pt-4">
          <button
            type="button"
            disabled={busy || !extraction}
            onClick={handleEvaluateEligibility}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#2D4263] bg-[#15223B] px-4 py-2 text-xs font-medium text-[#F1F5F9] hover:border-[#14B8A6]/60 disabled:opacity-50"
          >
            <Scale className="h-3.5 w-3.5 text-[#14B8A6]" />
            Save Context & Re-evaluate Eligibility
          </button>
        </div>
      </section>

      {/* Section 3: Draft Generation & Preview */}
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5">
        <div className="mb-4 flex flex-col gap-3 border-b border-[#1E2D45] pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
              3. Grounded Complaint Drafts
            </h2>
            {draftLockReason && (
              <p className="mt-1 flex items-center gap-1.5 text-xs text-[#FBBF24]">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                {draftLockReason}
              </p>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy || !hasValidApproval}
              onClick={() => {
                setActiveDraftTab('bank_grievance');
                onGenerateDraft(
                  'bank_grievance',
                  activeCase.approval?.approved_finding_ids ?? [],
                );
              }}
              className="rounded-md bg-[#14B8A6] px-3.5 py-2 text-xs font-semibold text-[#0B1220] hover:bg-[#0D9488] hover:text-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-40"
            >
              Generate Bank Grievance
            </button>
            <button
              type="button"
              disabled={busy || !hasValidApproval}
              onClick={() => {
                setActiveDraftTab('rbi_ombudsman');
                onGenerateDraft(
                  'rbi_ombudsman',
                  activeCase.approval?.approved_finding_ids ?? [],
                );
              }}
              className="rounded-md border border-[#14B8A6]/50 bg-[#14B8A6]/15 px-3.5 py-2 text-xs font-semibold text-[#2DD4BF] hover:bg-[#14B8A6]/25 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Generate RBI Ombudsman Draft
            </button>
          </div>
        </div>

        <div className="mb-4 flex border-b border-[#1E2D45]">
          <button
            type="button"
            onClick={() => setActiveDraftTab('bank_grievance')}
            className={`border-b-2 px-3 py-2 text-xs font-medium ${
              activeDraftTab === 'bank_grievance'
                ? 'border-[#14B8A6] text-[#F1F5F9]'
                : 'border-transparent text-[#94A3B8] hover:text-[#E2E8F0]'
            }`}
          >
            Bank Grievance Letter {latestBankDraft ? '✓' : ''}
          </button>
          <button
            type="button"
            onClick={() => setActiveDraftTab('rbi_ombudsman')}
            className={`border-b-2 px-3 py-2 text-xs font-medium ${
              activeDraftTab === 'rbi_ombudsman'
                ? 'border-[#14B8A6] text-[#F1F5F9]'
                : 'border-transparent text-[#94A3B8] hover:text-[#E2E8F0]'
            }`}
          >
            RBI Ombudsman Draft {latestRbiDraft ? '✓' : ''}
          </button>
        </div>

        {!activeDraft ? (
          <div className="rounded-lg border border-dashed border-[#2D4263] bg-[#0B1220] p-6 text-center text-xs text-[#94A3B8]">
            No{' '}
            {activeDraftTab === 'bank_grievance'
              ? 'Bank Grievance Letter'
              : 'RBI Ombudsman Draft'}{' '}
            generated yet. Approve findings above and click Generate.
          </div>
        ) : (
          <div className="print-only-card space-y-4 rounded-lg border border-[#1E2D45] bg-[#0B1220] p-5">
            <div className="no-print flex flex-wrap items-center justify-between gap-2 border-b border-[#1E2D45] pb-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={eligibilityVariant(activeDraft.eligibility_status)}>
                  {activeDraft.eligibility_status}
                </Badge>
                <Badge
                  variant={
                    activeDraft.draft_mode === 'READY_TO_FILE'
                      ? 'emerald'
                      : 'amber-dashed'
                  }
                >
                  {activeDraft.draft_mode}
                </Badge>
                <span className="tabular-nums font-mono text-[10px] text-[#64748B]">
                  {formatDateTime(activeDraft.created_at)}
                </span>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() =>
                    handleCopyDraft(
                      `${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}`,
                      activeDraft.draft_id,
                    )
                  }
                  className="inline-flex items-center gap-1 rounded border border-[#2D4263] bg-[#101A2E] px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] hover:bg-[#15223B]"
                >
                  {copiedId === activeDraft.draft_id ? (
                    <Check className="h-3 w-3 text-[#10B981]" />
                  ) : (
                    <Copy className="h-3 w-3" />
                  )}
                  {copiedId === activeDraft.draft_id ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadTextFile(
                      `${activeDraft.draft_type}_${activeCase.case_id}.md`,
                      `# ${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}\n`,
                      'text/markdown',
                    )
                  }
                  className="inline-flex items-center gap-1 rounded border border-[#2D4263] bg-[#101A2E] px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] hover:bg-[#15223B]"
                >
                  <Download className="h-3 w-3" />
                  .MD
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadTextFile(
                      `${activeDraft.draft_type}_${activeCase.case_id}.txt`,
                      `${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}\n`,
                      'text/plain',
                    )
                  }
                  className="inline-flex items-center gap-1 rounded border border-[#2D4263] bg-[#101A2E] px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] hover:bg-[#15223B]"
                >
                  <Download className="h-3 w-3" />
                  .TXT
                </button>
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1 rounded border border-[#2D4263] bg-[#101A2E] px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] hover:bg-[#15223B]"
                >
                  <Printer className="h-3 w-3" />
                  Print / PDF
                </button>
              </div>
            </div>

            {activeDraft.draft_mode === 'PRELIMINARY_DRAFT' && (
              <div className="flex items-start gap-2 rounded border border-dashed border-[#F59E0B]/55 bg-[#F59E0B]/10 p-3 text-xs text-[#FBBF24]">
                <FileWarning className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  <strong>PRELIMINARY DRAFT — DO NOT FILE YET.</strong> Review the eligibility
                  decision above ({activeDraft.eligibility_status}) before submitting to the
                  RBI Ombudsman.
                </span>
              </div>
            )}

            <div>
              <div className="text-[10px] font-medium uppercase tracking-wide text-[#64748B]">
                Subject
              </div>
              <h3 className="mt-0.5 text-sm font-semibold text-[#F1F5F9]">
                {activeDraft.subject}
              </h3>
            </div>

            <pre className="whitespace-pre-wrap rounded border border-[#1E2D45] bg-[#101A2E] p-4 font-sans text-[13px] leading-relaxed text-[#E2E8F0]">
              {activeDraft.body_markdown}
            </pre>

            <div className="rounded border border-[#1E2D45] bg-[#101A2E] p-3 text-[11px] leading-relaxed text-[#94A3B8]">
              <strong className="text-[#CBD5E1]">Disclaimer:</strong>{' '}
              {activeDraft.disclaimer || MANDATORY_LEGAL_DISCLAIMER}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
