"""PII, financial data, and secret redaction for logs and audit events.

Redacts (docs/SECURITY.md Section 1.8):
- Sensitive HTTP headers: Authorization, Cookie, Set-Cookie, X-Case-Session, X-API-Key
- Bank account numbers (retains last 4 digits only)
- PAN numbers (India: AAAAA9999A)
- Aadhaar numbers (12 digits, optional spaces/hyphens)
- Email addresses
- Phone numbers (Indian mobile / international prefixed)
- Bearer tokens & ttc_session cookies
- API keys (Google AIza..., OpenAI/generic sk-..., env assignments)
- Raw bank statement lines & long unstructured document payloads
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"

SENSITIVE_HEADERS: frozenset[str] = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-case-session",
        "x-api-key",
        "proxy-authorization",
    }
)

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-case-session",
        "x-api-key",
        "api_key",
        "gemini_api_key",
        "session_secret",
        "session_token",
        "raw_token",
        "token",
        "password",
        "secret",
        "pan",
        "aadhaar",
        "email",
        "phone",
        "mobile",
        "raw_text",
        "raw_prompt",
        "statement_line",
        "statement_lines",
        "raw_statement",
        "base64",
        "file_bytes",
    }
)

# Order matters: apply more specific token/key patterns before generic digit patterns.
_BEARER_RE = re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9\-._~+/]+=*")
_SESSION_COOKIE_RE = re.compile(r"(?i)\b(ttc_session\s*=\s*)[^;\s,\"']+")
_API_KEY_KV_RE = re.compile(
    r"(?i)\b((?:gemini_api_key|api_key|x-api-key|session_secret)\s*[:=]\s*[\"']?)[^\"'\s,;]+",
)
_GOOGLE_API_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b")
_GENERIC_SK_KEY_RE = re.compile(r"\bsk-[0-9A-Za-z\-_]{16,}\b")
_EMAIL_RE = re.compile(
    r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b"
)
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_ACCOUNT_LABEL_RE = re.compile(
    r"(?i)\b(a/c|acct|account|loan\s*acc(?:ount)?)(?:\s*(?:no\.?|number|id|#))?(\s*[:=-]?\s*)(\d{6,18})\b"
)
_LONG_DIGIT_RE = re.compile(r"\b\d{9,18}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_STATEMENT_LINE_RE = re.compile(
    r"(?im)^\s*\d{2,4}[-/]\d{2}[-/]\d{2,4}\s+.{10,}(?:dr|cr|debit|credit|\d+\.\d{2})\s*$"
)


def _mask_keep_last4(digits: str) -> str:
    clean = re.sub(r"\D", "", digits)
    if len(clean) <= 4:
        return "XXXX"
    return "X" * (len(clean) - 4) + clean[-4:]


def mask_account_number(value: str) -> str:
    """Mask an account number string, keeping only the last 4 digits."""
    return _mask_keep_last4(value)


def redact_text(text: str) -> str:
    """Redact PII, tokens, API keys, account numbers, and raw statement lines from text."""
    if not text:
        return text

    result = _STATEMENT_LINE_RE.sub("[REDACTED_STATEMENT_LINE]", text)
    result = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", result)
    result = _SESSION_COOKIE_RE.sub(r"\1[REDACTED_TOKEN]", result)
    result = _API_KEY_KV_RE.sub(r"\1[REDACTED_SECRET]", result)
    result = _GOOGLE_API_KEY_RE.sub("[REDACTED_API_KEY]", result)
    result = _GENERIC_SK_KEY_RE.sub("[REDACTED_API_KEY]", result)
    result = _EMAIL_RE.sub(r"\1***@\2", result)
    result = _PAN_RE.sub("[REDACTED_PAN]", result)
    result = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", result)
    result = _ACCOUNT_LABEL_RE.sub(
        lambda m: f"{m.group(1)}{m.group(2)}{_mask_keep_last4(m.group(3))}",
        result,
    )
    result = _PHONE_RE.sub("[REDACTED_PHONE]", result)
    result = _LONG_DIGIT_RE.sub(lambda m: _mask_keep_last4(m.group(0)), result)
    return result


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Return a copy of HTTP headers with sensitive authentication/cookie headers masked."""
    redacted: dict[str, str] = {}
    for key, value in headers.items():
        if key.lower() in SENSITIVE_HEADERS:
            redacted[key] = REDACTED
        else:
            redacted[key] = redact_text(str(value))
    return redacted


def _is_account_key(key_lower: str) -> bool:
    return (
        any(
            token in key_lower
            for token in (
                "account_no",
                "account_number",
                "acct_no",
                "loan_account",
                "account_id",
            )
        )
        and "masked" not in key_lower
    )


def redact_data(obj: Any, _depth: int = 0) -> Any:
    """Recursively redact sensitive keys and PII patterns in dicts, lists, and strings."""
    if _depth > 10:
        return "[REDACTED_DEPTH_LIMIT]"

    if isinstance(obj, Mapping):
        sanitized: dict[str, Any] = {}
        for k, v in obj.items():
            key_str = str(k)
            key_lower = key_str.lower()
            if key_lower in SENSITIVE_HEADERS or key_lower in SENSITIVE_KEYS:
                sanitized[key_str] = REDACTED
            elif _is_account_key(key_lower) and isinstance(v, (str, int)):
                sanitized[key_str] = _mask_keep_last4(str(v))
            elif isinstance(v, (bytes, bytearray)):
                sanitized[key_str] = f"[REDACTED_BYTES:{len(v)}]"
            else:
                sanitized[key_str] = redact_data(v, _depth + 1)
        return sanitized

    if isinstance(obj, list):
        return [redact_data(item, _depth + 1) for item in obj]

    if isinstance(obj, tuple):
        return tuple(redact_data(item, _depth + 1) for item in obj)

    if isinstance(obj, (bytes, bytearray)):
        return f"[REDACTED_BYTES:{len(obj)}]"

    if isinstance(obj, str):
        return redact_text(obj)

    return obj
