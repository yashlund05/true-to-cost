import type { CaseDetailResponse } from '../types/api';
import { Badge } from './Badge';
import type { WorkspaceView } from './TopNav';

interface AppHeaderProps {
  currentView: WorkspaceView;
  activeCase: CaseDetailResponse | null;
}

const VIEW_META: Record<WorkspaceView, { title: string; subtitle: string; eyebrow: string }> = {
  landing: {
    eyebrow: 'Welcome',
    title: 'True-To-Cost',
    subtitle: 'Loan transparency, APR forensics & grievance drafting',
  },
  dashboard: {
    eyebrow: 'Overview',
    title: 'Dashboard Overview',
    subtitle: 'Case summary, APR comparison, document status & recent activity',
  },
  1: {
    eyebrow: 'Step 01 of 04',
    title: 'Case & Document Upload',
    subtitle: 'Create a loan audit case and upload KFS, bank statement & app screenshots',
  },
  2: {
    eyebrow: 'Step 02 of 04',
    title: 'Reading & Verification',
    subtitle: 'Inspect and verify extracted figures with exact document source references',
  },
  3: {
    eyebrow: 'Step 03 of 04',
    title: 'Financial Analysis',
    subtitle: 'Disclosed vs. calculated effective APR, deductions & R1–R7 findings',
  },
  4: {
    eyebrow: 'Step 04 of 04',
    title: 'Approve & Complaint Draft',
    subtitle: 'Explicit borrower approval, RB-IOS 2026 eligibility & grievance letter preparation',
  },
};

export function AppHeader({ currentView, activeCase }: AppHeaderProps) {
  const meta = VIEW_META[currentView];

  return (
    <div className="no-print border-b border-line bg-surface-card/70">
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-end justify-between gap-3 px-4 py-5 sm:px-6 lg:px-8">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-teal-700">
              {meta.eyebrow}
            </span>
            {activeCase?.synthetic_badge && (
              <Badge variant="amber" dot>
                {activeCase.synthetic_badge}
              </Badge>
            )}
          </div>
          <h1 className="mt-1 font-serif text-2xl font-semibold tracking-[-0.015em] text-navy-950 sm:text-[28px]">
            {meta.title}
          </h1>
          <p className="mt-0.5 text-xs text-slate-600 sm:text-[13px]">{meta.subtitle}</p>
        </div>

        {activeCase && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-line bg-surface-subtle px-3 py-1 font-mono text-[11px] font-medium text-slate-700">
              Case: {activeCase.case_id}
            </span>
            <Badge variant="navy">{activeCase.status}</Badge>
          </div>
        )}
      </div>
    </div>
  );
}
