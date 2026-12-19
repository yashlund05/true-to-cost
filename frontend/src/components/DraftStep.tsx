import { useEffect, useMemo, useRef, useState } from 'react';
import { CheckCircle2, FileText, Scale } from 'lucide-react';
import type {
  CaseDetailResponse,
  DraftType,
  GrievanceContext,
  PatchExtractionPayload,
} from '../types/api';
import { Badge } from './Badge';
import { SegmentedTabs } from './ui';
import { ApprovalGatePanel } from './draft/ApprovalGatePanel';
import { DraftPreviewPanel } from './draft/DraftPreviewPanel';
import { EligibilityPanel } from './draft/EligibilityPanel';

interface DraftStepProps {
  activeCase: CaseDetailResponse;
  busy: boolean;
  onSaveGrievanceAndReanalyze: (payload: PatchExtractionPayload) => Promise<boolean>;
  onSubmitApprovals: (payload: {
    approved_finding_ids: string[];
    rejected_finding_ids: string[];
    confirmed_accuracy: boolean;
    borrower_name?: string;
  }) => Promise<void>;
  onGenerateDraft: (draftType: DraftType, findingIds: string[]) => Promise<void>;
  onDownloadDraft: (draftId: string, format: 'pdf' | 'docx') => Promise<void>;
}

type DraftSubTab = 'eligibility' | 'approve' | 'drafts';

function getDefaultSubTab(caseDetail: CaseDetailResponse): DraftSubTab {
  const hasGrievanceDate = Boolean(
    caseDetail.extraction?.grievance_context?.initial_grievance_date,
  );
  const hasValidApproval = Boolean(
    caseDetail.approval &&
      !caseDetail.approval.stale &&
      caseDetail.analysis &&
      !caseDetail.analysis.stale &&
      caseDetail.approval.analysis_version === caseDetail.analysis.analysis_version &&
      caseDetail.approval.approved_finding_ids.length > 0 &&
      caseDetail.approval.confirmed_accuracy,
  );
  return hasGrievanceDate || hasValidApproval ? 'approve' : 'eligibility';
}

export function DraftStep({
  activeCase,
  busy,
  onSaveGrievanceAndReanalyze,
  onSubmitApprovals,
  onGenerateDraft,
  onDownloadDraft,
}: DraftStepProps) {
  const analysis = activeCase.analysis;
  const extraction = activeCase.extraction;
  const activeFindings = useMemo(
    () => activeCase.findings.filter((f) => f.lifecycle_status !== 'SUPERSEDED' && !f.stale),
    [activeCase.findings],
  );

  const [subTab, setSubTab] = useState<DraftSubTab>(() => getDefaultSubTab(activeCase));
  const lastCaseIdRef = useRef<string>(activeCase.case_id);
  const [decisions, setDecisions] = useState<Record<string, 'approve' | 'reject'>>({});
  const [confirmedAccuracy, setConfirmedAccuracy] = useState(false);
  const [borrowerName, setBorrowerName] = useState('');

  useEffect(() => {
    if (lastCaseIdRef.current !== activeCase.case_id) {
      lastCaseIdRef.current = activeCase.case_id;
      setSubTab(getDefaultSubTab(activeCase));
    }
  }, [activeCase]);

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

  async function handleSaveApproval() {
    await onSubmitApprovals({
      approved_finding_ids: selectedApprovedIds,
      rejected_finding_ids: selectedRejectedIds,
      confirmed_accuracy: confirmedAccuracy,
      borrower_name: borrowerName.trim() || undefined,
    });
  }

  async function handleEvaluateEligibility() {
    if (!extraction) return;
    const ok = await onSaveGrievanceAndReanalyze({
      expected_extraction_version: extraction.extraction_version,
      grievance_context: gc,
    });
    if (ok) {
      setSubTab('approve');
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SegmentedTabs<DraftSubTab>
          ariaLabel="Approval and complaint drafting sections"
          activeId={subTab}
          onChange={setSubTab}
          items={[
            {
              id: 'eligibility',
              label: '1. RB-IOS Eligibility',
              icon: <Scale className="h-3.5 w-3.5" />,
            },
            {
              id: 'approve',
              label: '2. Borrower Approval',
              count: activeFindings.length,
              icon: <CheckCircle2 className="h-3.5 w-3.5" />,
              badge: hasValidApproval ? (
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
              ) : undefined,
            },
            {
              id: 'drafts',
              label: '3. Complaint Drafts',
              count: activeCase.drafts.length,
              icon: <FileText className="h-3.5 w-3.5" />,
            },
          ]}
        />

        {hasValidApproval ? (
          <Badge variant="emerald" size="md" dot>
            Drafting Unlocked
          </Badge>
        ) : (
          <Badge variant="rose" size="md" dot>
            Approval Required (403 Gate)
          </Badge>
        )}
      </div>

      <div key={subTab} className="tab-panel-enter">
        {subTab === 'approve' && (
          <ApprovalGatePanel
            activeCase={activeCase}
            activeFindings={activeFindings}
            decisions={decisions}
            confirmedAccuracy={confirmedAccuracy}
            borrowerName={borrowerName}
            hasValidApproval={hasValidApproval}
            busy={busy}
            onSetDecision={(id, choice) => setDecisions((prev) => ({ ...prev, [id]: choice }))}
            onApproveAll={() => {
              const all: Record<string, 'approve' | 'reject'> = {};
              activeFindings.forEach((f) => {
                all[f.finding_id] = 'approve';
              });
              setDecisions(all);
            }}
            onConfirmedAccuracyChange={setConfirmedAccuracy}
            onBorrowerNameChange={setBorrowerName}
            onSubmitApproval={handleSaveApproval}
            onTest403Gate={() =>
              onGenerateDraft(
                'bank_grievance',
                selectedApprovedIds.length > 0
                  ? selectedApprovedIds
                  : activeFindings.slice(0, 1).map((f) => f.finding_id),
              )
            }
          />
        )}

        {subTab === 'eligibility' && (
          <EligibilityPanel
            eligibility={analysis?.eligibility}
            gc={gc}
            hasExtraction={Boolean(extraction)}
            hasValidApproval={hasValidApproval}
            busy={busy}
            onChange={setGc}
            onSaveAndReevaluate={handleEvaluateEligibility}
          />
        )}

        {subTab === 'drafts' && (
          <DraftPreviewPanel
            activeCase={activeCase}
            hasValidApproval={hasValidApproval}
            draftLockReason={draftLockReason}
            busy={busy}
            onGenerateDraft={onGenerateDraft}
            onDownloadDraft={onDownloadDraft}
          />
        )}
      </div>
    </div>
  );
}
