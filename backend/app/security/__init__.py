"""Security & privacy primitives for True-To-Cost.

Exports:
- Authentication & session token helpers (`auth`)
- Log & event PII redaction (`redaction`)
- Service-layer HTTP 403 approval gate (`approval_gate`)
- Thread-safe in-memory token-bucket rate limiter (`rate_limit`)
"""

from app.security.approval_gate import (
    APPROVAL_REQUIRED_CODE,
    ApprovalGateError,
    ApprovalGateResult,
    enforce_approval_gate,
    validate_approval_gate,
)
from app.security.auth import (
    DEFAULT_SESSION_TTL_HOURS,
    AuthError,
    create_session_expiry,
    generate_session_token,
    hash_token,
    is_session_expired,
    is_session_revoked,
    token_hash_prefix,
    validate_case_ownership,
    validate_session_access,
    verify_token_hash,
)
from app.security.rate_limit import (
    DEFAULT_TIERS,
    MultiTierRateLimiter,
    RateLimitDecision,
    RateLimitRule,
    TokenBucketRateLimiter,
)
from app.security.redaction import (
    SENSITIVE_HEADERS,
    redact_data,
    redact_headers,
    redact_text,
)

__all__ = [
    "APPROVAL_REQUIRED_CODE",
    "DEFAULT_SESSION_TTL_HOURS",
    "DEFAULT_TIERS",
    "SENSITIVE_HEADERS",
    "ApprovalGateError",
    "ApprovalGateResult",
    "AuthError",
    "MultiTierRateLimiter",
    "RateLimitDecision",
    "RateLimitRule",
    "TokenBucketRateLimiter",
    "create_session_expiry",
    "enforce_approval_gate",
    "generate_session_token",
    "hash_token",
    "is_session_expired",
    "is_session_revoked",
    "redact_data",
    "redact_headers",
    "redact_text",
    "token_hash_prefix",
    "validate_approval_gate",
    "validate_case_ownership",
    "validate_session_access",
    "verify_token_hash",
]
