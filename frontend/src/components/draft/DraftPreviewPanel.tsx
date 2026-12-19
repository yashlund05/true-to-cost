import { useState } from 'react';
import {
  AlertTriangle,
  Check,
  Copy,
  Download,
  FileText,
  FileWarning,
  Printer,
  Scale,
} from 'lucide-react';
import {
  type CaseDetailResponse,
  type DraftType,
  type EligibilityStatus,
  MANDATORY_LEGAL_DISCLAIMER,
} from '../../types/api';
import { downloadTextFile, formatDateTime } from '../../utils/format';
import { Badge, type BadgeVariant } from '../Badge';
import { Button, Card, CardBody, CardHeader, EmptyState, SegmentedTabs } from '../ui';

interface DraftPreviewPanelProps {
  activeCase: CaseDetailResponse;
  hasValidApproval: boolean;
  draftLockReason: string | null;
  busy: boolean;
  onGenerateDraft: (draftType: DraftType, findingIds: string[]) => Promise<void>;
  onDownloadDraft: (draftId: string, format: 'pdf' | 'docx') => Promise<void>;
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

export function DraftPreviewPanel({
  activeCase,
  hasValidApproval,
  draftLockReason,
  busy,
  onGenerateDraft,
  onDownloadDraft,
}: DraftPreviewPanelProps) {
  const [activeDraftTab, setActiveDraftTab] = useState<DraftType>('bank_grievance');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [downloadingFormat, setDownloadingFormat] = useState<'pdf' | 'docx' | null>(null);

  const latestBankDraft = [...activeCase.drafts]
    .reverse()
    .find((d) => d.draft_type === 'bank_grievance');
  const latestRbiDraft = [...activeCase.drafts]
    .reverse()
    .find((d) => d.draft_type === 'rbi_ombudsman');
  const activeDraft = activeDraftTab === 'bank_grievance' ? latestBankDraft : latestRbiDraft;

  async function handleDownload(format: 'pdf' | 'docx') {
    if (!activeDraft?.draft_id || downloadingFormat !== null) return;
    setDownloadingFormat(format);
    try {
      await onDownloadDraft(activeDraft.draft_id, format);
    } finally {
      setDownloadingFormat(null);
    }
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

  return (
    <Card>
      <CardHeader
        title="Grounded Complaint Drafts"
        description={
          draftLockReason ? (
            <span className="inline-flex items-center gap-1.5 font-medium text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
              {draftLockReason}
            </span>
          ) : (
            'Generated drafts include only approved findings and verified figures. Review carefully before manual submission.'
          )
        }
        action={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="primary"
              size="sm"
              pill
              loading={busy}
              disabled={!hasValidApproval}
              onClick={() => {
                setActiveDraftTab('bank_grievance');
                void onGenerateDraft(
                  'bank_grievance',
                  activeCase.approval?.approved_finding_ids ?? [],
                );
              }}
            >
              Generate Bank Grievance
            </Button>
            <Button
              variant="navy"
              size="sm"
              pill
              loading={busy}
              disabled={!hasValidApproval}
              onClick={() => {
                setActiveDraftTab('rbi_ombudsman');
                void onGenerateDraft(
                  'rbi_ombudsman',
                  activeCase.approval?.approved_finding_ids ?? [],
                );
              }}
            >
              Generate RBI Draft
            </Button>
          </div>
        }
      />

      <CardBody className="space-y-5">
        <SegmentedTabs<DraftType>
          ariaLabel="Complaint draft type"
          variant="underline"
          activeId={activeDraftTab}
          onChange={setActiveDraftTab}
          items={[
            {
              id: 'bank_grievance',
              label: `Bank Grievance Letter${latestBankDraft ? ' ✓' : ''}`,
              icon: <FileText className="h-3.5 w-3.5" />,
            },
            {
              id: 'rbi_ombudsman',
              label: `RBI Ombudsman Draft${latestRbiDraft ? ' ✓' : ''}`,
              icon: <Scale className="h-3.5 w-3.5" />,
            },
          ]}
        />

        {!activeDraft ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title={`No ${
              activeDraftTab === 'bank_grievance' ? 'Bank Grievance Letter' : 'RBI Ombudsman Draft'
            } generated yet`}
            description="Approve your selected findings in the Approval tab, then click Generate above to prepare a formal draft grounded in verified evidence."
            className="rounded-2xl border border-dashed border-line-strong bg-surface-subtle"
          />
        ) : (
          <div
            key={activeDraft.draft_id}
            className="page-transition-enter paper-depth print-only-card space-y-5 rounded-2xl border border-line bg-white p-5 sm:p-7"
          >
            {/* Toolbar */}
            <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={eligibilityVariant(activeDraft.eligibility_status)} dot>
                  {activeDraft.eligibility_status}
                </Badge>
                <Badge
                  variant={
                    activeDraft.draft_mode === 'READY_TO_FILE' ? 'emerald' : 'amber-dashed'
                  }
                >
                  {activeDraft.draft_mode}
                </Badge>
                <span className="tabular-nums font-mono text-[11px] text-slate-500">
                  {formatDateTime(activeDraft.created_at)}
                </span>
              </div>

              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  pill
                  leftIcon={
                    copiedId === activeDraft.draft_id ? (
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" />
                    )
                  }
                  onClick={() =>
                    void handleCopyDraft(
                      `${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}`,
                      activeDraft.draft_id,
                    )
                  }
                >
                  {copiedId === activeDraft.draft_id ? 'Copied' : 'Copy'}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  pill
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() =>
                    downloadTextFile(
                      `${activeDraft.draft_type}_${activeCase.case_id}.md`,
                      `# ${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}\n`,
                      'text/markdown',
                    )
                  }
                >
                  .MD
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  pill
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() =>
                    downloadTextFile(
                      `${activeDraft.draft_type}_${activeCase.case_id}.txt`,
                      `${activeDraft.subject}\n\n${activeDraft.body_markdown}\n\n---\n${activeDraft.disclaimer}\n`,
                      'text/plain',
                    )
                  }
                >
                  .TXT
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  pill
                  loading={downloadingFormat === 'pdf'}
                  disabled={busy || downloadingFormat !== null || !activeDraft.draft_id}
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() => void handleDownload('pdf')}
                >
                  Download PDF
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  pill
                  loading={downloadingFormat === 'docx'}
                  disabled={busy || downloadingFormat !== null || !activeDraft.draft_id}
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() => void handleDownload('docx')}
                >
                  Download DOCX
                </Button>
                <Button
                  variant="navy"
                  size="sm"
                  pill
                  leftIcon={<Printer className="h-3.5 w-3.5" />}
                  onClick={() => window.print()}
                >
                  Print
                </Button>
              </div>
            </div>

            {activeDraft.draft_mode === 'PRELIMINARY_DRAFT' && (
              <div className="flex items-start gap-2.5 rounded-xl border border-dashed border-amber-400 bg-amber-50 p-3.5 text-xs text-amber-900">
                <FileWarning className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>
                  <strong>PRELIMINARY DRAFT — DO NOT FILE YET.</strong> Review the eligibility
                  decision ({activeDraft.eligibility_status}) and complete required waiting periods
                  before manual submission to the RBI Ombudsman.
                </span>
              </div>
            )}

            {/* Formal Document Sheet Header */}
            <div className="space-y-1 border-b border-line pb-4">
              <div className="text-[10px] font-semibold uppercase tracking-[0.06em] text-slate-500">
                Subject
              </div>
              <h3 className="text-base font-semibold text-navy-950">{activeDraft.subject}</h3>
              <p className="font-mono text-[10px] text-slate-500">
                Approval Ref: {activeDraft.approval_id} · Analysis v{activeDraft.analysis_version} ·{' '}
                {activeDraft.approved_finding_ids.length} approved finding(s)
              </p>
            </div>

            {/* Letter Body */}
            <pre className="whitespace-pre-wrap break-words rounded-xl border border-line bg-surface-subtle p-5 font-sans text-sm leading-7 text-slate-800 sm:p-6">
              {activeDraft.body_markdown}
            </pre>

            {/* Evidence References */}
            {activeDraft.evidence_refs.length > 0 && (
              <div className="rounded-xl border border-line bg-surface-subtle p-4">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                  Cited Evidence References ({activeDraft.evidence_refs.length})
                </p>
                <div className="flex flex-wrap gap-2">
                  {activeDraft.evidence_refs.map((ref, idx) => (
                    <Badge key={idx} variant="sky" className="font-mono text-[10px]">
                      {ref.doc_type.toUpperCase()}
                      {ref.page ? ` p.${ref.page}` : ''} · {ref.document_id}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {/* Mandatory Disclaimer & Manual Submission Guidance */}
            <div className="space-y-1.5 rounded-xl border border-line bg-surface-subtle p-4 text-xs leading-relaxed text-slate-600">
              <p>
                <strong className="text-navy-900">Disclaimer:</strong>{' '}
                {activeDraft.disclaimer || MANDATORY_LEGAL_DISCLAIMER}
              </p>
              <p className="text-[11px] text-slate-500">
                <strong>Manual submission guidance:</strong> True-To-Cost does not file
                complaints automatically. Verify every figure and attach your supporting documents
                before submitting through your lender’s official grievance portal or the RBI CMS
                Ombudsman portal.
              </p>
            </div>
          </div>
        )}
      </CardBody>
    </Card>
  );
}
