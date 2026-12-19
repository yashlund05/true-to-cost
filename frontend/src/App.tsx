import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, X } from 'lucide-react';
import { AppHeader } from './components/AppHeader';
import { AuditDrawer } from './components/AuditDrawer';
import { DraftStep } from './components/DraftStep';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { FindingsStep } from './components/FindingsStep';
import { Footer } from './components/Footer';
import { ReadingStep } from './components/ReadingStep';
import { StepperNav, type WorkspaceStep } from './components/StepperNav';
import { UploadStep } from './components/UploadStep';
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
  const [step, setStep] = useState<WorkspaceStep>(1);
  const [busy, setBusy] = useState(false);
  const [hydrating, setHydrating] = useState(true);
  const [banner, setBanner] = useState<BannerMessage | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const [evidenceState, setEvidenceState] = useState<{
    ref: SourceRef;
    label: string;
  } | null>(null);

  const reportError = useCallback((err: unknown, context: string) => {
    if (err instanceof ApiError) {
      setBanner({
        kind: 'error',
        title: `${context} failed (HTTP ${err.status} · ${err.code})`,
        detail: err.message,
      });
      if (err.status === 401) {
        clearCaseSession();
        setActiveCase(null);
        setStep(1);
      }
      return;
    }
    setBanner({
      kind: 'error',
      title: `${context} failed`,
      detail: err instanceof Error ? err.message : 'Unexpected network error.',
    });
  }, []);

  const refreshCase = useCallback(async (caseId: string): Promise<CaseDetailResponse> => {
    const detail = await api.getCase(caseId);
    setActiveCase(detail);
    return detail;
  }, []);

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
            if (detail.analysis) {
              setStep(3);
            } else if (detail.extraction) {
              setStep(2);
            } else {
              setStep(1);
            }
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
      setStep(2);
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
        setStep(3);
      } else if (detail.extraction) {
        setStep(2);
      } else {
        setStep(1);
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
      setStep(3);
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
    setStep(1);
    setBanner(null);
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#0B1220] text-[#F1F5F9]">
      <AppHeader
        health={health}
        healthError={healthError}
        activeCase={activeCase}
        onOpenAudit={() => setAuditOpen(true)}
        onNewCase={handleNewCase}
      />

      {activeCase && (
        <StepperNav
          currentStep={step}
          activeCase={activeCase}
          onSelectStep={(next) => setStep(next)}
        />
      )}

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {banner && (
          <div
            role="alert"
            className={`no-print mb-5 flex items-start justify-between gap-3 rounded-lg border px-4 py-3 text-xs ${
              banner.kind === 'error'
                ? 'border-[#F43F5E]/45 bg-[#F43F5E]/10 text-[#FECDD3]'
                : 'border-[#10B981]/40 bg-[#10B981]/10 text-[#D1FAE5]'
            }`}
          >
            <div className="flex items-start gap-2.5">
              {banner.kind === 'error' ? (
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#FB7185]" />
              ) : (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#34D399]" />
              )}
              <div>
                <p className="font-semibold">{banner.title}</p>
                <p className="mt-0.5 opacity-90">{banner.detail}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setBanner(null)}
              aria-label="Dismiss notification"
              className="rounded p-0.5 opacity-70 hover:opacity-100"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {hydrating ? (
          <div className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-8 text-center text-xs text-[#94A3B8]">
            Restoring active session…
          </div>
        ) : step === 1 || !activeCase ? (
          <UploadStep
            activeCase={activeCase}
            busy={busy}
            onCreateCase={handleCreateCase}
            onUploadDocuments={handleUploadDocuments}
            onExtract={(id) => handleExtract(id, false)}
            onLoadSample={handleLoadSample}
            onGoToReading={() => setStep(2)}
          />
        ) : step === 2 ? (
          <ReadingStep
            activeCase={activeCase}
            busy={busy}
            onExtract={(force) => handleExtract(activeCase.case_id, Boolean(force))}
            onSaveExtraction={handleSaveExtraction}
            onAnalyze={handleAnalyze}
            onInspectEvidence={(ref, label) => setEvidenceState({ ref, label })}
          />
        ) : step === 3 ? (
          <FindingsStep
            activeCase={activeCase}
            busy={busy}
            onReanalyze={handleAnalyze}
            onInspectEvidence={(ref, label) => setEvidenceState({ ref, label })}
            onProceedToDraft={() => setStep(4)}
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
        onClose={() => setAuditOpen(false)}
      />
    </div>
  );
}
export default App;
