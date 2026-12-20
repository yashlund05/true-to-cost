import { useEffect } from 'react';
import { motion, AnimatePresence, useReducedMotion } from 'motion/react';
import { CheckCircle2, FileText, Hash, ShieldCheck, Terminal, X } from 'lucide-react';
import type { LoanCasePreset, SourceRefDetail } from '../data/loanCases';
import { springGentle } from '../lib/motion';

interface EvidenceDrawerProps {
  sourceRef: SourceRefDetail | null;
  onClose: () => void;
}

export function EvidenceDrawer({ sourceRef, onClose }: EvidenceDrawerProps) {
  const prefersReduced = useReducedMotion();

  useEffect(() => {
    if (!sourceRef) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [sourceRef, onClose]);

  return (
    <AnimatePresence>
      {sourceRef && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#121211]/45"
          />
          <motion.aside
            role="dialog"
            aria-label="Evidence Provenance Drawer"
            data-lenis-prevent
            initial={prefersReduced ? false : { x: '100%' }}
            animate={{ x: 0 }}
            exit={prefersReduced ? undefined : { x: '100%' }}
            transition={springGentle}
            className="relative z-10 flex h-full w-full max-w-md flex-col overflow-y-auto border-l border-[#CCC9C0] bg-[#EAE9E4] p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between border-b border-[#CCC9C0] pb-4">
              <div>
                <div className="font-mono text-[11px] uppercase tracking-wider text-[#6E1423]">
                  SourceRef Provenance
                </div>
                <h3 className="font-display mt-1 text-lg font-semibold text-[#121211]">
                  {sourceRef.filename}
                </h3>
              </div>
              <button
                type="button"
                aria-label="Close evidence drawer"
                onClick={onClose}
                className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-1.5 text-[#4F4E4A] hover:text-[#121211] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6E1423]"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>

            <div className="mt-5 space-y-5">
              <div className="grid grid-cols-3 gap-2 font-mono text-xs">
                <div className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-3">
                  <div className="text-[10px] text-[#706E68]">DOC TYPE</div>
                  <div className="mt-1 text-[#121211]">{sourceRef.docType}</div>
                </div>
                <div className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-3">
                  <div className="text-[10px] text-[#706E68]">PAGE</div>
                  <div className="mt-1 tabular-nums text-[#121211]">p.{sourceRef.page}</div>
                </div>
                <div className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-3">
                  <div className="text-[10px] text-[#706E68]">CONFIDENCE</div>
                  <div className="mt-1 tabular-nums font-semibold text-[#6E1423]">
                    {(sourceRef.confidence * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              <div>
                <div className="font-mono text-[11px] uppercase tracking-wider text-[#4F4E4A]">
                  Verbatim Extracted Quote
                </div>
                <blockquote className="mt-2 rounded-md border border-[#B5B1A6] bg-[#FAF9F6] p-4 font-mono text-xs leading-relaxed text-[#121211]">
                  &ldquo;{sourceRef.quote}&rdquo;
                </blockquote>
              </div>

              <div>
                <div className="flex items-center justify-between font-mono text-[11px] text-[#4F4E4A]">
                  <span>NORMALIZED BBOX [ymin, xmin, ymax, xmax]</span>
                  <span className="text-[#6E1423]">[{sourceRef.bbox.join(', ')}]</span>
                </div>
                <div className="relative mt-2 h-48 w-full overflow-hidden rounded-md border border-[#CCC9C0] bg-[#FAF9F6]">
                  <div className="absolute inset-0 bg-architectural-grid opacity-50" />
                  <div className="flex items-center gap-1.5 p-3 font-mono text-[10px] text-[#706E68]">
                    <FileText className="h-3.5 w-3.5" strokeWidth={1.75} />
                    <span>
                      {sourceRef.filename} · Page {sourceRef.page}
                    </span>
                  </div>
                  <div
                    className="absolute rounded border-2 border-[#6E1423] bg-[#6E1423]/15"
                    style={{
                      top: `${sourceRef.bbox[0] / 10}%`,
                      left: `${sourceRef.bbox[1] / 10}%`,
                      height: `${Math.max(12, (sourceRef.bbox[2] - sourceRef.bbox[0]) / 10)}%`,
                      width: `${Math.max(20, (sourceRef.bbox[3] - sourceRef.bbox[1]) / 10)}%`,
                    }}
                  />
                </div>
              </div>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}

interface AuditDrawerProps {
  open: boolean;
  activeCase: LoanCasePreset;
  onClose: () => void;
}

export function AuditDrawer({ open, activeCase, onClose }: AuditDrawerProps) {
  const prefersReduced = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#121211]/45"
          />
          <motion.aside
            role="dialog"
            aria-label="Hash-Chained Audit Trail Drawer"
            data-lenis-prevent
            initial={prefersReduced ? false : { x: '100%' }}
            animate={{ x: 0 }}
            exit={prefersReduced ? undefined : { x: '100%' }}
            transition={springGentle}
            className="relative z-10 flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-[#CCC9C0] bg-[#EAE9E4] p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between border-b border-[#CCC9C0] pb-4">
              <div>
                <div className="flex items-center gap-2 font-mono text-[11px] font-medium text-[#6E1423]">
                  <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} />
                  <span>SHA-256 CHAIN INTEGRITY · VERIFIED</span>
                </div>
                <h3 className="font-display mt-1 text-lg font-semibold text-[#121211]">
                  Audit Trail · {activeCase.caseId}
                </h3>
              </div>
              <button
                type="button"
                aria-label="Close audit drawer"
                onClick={onClose}
                className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-1.5 text-[#4F4E4A] hover:text-[#121211] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6E1423]"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>

            <div className="mt-5 space-y-6">
              <div className="rounded-lg border border-[#CCC9C0] bg-[#FAF9F6] p-4">
                <div className="flex items-center justify-between font-mono text-[11px]">
                  <span className="flex items-center gap-1.5 font-medium text-[#6E1423]">
                    <Terminal className="h-3.5 w-3.5" strokeWidth={1.75} />
                    ToolCallTrace · {activeCase.toolTrace.tool}
                  </span>
                  <span className="text-[#4F4E4A]">{activeCase.toolTrace.durationMs}ms</span>
                </div>
                <pre className="mt-3 overflow-x-auto rounded border border-[#CCC9C0] bg-[#EAE9E4] p-3 font-mono text-[11px] leading-relaxed text-[#121211]">
                  {JSON.stringify(activeCase.toolTrace, null, 2)}
                </pre>
              </div>

              <div>
                <div className="mb-3 font-mono text-[11px] uppercase tracking-wider text-[#4F4E4A]">
                  Append-Only AuditEvent Timeline ({activeCase.auditEvents.length} events)
                </div>
                <div className="space-y-3">
                  {activeCase.auditEvents.map((ev) => (
                    <div
                      key={ev.seq}
                      className="rounded-md border border-[#CCC9C0] bg-[#FAF9F6] p-3.5 font-mono text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 font-medium text-[#6E1423]">
                          <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.75} />#
                          {ev.seq} · {ev.actor}
                        </span>
                        <span className="text-[10px] text-[#706E68]">{ev.timestamp}</span>
                      </div>
                      <div className="mt-1.5 text-[#121211]">{ev.action}</div>
                      <div className="mt-2 flex items-center gap-2 text-[10px] text-[#706E68]">
                        <Hash className="h-3 w-3" strokeWidth={1.75} />
                        <span>
                          hash: {ev.hash} ← prev: {ev.prevHash}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
