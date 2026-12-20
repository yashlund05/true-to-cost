import {
  ArrowRight,
  FileSearch,
  FlaskConical,
  PlayCircle,
  RotateCcw,
  X,
} from 'lucide-react';
import type { CaseDetailResponse, HealthResponse } from '../types/api';
import type { WorkspaceView } from './TopNav';

interface DemoPresenterBarProps {
  open: boolean;
  currentView: WorkspaceView;
  activeCase: CaseDetailResponse | null;
  health: HealthResponse | null;
  busy: boolean;
  onClose: () => void;
  onLoadSample: () => Promise<void>;
  onNavigate: (view: WorkspaceView) => void;
  onOpenAudit: () => void;
  onResetDemo: () => void;
}

const BEATS: Array<{
  id: WorkspaceView | 'audit';
  time: string;
  label: string;
  cue: string;
}> = [
  {
    id: 'dashboard',
    time: '0–15s',
    label: 'Intro & Case A',
    cue: 'Load synthetic Case A (POST /api/sample). Highlight the SYNTHETIC — FOR DEMO badge and live/fallback status.',
  },
  {
    id: 1,
    time: '15–25s',
    label: 'Upload',
    cue: 'Point out magic-byte validation, KFS/Statement/Screenshot separation, and untrusted-data security note.',
  },
  {
    id: 2,
    time: '25–40s',
    label: 'Reading',
    cue: 'Show extracted terms, Extracted vs. Corrected badges, and click any p.X chip for SourceRef provenance.',
  },
  {
    id: 3,
    time: '40–65s',
    label: 'True Cost Reveal',
    cue: 'Highlight Disclosed vs. Calculated Effective APR, stacked principal bar, ledger, and separate nominal APR label.',
  },
  {
    id: 4,
    time: '65–82s',
    label: '403 Gate & Draft',
    cue: 'Click Verify Backend 403 Gate first, then approve findings, check RB-IOS 30/90d timeline, and generate the draft.',
  },
  {
    id: 'audit',
    time: '82–90s',
    label: 'Audit Drawer',
    cue: 'Open Audit Log to show the SHA-256 hash chain, compute_apr tool trace, and consolidated Source Index.',
  },
];

export function DemoPresenterBar({
  open,
  currentView,
  activeCase,
  health,
  busy,
  onClose,
  onLoadSample,
  onNavigate,
  onOpenAudit,
  onResetDemo,
}: DemoPresenterBarProps) {
  if (!open) return null;

  const activeBeat = BEATS.find((b) => b.id === currentView) ?? BEATS[0];
  const isFallback =
    activeCase?.mode === 'demo_fallback' || (health !== null && !health.gemini_configured);

  return (
    <div
      role="region"
      aria-label="Presenter demo guide"
      className="no-print border-b border-teal-400/35 bg-navy-950 text-white shadow-card"
    >
      <div className="mx-auto max-w-[1360px] px-4 py-2.5 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:justify-between">
          {/* Left: Current Beat + Talking Point */}
          <div className="flex min-w-0 items-start gap-2.5 lg:items-center">
            <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-teal-300/40 bg-teal-400/15 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-teal-200">
              <PlayCircle className="h-3 w-3" />
              {activeBeat.time} · {activeBeat.label}
            </span>
            <p className="truncate text-xs text-slate-200 lg:max-w-xl" title={activeBeat.cue}>
              {activeBeat.cue}
            </p>
          </div>

          {/* Right: Quick Demo Controls */}
          <div className="flex flex-wrap items-center gap-2">
            {isFallback && (
              <span
                title="Gemini API key not active; running explicit cached/deterministic fallback mode."
                className="rounded-full border border-amber-300/40 bg-amber-400/15 px-2 py-0.5 text-[10px] font-semibold text-amber-200"
              >
                Fallback Mode Active
              </span>
            )}

            {!activeCase ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void onLoadSample()}
                className="gold-pill-gradient inline-flex min-h-[28px] items-center gap-1 rounded-full px-3 text-[11px] font-semibold text-navy-950 disabled:opacity-50"
              >
                <FlaskConical className="h-3 w-3" />
                Load Case A
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() =>
                    onNavigate(currentView === 'dashboard' ? 2 : currentView === 2 ? 3 : currentView === 3 ? 4 : 'dashboard')
                  }
                  className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-white/20 bg-white/10 px-2.5 text-[11px] font-medium text-white hover:bg-white/20"
                >
                  Next Beat
                  <ArrowRight className="h-3 w-3" />
                </button>
                <button
                  type="button"
                  onClick={onOpenAudit}
                  className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-teal-300/35 bg-teal-400/15 px-2.5 text-[11px] font-medium text-teal-200 hover:bg-teal-400/25"
                >
                  <FileSearch className="h-3 w-3" />
                  Audit
                </button>
                <button
                  type="button"
                  onClick={onResetDemo}
                  className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-white/15 bg-transparent px-2.5 text-[11px] font-medium text-slate-300 hover:bg-white/10 hover:text-white"
                  title="Clear current session and reset demo"
                >
                  <RotateCcw className="h-3 w-3" />
                  Reset
                </button>
              </>
            )}

            <button
              type="button"
              onClick={onClose}
              aria-label="Close presenter guide"
              className="flex h-7 w-7 items-center justify-center rounded-full border border-white/15 text-slate-300 hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
