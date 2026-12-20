"""Pure PII masking utilities for True-To-Cost.

Masks Indian PII patterns while preserving the last 4 characters:
1. Aadhaar numbers (12 digits, with or without spaces/hyphens)
2. Indian mobile numbers (optional +91 / 0 prefix, 10 digits starting 6-9)
3. PAN numbers (AAAAA9999A)
4. Bank / loan account numbers (9-18 digits)

All functions are pure (no I/O, no mutation) and idempotent:
``mask_text(mask_text(x)) == mask_text(x)``.
"""

from __future__ import annotations

import re
from typing import Any

# Rule order prevents collisions: Aadhaar -> Indian mobile -> PAN -> account number.
# Lookarounds exclude decimal/comma-grouped currency amounts (e.g. ₹5,00,000.00)
# while still matching PII followed by prose punctuation (e.g. "0123,") or ".pdf".
_AADHAAR_RE = re.compile(
    r"(?<![\d₹+A-Za-z])(?<!\d[.,])(?:\d{4}[\s-]\d{4}[\s-]\d{4}|\d{12})(?![\d%A-Za-z])(?![.,]\d)"
)
_MOBILE_RE = re.compile(
    r"(?<![\d₹A-Za-z])(?<!\d[.,])(?:\+91[\s-]?|0[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?![\d%A-Za-z])(?![.,]\d)"
)
_PAN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{5}[0-9]{4}[A-Z](?![A-Za-z0-9])")
_ACCOUNT_RE = re.compile(
    r"(?<![\d₹A-Za-z])(?<!\d[.,])\d{9,18}(?![\d%A-Za-z])(?![.,]\d)"
)


def _mask_digits_keep_last4(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) <= 4:
        return raw
    return "X" * (len(digits) - 4) + digits[-4:]


def _mask_pan(match: re.Match[str]) -> str:
    value = match.group(0)
    return "X" * (len(value) - 4) + value[-4:]


def mask_text(text: str) -> str:
    """Mask Aadhaar, Indian mobile, PAN, and 9-18 digit account numbers in ``text``.

    Keeps the last 4 characters visible and replaces preceding characters with ``X``.
    Leaves rupee amounts, dates, percentages, IFSC codes, tenures, and page numbers
    untouched. Idempotent: ``mask_text(mask_text(x)) == mask_text(x)``.
    """
    if not text:
        return text

    masked = _AADHAAR_RE.sub(lambda m: _mask_digits_keep_last4(m.group(0)), text)
    masked = _MOBILE_RE.sub(lambda m: _mask_digits_keep_last4(m.group(0)), masked)
    masked = _PAN_RE.sub(_mask_pan, masked)
    masked = _ACCOUNT_RE.sub(lambda m: _mask_digits_keep_last4(m.group(0)), masked)
    return masked


def mask_obj(obj: Any) -> Any:
    """Recursively mask all strings in dicts, lists, and tuples without mutating input."""
    if isinstance(obj, str):
        return mask_text(obj)
    if isinstance(obj, dict):
        return {k: mask_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask_obj(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(mask_obj(item) for item in obj)
    return obj
