import { useCallback, useEffect, useState } from 'react';
import { AppHeader } from './components/AppHeader';
import { AuditDrawer } from './components/AuditDrawer';
import { DashboardView } from './components/DashboardView';
import { DemoPresenterBar } from './components/DemoPresenterBar';
import { DraftStep } from './components/DraftStep';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { FindingsStep } from './components/FindingsStep';
import { Footer } from './components/Footer';
import { ReadingStep } from './components/ReadingStep';
import { TopNav, VIEW_PATHS, pathToView, type WorkspaceView } from './components/TopNav';
import { UploadStep } from './components/UploadStep';
import { AlertBanner } from './components/ui/AlertBanner';
import {
  ApiError,
  api,
  clearCaseSession,
  getStoredCaseId,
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
  const [auditOpen, setAuditOpen] = useState(false);
  const [demoGuideOpen, setDemoGuideOpen] = useState(true);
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

  const reportError = useCallback(
    (err: unknown, context: string) => {
      if (err instanceof ApiError) {
        const statusLabel = err.status > 0 ? `HTTP ${err.status} · ` : '';
        setBanner({
          kind: 'error',
          title: `${context} failed (${statusLabel}${err.code})`,
          detail: err.message,
        });
        if (err.status === 401) {
          clearCaseSession();
          setActiveCase(null);
          navigate('dashboard', true);
        }
        return;
      }
      setBanner({
        kind: 'error',
        title: `${context} failed`,
        detail: err instanceof Error ? err.message : 'Unexpected network error.',
      });
    },
    [navigate],
  );

  const refreshCase = useCallback(async (caseId: string): Promise<CaseDetailResponse> => {
    const detail = await api.getCase(caseId);
    setActiveCase(detail);
    return detail;
  }, []);

  const handleOpenAudit = useCallback(async () => {
    if (!activeCase) return;
    try {
      const audit = await api.getCaseAudit(activeCase.case_id);
      setActiveCase((current) =>
        current && current.case_id === audit.case_id
          ? { ...current, audit_events: audit.events }
          : current,
      );
      setAuditOpen(true);
    } catch (err) {
      reportError(err, 'Load audit history');
    }
  }, [activeCase, reportError]);

  // Load health probe and hydrate existing sessionStorage case on mount
  useEffect(() => {
    let cancelled = false;

    async function checkHealth() {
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
    }

    async function init() {
      await checkHealth();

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
    const healthInterval = window.setInterval(() => {
      void checkHealth();
    }, 5000);

    return () => {
      cancelled = true;
      window.clearInterval(healthInterval);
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
      reportError(err, 'Upload documents');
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
      reportError(err, 'Document extraction');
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
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.patchExtraction(activeCase.case_id, payload);
      await refreshCase(activeCase.case_id);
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
      reportError(err, 'Save extraction');
    } finally {
      setBusy(false);
    }
  }

  async function handleAnalyze(): Promise<void> {
    if (!activeCase) return;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.analyze(activeCase.case_id, true);
      await refreshCase(activeCase.case_id);
      navigate(3);
      setBanner({
        kind: 'success',
        title: `Analysis v${res.analysis_version} complete`,
        detail: `Deterministic Python APR engine finished (${res.findings.length} findings, ${res.tool_call_traces.length} tool trace${res.tool_call_traces.length === 1 ? '' : 's'}).`,
      });
    } catch (err) {
      reportError(err, 'Deterministic analysis');
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveGrievanceAndReanalyze(
    payload: PatchExtractionPayload,
  ): Promise<void> {
    if (!activeCase) return;
    setBusy(true);
    setBanner(null);
    try {
      await api.patchExtraction(activeCase.case_id, payload);
      const res = await api.analyze(activeCase.case_id, true);
      await refreshCase(activeCase.case_id);
      setBanner({
        kind: 'success',
        title: `Eligibility re-evaluated (${res.analysis.eligibility.eligibility_status})`,
        detail: `Rule applied: ${res.analysis.eligibility.rule_applied} · draft_mode: ${res.analysis.eligibility.draft_mode}.`,
      });
    } catch (err) {
      reportError(err, 'Re-evaluate eligibility');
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
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.submitApprovals(activeCase.case_id, payload);
      await refreshCase(activeCase.case_id);
      setBanner({
        kind: 'success',
        title: 'Explicit approval recorded',
        detail: `${res.approval.approved_finding_ids.length} finding(s) approved for Analysis v${res.approval.analysis_version}. Drafting is now unlocked.`,
      });
    } catch (err) {
      reportError(err, 'Record approval');
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateDraft(
    draftType: DraftType,
    findingIds: string[],
  ): Promise<void> {
    if (!activeCase) return;
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.generateDraft(activeCase.case_id, {
        draft_type: draftType,
        finding_ids: findingIds,
        tone: 'formal_borrower',
      });
      await refreshCase(activeCase.case_id);
      setBanner({
        kind: 'success',
        title: 'Draft generated',
        detail: `${res.draft.draft_type} created (${res.draft.draft_mode}).`,
      });
    } catch (err) {
      reportError(err, 'Generate draft');
    } finally {
      setBusy(false);
    }
  }

  function handleNewCase() {
    clearCaseSession();
    setActiveCase(null);
    setBanner(null);
    navigate(1);
  }

  return (
    <div className="flex min-h-screen flex-col text-slate-900">
      <TopNav
        currentView={view}
        activeCase={activeCase}
        health={health}
        healthError={healthError}
        onSelectView={(next) => navigate(next)}
        onOpenAudit={handleOpenAudit}
        onNewCase={handleNewCase}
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
        onOpenAudit={handleOpenAudit}
        onResetDemo={handleNewCase}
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
          <div className="rounded-2xl border border-line bg-surface-card p-10 text-center text-xs text-slate-500 shadow-card">
            Restoring active case session…
          </div>
        ) : view === 'dashboard' ? (
          <DashboardView
            activeCase={activeCase}
            health={health}
            busy={busy}
            onStartNewCaseFlow={() => navigate(1)}
            onLoadSample={handleLoadSample}
            onNavigate={(next) => navigate(next)}
            onOpenAudit={handleOpenAudit}
          />
        ) : view === 1 || !activeCase ? (
          <UploadStep
            activeCase={activeCase}
            busy={busy}
            onCreateCase={handleCreateCase}
            onUploadDocuments={handleUploadDocuments}
            onExtract={(id) => handleExtract(id, false)}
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
          />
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
    </div>
  );
}
export default App;
