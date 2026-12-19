import { Calendar, Scale } from 'lucide-react';
import type {
  ApplicableTimelineSource,
  EligibilityDecision,
  EligibilityStatus,
  GrievanceContext,
  REResponseStatus,
} from '../../types/api';
import { Badge, type BadgeVariant } from '../Badge';
import { Button, Card, CardBody, CardFooter, CardHeader, Checkbox, FormField, Input, Select } from '../ui';

interface EligibilityPanelProps {
  eligibility?: EligibilityDecision;
  gc: GrievanceContext;
  hasExtraction: boolean;
  hasValidApproval: boolean;
  busy: boolean;
  onChange: (updater: (prev: GrievanceContext) => GrievanceContext) => void;
  onSaveAndReevaluate: () => Promise<void>;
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

export function EligibilityPanel({
  eligibility,
  gc,
  hasExtraction,
  hasValidApproval,
  busy,
  onChange,
  onSaveAndReevaluate,
}: EligibilityPanelProps) {
  const dates = eligibility?.relevant_dates;

  return (
    <Card>
      <CardHeader
        title="RB-IOS 2026 Maintainability Check"
        description="Evaluated deterministically in Python — never by Gemini. Saving updates re-evaluates deadlines and increments extraction version."
        action={
          eligibility && (
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={eligibilityVariant(eligibility.eligibility_status)} size="md" dot>
                {eligibility.eligibility_status}
              </Badge>
              <Badge
                variant={eligibility.draft_mode === 'READY_TO_FILE' ? 'emerald' : 'amber-dashed'}
                size="md"
              >
                {eligibility.draft_mode}
              </Badge>
            </div>
          )
        }
      />

      <CardBody className="space-y-6">
        {eligibility && (
          <div className="rounded-2xl border border-line bg-surface-subtle p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-xs font-semibold text-teal-800">
                {eligibility.rule_applied}
              </span>
              <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                <Calendar className="h-3.5 w-3.5 text-slate-400" />
                Evaluated: <span className="tabular-nums font-mono">{dates?.evaluation_date ?? '—'}</span>
              </span>
            </div>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">{eligibility.reason}</p>

            {/* 30-day wait / 90-day filing timeline cards */}
            {(dates?.initial_grievance_date || dates?.wait_expiry_date || dates?.filing_deadline_date) && (
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-line bg-white p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Initial RE Grievance
                  </p>
                  <p className="tabular-nums mt-1 font-mono text-xs font-semibold text-navy-950">
                    {dates.initial_grievance_date ?? '—'}
                  </p>
                </div>
                <div className="rounded-xl border border-line bg-white p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Wait Period Expiry ({dates.applicable_wait_days ?? 30}d)
                  </p>
                  <p className="tabular-nums mt-1 font-mono text-xs font-semibold text-navy-950">
                    {dates.wait_expiry_date ?? '—'}
                  </p>
                  {typeof dates.days_until_wait_expiry === 'number' && (
                    <p className="tabular-nums mt-0.5 text-[11px] text-slate-500">
                      {dates.days_until_wait_expiry > 0
                        ? `${dates.days_until_wait_expiry} day(s) remaining`
                        : 'Wait period elapsed'}
                    </p>
                  )}
                </div>
                <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-teal-800">
                    90-Day Filing Deadline
                  </p>
                  <p className="tabular-nums mt-1 font-mono text-xs font-semibold text-navy-950">
                    {dates.filing_deadline_date ?? '—'}
                  </p>
                  {typeof dates.days_until_filing_deadline === 'number' && (
                    <p className="tabular-nums mt-0.5 text-[11px] text-teal-800">
                      {dates.days_until_filing_deadline >= 0
                        ? `${dates.days_until_filing_deadline} day(s) remaining`
                        : 'Deadline passed'}
                    </p>
                  )}
                </div>
              </div>
            )}

            {eligibility.supporting_evidence.length > 0 && (
              <p className="mt-3 font-mono text-[10px] text-slate-500">
                Evidence inputs: {eligibility.supporting_evidence.join(', ')}
              </p>
            )}
          </div>
        )}

        {/* Group 1: Bank Escalation History */}
        <div className="space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-[0.05em] text-navy-900">
            1. Bank Escalation History
          </h3>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <FormField label="Approached RE First?" htmlFor="gc-approached-re">
              <Select
                id="gc-approached-re"
                value={toTriValue(gc.approached_re_first)}
                onChange={(e) =>
                  onChange((p) => ({ ...p, approached_re_first: parseTriBool(e.target.value) }))
                }
              >
                <option value="">Unknown / Select</option>
                <option value="true">Yes — Written complaint lodged</option>
                <option value="false">No — Not yet lodged</option>
              </Select>
            </FormField>

            <FormField label="Initial Grievance Date" htmlFor="gc-initial-date">
              <Input
                id="gc-initial-date"
                type="date"
                className="tabular-nums"
                value={gc.initial_grievance_date ?? ''}
                onChange={(e) =>
                  onChange((p) => ({ ...p, initial_grievance_date: e.target.value || null }))
                }
              />
            </FormField>

            <FormField label="Applicable Timeline Source" htmlFor="gc-timeline-source">
              <Select
                id="gc-timeline-source"
                value={gc.applicable_timeline_source}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    applicable_timeline_source: e.target.value as ApplicableTimelineSource,
                  }))
                }
              >
                <option value="DEFAULT_30D">Default 30 Days</option>
                <option value="RBI_GUIDELINE">RBI Guideline</option>
                <option value="NPCI_GUIDELINE">NPCI Guideline</option>
                <option value="CARD_NETWORK">Card Network</option>
                <option value="UNKNOWN">Unknown</option>
              </Select>
            </FormField>

            <FormField label="Applicable Wait Days (min 30)" htmlFor="gc-wait-days">
              <Input
                id="gc-wait-days"
                type="number"
                min={30}
                className="tabular-nums"
                value={gc.applicable_wait_days ?? 30}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    applicable_wait_days: e.target.value ? Number(e.target.value) : 30,
                  }))
                }
              />
            </FormField>

            <FormField label="RE Response Status" htmlFor="gc-re-status">
              <Select
                id="gc-re-status"
                value={gc.re_response_status ?? ''}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    re_response_status: (e.target.value || null) as REResponseStatus | null,
                  }))
                }
              >
                <option value="">Unknown / Select</option>
                <option value="NONE">No Reply (NONE)</option>
                <option value="INTERIM">Interim Acknowledgement</option>
                <option value="REPLY_RECEIVED">Final Reply Received</option>
              </Select>
            </FormField>

            <FormField label="Last RE Communication Date" htmlFor="gc-re-date">
              <Input
                id="gc-re-date"
                type="date"
                className="tabular-nums"
                value={gc.re_last_communication_date ?? ''}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    re_last_communication_date: e.target.value || null,
                  }))
                }
              />
            </FormField>

            <FormField label="Borrower Satisfied with Reply?" htmlFor="gc-satisfied">
              <Select
                id="gc-satisfied"
                value={toTriValue(gc.borrower_satisfied)}
                onChange={(e) =>
                  onChange((p) => ({ ...p, borrower_satisfied: parseTriBool(e.target.value) }))
                }
              >
                <option value="">Unknown / N/A</option>
                <option value="false">No — Dissatisfied</option>
                <option value="true">Yes — Satisfied</option>
              </Select>
            </FormField>

            <FormField label="Evaluation Reference Date" htmlFor="gc-eval-date">
              <Input
                id="gc-eval-date"
                type="date"
                className="tabular-nums"
                value={gc.evaluation_date ?? ''}
                onChange={(e) =>
                  onChange((p) => ({ ...p, evaluation_date: e.target.value || null }))
                }
              />
            </FormField>
          </div>
        </div>

        {/* Group 2: Clause 10 Maintainability & Exclusions */}
        <div className="space-y-3 border-t border-line pt-5">
          <h3 className="text-xs font-semibold uppercase tracking-[0.05em] text-navy-900">
            2. Maintainability & Exclusion Checks
          </h3>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <FormField label="Within Limitation Act, 1963?" htmlFor="gc-limitation">
              <Select
                id="gc-limitation"
                value={toTriValue(gc.within_limitation_act)}
                onChange={(e) =>
                  onChange((p) => ({ ...p, within_limitation_act: parseTriBool(e.target.value) }))
                }
              >
                <option value="">Unknown</option>
                <option value="true">Yes</option>
                <option value="false">No</option>
              </Select>
            </FormField>

            <FormField label="Pending / Decided Elsewhere?" htmlFor="gc-pending">
              <Select
                id="gc-pending"
                value={toTriValue(gc.pending_or_decided_elsewhere)}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    pending_or_decided_elsewhere: parseTriBool(e.target.value),
                  }))
                }
              >
                <option value="">Unknown</option>
                <option value="false">No</option>
                <option value="true">Yes — Excluded forum</option>
              </Select>
            </FormField>

            <FormField label="Filed by Non-Aggrieved Advocate?" htmlFor="gc-advocate">
              <Select
                id="gc-advocate"
                value={toTriValue(gc.filed_by_advocate)}
                onChange={(e) =>
                  onChange((p) => ({ ...p, filed_by_advocate: parseTriBool(e.target.value) }))
                }
              >
                <option value="">Unknown</option>
                <option value="false">No</option>
                <option value="true">Yes</option>
              </Select>
            </FormField>

            <FormField label="Subject Exclusion Flagged?" htmlFor="gc-exclusion">
              <Select
                id="gc-exclusion"
                value={toTriValue(gc.subject_exclusion_flagged)}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    subject_exclusion_flagged: parseTriBool(e.target.value),
                  }))
                }
              >
                <option value="">Unknown</option>
                <option value="false">No</option>
                <option value="true">Yes</option>
              </Select>
            </FormField>

            <FormField label="Addressed Directly to Ombudsman?" htmlFor="gc-direct">
              <Select
                id="gc-direct"
                value={toTriValue(gc.addressed_directly_to_ombudsman)}
                onChange={(e) =>
                  onChange((p) => ({
                    ...p,
                    addressed_directly_to_ombudsman: parseTriBool(e.target.value),
                  }))
                }
              >
                <option value="">Unknown</option>
                <option value="true">Yes — Direct</option>
                <option value="false">No — CC / Endorsed only</option>
              </Select>
            </FormField>

            <FormField label="Has Mandatory Complaint Details?" htmlFor="gc-mandatory">
              <Select
                id="gc-mandatory"
                value={toTriValue(gc.has_mandatory_details)}
                onChange={(e) =>
                  onChange((p) => ({ ...p, has_mandatory_details: parseTriBool(e.target.value) }))
                }
              >
                <option value="">Unknown</option>
                <option value="true">Yes</option>
                <option value="false">No — Missing details</option>
              </Select>
            </FormField>
          </div>

          <div className="rounded-xl border border-line bg-surface-subtle p-3.5">
            <Checkbox
              id="gc-legacy-2021"
              checked={gc.pre_july_2026_legacy_filing}
              onChange={(e) =>
                onChange((p) => ({ ...p, pre_july_2026_legacy_filing: e.target.checked }))
              }
              label="Pre-July 1, 2026 legacy filing (RB-IOS 2021)"
            />
          </div>
        </div>
      </CardBody>

      <CardFooter>
        <div className="space-y-1">
          <p className="text-[11px] text-slate-500">
            Re-evaluating eligibility updates <code className="font-mono">extraction_version</code>{' '}
            and refreshes deadlines from the backend engine.
          </p>
          {hasValidApproval && (
            <p className="text-[11px] font-medium text-amber-800">
              Saving re-runs the analysis and clears your approval; you will confirm again.
            </p>
          )}
        </div>
        <Button
          variant="navy"
          size="md"
          pill
          loading={busy}
          disabled={!hasExtraction}
          onClick={() => void onSaveAndReevaluate()}
          leftIcon={<Scale className="h-4 w-4 text-teal-300" />}
        >
          Save Context & Re-evaluate Eligibility
        </Button>
      </CardFooter>
    </Card>
  );
}
