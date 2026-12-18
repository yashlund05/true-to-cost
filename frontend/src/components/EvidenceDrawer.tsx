import { useEffect } from 'react';
import { FileText, MapPin, Quote, X } from 'lucide-react';
import type { DocumentRecord, SourceRef } from '../types/api';
import { docTypeLabel, formatBytes } from '../utils/format';
import { Badge } from './Badge';

interface EvidenceDrawerProps {
  sourceRef: SourceRef | null;
  documents: DocumentRecord[];
  contextLabel?: string;
  onClose: () => void;
}

export function EvidenceDrawer({
  sourceRef,
  documents,
  contextLabel,
  onClose,
}: EvidenceDrawerProps) {
  useEffect(() => {
    if (!sourceRef) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [sourceRef, onClose]);

  if (!sourceRef) return null;

  const doc = documents.find((d) => d.document_id === sourceRef.document_id);
  const confidencePct =
    sourceRef.confidence !== null && sourceRef.confidence !== undefined
      ? Math.round(sourceRef.confidence * 100)
      : null;

  return (
    <div
      className="no-print fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-[1px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Source evidence inspector"
    >
      <div
        className="flex h-full w-full max-w-md flex-col border-l border-[#1E2D45] bg-[#101A2E]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-[#1E2D45] px-5 py-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-[#38BDF8]" />
              <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
                Evidence SourceRef
              </h2>
            </div>
            {contextLabel && (
              <p className="mt-1 truncate text-xs text-[#94A3B8]">{contextLabel}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close evidence drawer"
            className="rounded-md border border-transparent p-1 text-[#94A3B8] hover:border-[#1E2D45] hover:bg-[#15223B] hover:text-[#F1F5F9]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <div className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Badge variant="sky">{docTypeLabel(sourceRef.doc_type)}</Badge>
              {sourceRef.page !== null && sourceRef.page !== undefined ? (
                <Badge variant="slate" className="tabular-nums">
                  Page {sourceRef.page}
                </Badge>
              ) : (
                <Badge variant="slate">Page not specified</Badge>
              )}
            </div>

            <dl className="mt-4 space-y-2.5 text-xs">
              <div className="flex justify-between gap-4">
                <dt className="text-[#64748B]">Document ID</dt>
                <dd className="truncate font-mono text-[#E2E8F0]">
                  {sourceRef.document_id}
                </dd>
              </div>
              {doc && (
                <>
                  <div className="flex justify-between gap-4">
                    <dt className="text-[#64748B]">Filename</dt>
                    <dd className="truncate text-[#E2E8F0]">{doc.original_filename}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-[#64748B]">File Size</dt>
                    <dd className="tabular-nums text-[#E2E8F0]">
                      {formatBytes(doc.size_bytes)}
                    </dd>
                  </div>
                </>
              )}
            </dl>
          </div>

          <div className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-[#94A3B8]">
              <Quote className="h-3.5 w-3.5 text-[#14B8A6]" />
              <span>Verbatim Quotation</span>
            </div>
            {sourceRef.quote ? (
              <blockquote className="border-l-2 border-[#14B8A6] pl-3 text-[13px] leading-relaxed text-[#F1F5F9]">
                “{sourceRef.quote}”
              </blockquote>
            ) : (
              <p className="text-xs text-[#64748B]">
                No verbatim quote recorded for this reference.
              </p>
            )}
          </div>

          {confidencePct !== null && (
            <div className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="text-[#94A3B8]">Extraction Confidence</span>
                <span className="tabular-nums font-medium text-[#F1F5F9]">
                  {confidencePct}%
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded bg-[#1E2D45]">
                <div
                  className={`h-full rounded ${
                    confidencePct >= 80
                      ? 'bg-[#10B981]'
                      : confidencePct >= 60
                        ? 'bg-[#F59E0B]'
                        : 'bg-[#F43F5E]'
                  }`}
                  style={{ width: `${Math.min(100, Math.max(0, confidencePct))}%` }}
                />
              </div>
            </div>
          )}

          <div className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-[#94A3B8]">
              <MapPin className="h-3.5 w-3.5 text-[#94A3B8]" />
              <span>Bounding Box Metadata (Normalized 0–1)</span>
            </div>
            {sourceRef.bbox && sourceRef.bbox.length === 4 ? (
              <div className="grid grid-cols-4 gap-2 text-center font-mono text-[11px]">
                {(['ymin', 'xmin', 'ymax', 'xmax'] as const).map((label, idx) => (
                  <div
                    key={label}
                    className="rounded border border-[#1E2D45] bg-[#101A2E] py-1.5"
                  >
                    <div className="text-[10px] text-[#64748B]">{label}</div>
                    <div className="tabular-nums text-[#E2E8F0]">
                      {sourceRef.bbox?.[idx]?.toFixed(3)}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#64748B]">
                Bounding box not provided by extractor (never fabricated).
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
