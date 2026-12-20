import {
  Activity,
  Check,
  FileSearch,
  FileUp,
  Landmark,
  LayoutDashboard,
  Lock,
  Menu,
  PlayCircle,
  Plus,
  Scale,
  ScanText,
  TrendingUp,
  X,
} from 'lucide-react';
import { useState } from 'react';
import type { CaseDetailResponse, HealthResponse } from '../types/api';
import { verifyChainLinkage } from '../utils/format';

export type WorkspaceView = 'landing' | 'dashboard' | 1 | 2 | 3 | 4;

export const VIEW_PATHS: Record<WorkspaceView, string> = {
  landing: '/',
  dashboard: '/dashboard',
  1: '/upload',
  2: '/reading',
  3: '/findings',
  4: '/draft',
};

export function pathToView(pathname: string): WorkspaceView {
  const clean = pathname.replace(/\/+$/, '') || '/';
  if (clean === '/dashboard') return 'dashboard';
  if (clean === '/upload') return 1;
  if (clean === '/reading') return 2;
  if (clean === '/findings') return 3;
  if (clean === '/draft') return 4;
  return 'landing';
}

interface TopNavProps {
  currentView: WorkspaceView;
  activeCase: CaseDetailResponse | null;
  health: HealthResponse | null;
  healthError?: string | null;
  onSelectView: (view: WorkspaceView) => void;
  onOpenAudit: () => void;
  onNewCase: () => void;
  demoGuideOpen: boolean;
  onToggleDemoGuide: () => void;
}

interface NavItem {
  id: WorkspaceView;
  label: string;
  shortLabel: string;
  icon: typeof LayoutDashboard;
  stepNum?: number;
}

const NAV_ITEMS: NavItem[] = [
  { id: 'dashboard', label: 'Dashboard', shortLabel: 'Home', icon: LayoutDashboard },
  { id: 1, label: 'Case & Upload', shortLabel: 'Upload', icon: FileUp, stepNum: 1 },
  { id: 2, label: 'Reading & Review', shortLabel: 'Review', icon: ScanText, stepNum: 2 },
  { id: 3, label: 'Financial Analysis', shortLabel: 'Findings', icon: TrendingUp, stepNum: 3 },
  { id: 4, label: 'Approve & Draft', shortLabel: 'Draft', icon: Scale, stepNum: 4 },
];

export function TopNav({
  currentView,
  activeCase,
  health,
  healthError,
  onSelectView,
  onOpenAudit,
  onNewCase,
  demoGuideOpen,
  onToggleDemoGuide,
}: TopNavProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const hasDocs = (activeCase?.documents.length ?? 0) > 0;
  const hasExtraction = Boolean(activeCase?.extraction);
  const hasAnalysis = Boolean(activeCase?.analysis);
  const analysisStale = Boolean(activeCase?.analysis?.stale);
  const chainCheck = activeCase ? verifyChainLinkage(activeCase.audit_events) : null;
  const isLocalStorage = health !== null && health.storage_mode !== 'firestore_gcs';

  function canVisit(view: WorkspaceView): boolean {
    if (view === 'landing' || view === 'dashboard' || view === 1) return true;
    if (!activeCase) return false;
    if (view === 2) return hasDocs || hasExtraction;
    if (view === 3 || view === 4) return hasAnalysis;
    return false;
  }

  function isCompleted(view: WorkspaceView): boolean {
    if (!activeCase) return false;
    if (view === 1) return hasDocs;
    if (view === 2) return hasExtraction;
    if (view === 3) return hasAnalysis && !analysisStale;
    if (view === 4) return activeCase.drafts.length > 0;
    return false;
  }

  function handleNavigate(view: WorkspaceView) {
    if (!canVisit(view)) return;
    onSelectView(view);
    setMobileOpen(false);
  }

  return (
    <header className="no-print sticky top-0 z-30 border-b border-line bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex h-[70px] max-w-[1360px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        {/* Brand — Vantage Bank serif + champagne gold emblem */}
        <a
          href={VIEW_PATHS.landing}
          onClick={(e) => {
            e.preventDefault();
            handleNavigate('landing');
          }}
          className="flex shrink-0 items-center gap-2.5 text-left"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-teal-200 bg-teal-50 text-teal-600 shadow-card">
            <Landmark className="h-5 w-5" strokeWidth={1.9} />
          </div>
          <div className="min-w-0">
            <span className="block font-serif text-[19px] font-bold leading-none tracking-[-0.01em] text-navy-950">
              True-To-Cost
            </span>
            <span className="mt-1 hidden text-[9.5px] font-medium uppercase tracking-[0.11em] text-slate-500 sm:block">
              Transparency Beyond Limits
            </span>
          </div>
        </a>

        {/* Desktop Horizontal Navigation */}
        <nav
          aria-label="Primary workspace navigation"
          className="hidden items-center gap-1 rounded-full border border-line bg-surface-subtle p-1 lg:flex"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = currentView === item.id;
            const unlocked = canVisit(item.id);
            const done = isCompleted(item.id);
            const showStaleDot = (item.id === 3 || item.id === 4) && analysisStale;

            return (
              <a
                key={String(item.id)}
                href={VIEW_PATHS[item.id]}
                onClick={(e) => {
                  e.preventDefault();
                  handleNavigate(item.id);
                }}
                aria-current={active ? 'page' : undefined}
                aria-disabled={!unlocked}
                tabIndex={unlocked ? 0 : -1}
                className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-medium transition-all duration-150 ${
                  active
                    ? 'bg-navy-950 font-semibold text-white shadow-card'
                    : unlocked
                      ? 'text-slate-600 hover:bg-white hover:text-navy-950'
                      : 'cursor-not-allowed text-slate-400'
                }`}
              >
                {done && !active && item.stepNum ? (
                  <Check className="h-3.5 w-3.5 text-emerald-600" strokeWidth={2.5} />
                ) : !unlocked ? (
                  <Lock className="h-3 w-3 opacity-70" />
                ) : (
                  <Icon className={`h-3.5 w-3.5 ${active ? 'text-teal-300' : ''}`} />
                )}
                <span className="whitespace-nowrap">{item.shortLabel}</span>
                {showStaleDot && (
                  <span
                    title="Analysis is stale after extraction edit"
                    className="h-1.5 w-1.5 rounded-full bg-amber-500"
                  />
                )}
              </a>
            );
          })}
        </nav>

        {/* Right Controls */}
        <div className="flex shrink-0 items-center gap-2">
          {activeCase?.mode === 'demo_fallback' ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
              <Activity className="h-3 w-3" />
              <span className="hidden xl:inline">DEMO FALLBACK</span>
              <span className="xl:hidden">DEMO</span>
            </span>
          ) : activeCase?.mode === 'live' ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-800">
              <Activity className="h-3 w-3" />
              <span className="hidden xl:inline">LIVE GEMINI</span>
              <span className="xl:hidden">LIVE</span>
            </span>
          ) : health ? (
            <span
              className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold sm:inline-flex ${
                isLocalStorage
                  ? 'border-amber-200 bg-amber-50 text-amber-800'
                  : 'border-emerald-200 bg-emerald-50 text-emerald-800'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  isLocalStorage ? 'bg-amber-500' : 'bg-emerald-500'
                }`}
              />
              {health.storage_mode === 'firestore_gcs' ? 'CLOUD' : 'LOCAL'}
            </span>
          ) : healthError ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-800">
              Offline
            </span>
          ) : null}

          <button
            type="button"
            onClick={onToggleDemoGuide}
            aria-pressed={demoGuideOpen}
            className={`hidden min-h-[36px] items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors md:inline-flex ${
              demoGuideOpen
                ? 'border-teal-400 bg-teal-50 text-teal-800'
                : 'border-line-strong bg-white text-slate-700 hover:border-teal-300 hover:bg-teal-50/60'
            }`}
            title="Toggle 90-second Buildathon Presenter Guide"
          >
            <PlayCircle className="h-3.5 w-3.5 text-teal-600" />
            <span>Demo Guide</span>
          </button>

          {activeCase && (
            <>
              <button
                type="button"
                onClick={onOpenAudit}
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-line-strong bg-white px-3 py-1.5 text-xs font-medium text-navy-950 shadow-card transition-colors hover:border-teal-400 hover:bg-teal-50"
              >
                <FileSearch className="h-3.5 w-3.5 text-teal-600" />
                <span className="hidden sm:inline">Audit</span>
                <span className="tabular-nums rounded-full bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] font-semibold text-navy-900">
                  {activeCase.audit_events.length}
                </span>
                {chainCheck && (
                  <span
                    title={chainCheck.reason}
                    className={`h-1.5 w-1.5 rounded-full ${
                      chainCheck.valid ? 'bg-emerald-500' : 'bg-rose-500'
                    }`}
                  />
                )}
              </button>

              <button
                type="button"
                onClick={onNewCase}
                className="hidden min-h-[36px] items-center gap-1.5 rounded-full bg-navy-950 px-3.5 py-1.5 text-xs font-semibold text-white shadow-card transition-colors hover:bg-navy-800 sm:inline-flex"
              >
                <Plus className="h-3.5 w-3.5 text-teal-300" />
                <span>New Case</span>
              </button>
            </>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-line-strong bg-white text-navy-950 hover:bg-surface-subtle lg:hidden"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Dropdown Navigation */}
      {mobileOpen && (
        <nav
          aria-label="Mobile workspace navigation"
          className="dropdown-enter border-t border-line bg-white px-4 py-3 shadow-elevated lg:hidden"
        >
          <ul className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = currentView === item.id;
              const unlocked = canVisit(item.id);
              const done = isCompleted(item.id);

              return (
                <li key={String(item.id)}>
                  <a
                    href={VIEW_PATHS[item.id]}
                    onClick={(e) => {
                      e.preventDefault();
                      handleNavigate(item.id);
                    }}
                    aria-current={active ? 'page' : undefined}
                    aria-disabled={!unlocked}
                    className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-xs font-medium transition-colors ${
                      active
                        ? 'bg-navy-950 font-semibold text-white'
                        : unlocked
                          ? 'text-slate-700 hover:bg-surface-muted'
                          : 'cursor-not-allowed text-slate-400'
                    }`}
                  >
                    <span className="flex items-center gap-2.5">
                      {done && !active && item.stepNum ? (
                        <Check className="h-4 w-4 text-emerald-600" strokeWidth={2.5} />
                      ) : !unlocked ? (
                        <Lock className="h-3.5 w-3.5" />
                      ) : (
                        <Icon className={`h-4 w-4 ${active ? 'text-teal-300' : ''}`} />
                      )}
                      {item.label}
                    </span>
                  </a>
                </li>
              );
            })}
          </ul>
          <button
            type="button"
            onClick={onToggleDemoGuide}
            aria-pressed={demoGuideOpen}
            className={`hidden min-h-[36px] items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors md:inline-flex ${
              demoGuideOpen
                ? 'border-teal-400 bg-teal-50 text-teal-800'
                : 'border-line-strong bg-white text-slate-700 hover:border-teal-300 hover:bg-teal-50/60'
            }`}
            title="Toggle 90-second Buildathon Presenter Guide"
          >
            <PlayCircle className="h-3.5 w-3.5 text-teal-600" />
            <span>Demo Guide</span>
          </button>

          {activeCase && (
            <button
              type="button"
              onClick={() => {
                onNewCase();
                setMobileOpen(false);
              }}
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-full bg-navy-950 py-2 text-xs font-semibold text-white hover:bg-navy-800"
            >
              <Plus className="h-3.5 w-3.5 text-teal-300" />
              Start New Case
            </button>
          )}
        </nav>
      )}
    </header>
  );
}
