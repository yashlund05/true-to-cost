"""Session authentication, token hashing, and case-ownership helpers.

Security guarantees (docs/SECURITY.md Section 1.1 & 1.2):
- Raw session tokens are generated with CSPRNG (`secrets.token_urlsafe(32)`).
- Only SHA-256 hex digests (`token_hash`) are stored server-side.
- Hash verification uses constant-time comparison (`hmac.compare_digest`).
- Expiry and revocation are strictly enforced before case access.
- Case-ID ownership binding is checked explicitly on every `/api/cases/{id}*` route.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

DEFAULT_SESSION_TTL_HOURS = 24
TOKEN_BYTES = 32  # 256 bits of entropy


class AuthError(Exception):
    """Structured authentication (401) or authorization/IDOR (403) error."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}

    def to_error_envelope(self, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }
        if request_id is not None:
            payload["error"]["request_id"] = request_id
        return payload


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso_utc(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_iso_utc(dt: datetime) -> str:
    """Format a datetime as UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_session_token() -> str:
    """Generate a cryptographically strong URL-safe session token (256-bit)."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(raw_token: str) -> str:
    """Return the lowercase SHA-256 hex digest of a raw session token."""
    if not isinstance(raw_token, str) or not raw_token:
        raise ValueError("Session token must be a non-empty string.")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_token_hash(raw_token: str, expected_hash: str) -> bool:
    """Constant-time verification of a raw token against a stored SHA-256 hex digest."""
    if not raw_token or not expected_hash:
        return False
    if not isinstance(raw_token, str) or not isinstance(expected_hash, str):
        return False
    actual_hash = hash_token(raw_token)
    return hmac.compare_digest(actual_hash, expected_hash.lower())


def token_hash_prefix(token_hash: str, length: int = 12) -> str:
    """Return a short non-secret prefix suitable for redacted audit logs."""
    if not token_hash or length <= 0:
        return "anonymous"
    return token_hash[:length]


def create_session_expiry(
    hours: int = DEFAULT_SESSION_TTL_HOURS,
    now: datetime | None = None,
) -> str:
    """Compute a UTC ISO-8601 expiry timestamp `hours` ahead of `now`."""
    if hours <= 0:
        raise ValueError("Session TTL hours must be positive.")
    base = now if now is not None else _utc_now()
    return format_iso_utc(base + timedelta(hours=hours))


def is_session_expired(
    expires_at: str | datetime | None,
    now: datetime | None = None,
) -> bool:
    """Return True if the session expiry timestamp is missing, invalid, or in the past."""
    if expires_at is None:
        return True
    try:
        expiry_dt = _parse_iso_utc(expires_at)
    except (ValueError, TypeError):
        return True
    current_dt = _parse_iso_utc(now) if now is not None else _utc_now()
    return current_dt >= expiry_dt


def is_session_revoked(revoked_at: str | datetime | None) -> bool:
    """Return True if the session has been revoked."""
    return revoked_at is not None and revoked_at != ""


def validate_case_ownership(session_case_id: str | None, target_case_id: str | None) -> bool:
    """Verify explicit ownership binding between session `case_id` and requested `case_id`."""
    if not session_case_id or not target_case_id:
        return False
    if not isinstance(session_case_id, str) or not isinstance(target_case_id, str):
        return False
    return hmac.compare_digest(session_case_id, target_case_id)


def validate_session_access(
    raw_token: str | None,
    session_record: Any | None,
    target_case_id: str,
    now: datetime | None = None,
) -> None:
    """Validate token hash, revocation, expiry, and case ownership.

    Raises:
        AuthError(401, ...) for missing, invalid, revoked, or expired credentials.
        AuthError(403, ...) for valid session attempting to access a different case (IDOR).
    """
    if not raw_token or not isinstance(raw_token, str):
        raise AuthError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Missing session credential.",
        )

    if session_record is None:
        raise AuthError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Invalid session credential.",
        )

    stored_hash = _get_field(session_record, "token_hash")
    if not verify_token_hash(raw_token, stored_hash or ""):
        raise AuthError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Invalid session credential.",
        )

    revoked_at = _get_field(session_record, "revoked_at")
    if is_session_revoked(revoked_at):
        raise AuthError(
            status_code=401,
            code="SESSION_REVOKED",
            message="Session has been revoked.",
        )

    expires_at = _get_field(session_record, "expires_at")
    if is_session_expired(expires_at, now=now):
        raise AuthError(
            status_code=401,
            code="SESSION_EXPIRED",
            message="Session has expired.",
        )

    bound_case_id = _get_field(session_record, "case_id")
    if not validate_case_ownership(bound_case_id, target_case_id):
        raise AuthError(
            status_code=403,
            code="CASE_ACCESS_DENIED",
            message="Session is not authorized to access this case.",
        )
