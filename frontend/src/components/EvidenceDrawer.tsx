import { FileText, MapPin, Quote } from 'lucide-react';
import type { DocumentRecord, SourceRef } from '../types/api';
import { docTypeLabel, formatBytes } from '../utils/format';
import { Badge } from './Badge';
import { Drawer } from './ui/Drawer';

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
  const doc = sourceRef
    ? documents.find((d) => d.document_id === sourceRef.document_id)
    : undefined;
  const confidencePct =
    sourceRef && sourceRef.confidence !== null && sourceRef.confidence !== undefined
      ? Math.round(sourceRef.confidence * 100)
      : null;

  return (
    <Drawer
      open={Boolean(sourceRef)}
      onClose={onClose}
      title="Evidence SourceRef"
      subtitle={contextLabel}
      icon={<FileText className="h-4 w-4 text-teal-400" />}
      maxWidthClass="max-w-md"
      ariaLabel="source evidence inspector"
    >
      {sourceRef && (
        <div className="flex-1 space-y-4 overflow-y-auto bg-surface-canvas p-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card">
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
                <dt className="text-slate-500">Document ID</dt>
                <dd className="truncate font-mono text-navy-950">{sourceRef.document_id}</dd>
              </div>
              {doc && (
                <>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-500">Filename</dt>
                    <dd className="truncate font-medium text-navy-950">
                      {doc.original_filename}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-500">File Size</dt>
                    <dd className="tabular-nums text-navy-950">{formatBytes(doc.size_bytes)}</dd>
                  </div>
                </>
              )}
            </dl>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-navy-900">
              <Quote className="h-3.5 w-3.5 text-teal-600" />
              <span>Verbatim Quotation</span>
            </div>
            {sourceRef.quote ? (
              <blockquote className="rounded-r-lg border-l-2 border-teal-600 bg-teal-50/50 py-2.5 pl-3 pr-2 text-[13px] leading-relaxed text-navy-950">
                “{sourceRef.quote}”
              </blockquote>
            ) : (
              <p className="text-xs text-slate-500">
                No verbatim quote recorded for this reference.
              </p>
            )}
          </div>

          {confidencePct !== null && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-medium text-slate-600">Extraction Confidence</span>
                <span className="tabular-nums font-semibold text-navy-950">{confidencePct}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full rounded-full ${
                    confidencePct >= 80
                      ? 'bg-emerald-500'
                      : confidencePct >= 60
                        ? 'bg-amber-500'
                        : 'bg-rose-500'
                  }`}
                  style={{ width: `${Math.min(100, Math.max(0, confidencePct))}%` }}
                />
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-navy-900">
              <MapPin className="h-3.5 w-3.5 text-slate-500" />
              <span>Bounding Box Metadata (Normalized 0–1)</span>
            </div>
            {sourceRef.bbox && sourceRef.bbox.length === 4 ? (
              <div className="grid grid-cols-4 gap-2 text-center font-mono text-[11px]">
                {(['ymin', 'xmin', 'ymax', 'xmax'] as const).map((label, idx) => (
                  <div
                    key={label}
                    className="rounded-lg border border-slate-200 bg-slate-50 py-2"
                  >
                    <div className="text-[10px] text-slate-500">{label}</div>
                    <div className="tabular-nums font-semibold text-navy-950">
                      {sourceRef.bbox?.[idx]?.toFixed(3)}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                Bounding box not provided by extractor (never fabricated).
              </p>
            )}
          </div>
        </div>
      )}
    </Drawer>
  );
}
