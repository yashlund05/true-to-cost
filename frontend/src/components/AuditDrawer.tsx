import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Link2,
  ShieldCheck,
  X,
} from 'lucide-react';
import type { CaseDetailResponse } from '../types/api';
import { formatDateTime, shortHash, verifyChainLinkage } from '../utils/format';
import { Badge } from './Badge';

interface AuditDrawerProps {
  open: boolean;
  activeCase: CaseDetailResponse | null;
  onClose: () => void;
}

export function AuditDrawer({ open, activeCase, onClose }: AuditDrawerProps) {
  const [tab, setTab] = useState<'events' | 'traces'>('events');

  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open || !activeCase) return null;

  const events = [...activeCase.audit_events].sort((a, b) => a.sequence_no - b.sequence_no);
  const traces = activeCase.tool_call_traces;
  const chainCheck = verifyChainLinkage(events);

  return (
    <div
      className="no-print fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-[1px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Audit trail and tool call trace"
    >
      <div
        className="flex h-full w-full max-w-xl flex-col border-l border-[#1E2D45] bg-[#101A2E]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-[#1E2D45] px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#14B8A6]" />
              <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-[#F1F5F9]">
                Audit Trail & Provenance Log
              </h2>
            </div>
            <p className="mt-0.5 font-mono text-[11px] text-[#94A3B8]">
              {activeCase.case_id} · mode: {activeCase.mode}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close audit drawer"
            className="rounded-md border border-transparent p-1 text-[#94A3B8] hover:border-[#1E2D45] hover:bg-[#15223B] hover:text-[#F1F5F9]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="border-b border-[#1E2D45] bg-[#0B1220] px-5 py-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs">
              {chainCheck.valid ? (
                <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-[#F43F5E]" />
              )}
              <span
                className={
                  chainCheck.valid ? 'font-medium text-[#34D399]' : 'font-medium text-[#FB7185]'
                }
              >
                {chainCheck.valid ? 'Hash Chain Verified' : 'Chain Integrity Alert'}
              </span>
            </div>
            <Badge variant={chainCheck.valid ? 'emerald' : 'rose'}>
              <Link2 className="h-3 w-3" />
              SHA-256
            </Badge>
          </div>
          <p className="mt-1 text-[11px] text-[#94A3B8]">{chainCheck.reason}</p>
        </div>

        <div className="flex border-b border-[#1E2D45] px-5">
          <button
            type="button"
            onClick={() => setTab('events')}
            className={`border-b-2 px-3 py-2.5 text-xs font-medium transition-colors ${
              tab === 'events'
                ? 'border-[#14B8A6] text-[#F1F5F9]'
                : 'border-transparent text-[#94A3B8] hover:text-[#E2E8F0]'
            }`}
          >
            Audit Events ({events.length})
          </button>
          <button
            type="button"
            onClick={() => setTab('traces')}
            className={`border-b-2 px-3 py-2.5 text-xs font-medium transition-colors ${
              tab === 'traces'
                ? 'border-[#14B8A6] text-[#F1F5F9]'
                : 'border-transparent text-[#94A3B8] hover:text-[#E2E8F0]'
            }`}
          >
            Tool Call Traces ({traces.length})
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {tab === 'events' ? (
            events.length === 0 ? (
              <p className="text-xs text-[#64748B]">No audit events recorded yet.</p>
            ) : (
              <ol className="space-y-3">
                {events.map((ev) => (
                  <li
                    key={ev.event_id}
                    className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="tabular-nums rounded border border-[#1E2D45] bg-[#101A2E] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#14B8A6]">
                          #{ev.sequence_no}
                        </span>
                        <span className="font-mono text-[11px] font-medium text-[#F1F5F9]">
                          {ev.event_type}
                        </span>
                      </div>
                      <Badge
                        variant={
                          ev.event_type.includes('403') || ev.event_type.includes('BLOCKED')
                            ? 'rose'
                            : ev.actor_type === 'borrower'
                              ? 'teal'
                              : ev.actor_type === 'python_engine'
                                ? 'emerald'
                                : 'slate'
                        }
                      >
                        {ev.actor_type}
                      </Badge>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-[#CBD5E1]">
                      {ev.summary}
                    </p>
                    <div className="mt-2.5 grid grid-cols-1 gap-1 border-t border-[#1E2D45] pt-2 font-mono text-[10px] text-[#64748B] sm:grid-cols-2">
                      <div className="tabular-nums">{formatDateTime(ev.timestamp)}</div>
                      <div className="sm:text-right">
                        hash: <span className="text-[#94A3B8]">{shortHash(ev.event_hash, 12)}</span>
                        {' · '}prev:{' '}
                        <span className="text-[#94A3B8]">{shortHash(ev.prev_hash, 8)}</span>
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            )
          ) : traces.length === 0 ? (
            <p className="text-xs text-[#64748B]">
              No `compute_apr` tool call traces yet. Run analysis on Step 2/3.
            </p>
          ) : (
            <div className="space-y-4">
              {traces.map((tr) => (
                <div
                  key={tr.trace_id}
                  className="rounded-lg border border-[#1E2D45] bg-[#0B1220] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Cpu className="h-3.5 w-3.5 text-[#14B8A6]" />
                      <span className="font-mono text-xs font-semibold text-[#F1F5F9]">
                        {tr.tool_name}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={tr.status === 'ok' ? 'emerald' : 'rose'}>
                        {tr.status}
                      </Badge>
                      <span className="tabular-nums font-mono text-[10px] text-[#94A3B8]">
                        {tr.duration_ms} ms
                      </span>
                    </div>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[10px] text-[#64748B]">
                    <span>model: {tr.model_id}</span>
                    <span>call_id: {tr.call_id}</span>
                  </div>
                  <div className="mt-3 space-y-2">
                    <div>
                      <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-[#64748B]">
                        Arguments
                      </div>
                      <pre className="max-h-36 overflow-auto rounded border border-[#1E2D45] bg-[#101A2E] p-2.5 font-mono text-[11px] text-[#CBD5E1]">
                        {JSON.stringify(tr.args_json, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-[#64748B]">
                        Python Engine Result
                      </div>
                      <pre className="max-h-44 overflow-auto rounded border border-[#1E2D45] bg-[#101A2E] p-2.5 font-mono text-[11px] text-[#2DD4BF]">
                        {JSON.stringify(tr.result_json, null, 2)}
                      </pre>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
