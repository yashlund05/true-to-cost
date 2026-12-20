import { useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileImage,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  Info,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
} from 'lucide-react';
import type { CaseDetailResponse, DocumentType } from '../types/api';
import { formatBytes, validateClientFile } from '../utils/format';
import { Badge } from './Badge';
import {
  Button,
  Card,
  CardBody,
  CardFooter,
  CardHeader,
  FormField,
  Input,
  ParallaxHeroBg,
  StaggerItem,
} from './ui';

interface UploadStepProps {
  activeCase: CaseDetailResponse | null;
  busy: boolean;
  onCreateCase: (title: string) => Promise<string>;
  onUploadDocuments: (
    caseId: string,
    items: Array<{ docType: DocumentType; file: File }>,
  ) => Promise<void>;
  onExtract: (caseId: string, forceReextract?: boolean) => Promise<void>;
  onLoadSample: () => Promise<void>;
  onGoToReading: () => void;
}

interface ZoneConfig {
  docType: DocumentType;
  title: string;
  required: boolean;
  hint: string;
  formats: string;
  accept: string;
  icon: typeof FileText;
}

const ZONES: ZoneConfig[] = [
  {
    docType: 'kfs',
    title: 'Key Facts Statement (KFS)',
    required: true,
    hint: 'Shows lender-disclosed APR, processing fee, net disbursal, EMI, and tenure. Scanned or skewed photos supported.',
    formats: 'PDF, PNG, or JPG · max 10 MB',
    accept: '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg',
    icon: FileText,
  },
  {
    docType: 'statement',
    title: 'Bank Statement',
    required: true,
    hint: 'Must show the actual loan disbursal credit and any upfront fee, insurance, or documentation debits.',
    formats: 'PDF, PNG, or JPG · max 10 MB',
    accept: '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg',
    icon: FileSpreadsheet,
  },
  {
    docType: 'screenshot',
    title: 'Loan App Screenshot',
    required: false,
    hint: 'Captures marketing promises such as “Zero hidden charges” or advertised rates to compare against actual debits.',
    formats: 'PNG or JPG · max 10 MB',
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
  const [uploadStage, setUploadStage] = useState<'idle' | 'creating' | 'uploading' | 'extracting'>('idle');
  const inputRefs = useRef<Partial<Record<DocumentType, HTMLInputElement | null>>>({});

  const uploadedDocs = activeCase?.documents ?? [];
  const hasAnyStaged = Object.values(selectedFiles).some(Boolean);
  const hasAnyUploaded = uploadedDocs.length > 0;
  const hasKfs = Boolean(selectedFiles.kfs) || uploadedDocs.some((d) => d.doc_type === 'kfs');
  const hasStatement =
    Boolean(selectedFiles.statement) || uploadedDocs.some((d) => d.doc_type === 'statement');
  const missingRequired = !hasKfs || !hasStatement;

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

    try {
      let caseId = activeCase?.case_id;
      const hadExistingExtraction = Boolean(activeCase?.extraction);
      if (!caseId) {
        setUploadStage('creating');
        caseId = await onCreateCase(caseTitle.trim() || 'Loan Audit Case');
      }

      if (items.length > 0) {
        setUploadStage('uploading');
        await onUploadDocuments(caseId, items);
        setSelectedFiles({});
      }

      if (items.length > 0 || uploadedDocs.length > 0) {
        setUploadStage('extracting');
        await onExtract(caseId, items.length > 0 && hadExistingExtraction);
      }
    } catch {
      // The parent handler has already rendered the structured API error banner.
      // Swallow here so the click handler does not create an unhandled rejection.
    } finally {
      setUploadStage('idle');
    }
  }

  async function handleCreateEmptyCase() {
    setUploadStage('creating');
    try {
      await onCreateCase(caseTitle.trim() || 'Loan Audit Case');
    } catch {
      // The parent handler owns user-facing error reporting.
    } finally {
      setUploadStage('idle');
    }
  }

  const readyCount = ZONES.filter(
    (z) => Boolean(selectedFiles[z.docType]) || uploadedDocs.some((d) => d.doc_type === z.docType),
  ).length;

  return (
    <div className="space-y-6">
      {/* Top Midnight-Navy Architectural Banner with Subtle Parallax */}
      <section className="relative overflow-hidden rounded-3xl border border-navy-800 bg-navy-950 p-6 text-white shadow-elevated sm:p-7">
        <ParallaxHeroBg src="/images/hero-banner.jpg" className="opacity-70" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/80 to-[#0B1B36]/55" />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-400/35 bg-teal-500/15 px-3 py-1 text-[11px] font-medium text-teal-200">
                <ShieldCheck className="h-3.5 w-3.5" />
                Step 1 of 4 · Document Intake
              </span>
              <span className="rounded-full border border-navy-700 bg-navy-900/70 px-3 py-1 text-[11px] font-medium text-slate-300">
                {readyCount} of 3 categories ready
              </span>
            </div>
            <h2 className="text-xl font-semibold tracking-[-0.025em] text-white sm:text-2xl">
              Upload your loan documents to begin the audit
            </h2>
            <p className="text-sm leading-relaxed text-slate-300">
              Attach your Key Facts Statement, bank statement, and an optional loan app
              screenshot. Files are validated by size, MIME type, and magic bytes before extraction.
            </p>
          </div>

          <div className="flex shrink-0 flex-col gap-2.5 rounded-xl border border-amber-400/35 bg-amber-500/10 p-4 sm:flex-row lg:w-80 lg:flex-col">
            <div className="min-w-0 flex-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.05em] text-amber-200">
                Synthetic Demo Option
              </p>
              <p className="mt-0.5 text-xs leading-relaxed text-amber-100/90">
                Don’t have a PDF handy? Load fictional <strong>Case A</strong> via the sample API.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                pill
                loading={busy && uploadStage === 'idle'}
                onClick={() => void onLoadSample()}
                leftIcon={<FlaskConical className="h-3.5 w-3.5 text-amber-700" />}
                className="w-full border-amber-300 bg-amber-50 text-amber-950 hover:border-amber-400 hover:bg-amber-100"
              >
                Load Sample Case A
              </Button>
              {activeCase?.extraction && (
                <Button
                  variant="primary"
                  size="sm"
                  pill
                  disabled={busy}
                  onClick={onGoToReading}
                  rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
                  className="w-full"
                >
                  Continue to Review
                </Button>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Main Upload Card */}
      <Card>
        <CardHeader
          title="Case Setup & Document Checklist"
          description="Create a named case and attach your KFS, bank statement, and optional screenshot."
          action={
            activeCase ? (
              <Badge variant="emerald" size="md" dot>
                <span className="font-mono text-[11px]">{activeCase.case_id}</span>
              </Badge>
            ) : (
              <Button
                variant="outline"
                size="sm"
                pill
                loading={busy && uploadStage === 'creating'}
                onClick={() => void handleCreateEmptyCase()}
              >
                Create Empty Case
              </Button>
            )
          }
        />

        <CardBody className="space-y-6">
          {/* Case Label Row */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:items-end">
            <FormField
              label="Case Label"
              htmlFor="case-title-input"
              helperText="A short label to identify this loan audit session."
              className="lg:col-span-6"
            >
              <Input
                id="case-title-input"
                type="text"
                value={caseTitle}
                disabled={busy || Boolean(activeCase)}
                onChange={(e) => setCaseTitle(e.target.value)}
                placeholder="e.g., Personal Loan Fee Audit"
              />
            </FormField>

            <div className="flex items-start gap-2.5 rounded-xl border border-line bg-surface-subtle px-4 py-3 text-xs text-slate-600 lg:col-span-6">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" />
              <p>
                <strong>Supported formats:</strong> PDF, PNG, or JPG up to <strong>10 MB</strong>{' '}
                each. Mask sensitive account numbers before uploading if preferred.
              </p>
            </div>
          </div>

          {/* Honest Indeterminate Upload / Processing Banner (no fabricated percentages) */}
          {busy && uploadStage !== 'idle' && (
            <div
              role="status"
              aria-live="polite"
              className="alert-enter rounded-xl border border-teal-200 bg-teal-50/70 p-4"
            >
              <div className="flex items-center justify-between gap-2 text-xs font-semibold text-teal-900">
                <span>
                  {uploadStage === 'creating'
                    ? 'Creating secure case session…'
                    : uploadStage === 'uploading'
                      ? 'Validating and uploading documents…'
                      : 'Running document extraction…'}
                </span>
                <span className="tabular-nums font-mono text-[11px] text-teal-700">
                  {uploadStage === 'creating'
                    ? 'Step 1 of 3'
                    : uploadStage === 'uploading'
                      ? 'Step 2 of 3'
                      : 'Step 3 of 3'}
                </span>
              </div>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-teal-100">
                <div className="gold-pill-gradient indeterminate-bar h-full w-1/3 rounded-full" />
              </div>
            </div>
          )}

          {/* 3 Separate Document Upload Zones */}
          <div className="space-y-3.5">
            {ZONES.map((zone, zoneIdx) => {
              const Icon = zone.icon;
              const staged = selectedFiles[zone.docType];
              const existing = uploadedDocs.filter((d) => d.doc_type === zone.docType);
              const error = zoneErrors[zone.docType];
              const isDragging = draggingZone === zone.docType;
              const hasFile = Boolean(staged) || existing.length > 0;

              return (
                <StaggerItem key={zone.docType} index={zoneIdx} stepMs={60}>
                <div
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
                  className={`rounded-2xl border p-4 transition-all duration-150 sm:p-5 ${
                    error
                      ? 'border-rose-300 bg-rose-50/40'
                      : isDragging
                        ? 'border-teal-500 bg-teal-50/60 ring-2 ring-teal-500/20'
                        : hasFile
                          ? 'paper-depth-hover border-emerald-200 bg-white shadow-card'
                          : 'paper-depth-hover border-dashed border-line-strong bg-surface-subtle hover:border-teal-400 hover:bg-white'
                  }`}
                >
                  <input
                    ref={(el) => {
                      inputRefs.current[zone.docType] = el;
                    }}
                    type="file"
                    accept={zone.accept}
                    className="hidden"
                    onChange={(e) => assignFile(zone.docType, e.target.files?.[0] ?? null)}
                  />

                  <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                    {/* Left: Category Description */}
                    <div className="flex min-w-0 items-start gap-3.5 lg:max-w-md">
                      <div
                        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
                          hasFile
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                            : 'border-line bg-white text-teal-700'
                        }`}
                      >
                        <Icon className="h-5 w-5" strokeWidth={1.75} />
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-sm font-semibold text-navy-950">{zone.title}</h3>
                          <Badge variant={zone.required ? 'navy' : 'slate'}>
                            {zone.required ? 'Required' : 'Optional'}
                          </Badge>
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">{zone.hint}</p>
                        <p className="mt-1 font-mono text-[10px] text-slate-400">{zone.formats}</p>
                      </div>
                    </div>

                    {/* Right: Interactive Drop / File Status Box (Ref 1 style) */}
                    <div className="w-full lg:w-[400px] lg:shrink-0">
                      {staged ? (
                        <div className="alert-enter overflow-hidden rounded-xl border border-teal-200 bg-teal-50/40">
                          <div className="flex items-center justify-between gap-3 px-4 py-3">
                            <div className="min-w-0">
                              <p className="truncate text-xs font-semibold text-navy-950">
                                {staged.name}
                              </p>
                              <p className="tabular-nums mt-0.5 text-[11px] text-slate-600">
                                {formatBytes(staged.size)} · Ready to upload
                              </p>
                            </div>
                            <div className="flex shrink-0 items-center gap-1.5">
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => inputRefs.current[zone.docType]?.click()}
                                aria-label={`Replace ${zone.title}`}
                                className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-white text-slate-600 hover:border-teal-400 hover:text-teal-700"
                                title="Replace file"
                              >
                                <RefreshCw className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => removeStagedFile(zone.docType)}
                                aria-label={`Remove ${zone.title}`}
                                className="flex h-8 w-8 items-center justify-center rounded-lg border border-rose-200 bg-white text-rose-600 hover:bg-rose-50"
                                title="Remove staged file"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>
                          <div className="h-1.5 w-full bg-teal-100">
                            <div
                              className={`h-full bg-teal-600 transition-all duration-300 ${
                                busy && uploadStage === 'uploading' ? 'w-3/4 animate-pulse' : 'w-full'
                              }`}
                            />
                          </div>
                        </div>
                      ) : existing.length > 0 ? (
                        <div className="overflow-hidden rounded-xl border border-emerald-200 bg-emerald-50/40">
                          {existing.map((doc) => (
                            <div
                              key={doc.document_id}
                              className="flex items-center justify-between gap-3 px-4 py-3"
                            >
                              <div className="min-w-0">
                                <div className="flex items-center gap-1.5">
                                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                                  <p className="truncate text-xs font-semibold text-navy-950">
                                    {doc.original_filename}
                                  </p>
                                </div>
                                <p className="tabular-nums mt-0.5 text-[11px] text-emerald-800">
                                  {formatBytes(doc.size_bytes)} · Uploaded & validated
                                </p>
                              </div>
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => inputRefs.current[zone.docType]?.click()}
                                className="inline-flex min-h-[32px] shrink-0 items-center gap-1 rounded-full border border-emerald-300 bg-white px-3 py-1 text-[11px] font-medium text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
                              >
                                <RefreshCw className="h-3 w-3" />
                                Replace
                              </button>
                            </div>
                          ))}
                          <div className="h-1.5 w-full bg-emerald-500" />
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => inputRefs.current[zone.docType]?.click()}
                          className="flex min-h-[72px] w-full items-center justify-center gap-2.5 rounded-xl border border-line-strong bg-white px-4 py-3 text-xs font-medium text-slate-700 transition-colors hover:border-teal-500 hover:bg-teal-50/40 hover:text-teal-800 disabled:opacity-50"
                        >
                          <Upload className="h-4 w-4 text-teal-600" />
                          <span>
                            Drag & drop here or{' '}
                            <span className="font-semibold text-teal-700 underline underline-offset-2">
                              click to browse
                            </span>
                          </span>
                        </button>
                      )}

                      {error && (
                        <div
                          role="alert"
                          className="alert-enter mt-2 flex items-start gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] font-medium text-rose-800"
                        >
                          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-600" />
                          <span>{error}</span>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
                </StaggerItem>
              );
            })}
          </div>

          {missingRequired && (hasAnyStaged || hasAnyUploaded) && (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <p>
                For an accurate APR audit, attach both the{' '}
                <strong>Key Facts Statement (KFS)</strong> and the <strong>Bank Statement</strong>.
                You can still proceed to test extraction with partial documents.
              </p>
            </div>
          )}
          {Boolean(activeCase?.extraction) && hasAnyStaged && (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <p>
                Replacing documents will re-run extraction and overwrite manual field edits. Re-run
                analysis afterward to update findings (which marks prior approvals stale).
              </p>
            </div>
          )}
        </CardBody>

        <CardFooter>
          <p className="max-w-xl text-[11px] leading-relaxed text-slate-500">
            Uploaded PDFs and images are treated strictly as untrusted data. Embedded instructions
            inside user documents are ignored for prompt-injection defense.
          </p>
          <Button
            variant="primary"
            size="lg"
            pill
            loading={busy && uploadStage !== 'idle'}
            disabled={busy || (!hasAnyStaged && !hasAnyUploaded)}
            onClick={() => void handleUploadAndProceed()}
            rightIcon={<ArrowRight className="h-4 w-4" />}
          >
            {hasAnyStaged ? 'Upload & Extract Documents' : 'Extract Uploaded Documents'}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
