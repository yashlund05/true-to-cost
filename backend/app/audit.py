"""Append-only SHA-256 hash-chained AuditEvent logger & verifier.

Guarantees:
- Strictly monotonic `sequence_no` per case (1, 2, 3, ...).
- `prev_hash` links to prior event's `event_hash` (genesis = "0" * 64).
- `event_hash = SHA-256(canonical_json(payload_without_event_hash) + prev_hash)`.
- PII/secret redaction applied before persistence.
- Fail-closed behavior: if persisting an AuditEvent fails, raises `AuditWriteError`.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Any, Literal

from app.schemas import GENESIS_PREV_HASH, AuditEvent, utc_now_iso
from app.store import CaseStore


class AuditWriteError(RuntimeError):
    """Raised when mandatory audit event persistence fails (fail-closed)."""


_SENSITIVE_KEY_SUBSTRINGS = (
    "token",
    "secret",
    "password",
    "authorization",
    "cookie",
    "api_key",
    "apikey",
    "pan",
    "aadhaar",
    "email",
    "phone",
    "mobile",
    "account_number",
    "account_no",
    "raw_bytes",
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_LONG_DIGITS_RE = re.compile(r"\b\d{9,18}\b")


def _fallback_redact_str(value: str) -> str:
    value = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
    value = _PAN_RE.sub("[REDACTED_PAN]", value)
    value = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", value)
    value = _LONG_DIGITS_RE.sub(lambda m: f"XXXX{m.group(0)[-4:]}", value)
    return value


def redact_audit_data(data: Any) -> Any:
    """Recursively redact sensitive fields and PII patterns for audit storage."""
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            key_lower = str(k).lower()
            if any(sub in key_lower for sub in _SENSITIVE_KEY_SUBSTRINGS):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_audit_data(v)
        return sanitized
    if isinstance(data, list):
        return [redact_audit_data(item) for item in data]
    if isinstance(data, str):
        return _fallback_redact_str(data)
    return data


def _canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def compute_event_hash(payload_without_hash: dict[str, Any], prev_hash: str) -> str:
    """Compute SHA-256 over canonical JSON payload concatenated with prev_hash."""
    raw = f"{_canonical_json(payload_without_hash)}{prev_hash}".encode()
    return hashlib.sha256(raw).hexdigest()


class AuditLogger:
    """Fail-closed append-only SHA-256 hash-chained audit event writer."""

    def __init__(self, store: CaseStore) -> None:
        self._store = store

    def log_event(
        self,
        case_id: str,
        event_type: str,
        actor_id: str,
        actor_type: Literal["borrower", "system", "python_engine", "gemini"],
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Append a redacted, hash-chained AuditEvent. Raises AuditWriteError on failure."""
        try:
            case = self._store.get_case(case_id)
            if case is None:
                raise AuditWriteError(
                    f"Cannot record audit event; case not found: {case_id}"
                )

            existing = case.audit_events
            if existing:
                last = existing[-1]
                sequence_no = last.sequence_no + 1
                prev_hash = last.event_hash
            else:
                sequence_no = 1
                prev_hash = GENESIS_PREV_HASH

            event_id = f"evt_{uuid.uuid4().hex[:16]}"
            timestamp = utc_now_iso()
            safe_summary = _fallback_redact_str(summary)[:500]
            safe_metadata = redact_audit_data(metadata or {})
            safe_actor = _fallback_redact_str(actor_id)[:120]

            payload_without_hash: dict[str, Any] = {
                "event_id": event_id,
                "case_id": case_id,
                "sequence_no": sequence_no,
                "event_type": event_type,
                "actor_id": safe_actor,
                "actor_type": actor_type,
                "summary": safe_summary,
                "metadata": safe_metadata,
                "prev_hash": prev_hash,
                "timestamp": timestamp,
            }
            event_hash = compute_event_hash(payload_without_hash, prev_hash)
            event = AuditEvent(
                **payload_without_hash,
                event_hash=event_hash,
            )
            return self._store.append_audit_event(case_id, event)
        except AuditWriteError:
            raise
        except Exception as exc:
            raise AuditWriteError(f"Mandatory audit persistence failed: {exc}") from exc


def verify_audit_chain(events: list[AuditEvent]) -> tuple[bool, str | None]:
    """Verify monotonic sequence numbers, prev_hash links, and SHA-256 digests."""
    expected_prev = GENESIS_PREV_HASH
    for idx, event in enumerate(events, start=1):
        if event.sequence_no != idx:
            return (
                False,
                f"Sequence gap/mismatch at index {idx}: got {event.sequence_no}",
            )
        if event.prev_hash != expected_prev:
            return False, f"Hash link broken at sequence_no={event.sequence_no}"
        payload_without_hash = event.model_dump(mode="json", exclude={"event_hash"})
        recomputed = compute_event_hash(payload_without_hash, event.prev_hash)
        if recomputed != event.event_hash:
            return False, f"Digest mismatch at sequence_no={event.sequence_no}"
        expected_prev = event.event_hash
    return True, None
