"""FastAPI dependencies for config, store, audit, rate-limiting, and case ownership."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.audit import AuditLogger
from app.config import AppConfig, get_config
from app.schemas import CaseRecord, CaseSession
from app.security.auth import (
    create_session_expiry,
    generate_session_token,
    hash_token,
    is_session_expired,
    token_hash_prefix,
    verify_token_hash,
)
from app.security.rate_limit import MultiTierRateLimiter
from app.store import CaseStore, create_store

# Module-level singletons initialized per app lifecycle.
_STORE_INSTANCE: CaseStore | None = None
_RATE_LIMITER: MultiTierRateLimiter | None = None


def init_store(config: AppConfig) -> CaseStore:
    global _STORE_INSTANCE, _RATE_LIMITER
    _STORE_INSTANCE = create_store(config)
    _RATE_LIMITER = MultiTierRateLimiter()
    return _STORE_INSTANCE


def set_store_for_tests(store: CaseStore | None) -> None:
    """Allow tests to inject an isolated store instance."""
    global _STORE_INSTANCE
    _STORE_INSTANCE = store


def reset_rate_limiter() -> None:
    """Reset in-memory rate-limit buckets (for test isolation)."""
    global _RATE_LIMITER
    _RATE_LIMITER = MultiTierRateLimiter()


def get_app_config() -> AppConfig:
    return get_config()


def get_store(config: Annotated[AppConfig, Depends(get_app_config)]) -> CaseStore:
    global _STORE_INSTANCE
    if _STORE_INSTANCE is None:
        _STORE_INSTANCE = create_store(config)
    return _STORE_INSTANCE


def get_rate_limiter() -> MultiTierRateLimiter:
    global _RATE_LIMITER
    if _RATE_LIMITER is None:
        _RATE_LIMITER = MultiTierRateLimiter()
    return _RATE_LIMITER


def get_audit_logger(store: Annotated[CaseStore, Depends(get_store)]) -> AuditLogger:
    return AuditLogger(store)


def hash_session_token(raw_token: str) -> str:
    return hash_token(raw_token)


def verify_session_token_hash(raw_token: str, stored_hash: str) -> bool:
    return verify_token_hash(raw_token, stored_hash)


def make_expiry_iso(hours: int) -> str:
    return create_session_expiry(hours=hours)


def enforce_rate_limit(
    request: Request,
    tier: str,
    limiter: MultiTierRateLimiter,
    *,
    session_key: str | None = None,
) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"{session_key or client_ip}"
    decision = limiter.check(tier, key)
    if not decision.allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "RATE_LIMIT_EXCEEDED",
                "message": f"Rate limit exceeded for '{tier}' tier. Please retry shortly.",
                "details": {
                    "tier": tier,
                    "retry_after_seconds": decision.retry_after_seconds,
                },
            },
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def extract_session_token(
    request: Request, cookie_name: str = "ttc_session"
) -> str | None:
    """Extract session token from X-Case-Session, Authorization Bearer, or cookie."""
    header_token = request.headers.get("X-Case-Session")
    if header_token and header_token.strip():
        return header_token.strip()

    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        bearer = auth_header[7:].strip()
        if bearer:
            return bearer

    cookie_token = request.cookies.get(cookie_name)
    if cookie_token and cookie_token.strip():
        return cookie_token.strip()

    return None


def authenticate_case_owner(
    case_id: str,
    request: Request,
    store: Annotated[CaseStore, Depends(get_store)],
    config: Annotated[AppConfig, Depends(get_app_config)],
) -> tuple[CaseRecord, CaseSession]:
    """Enforce authentication (401) and explicit case ownership (403)."""
    raw_token = extract_session_token(request, cookie_name=config.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Missing session token. Provide X-Case-Session, Bearer token, or session cookie.",
                "details": {},
            },
        )

    token_hash = hash_token(raw_token)
    session = store.find_session_by_token_hash(token_hash)
    if session is None or not verify_token_hash(raw_token, session.token_hash):
        raise HTTPException(
            status_code=401,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Invalid session token.",
                "details": {},
            },
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "SESSION_REVOKED",
                "message": "Session has been revoked.",
                "details": {},
            },
        )

    if is_session_expired(session.expires_at):
        raise HTTPException(
            status_code=401,
            detail={
                "code": "SESSION_EXPIRED",
                "message": "Session has expired.",
                "details": {},
            },
        )

    if session.case_id != case_id:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "FORBIDDEN",
                "message": "Authenticated session is not authorized for this case.",
                "details": {},
            },
        )

    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "CASE_NOT_FOUND",
                "message": f"Case '{case_id}' was not found.",
                "details": {},
            },
        )

    return case, session


__all__ = [
    "authenticate_case_owner",
    "enforce_rate_limit",
    "extract_session_token",
    "generate_session_token",
    "get_app_config",
    "get_audit_logger",
    "get_rate_limiter",
    "get_store",
    "hash_session_token",
    "init_store",
    "make_expiry_iso",
    "reset_rate_limiter",
    "set_store_for_tests",
    "token_hash_prefix",
    "verify_session_token_hash",
]
