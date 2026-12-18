"""Unit tests for session authentication, token hashing, and case-isolation (anti-IDOR).

Note: Full FastAPI route-level isolation tests run once `backend/app/main.py`
is implemented by `backend-api`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pytest

from app.security.auth import (
    AuthError,
    create_session_expiry,
    format_iso_utc,
    generate_session_token,
    hash_token,
    is_session_expired,
    is_session_revoked,
    token_hash_prefix,
    validate_case_ownership,
    validate_session_access,
    verify_token_hash,
)


def test_generate_token_entropy_and_uniqueness() -> None:
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert t1 != t2
    assert len(t1) >= 43  # 32 bytes base64url encoded


def test_hash_and_constant_time_verify() -> None:
    raw = generate_session_token()
    digest = hash_token(raw)
    assert len(digest) == 64
    assert digest != raw
    assert verify_token_hash(raw, digest) is True
    assert verify_token_hash(raw, digest.upper()) is True
    assert verify_token_hash("wrong-token", digest) is False
    assert verify_token_hash("", digest) is False
    assert verify_token_hash(raw, "") is False
    assert token_hash_prefix(digest) == digest[:12]


def test_expiry_and_revocation_helpers() -> None:
    now = datetime(2026, 12, 19, 10, 0, 0, tzinfo=timezone.utc)
    expires_at = create_session_expiry(hours=24, now=now)
    assert expires_at == "2026-12-20T10:00:00Z"
    assert is_session_expired(expires_at, now=now) is False
    assert is_session_expired(expires_at, now=now + timedelta(hours=24)) is True
    assert is_session_expired(expires_at, now=now + timedelta(hours=25)) is True
    assert is_session_expired(None, now=now) is True
    assert is_session_expired("not-a-timestamp", now=now) is True

    assert is_session_revoked(None) is False
    assert is_session_revoked("") is False
    assert is_session_revoked("2026-12-19T11:00:00Z") is True


def test_case_ownership_validation() -> None:
    assert validate_case_ownership("case_A", "case_A") is True
    assert validate_case_ownership("case_A", "case_B") is False
    assert validate_case_ownership(None, "case_A") is False
    assert validate_case_ownership("case_A", "") is False


def test_validate_session_access_happy_path_and_failures() -> None:
    now = datetime(2026, 12, 19, 10, 0, 0, tzinfo=timezone.utc)
    raw = generate_session_token()
    session = {
        "session_id": "sess_01",
        "case_id": "case_A",
        "token_hash": hash_token(raw),
        "created_at": format_iso_utc(now),
        "expires_at": create_session_expiry(hours=24, now=now),
        "revoked_at": None,
    }

    # Valid owner access
    validate_session_access(raw, session, "case_A", now=now)

    # Missing token -> 401
    with pytest.raises(AuthError) as exc_missing:
        validate_session_access(None, session, "case_A", now=now)
    assert exc_missing.value.status_code == 401

    # Wrong token -> 401
    with pytest.raises(AuthError) as exc_bad:
        validate_session_access("forged-token", session, "case_A", now=now)
    assert exc_bad.value.status_code == 401

    # Cross-case IDOR -> 403
    with pytest.raises(AuthError) as exc_idor:
        validate_session_access(raw, session, "case_B", now=now)
    assert exc_idor.value.status_code == 403
    assert exc_idor.value.code == "CASE_ACCESS_DENIED"

    # Revoked session -> 401
    revoked = {**session, "revoked_at": format_iso_utc(now)}
    with pytest.raises(AuthError) as exc_revoked:
        validate_session_access(raw, revoked, "case_A", now=now)
    assert exc_revoked.value.status_code == 401
    assert exc_revoked.value.code == "SESSION_REVOKED"

    # Expired session -> 401
    with pytest.raises(AuthError) as exc_expired:
        validate_session_access(raw, session, "case_A", now=now + timedelta(hours=25))
    assert exc_expired.value.status_code == 401
    assert exc_expired.value.code == "SESSION_EXPIRED"
