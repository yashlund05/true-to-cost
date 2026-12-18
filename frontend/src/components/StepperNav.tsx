import { Check, Lock } from 'lucide-react';
import type { CaseDetailResponse } from '../types/api';

export type WorkspaceStep = 1 | 2 | 3 | 4;

interface StepperNavProps {
  currentStep: WorkspaceStep;
  activeCase: CaseDetailResponse | null;
  onSelectStep: (step: WorkspaceStep) => void;
}

const STEPS: Array<{ id: WorkspaceStep; label: string; subtitle: string }> = [
  { id: 1, label: 'Upload', subtitle: 'Documents' },
  { id: 2, label: 'Reading', subtitle: 'Review & Edit' },
  { id: 3, label: 'Findings', subtitle: 'Show the Maths' },
  { id: 4, label: 'Approve & Draft', subtitle: 'RB-IOS 2026' },
];

export function StepperNav({ currentStep, activeCase, onSelectStep }: StepperNavProps) {
  const hasDocs = (activeCase?.documents.length ?? 0) > 0;
  const hasExtraction = Boolean(activeCase?.extraction);
  const hasAnalysis = Boolean(activeCase?.analysis);
  const analysisStale = Boolean(activeCase?.analysis?.stale);

  function canVisit(step: WorkspaceStep): boolean {
    if (step === 1) return true;
    if (!activeCase) return false;
    if (step === 2) return hasDocs || hasExtraction;
    if (step === 3) return hasAnalysis;
    if (step === 4) return hasAnalysis;
    return false;
  }

  function isCompleted(step: WorkspaceStep): boolean {
    if (!activeCase) return false;
    if (step === 1) return hasDocs;
    if (step === 2) return hasExtraction;
    if (step === 3) return hasAnalysis && !analysisStale;
    if (step === 4) return activeCase.drafts.length > 0;
    return false;
  }

  return (
    <nav
      aria-label="Audit workflow steps"
      className="no-print border-b border-[#1E2D45] bg-[#101A2E]/70"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <ol className="grid grid-cols-2 gap-1 py-2 sm:grid-cols-4 sm:gap-2">
          {STEPS.map((step) => {
            const active = currentStep === step.id;
            const unlocked = canVisit(step.id);
            const done = isCompleted(step.id);
            const showStaleDot = (step.id === 3 || step.id === 4) && analysisStale;

            return (
              <li key={step.id}>
                <button
                  type="button"
                  disabled={!unlocked}
                  onClick={() => onSelectStep(step.id)}
                  className={`flex w-full items-center gap-2.5 rounded-md border px-3 py-2 text-left transition-colors ${
                    active
                      ? 'border-[#14B8A6]/60 bg-[#14B8A6]/10 text-[#F1F5F9]'
                      : unlocked
                        ? 'border-transparent text-[#CBD5E1] hover:border-[#1E2D45] hover:bg-[#15223B]'
                        : 'cursor-not-allowed border-transparent text-[#64748B]'
                  }`}
                >
                  <span
                    className={`tabular-nums flex h-6 w-6 shrink-0 items-center justify-center rounded border text-[11px] font-semibold ${
                      active
                        ? 'border-[#14B8A6] bg-[#14B8A6] text-[#0B1220]'
                        : done
                          ? 'border-[#10B981]/50 bg-[#10B981]/15 text-[#34D399]'
                          : unlocked
                            ? 'border-[#2D4263] bg-[#0B1220] text-[#94A3B8]'
                            : 'border-[#1E2D45] bg-[#0B1220] text-[#64748B]'
                    }`}
                  >
                    {done && !active ? (
                      <Check className="h-3.5 w-3.5" strokeWidth={2.5} />
                    ) : !unlocked ? (
                      <Lock className="h-3 w-3" />
                    ) : (
                      step.id
                    )}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <span className="truncate text-xs font-medium">{step.label}</span>
                      {showStaleDot && (
                        <span
                          title="Analysis is stale after extraction edit"
                          className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#F59E0B]"
                        />
                      )}
                    </div>
                    <span className="block truncate text-[10px] text-[#64748B]">
                      {step.subtitle}
                    </span>
                  </div>
                </button>
              </li>
            );
          })}
        </ol>
      </div>
    </nav>
  );
}
