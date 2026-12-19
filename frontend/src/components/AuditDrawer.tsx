import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  FileText,
  Link2,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import type { CaseDetailResponse, HealthResponse, SourceRef } from '../types/api';
import { docTypeLabel, formatDateTime, shortHash, verifyChainLinkage } from '../utils/format';
import { Badge } from './Badge';
import { Drawer } from './ui/Drawer';

interface AuditDrawerProps {
  open: boolean;
  activeCase: CaseDetailResponse | null;
  health?: HealthResponse | null;
  onClose: () => void;
}

type AuditTab = 'events' | 'traces' | 'sources';

export function AuditDrawer({ open, activeCase, health, onClose }: AuditDrawerProps) {
  const [tab, setTab] = useState<AuditTab>('events');
  const [auditVerify, setAuditVerify] = useState<
    | { status: 'idle' }
    | { status: 'loading' }
    | { status: 'verified' }
    | { status: 'invalid'; error: string | null }
    | { status: 'error' }
  >({ status: 'idle' });

  const caseId = activeCase?.case_id ?? null;
  const eventCount = activeCase?.audit_events.length ?? 0;

  useEffect(() => {
    if (!open || !caseId) {
      setAuditVerify({ status: 'idle' });
      return;
    }
    let cancelled = false;
    setAuditVerify({ status: 'loading' });
    api
      .getAudit(caseId)
      .then((res) => {
        if (cancelled) return;
        if (res.chain_valid) {
          setAuditVerify({ status: 'verified' });
        } else {
          setAuditVerify({ status: 'invalid', error: res.error });
        }
      })
      .catch(() => {
        if (cancelled) return;
        setAuditVerify({ status: 'error' });
      });
    return () => {
      cancelled = true;
    };
  }, [open, caseId, eventCount]);

  const sourceRefs = useMemo<Array<{ ref: SourceRef; label: string }>>(() => {
    if (!activeCase) return [];
    const items: Array<{ ref: SourceRef; label: string }> = [];
    const ext = activeCase.extraction;
    if (ext) {
      ext.kfs.source_refs.forEach((r) => items.push({ ref: r, label: 'KFS Document' }));
      ext.kfs.upfront_fees.forEach((f) => {
        if (f.source_ref) items.push({ ref: f.source_ref, label: `KFS Fee: ${f.label}` });
      });
      ext.statement.source_refs.forEach((r) => items.push({ ref: r, label: 'Bank Statement' }));
      ext.statement.transactions.forEach((t) => {
        if (t.source_ref) items.push({ ref: t.source_ref, label: `Debit: ${t.description}` });
      });
      ext.screenshot.source_refs.forEach((r) => items.push({ ref: r, label: 'App Screenshot' }));
      ext.screenshot.claims.forEach((c) => {
        if (c.source_ref) items.push({ ref: c.source_ref, label: `Claim: ${c.claim_text}` });
      });
    }
    activeCase.findings.forEach((f) => {
      f.source_refs.forEach((r) => items.push({ ref: r, label: `${f.rule_id}: ${f.title}` }));
    });
    return items;
  }, [activeCase]);

  const events = activeCase
    ? [...activeCase.audit_events].sort((a, b) => a.sequence_no - b.sequence_no)
    : [];
  const traces = activeCase?.tool_call_traces ?? [];
  const chainCheck = verifyChainLinkage(events);

  return (
    <Drawer
      open={open && Boolean(activeCase)}
      onClose={onClose}
      title="Audit Trail & Provenance Log"
      subtitle={activeCase ? `${activeCase.case_id} · mode: ${activeCase.mode}` : undefined}
      icon={<ShieldCheck className="h-4 w-4 text-teal-400" />}
      maxWidthClass="max-w-xl"
      ariaLabel="audit trail and tool call trace"
    >
      {activeCase && (
        <>
          {/* Chain integrity & runtime summary */}
          <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs">
                {auditVerify.status === 'verified' ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : auditVerify.status === 'invalid' ? (
                  <AlertTriangle className="h-4 w-4 text-rose-600" />
                ) : auditVerify.status === 'error' ? (
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                ) : (
                  <ShieldCheck className="h-4 w-4 text-slate-500" />
                )}
                <span
                  className={
                    auditVerify.status === 'verified'
                      ? 'font-semibold text-emerald-800'
                      : auditVerify.status === 'invalid'
                        ? 'font-semibold text-rose-800'
                        : auditVerify.status === 'error'
                          ? 'font-semibold text-amber-800'
                          : 'font-semibold text-slate-700'
                  }
                >
                  {auditVerify.status === 'verified'
                    ? 'Hash chain verified by server'
                    : auditVerify.status === 'invalid'
                      ? 'Chain Integrity Alert'
                      : auditVerify.status === 'error'
                        ? 'Linkage check only: hashes not verified in this view'
                        : 'Verifying...'}
                </span>
              </div>
              {auditVerify.status === 'verified' ? (
                <Badge variant="emerald">
                  <Link2 className="h-3 w-3" />
                  SHA-256
                </Badge>
              ) : auditVerify.status === 'invalid' ? (
                <Badge variant="rose">
                  <Link2 className="h-3 w-3" />
                  Invalid
                </Badge>
              ) : auditVerify.status === 'error' ? (
                <Badge variant="amber">
                  <Link2 className="h-3 w-3" />
                  Linkage only
                </Badge>
              ) : null}
            </div>
            <p className="mt-1 text-[11px] text-slate-600">
              {auditVerify.status === 'verified'
                ? `Server verified SHA-256 hash chain across ${events.length} event${events.length === 1 ? '' : 's'}.`
                : auditVerify.status === 'invalid'
                  ? auditVerify.error || 'Server detected an audit hash-chain mismatch.'
                  : auditVerify.status === 'error'
                    ? chainCheck.reason
                    : 'Requesting server audit chain verification…'}
            </p>
            {health && (
              <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 font-mono text-[10px] text-slate-500">
                <span>storage: {health.storage_mode}</span>
                <span>gemini: {health.gemini_configured ? 'configured' : 'fallback'}</span>
                <span>env: {health.app_env}</span>
              </div>
            )}
          </div>

          {/* Drawer Tabs */}
          <div className="flex border-b border-slate-200 bg-white px-5">
            {(
              [
                { id: 'events', label: `Audit Events (${events.length})` },
                { id: 'traces', label: `Tool Traces (${traces.length})` },
                { id: 'sources', label: `Sources (${sourceRefs.length})` },
              ] as const
            ).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`border-b-2 px-3 py-3 text-xs font-medium transition-colors ${
                  tab === item.id
                    ? 'border-teal-600 text-navy-950'
                    : 'border-transparent text-slate-500 hover:text-navy-900'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div key={tab} className="tab-panel-enter flex-1 overflow-y-auto bg-surface-canvas p-5">
            {tab === 'events' ? (
              events.length === 0 ? (
                <p className="text-xs text-slate-500">No audit events recorded yet.</p>
              ) : (
                <ol className="space-y-3">
                  {events.map((ev) => (
                    <li
                      key={ev.event_id}
                      className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-card"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="tabular-nums rounded border border-teal-200 bg-teal-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-teal-800">
                            #{ev.sequence_no}
                          </span>
                          <span className="font-mono text-[11px] font-semibold text-navy-950">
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
                      <p className="mt-2 text-xs leading-relaxed text-slate-700">{ev.summary}</p>
                      <div className="mt-2.5 grid grid-cols-1 gap-1 border-t border-slate-100 pt-2 font-mono text-[10px] text-slate-500 sm:grid-cols-2">
                        <div className="tabular-nums">{formatDateTime(ev.timestamp)}</div>
                        <div className="sm:text-right">
                          hash: <span className="text-slate-700">{shortHash(ev.event_hash, 12)}</span>
                          {' · '}prev:{' '}
                          <span className="text-slate-700">{shortHash(ev.prev_hash, 8)}</span>
                        </div>
                      </div>
                    </li>
                  ))}
                </ol>
              )
            ) : tab === 'traces' ? (
              traces.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No `compute_apr` tool call traces yet. Run Financial Analysis to inspect tool
                  calls.
                </p>
              ) : (
                <div className="space-y-4">
                  {traces.map((tr) => (
                    <div
                      key={tr.trace_id}
                      className="rounded-xl border border-slate-200 bg-white p-4 shadow-card"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <Cpu className="h-3.5 w-3.5 text-teal-600" />
                          <span className="font-mono text-xs font-semibold text-navy-950">
                            {tr.tool_name}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant={tr.status === 'ok' ? 'emerald' : 'rose'}>
                            {tr.status}
                          </Badge>
                          <span className="tabular-nums font-mono text-[10px] text-slate-500">
                            {tr.duration_ms} ms
                          </span>
                        </div>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[10px] text-slate-500">
                        <span>model: {tr.model_id}</span>
                        <span className="break-all">call_id: {tr.call_id}</span>
                      </div>
                      <div className="mt-3 space-y-2.5">
                        <div>
                          <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                            Arguments
                          </div>
                          <pre className="max-h-36 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5 font-mono text-[11px] text-slate-800">
                            {JSON.stringify(tr.args_json, null, 2)}
                          </pre>
                        </div>
                        <div>
                          <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                            Python Engine Result
                          </div>
                          <pre className="max-h-44 overflow-auto rounded-lg border border-navy-800 bg-navy-950 p-2.5 font-mono text-[11px] text-teal-300">
                            {JSON.stringify(tr.result_json, null, 2)}
                          </pre>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : sourceRefs.length === 0 ? (
              <p className="text-xs text-slate-500">
                No SourceRef citations extracted yet. Upload and extract documents first.
              </p>
            ) : (
              <ul className="space-y-2.5">
                {sourceRefs.map((item, idx) => (
                  <li
                    key={`${item.ref.document_id}-${idx}`}
                    className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-card"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-1.5">
                        <FileText className="h-3.5 w-3.5 shrink-0 text-sky-600" />
                        <span className="truncate text-xs font-semibold text-navy-950">
                          {item.label}
                        </span>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <Badge variant="sky">{docTypeLabel(item.ref.doc_type)}</Badge>
                        {item.ref.page !== null && item.ref.page !== undefined && (
                          <Badge variant="slate" className="tabular-nums">
                            p.{item.ref.page}
                          </Badge>
                        )}
                      </div>
                    </div>
                    {item.ref.quote && (
                      <p className="mt-2 line-clamp-2 border-l-2 border-teal-500 pl-2.5 text-[11px] italic text-slate-600">
                        “{item.ref.quote}”
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </Drawer>
  );
}
