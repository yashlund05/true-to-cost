import { Activity, FileSearch, Plus, ShieldCheck } from 'lucide-react';
import type { CaseDetailResponse, HealthResponse } from '../types/api';
import { verifyChainLinkage } from '../utils/format';
import { Badge } from './Badge';

interface AppHeaderProps {
  health: HealthResponse | null;
  healthError?: string | null;
  activeCase: CaseDetailResponse | null;
  onOpenAudit: () => void;
  onNewCase: () => void;
}

export function AppHeader({
  health,
  healthError,
  activeCase,
  onOpenAudit,
  onNewCase,
}: AppHeaderProps) {
  const isDemoFallback =
    activeCase?.mode === 'demo_fallback' ||
    (health !== null && health.storage_mode !== 'firestore_gcs');

  const chainCheck = activeCase ? verifyChainLinkage(activeCase.audit_events) : null;

  return (
    <header className="no-print sticky top-0 z-30 border-b border-[#1E2D45] bg-[#0B1220]/95 backdrop-blur-sm">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#14B8A6]/40 bg-[#14B8A6]/10 text-[#14B8A6]">
            <ShieldCheck className="h-4 w-4" strokeWidth={1.75} />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="truncate text-[15px] font-semibold tracking-[-0.02em] text-[#F1F5F9]">
                True-To-Cost
              </span>
              {activeCase?.synthetic_badge && (
                <Badge variant="amber" className="hidden sm:inline-flex">
                  {activeCase.synthetic_badge}
                </Badge>
              )}
            </div>
            <p className="hidden truncate text-[11px] text-[#94A3B8] sm:block">
              Gemini reads. Code calculates. You approve.
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
          {activeCase?.mode === 'demo_fallback' ? (
            <Badge variant="amber">
              <Activity className="h-3 w-3" />
              <span className="hidden md:inline">DEMO FALLBACK</span>
              <span className="md:hidden">DEMO</span>
            </Badge>
          ) : activeCase?.mode === 'live' ? (
            <Badge variant="teal">
              <Activity className="h-3 w-3" />
              <span className="hidden md:inline">LIVE GEMINI</span>
              <span className="md:hidden">LIVE</span>
            </Badge>
          ) : health ? (
            <Badge variant={isDemoFallback ? 'amber' : 'teal'}>
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  isDemoFallback ? 'bg-[#F59E0B]' : 'bg-[#14B8A6]'
                }`}
              />
              <span className="hidden md:inline">
                {health.storage_mode === 'firestore_gcs'
                  ? 'FIRESTORE + GCS'
                  : `STORAGE: ${health.storage_mode.toUpperCase()}`}
              </span>
              <span className="md:hidden">
                {health.storage_mode === 'firestore_gcs' ? 'CLOUD' : 'LOCAL'}
              </span>
            </Badge>
          ) : healthError ? (
            <Badge variant="rose">
              <span className="h-1.5 w-1.5 rounded-full bg-[#F43F5E]" />
              <span title={healthError}>Backend offline</span>
            </Badge>
          ) : null}

          {activeCase && (
            <>
              <span className="hidden rounded border border-[#1E2D45] bg-[#101A2E] px-2 py-1 font-mono text-[11px] text-[#94A3B8] lg:inline">
                {activeCase.case_id.slice(0, 14)}
              </span>

              <button
                type="button"
                onClick={onOpenAudit}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#1E2D45] bg-[#101A2E] px-2.5 py-1.5 text-xs font-medium text-[#E2E8F0] transition-colors hover:border-[#2D4263] hover:bg-[#15223B]"
              >
                <FileSearch className="h-3.5 w-3.5 text-[#14B8A6]" />
                <span>Audit</span>
                <span className="tabular-nums rounded bg-[#15223B] px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8]">
                  {activeCase.audit_events.length}
                </span>
                {chainCheck && (
                  <span
                    title={chainCheck.reason}
                    className={`h-1.5 w-1.5 rounded-full ${
                      chainCheck.valid ? 'bg-[#10B981]' : 'bg-[#F43F5E]'
                    }`}
                  />
                )}
              </button>

              <button
                type="button"
                onClick={onNewCase}
                className="inline-flex items-center gap-1 rounded-md border border-[#1E2D45] bg-transparent px-2.5 py-1.5 text-xs font-medium text-[#94A3B8] transition-colors hover:border-[#2D4263] hover:text-[#F1F5F9]"
                title="Start a new case"
              >
                <Plus className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">New Case</span>
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
