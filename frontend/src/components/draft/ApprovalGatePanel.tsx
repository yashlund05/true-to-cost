import { CheckCircle2, Lock, ShieldAlert, XCircle } from 'lucide-react';
import type { CaseDetailResponse, Finding } from '../../types/api';
import { formatINR } from '../../utils/format';
import { Badge } from '../Badge';
import { Button, Card, CardBody, CardFooter, CardHeader, Checkbox, FormField, Input } from '../ui';

interface ApprovalGatePanelProps {
  activeCase: CaseDetailResponse;
  activeFindings: Finding[];
  decisions: Record<string, 'approve' | 'reject'>;
  confirmedAccuracy: boolean;
  borrowerName: string;
  hasValidApproval: boolean;
  busy: boolean;
  onSetDecision: (findingId: string, decision: 'approve' | 'reject') => void;
  onApproveAll: () => void;
  onConfirmedAccuracyChange: (checked: boolean) => void;
  onBorrowerNameChange: (name: string) => void;
  onSubmitApproval: () => Promise<void>;
  onTest403Gate: () => Promise<void>;
}

export function ApprovalGatePanel({
  activeCase,
  activeFindings,
  decisions,
  confirmedAccuracy,
  borrowerName,
  hasValidApproval,
  busy,
  onSetDecision,
  onApproveAll,
  onConfirmedAccuracyChange,
  onBorrowerNameChange,
  onSubmitApproval,
  onTest403Gate,
}: ApprovalGatePanelProps) {
  const analysis = activeCase.analysis;
  const selectedApprovedIds = activeFindings
    .filter((f) => decisions[f.finding_id] === 'approve')
    .map((f) => f.finding_id);
  const selectedRejectedIds = activeFindings
    .filter((f) => decisions[f.finding_id] === 'reject')
    .map((f) => f.finding_id);

  return (
    <Card>
      <CardHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            <span>Explicit Borrower Approval Gate</span>
            {hasValidApproval ? (
              <Badge variant="emerald" dot>
                Approval Recorded
              </Badge>
            ) : (
              <Badge variant="rose" dot>
                <Lock className="h-3 w-3" />
                Drafting Locked (HTTP 403)
              </Badge>
            )}
          </span>
        }
        description="Review each finding individually and choose Approve or Reject. The backend rejects draft requests with HTTP 403 without persisted explicit approval for the active analysis version."
        action={
          <div className="flex flex-wrap items-center gap-2">
            {activeCase.approval && (
              <span className="tabular-nums font-mono text-[11px] text-slate-500">
                {activeCase.approval.approval_id} · v{activeCase.approval.analysis_version}
                {activeCase.approval.stale ? ' (STALE)' : ''}
              </span>
            )}
            {activeFindings.length > 0 && (
              <Button variant="outline" size="sm" pill onClick={onApproveAll} disabled={busy}>
                Select All
              </Button>
            )}
          </div>
        }
      />

      <CardBody className="space-y-4">
        {activeFindings.length === 0 ? (
          <p className="text-xs text-slate-500">
            No active non-stale findings available for approval.
          </p>
        ) : (
          <div className="space-y-3">
            {activeFindings.map((f) => {
              const choice = decisions[f.finding_id];
              return (
                <div
                  key={f.finding_id}
                  className={`rounded-2xl border p-4 transition-all duration-150 ${
                    choice === 'approve'
                      ? 'border-emerald-300 bg-emerald-50/40 shadow-card'
                      : choice === 'reject'
                        ? 'border-rose-200 bg-rose-50/35'
                        : 'border-line bg-surface-subtle/60 hover:border-line-strong hover:bg-white'
                  }`}
                >
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-md bg-navy-900 px-2 py-0.5 font-mono text-[11px] font-semibold text-white">
                          {f.rule_id}
                        </span>
                        <h3 className="text-sm font-semibold text-navy-950">{f.title}</h3>
                        {f.amount_impact_inr !== null && f.amount_impact_inr !== undefined && (
                          <Badge variant="amber" className="tabular-nums font-mono">
                            {formatINR(f.amount_impact_inr)}
                          </Badge>
                        )}
                        {choice === 'approve' && (
                          <Badge variant="emerald" dot>
                            Selected for draft
                          </Badge>
                        )}
                        {choice === 'reject' && (
                          <Badge variant="rose" dot>
                            Excluded
                          </Badge>
                        )}
                      </div>
                      <p className="text-xs leading-relaxed text-slate-600">{f.summary}</p>
                      {f.regulatory_basis && (
                        <p className="font-mono text-[10px] text-slate-500">
                          Basis: {f.regulatory_basis} · Consent: {f.consent_status}
                        </p>
                      )}
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onSetDecision(f.finding_id, 'approve')}
                        aria-pressed={choice === 'approve'}
                        className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition-colors ${
                          choice === 'approve'
                            ? 'border-emerald-600 bg-emerald-600 text-white shadow-card'
                            : 'border-line-strong bg-white text-slate-700 hover:border-emerald-400 hover:bg-emerald-50 hover:text-emerald-800'
                        }`}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => onSetDecision(f.finding_id, 'reject')}
                        aria-pressed={choice === 'reject'}
                        className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition-colors ${
                          choice === 'reject'
                            ? 'border-rose-600 bg-rose-600 text-white shadow-card'
                            : 'border-line-strong bg-white text-slate-700 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-800'
                        }`}
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 border-t border-line pt-5 lg:grid-cols-12 lg:items-start">
          <FormField
            label="Borrower Name (for Letter Signature)"
            htmlFor="borrower-sig-name"
            helperText="Included at the bottom of your grievance letter draft."
            className="lg:col-span-5"
          >
            <Input
              id="borrower-sig-name"
              type="text"
              value={borrowerName}
              onChange={(e) => onBorrowerNameChange(e.target.value)}
              placeholder="Your display name"
            />
          </FormField>

          <div className="rounded-xl border border-line bg-surface-subtle p-4 lg:col-span-7">
            <Checkbox
              id="confirm-accuracy-checkbox"
              checked={confirmedAccuracy}
              onChange={(e) => onConfirmedAccuracyChange(e.target.checked)}
              label="I have reviewed the selected findings and extracted figures and explicitly approve them for inclusion in my complaint draft."
              description="Required before the server unlocks Bank Grievance and RBI Ombudsman drafting."
            />
          </div>
        </div>
      </CardBody>

      <CardFooter>
        <div className="tabular-nums text-xs text-slate-600">
          Selected:{' '}
          <strong className="text-emerald-700">{selectedApprovedIds.length} approved</strong>
          {' · '}
          <strong className="text-rose-700">{selectedRejectedIds.length} rejected</strong>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!hasValidApproval && (
            <Button
              variant="danger"
              size="sm"
              pill
              disabled={busy}
              onClick={() => void onTest403Gate()}
              leftIcon={<ShieldAlert className="h-3.5 w-3.5" />}
              title="Sends a live request to verify backend HTTP 403 enforcement"
            >
              Verify Backend 403 Gate
            </Button>
          )}
          <Button
            variant="primary"
            size="md"
            pill
            loading={busy}
            disabled={
              selectedApprovedIds.length === 0 || !confirmedAccuracy || Boolean(analysis?.stale)
            }
            onClick={() => void onSubmitApproval()}
            leftIcon={<CheckCircle2 className="h-4 w-4" />}
          >
            Approve Selected Findings
          </Button>
        </div>
      </CardFooter>
    </Card>
  );
}
