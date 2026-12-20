"""Phase 6A borrower approval service, hash-chained audit & single gate path.

Principle: Gemini reads. Code calculates. You approve.
- Reuses ``app.audit.AuditLogger`` and ``app.audit.verify_audit_chain`` directly.
- Every decision appends a SHA-256 hash-chained ``AuditEvent`` whose hash covers
  ``prev_hash``, ``timestamp``, ``finding_id``, ``decision``, ``note_hash``, and
  ``analysis_hash``.
- Notes are masked with ``mask_text`` before persistence.
- Latest decision per ``finding_id`` wins; re-approving and rejecting are both
  allowed and both audited.
- ``get_approved_findings(case)`` is the SINGLE gate code path used by both the
  draft route and the drafter.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Sequence
from typing import Any, Literal

from .audit import AuditLogger, verify_audit_chain
from .mask import mask_text
from .schemas import (
    Analysis,
    AuditEvent,
    CaseRecord,
    Finding,
    FindingLifecycle,
)
from .store import CaseStore

APPROVAL_DECISION_EVENT = "FINDING_APPROVAL_DECISION"
MAX_NOTE_LENGTH = 500
VALID_DECISIONS = frozenset({"approve", "reject"})

_LOCKS_GUARD = threading.Lock()
_CASE_LOCKS: dict[str, threading.RLock] = {}


def get_case_lock(case_id: str) -> threading.RLock:
    """Return the per-case re-entrant lock used to serialize approvals and gate reads."""
    with _LOCKS_GUARD:
        lock = _CASE_LOCKS.get(case_id)
        if lock is None:
            lock = threading.RLock()
            _CASE_LOCKS[case_id] = lock
        return lock


class ApprovalGateException(Exception):
    """Structured HTTP error raised by ``record_approval`` and ``get_approved_findings``."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _active_findings_for(case: CaseRecord, analysis: Analysis) -> list[Finding]:
    """Return active, non-stale findings belonging to ``analysis.analysis_version``."""
    return [
        f
        for f in case.findings
        if f.analysis_version == analysis.analysis_version
        and not f.stale
        and f.lifecycle_status == FindingLifecycle.ACTIVE
    ]


def compute_analysis_hash(analysis: Analysis, findings: Sequence[Finding]) -> str:
    """Compute a canonical SHA-256 hash covering the stored analysis and active findings."""
    payload: dict[str, Any] = {
        "analysis_version": analysis.analysis_version,
        "extraction_version": analysis.extraction_version,
        "disclosed_apr_pct": analysis.disclosed_apr_pct,
        "disclosed_apr_nominal_pct": analysis.disclosed_apr_nominal_pct,
        "apr_nominal_pct": analysis.apr_nominal_pct,
        "net_disbursed_inr": analysis.net_disbursed_inr,
        "total_undisclosed_charges_inr": analysis.total_undisclosed_charges_inr,
        "cash_flows_inr": list(analysis.cash_flows_inr),
        "findings": sorted(
            [
                {
                    "finding_id": f.finding_id,
                    "rule_id": f.rule_id,
                    "amount_impact_inr": f.amount_impact_inr,
                    "title": f.title,
                    "severity": f.severity.value,
                }
                for f in findings
            ],
            key=lambda item: item["finding_id"],
        ),
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def record_approval(
    store: CaseStore,
    audit_logger: AuditLogger,
    case_id: str,
    *,
    finding_id: str,
    decision: Literal["approve", "reject"],
    note: str | None = None,
    actor_id: str = "borrower",
) -> AuditEvent:
    """Validate and append a hash-chained approval/rejection decision for one finding."""
    if decision not in VALID_DECISIONS:
        raise ApprovalGateException(
            422,
            "INVALID_DECISION",
            "Decision must be 'approve' or 'reject'.",
        )
    if note is not None and len(note) > MAX_NOTE_LENGTH:
        raise ApprovalGateException(
            422,
            "NOTE_TOO_LONG",
            f"Note must be at most {MAX_NOTE_LENGTH} characters.",
        )

    with get_case_lock(case_id):
        case = store.get_case(case_id)
        if case is None:
            raise ApprovalGateException(404, "CASE_NOT_FOUND", "Case not found.")

        analysis = case.latest_analysis
        if analysis is None:
            raise ApprovalGateException(
                409,
                "NO_ANALYSIS",
                "Run analysis before recording approvals.",
            )

        active = _active_findings_for(case, analysis)
        target = next((f for f in active if f.finding_id == finding_id), None)
        if target is None:
            raise ApprovalGateException(
                422,
                "UNKNOWN_FINDING_ID",
                f"Finding '{finding_id}' does not exist in the current analysis.",
            )

        masked_note = mask_text(note.strip()) if note and note.strip() else ""
        note_hash = hashlib.sha256(masked_note.encode()).hexdigest()
        analysis_hash = compute_analysis_hash(analysis, active)

        event = audit_logger.log_event(
            case_id=case_id,
            event_type=APPROVAL_DECISION_EVENT,
            actor_id=mask_text(actor_id),
            actor_type="borrower",
            summary=f"Finding {finding_id} marked '{decision}' by borrower.",
            metadata={
                "finding_id": finding_id,
                "decision": decision,
                "note_hash": note_hash,
                "note": masked_note,
                "analysis_hash": analysis_hash,
                "analysis_version": analysis.analysis_version,
            },
        )

        # Re-read case (in case store copies objects) and persist latest boolean flag.
        latest_case = store.get_case(case_id) or case
        for f in latest_case.findings:
            if (
                f.finding_id == finding_id
                and f.analysis_version == analysis.analysis_version
                and not f.stale
                and f.lifecycle_status == FindingLifecycle.ACTIVE
            ):
                f.approved = decision == "approve"
        store.save_case(latest_case)
        return event


def get_approved_findings(case: CaseRecord) -> list[Finding]:
    """Single authoritative gate code path used by both routes and drafter.

    Raises:
        ApprovalGateException(409, "NO_ANALYSIS"): when case has no stored analysis.
        ApprovalGateException(409, "ANALYSIS_CHANGED"): when any active approval
            references a different ``analysis_hash`` than the current stored analysis.
        ApprovalGateException(403, "APPROVAL_REQUIRED"): when zero findings are
            currently approved (including approve-then-reject).
    """
    with get_case_lock(case.case_id):
        analysis = case.latest_analysis
        if analysis is None:
            raise ApprovalGateException(
                409,
                "NO_ANALYSIS",
                "Run analysis before drafting letters.",
            )

        active = _active_findings_for(case, analysis)
        active_by_id = {f.finding_id: f for f in active}
        current_hash = compute_analysis_hash(analysis, active)

        # Replay decision events in chronological order; latest decision per finding wins.
        latest_decision_by_id: dict[str, dict[str, Any]] = {}
        for event in case.audit_events:
            if event.event_type != APPROVAL_DECISION_EVENT:
                continue
            meta = event.metadata or {}
            fid = str(meta.get("finding_id") or "").strip()
            decision = str(meta.get("decision") or "").strip().lower()
            if not fid or decision not in VALID_DECISIONS:
                continue
            latest_decision_by_id[fid] = {
                "decision": decision,
                "analysis_hash": str(meta.get("analysis_hash") or ""),
            }

        approved_ids: list[str] = []
        for fid, info in latest_decision_by_id.items():
            if info["decision"] != "approve":
                continue
            if info["analysis_hash"] != current_hash:
                raise ApprovalGateException(
                    409,
                    "ANALYSIS_CHANGED",
                    "Stored analysis changed after approval; please re-review and re-approve findings.",
                )
            if fid in active_by_id:
                approved_ids.append(fid)

        if not approved_ids:
            raise ApprovalGateException(
                403,
                "APPROVAL_REQUIRED",
                "At least one finding must be approved before generating a draft.",
            )

        approved_set = set(approved_ids)
        return [f for f in active if f.finding_id in approved_set]


def verify_chain(events: list[AuditEvent]) -> tuple[bool, str | None]:
    """Verify monotonic sequence numbers, prev_hash links, and SHA-256 digests."""
    return verify_audit_chain(events)
