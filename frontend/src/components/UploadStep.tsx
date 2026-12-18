import { useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileImage,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  Loader2,
  Trash2,
  Upload,
} from 'lucide-react';
import type { CaseDetailResponse, DocumentType } from '../types/api';
import { formatBytes, validateClientFile } from '../utils/format';
import { Badge } from './Badge';

interface UploadStepProps {
  activeCase: CaseDetailResponse | null;
  busy: boolean;
  onCreateCase: (title: string) => Promise<string>;
  onUploadDocuments: (
    caseId: string,
    items: Array<{ docType: DocumentType; file: File }>,
  ) => Promise<void>;
  onExtract: (caseId: string) => Promise<void>;
  onLoadSample: () => Promise<void>;
  onGoToReading: () => void;
}

interface ZoneConfig {
  docType: DocumentType;
  title: string;
  requiredLabel: string;
  hint: string;
  accept: string;
  icon: typeof FileText;
}

const ZONES: ZoneConfig[] = [
  {
    docType: 'kfs',
    title: 'Key Facts Statement (KFS)',
    requiredLabel: 'Required',
    hint: 'PDF, PNG, or JPG (max 10 MB). Scanned/skewed photos supported.',
    accept: '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg',
    icon: FileText,
  },
  {
    docType: 'statement',
    title: 'Bank Statement',
    requiredLabel: 'Required',
    hint: 'PDF, PNG, or JPG (max 10 MB). Must show disbursal and fee debits.',
    accept: '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg',
    icon: FileSpreadsheet,
  },
  {
    docType: 'screenshot',
    title: 'Loan App Screenshot',
    requiredLabel: 'Optional',
    hint: 'PNG or JPG (max 10 MB). Captures fee promises or marketing claims.',
    accept: '.png,.jpg,.jpeg,image/png,image/jpeg',
    icon: FileImage,
  },
];

export function UploadStep({
  activeCase,
  busy,
  onCreateCase,
  onUploadDocuments,
  onExtract,
  onLoadSample,
  onGoToReading,
}: UploadStepProps) {
  const [caseTitle, setCaseTitle] = useState('Personal Loan Fee Audit');
  const [selectedFiles, setSelectedFiles] = useState<Partial<Record<DocumentType, File>>>({});
  const [zoneErrors, setZoneErrors] = useState<Partial<Record<DocumentType, string>>>({});
  const [draggingZone, setDraggingZone] = useState<DocumentType | null>(null);
  const inputRefs = useRef<Partial<Record<DocumentType, HTMLInputElement | null>>>({});

  const uploadedDocs = activeCase?.documents ?? [];
  const hasAnyStaged = Object.values(selectedFiles).some(Boolean);
  const hasAnyUploaded = uploadedDocs.length > 0;

  function assignFile(docType: DocumentType, file: File | null) {
    if (!file) return;
    const err = validateClientFile(docType, file);
    if (err) {
      setZoneErrors((prev) => ({ ...prev, [docType]: err }));
      return;
    }
    setZoneErrors((prev) => ({ ...prev, [docType]: undefined }));
    setSelectedFiles((prev) => ({ ...prev, [docType]: file }));
  }

  function removeStagedFile(docType: DocumentType) {
    setSelectedFiles((prev) => {
      const next = { ...prev };
      delete next[docType];
      return next;
    });
    setZoneErrors((prev) => ({ ...prev, [docType]: undefined }));
    const el = inputRefs.current[docType];
    if (el) el.value = '';
  }

  async function handleUploadAndProceed() {
    const items: Array<{ docType: DocumentType; file: File }> = [];
    (['kfs', 'statement', 'screenshot'] as DocumentType[]).forEach((dt) => {
      const f = selectedFiles[dt];
      if (f) items.push({ docType: dt, file: f });
    });

    let caseId = activeCase?.case_id;
    if (!caseId) {
      caseId = await onCreateCase(caseTitle.trim() || 'Loan Audit Case');
    }

    if (items.length > 0) {
      await onUploadDocuments(caseId, items);
      setSelectedFiles({});
    }

    if (items.length > 0 || uploadedDocs.length > 0) {
      await onExtract(caseId);
    }
  }

  async function handleCreateEmptyCase() {
    await onCreateCase(caseTitle.trim() || 'Loan Audit Case');
  }

  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5 sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="teal">RBI KFS & RB-IOS 2026</Badge>
              <Badge variant="slate">Approval-Gated Drafting</Badge>
            </div>
            <h1 className="text-xl font-semibold tracking-[-0.02em] text-[#F1F5F9] sm:text-2xl">
              Audit loan disclosures against actual bank debits
            </h1>
            <p className="text-sm leading-relaxed text-[#94A3B8]">
              Upload your Key Facts Statement, bank statement, and optional loan app screenshot.
              Gemini extracts structured facts with page citations, deterministic Python calculates
              effective APR, and nothing is drafted without your explicit approval.
            </p>
          </div>

          <div className="flex shrink-0 flex-col gap-2 sm:flex-row lg:flex-col">
            <button
              type="button"
              disabled={busy}
              onClick={onLoadSample}
              className="inline-flex items-center justify-center gap-2 rounded-md border border-[#F59E0B]/50 bg-[#F59E0B]/10 px-4 py-2.5 text-xs font-semibold text-[#FBBF24] transition-colors hover:bg-[#F59E0B]/20 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FlaskConical className="h-3.5 w-3.5" />
              )}
              Load Sample Case A (Synthetic)
            </button>
            {activeCase?.extraction && (
              <button
                type="button"
                disabled={busy}
                onClick={onGoToReading}
                className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#2D4263] bg-[#15223B] px-4 py-2 text-xs font-medium text-[#E2E8F0] transition-colors hover:border-[#14B8A6]/60"
              >
                Continue to Review
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-lg border border-[#1E2D45] bg-[#101A2E] p-5 sm:p-6">
        <div className="mb-5 flex flex-col gap-3 border-b border-[#1E2D45] pb-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="flex-1 max-w-md">
            <label
              htmlFor="case-title-input"
              className="mb-1.5 block text-xs font-medium text-[#CBD5E1]"
            >
              Case Label
            </label>
            <input
              id="case-title-input"
              type="text"
              value={caseTitle}
              disabled={busy || Boolean(activeCase)}
              onChange={(e) => setCaseTitle(e.target.value)}
              placeholder="e.g., Personal Loan Fee Audit"
              className="w-full rounded-md border border-[#1E2D45] bg-[#0B1220] px-3 py-2 text-sm text-[#F1F5F9] placeholder-[#64748B] focus:border-[#14B8A6] focus:outline-none disabled:opacity-60"
            />
          </div>
          {!activeCase ? (
            <button
              type="button"
              disabled={busy}
              onClick={handleCreateEmptyCase}
              className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#2D4263] bg-[#15223B] px-3.5 py-2 text-xs font-medium text-[#E2E8F0] transition-colors hover:border-[#14B8A6]/60 disabled:opacity-50"
            >
              Create Empty Case
            </button>
          ) : (
            <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
              <CheckCircle2 className="h-3.5 w-3.5 text-[#10B981]" />
              <span>
                Active: <span className="font-mono text-[#E2E8F0]">{activeCase.case_id}</span>
              </span>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {ZONES.map((zone) => {
            const Icon = zone.icon;
            const staged = selectedFiles[zone.docType];
            const existing = uploadedDocs.filter((d) => d.doc_type === zone.docType);
            const error = zoneErrors[zone.docType];
            const isDragging = draggingZone === zone.docType;

            return (
              <div
                key={zone.docType}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDraggingZone(zone.docType);
                }}
                onDragLeave={() => setDraggingZone(null)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDraggingZone(null);
                  const dropped = e.dataTransfer.files?.[0] ?? null;
                  assignFile(zone.docType, dropped);
                }}
                className={`flex flex-col rounded-lg border p-4 transition-colors ${
                  error
                    ? 'border-[#F43F5E]/60 bg-[#F43F5E]/5'
                    : isDragging
                      ? 'border-[#14B8A6] bg-[#14B8A6]/10'
                      : staged || existing.length > 0
                        ? 'border-[#14B8A6]/40 bg-[#0B1220]'
                        : 'border-dashed border-[#2D4263] bg-[#0B1220] hover:border-[#14B8A6]/50'
                }`}
              >
                <div className="mb-3 flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded border border-[#1E2D45] bg-[#101A2E] text-[#14B8A6]">
                      <Icon className="h-4 w-4" strokeWidth={1.75} />
                    </div>
                    <div>
                      <h2 className="text-xs font-semibold text-[#F1F5F9]">{zone.title}</h2>
                      <span className="text-[10px] text-[#64748B]">{zone.requiredLabel}</span>
                    </div>
                  </div>
                  {(staged || existing.length > 0) && (
                    <Badge variant={staged ? 'teal' : 'emerald'}>
                      {staged ? 'Staged' : 'Uploaded'}
                    </Badge>
                  )}
                </div>

                <p className="mb-3 text-[11px] leading-relaxed text-[#94A3B8]">{zone.hint}</p>

                <input
                  ref={(el) => {
                    inputRefs.current[zone.docType] = el;
                  }}
                  type="file"
                  accept={zone.accept}
                  className="hidden"
                  onChange={(e) => assignFile(zone.docType, e.target.files?.[0] ?? null)}
                />

                {staged ? (
                  <div className="mt-auto rounded border border-[#1E2D45] bg-[#101A2E] p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-[#F1F5F9]">
                          {staged.name}
                        </p>
                        <p className="tabular-nums text-[10px] text-[#94A3B8]">
                          {formatBytes(staged.size)} · {staged.type}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeStagedFile(zone.docType)}
                        aria-label={`Remove ${zone.title}`}
                        className="rounded p-1 text-[#94A3B8] hover:bg-[#F43F5E]/10 hover:text-[#FB7185]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ) : existing.length > 0 ? (
                  <div className="mt-auto space-y-2">
                    {existing.map((doc) => (
                      <div
                        key={doc.document_id}
                        className="rounded border border-[#1E2D45] bg-[#101A2E] p-2.5"
                      >
                        <p className="truncate text-xs font-medium text-[#F1F5F9]">
                          {doc.original_filename}
                        </p>
                        <p className="tabular-nums text-[10px] text-[#94A3B8]">
                          {formatBytes(doc.size_bytes)} · {doc.content_type}
                        </p>
                      </div>
                    ))}
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => inputRefs.current[zone.docType]?.click()}
                      className="w-full rounded border border-[#1E2D45] bg-transparent py-1.5 text-[11px] font-medium text-[#CBD5E1] hover:border-[#2D4263] hover:bg-[#15223B]"
                    >
                      Replace File
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => inputRefs.current[zone.docType]?.click()}
                    className="mt-auto inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-[#2D4263] bg-[#101A2E] px-3 py-2 text-xs font-medium text-[#E2E8F0] transition-colors hover:border-[#14B8A6]/60 hover:bg-[#15223B] disabled:opacity-50"
                  >
                    <Upload className="h-3.5 w-3.5 text-[#14B8A6]" />
                    Choose File
                  </button>
                )}

                {error && (
                  <div className="mt-2.5 flex items-start gap-1.5 text-[11px] text-[#FB7185]">
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{error}</span>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-6 flex flex-col gap-3 border-t border-[#1E2D45] pt-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-[#94A3B8]">
            Uploaded files are treated as untrusted data. Instructions embedded inside PDFs or
            images are ignored. Files are validated by size, MIME type, and magic bytes.
          </p>
          <button
            type="button"
            disabled={busy || (!hasAnyStaged && !hasAnyUploaded)}
            onClick={handleUploadAndProceed}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-md bg-[#14B8A6] px-5 py-2.5 text-xs font-semibold text-[#0B1220] transition-colors hover:bg-[#0D9488] hover:text-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ArrowRight className="h-3.5 w-3.5" />
            )}
            {hasAnyStaged ? 'Upload & Extract Documents' : 'Extract Uploaded Documents'}
          </button>
        </div>
      </section>
    </div>
  );
}
