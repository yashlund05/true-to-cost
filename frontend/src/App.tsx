import { useCallback, useEffect, useRef, useState } from 'react';
import { AppHeader } from './components/AppHeader';
import { AuditDrawer } from './components/AuditDrawer';
import { DashboardView } from './components/DashboardView';
import { DemoPresenterBar } from './components/DemoPresenterBar';
import { DraftStep } from './components/DraftStep';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { FindingsStep } from './components/FindingsStep';
import { Footer } from './components/Footer';
import { ReadingStep } from './components/ReadingStep';
import { LandingPage } from './landing/LandingPage';
import { TopNav, VIEW_PATHS, pathToView, type WorkspaceView } from './components/TopNav';
import { UploadStep } from './components/UploadStep';
import { AlertBanner } from './components/ui/AlertBanner';
import { AnimatedToast, type ToastItem } from './components/ui/AnimatedToast';
import { TopProgressBar } from './components/ui/Loader';
import { PageReveal } from './components/ui/Motion';
import { DashboardSkeleton } from './components/ui/States';
import {
  ApiError,
  api,
  clearCaseSession,
  getStoredCaseId,
  getStoredSessionToken,
} from './services/api';
import type {
  CaseDetailResponse,
  DocumentType,
  DraftType,
  HealthResponse,
  PatchExtractionPayload,
  SourceRef,
} from './types/api';

interface BannerMessage {
  kind: 'error' | 'success';
  title: string;
  detail: string;
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [activeCase, setActiveCase] = useState<CaseDetailResponse | null>(null);
  const [view, setView] = useState<WorkspaceView>(() => pathToView(window.location.pathname));
  const [busy, setBusy] = useState(false);
  const [hydrating, setHydrating] = useState(true);
  const [banner, setBanner] = useState<BannerMessage | null>(null);
  const [toast, setToast] = useState<ToastItem | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const staleRefreshInFlightRef = useRef(false);
  const [demoGuideOpen, setDemoGuideOpen] = useState(false);
  const [evidenceState, setEvidenceState] = useState<{
    ref: SourceRef;
    label: string;
  } | null>(null);

  const navigate = useCallback((next: WorkspaceView, replace = false) => {
    setView(next);
    const targetPath = VIEW_PATHS[next];
    if (window.location.pathname !== targetPath) {
      if (replace) {
        window.history.replaceState({}, '', targetPath);
      } else {
        window.history.pushState({}, '', targetPath);
      }
    }
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  // Support browser Back / Forward navigation
  useEffect(() => {
    function onPopState() {
      setView(pathToView(window.location.pathname));
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const refreshCase = useCallback(async (caseId: string): Promise<CaseDetailResponse> => {
    const detail = await api.getCase(caseId);
    setActiveCase(detail);
    return detail;
  }, []);

  const reportError = useCallback(
    (err: unknown, context: string, failingCaseId?: string) => {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setBanner({
            kind: 'error',
            title: `${context} failed (HTTP ${err.status} · ${err.code})`,
            detail: err.message,
          });
          clearCaseSession();
          setActiveCase(null);
          navigate('dashboard', true);
          return;
        }
        if (err.status === 409 && err.code === 'STALE_EXTRACTION_VERSION') {
          const bannerMsg: BannerMessage = {
            kind: 'error',
            title: `${context} failed (HTTP 409 · ${err.code})`,
            detail:
              'Your extraction was out of date and has been reloaded with the latest version. Review your changes and save again.',
          };
          if (failingCaseId && !staleRefreshInFlightRef.current) {
            staleRefreshInFlightRef.current = true;
            void (async () => {
              try {
                await refreshCase(failingCaseId);
              } catch {
                // Keep stale-version guidance visible even if reload fails
              } finally {
                staleRefreshInFlightRef.current = false;
              }
              setBanner(bannerMsg);
            })();
            return;
          }
          setBanner(bannerMsg);
          return;
        }

        let detail = err.message;
        if (err.code === 'NETWORK_TIMEOUT') {
          detail =
            'The server is still working; wait a moment and refresh the case before retrying.';
        } else if (err.status === 429) {
          detail = err.retryAfterSeconds
            ? `Too many requests. Try again in ${err.retryAfterSeconds} seconds.`
            : 'Too many requests. Please wait a moment and try again.';
        } else if (err.status === 403 && err.code === 'APPROVAL_REQUIRED') {
          detail = 'Drafting is locked until you confirm findings on the Borrower Approval tab.';
        } else if (err.status === 502 && err.code === 'GEMINI_UNAVAILABLE') {
          detail =
            'Live Gemini is currently unavailable. Retry in a moment or load Synthetic Case A.';
        } else if (err.status === 400 && err.code === 'NO_DOCUMENTS') {
          detail = 'Upload at least one loan document on Step 1 before running extraction.';
        } else if (err.status === 400 && err.code === 'NO_EXTRACTION') {
          detail = 'Run document extraction on Step 1 or Step 2 before continuing.';
        }

        setBanner({
          kind: 'error',
          title:
            err.status > 0
              ? `${context} failed (HTTP ${err.status} · ${err.code})`
              : `${context} failed (${err.code})`,
          detail,
        });
        return;
      }
      setBanner({
        kind: 'error',
        title: `${context} failed`,
        detail: err instanceof Error ? err.message : 'Unexpected network error.',
      });
    },
    [navigate, refreshCase],
  );

  // Load health probe and hydrate existing sessionStorage case on mount
  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        const h = await api.getHealth();
        if (!cancelled) {
          setHealth(h);
          setHealthError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setHealth(null);
          setHealthError(
            err instanceof Error ? err.message : 'Unable to reach the backend API.',
          );
        }
      }

      const savedCaseId = getStoredCaseId();
      if (savedCaseId) {
        try {
          const detail = await api.getCase(savedCaseId);
          if (!cancelled) {
            setActiveCase(detail);
          }
        } catch {
          clearCaseSession();
        }
      }
      if (!cancelled) setHydrating(false);
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleCreateCase(title: string): Promise<string> {
    setBusy(true);
    setBanner(null);
    try {
      const created = await api.createCase(title);
      await refreshCase(created.case_id);
      setBanner({
        kind: 'success',
        title: 'Case created',
        detail: `Session bound to ${created.case_id}. Ready for document upload.`,
      });
      return created.case_id;
    } catch (err) {
      reportError(err, 'Create case');
      throw err;
    } finally {
      setBusy(false);
    }
  }

  async function handleUploadDocuments(
    caseId: string,
    items: Array<{ docType: DocumentType; file: File }>,
  ): Promise<void> {
    setBusy(true);
    setBanner(null);
    try {
      await api.uploadDocuments(caseId, items);
      await refreshCase(caseId);
      setBanner({
        kind: 'success',
        title: 'Documents uploaded',
        detail: `${items.length} file${items.length === 1 ? '' : 's'} validated and stored.`,
      });
    } catch (err) {
      reportError(err, 'Upload documents', caseId);
      throw err;
    } finally {
      setBusy(false);
    }
  }

  async function handleExtract(caseId: string, forceReextract = false): Promise<void> {
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.extract(caseId, forceReextract);
      await refreshCase(caseId);
      navigate(2);
      setBanner({
        kind: 'success',
        title: 'Extraction complete',
        detail: `Structured fields extracted in ${res.elapsed_ms} ms (mode: ${res.mode}).`,
      });
    } catch (err) {
      reportError(err, 'Document extraction', caseId);
    } finally {
      setBusy(false);
    }
  }

  async function handleLoadSample(): Promise<void> {
    setBusy(true);
    setBanner(null);
    try {
      const sample = await api.loadSampleCase('case_a');
      const detail = await refreshCase(sample.case_id);
      if (detail.analysis) {
        navigate('dashboard');
      } else if (detail.extraction) {
        navigate(2);
      } else {
        navigate(1);
      }
      setBanner({
        kind: 'success',
        title: 'Synthetic Case A loaded',
        detail: `Mode: ${sample.mode}. Clearly badged as synthetic demo data.`,
      });
    } catch (err) {
      reportError(err, 'Load sample case');
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveExtraction(payload: PatchExtractionPayload): Promise<void> {
    if (!activeCase) return;
    const targetCaseId = activeCase.case_id;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.patchExtraction(targetCaseId, payload);
      await refreshCase(targetCaseId);
      setBanner({
        kind: 'success',
        title: `Saved extraction v${res.extraction_version}`,
        detail:
          res.invalidated_analysis_version !== null &&
          res.invalidated_analysis_version !== undefined
            ? `Prior Analysis v${res.invalidated_analysis_version} marked stale. Re-run analysis to update findings.`
            : 'Extraction updates persisted.',
      });
    } catch (err) {
      reportError(err, 'Save extraction', targetCaseId);
    } finally {
      setBusy(false);
    }
  }

  async function handleAnalyze(): Promise<void> {
    if (!activeCase) return;
    const targetCaseId = activeCase.case_id;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.analyze(targetCaseId, true);
      await refreshCase(targetCaseId);
      navigate(3);
      setBanner({
        kind: 'success',
        title: `Analysis v${res.analysis_version} complete`,
        detail: `Deterministic Python APR engine finished (${res.findings.length} findings, ${res.tool_call_traces.length} tool trace${res.tool_call_traces.length === 1 ? '' : 's'}).`,
      });
    } catch (err) {
      reportError(err, 'Deterministic analysis', targetCaseId);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveGrievanceAndReanalyze(
    payload: PatchExtractionPayload,
  ): Promise<boolean> {
    if (!activeCase) return false;
    const targetCaseId = activeCase.case_id;
    setBusy(true);
    setBanner(null);
    try {
      await api.patchExtraction(targetCaseId, payload);
      const res = await api.analyze(targetCaseId, true);
      await refreshCase(targetCaseId);
      setBanner({
        kind: 'success',
        title: `Eligibility re-evaluated (${res.analysis.eligibility.eligibility_status})`,
        detail: `Rule applied: ${res.analysis.eligibility.rule_applied} · draft_mode: ${res.analysis.eligibility.draft_mode}.`,
      });
      return true;
    } catch (err) {
      reportError(err, 'Re-evaluate eligibility', targetCaseId);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmitApprovals(payload: {
    approved_finding_ids: string[];
    rejected_finding_ids: string[];
    confirmed_accuracy: boolean;
    borrower_name?: string;
  }): Promise<void> {
    if (!activeCase) return;
    const targetCaseId = activeCase.case_id;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.submitApprovals(targetCaseId, payload);
      await refreshCase(targetCaseId);
      setBanner({
        kind: 'success',
        title: 'Explicit approval recorded',
        detail: `${res.approval.approved_finding_ids.length} finding(s) approved for Analysis v${res.approval.analysis_version}. Drafting is now unlocked.`,
      });
    } catch (err) {
      reportError(err, 'Record approval', targetCaseId);
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateDraft(
    draftType: DraftType,
    findingIds: string[],
  ): Promise<void> {
    if (!activeCase) return;
    const targetCaseId = activeCase.case_id;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.generateDraft(targetCaseId, {
        draft_type: draftType,
        finding_ids: findingIds,
        tone: 'formal_borrower',
      });
      await refreshCase(targetCaseId);
      setBanner({
        kind: 'success',
        title: 'Draft generated',
        detail: `${res.draft.draft_type} created (${res.draft.draft_mode}).`,
      });
    } catch (err) {
      reportError(err, 'Generate draft', targetCaseId);
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadDraft(
    draftId: string,
    format: 'pdf' | 'docx',
  ): Promise<void> {
    if (!activeCase) return;
    const targetCaseId = activeCase.case_id;
    let objectUrl: string | null = null;
    try {
      const { blob, filename } = await api.downloadDraft(
        targetCaseId,
        draftId,
        format,
      );
      objectUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } catch (err) {
      reportError(err, 'Download draft', targetCaseId);
    } finally {
      if (objectUrl) {
        const urlToRevoke = objectUrl;
        window.setTimeout(() => URL.revokeObjectURL(urlToRevoke), 1000);
      }
    }
  }

  function handleNewCase() {
    const currentCaseId = activeCase?.case_id;
    const currentToken = getStoredSessionToken();
    if (currentCaseId) {
      void api.revokeSession(currentCaseId, currentToken).catch(() => {});
    }
    clearCaseSession();
    setActiveCase(null);
    setBanner(null);
    navigate(1);
  }

  function handleResetDemo() {
    clearCaseSession();
    setActiveCase(null);
    setBanner(null);
    navigate('dashboard');
  }

  useEffect(() => {
    if (!banner) return;
    setToast({
      id: `${Date.now()}-${banner.title}`,
      kind: banner.kind,
      title: banner.title,
      detail: banner.detail,
    });
  }, [banner]);

  if (view === 'landing') {
    return (
      <>
        <LandingPage onSeeDashboard={() => navigate('dashboard')} />
        <AnimatedToast toast={toast} onDismiss={() => setToast(null)} />
      </>
    );
  }

  return (
    <div className="flex min-h-screen flex-col text-slate-900">
      <TopProgressBar active={busy || hydrating} />
      <TopNav
        currentView={view}
        activeCase={activeCase}
        health={health}
        healthError={healthError}
        onSelectView={(next) => navigate(next)}
        onOpenAudit={() => setAuditOpen(true)}
        onNewCase={handleNewCase}
        demoGuideOpen={demoGuideOpen}
        onToggleDemoGuide={() => setDemoGuideOpen((prev) => !prev)}
      />

      <DemoPresenterBar
        open={demoGuideOpen}
        currentView={view}
        activeCase={activeCase}
        health={health}
        busy={busy}
        onClose={() => setDemoGuideOpen(false)}
        onLoadSample={handleLoadSample}
        onNavigate={(next) => navigate(next)}
        onOpenAudit={() => setAuditOpen(true)}
        onResetDemo={handleResetDemo}
      />

      <AppHeader currentView={view} activeCase={activeCase} />

      <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {banner && (
          <AlertBanner
            kind={banner.kind}
            title={banner.title}
            detail={banner.detail}
            onDismiss={() => setBanner(null)}
            className="mb-5"
          />
        )}

        {hydrating ? (
          <DashboardSkeleton />
        ) : (
          <PageReveal key={String(view)}>
            {view === 'dashboard' ? (
              <DashboardView
                activeCase={activeCase}
                health={health}
                busy={busy}
                onStartNewCaseFlow={() => navigate(1)}
                onLoadSample={handleLoadSample}
                onNavigate={(next) => navigate(next)}
                onOpenAudit={() => setAuditOpen(true)}
              />
            ) : view === 1 || !activeCase ? (
              <UploadStep
                activeCase={activeCase}
                busy={busy}
                onCreateCase={handleCreateCase}
                onUploadDocuments={handleUploadDocuments}
                onExtract={(id, forceReextract) => handleExtract(id, Boolean(forceReextract))}
                onLoadSample={handleLoadSample}
                onGoToReading={() => navigate(2)}
              />
            ) : view === 2 ? (
              <ReadingStep
                activeCase={activeCase}
                busy={busy}
                onExtract={(force) => handleExtract(activeCase.case_id, Boolean(force))}
                onSaveExtraction={handleSaveExtraction}
                onAnalyze={handleAnalyze}
                onInspectEvidence={(ref, label) => setEvidenceState({ ref, label })}
              />
            ) : view === 3 ? (
              <FindingsStep
                activeCase={activeCase}
                busy={busy}
                onReanalyze={handleAnalyze}
                onInspectEvidence={(ref, label) => setEvidenceState({ ref, label })}
                onProceedToDraft={() => navigate(4)}
              />
            ) : (
              <DraftStep
                activeCase={activeCase}
                busy={busy}
                onSaveGrievanceAndReanalyze={handleSaveGrievanceAndReanalyze}
                onSubmitApprovals={handleSubmitApprovals}
                onGenerateDraft={handleGenerateDraft}
                onDownloadDraft={handleDownloadDraft}
              />
            )}
          </PageReveal>
        )}
      </main>

      <Footer />

      <EvidenceDrawer
        sourceRef={evidenceState?.ref ?? null}
        documents={activeCase?.documents ?? []}
        contextLabel={evidenceState?.label}
        onClose={() => setEvidenceState(null)}
      />

      <AuditDrawer
        open={auditOpen}
        activeCase={activeCase}
        health={health}
        onClose={() => setAuditOpen(false)}
      />

      <AnimatedToast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
export default App;
