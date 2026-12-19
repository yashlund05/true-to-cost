"""Unit tests for backend.app.mask (PII masking)."""

from __future__ import annotations

import copy

import pytest

from app.mask import mask_obj, mask_text

# ---------------------------------------------------------------------------
# 1. Aadhaar (12 digits, with or without spaces/hyphens)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Aadhaar: 2345 6789 0123", "Aadhaar: XXXXXXXX0123"),
        ("UID 2345-6789-0123 verified", "UID XXXXXXXX0123 verified"),
        ("234567890123", "XXXXXXXX0123"),
    ],
)
def test_aadhaar_positive(raw: str, expected: str) -> None:
    assert mask_text(raw) == expected


@pytest.mark.parametrize(
    "safe",
    [
        "Principal: ₹5,00,000.00",
        "Date: 2026-11-03",
        "Rate: 14.84%",
        "IFSC: SBIN0001234",
        "Page 1 of 2, tenure 36 months",
    ],
)
def test_aadhaar_negative(safe: str) -> None:
    assert mask_text(safe) == safe


# ---------------------------------------------------------------------------
# 2. Indian mobile numbers (optional +91/0 prefix, 10 digits starting 6-9)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Call +91 98765 43210", "Call XXXXXXXX3210"),
        ("Phone: +91-8123456789", "Phone: XXXXXXXX6789"),
        ("Mobile 09876543210 or 70123 45678", "Mobile XXXXXXX3210 or XXXXXX5678"),
    ],
)
def test_mobile_positive(raw: str, expected: str) -> None:
    assert mask_text(raw) == expected


@pytest.mark.parametrize(
    "safe",
    [
        "Undisclosed fees: ₹26,720",
        "Disbursal date: 03/11/2026",
        "Effective APR: 18.82%",
        "IFSC: HDFC0000123",
        "Tenure: 36 months, EMI: 17,086",
    ],
)
def test_mobile_negative(safe: str) -> None:
    assert mask_text(safe) == safe


# ---------------------------------------------------------------------------
# 3. PAN (AAAAA9999A)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("PAN: ABCDE1234F", "PAN: XXXXXX234F"),
        ("Tax ID BZTPA9876K submitted", "Tax ID XXXXXX876K submitted"),
        ("AAACR5055K", "XXXXXX055K"),
    ],
)
def test_pan_positive(raw: str, expected: str) -> None:
    assert mask_text(raw) == expected


@pytest.mark.parametrize(
    "safe",
    [
        "IFSC: ICIC0001234",
        "Amount: ₹4,94,000.00",
        "Date: 2026-11-05",
        "APR: 15.89%",
        "Page 2 of 2, lowercase abcde1234f not pan",
    ],
)
def test_pan_negative(safe: str) -> None:
    assert mask_text(safe) == safe


# ---------------------------------------------------------------------------
# 4. Bank / loan account numbers (9-18 digits)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Account 123456789", "Account XXXXX6789"),
        ("Loan A/C: 00123456789012", "Loan A/C: XXXXXXXXXX9012"),
        ("Acct 501001234567890123", "Acct XXXXXXXXXXXXXX0123"),
    ],
)
def test_account_positive(raw: str, expected: str) -> None:
    assert mask_text(raw) == expected


@pytest.mark.parametrize(
    "safe",
    [
        "₹5,00,000.00 and 26,720",
        "2026-11-03 and 03/11/2026",
        "14.84% p.a.",
        "IFSC: UTIB0000456",
        "Tenure 36, Page 1 of 2, short ref 12345678",
    ],
)
def test_account_negative(safe: str) -> None:
    assert mask_text(safe) == safe


# ---------------------------------------------------------------------------
# 5. Idempotence & mask_obj non-mutation
# ---------------------------------------------------------------------------


def test_mask_text_idempotent() -> None:
    sample = (
        "Borrower Aadhaar 2345 6789 0123, mobile +91 98765 43210, "
        "PAN ABCDE1234F, account 00123456789012, principal ₹5,00,000.00 on 2026-11-03 at 14.84%."
    )
    once = mask_text(sample)
    twice = mask_text(once)
    assert once == twice
    assert "2345 6789 0123" not in once
    assert "98765 43210" not in once
    assert "ABCDE1234F" not in once
    assert "00123456789012" not in once
    assert "₹5,00,000.00" in once
    assert "2026-11-03" in once
    assert "14.84%" in once


def test_mask_obj_recursive_non_mutating_and_idempotent() -> None:
    original = {
        "pan": "ABCDE1234F",
        "nested": {
            "aadhaar": "2345-6789-0123",
            "phones": ["+91-9876543210", "₹26,720"],
            "tuple_val": ("12345678901234", 500000.0, None, True),
        },
        "amount": 500000,
    }
    snapshot = copy.deepcopy(original)
    masked = mask_obj(original)

    assert original == snapshot
    assert masked is not original
    assert masked["nested"] is not original["nested"]
    assert masked["pan"] == "XXXXXX234F"
    assert masked["nested"]["aadhaar"] == "XXXXXXXX0123"
    assert masked["nested"]["phones"] == ["XXXXXXXX3210", "₹26,720"]
    assert masked["nested"]["tuple_val"] == ("XXXXXXXXXX1234", 500000.0, None, True)
    assert masked["amount"] == 500000
    assert mask_obj(masked) == masked
