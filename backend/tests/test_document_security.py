"""Unit tests for document_security, PII redaction, and rate limiting."""

from __future__ import annotations

import hashlib

import pytest
from app.document_security import (
    DocumentValidationError,
    build_storage_key,
    normalize_content_type,
    sanitize_filename,
    validate_file_count,
    validate_upload,
)
from app.security.rate_limit import (
    MultiTierRateLimiter,
    RateLimitRule,
    TokenBucketRateLimiter,
)
from app.security.redaction import (
    mask_account_number,
    redact_data,
    redact_headers,
    redact_text,
)

MINIMAL_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    b"2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\n"
    b"trailer << /Root 1 0 R >>\n"
    b"%%EOF\n"
)

MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)

MINIMAL_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
)


# ---------------------------------------------------------------------------
# document_security: happy paths
# ---------------------------------------------------------------------------


def test_valid_pdf_upload() -> None:
    result = validate_upload(
        filename="My KFS Statement (2026).pdf",
        content_type="application/pdf; charset=binary",
        data=MINIMAL_PDF,
        case_id="case_01JABC",
        document_id="doc_01JXYZ",
    )
    assert result.content_type == "application/pdf"
    assert result.extension == ".pdf"
    assert result.size_bytes == len(MINIMAL_PDF)
    assert result.sha256 == hashlib.sha256(MINIMAL_PDF).hexdigest()
    assert result.sanitized_filename == "My_KFS_Statement_2026.pdf"
    assert (
        result.storage_key
        == "cases/case_01JABC/documents/doc_01JXYZ/My_KFS_Statement_2026.pdf"
    )


def test_valid_png_upload() -> None:
    result = validate_upload(
        filename="loan_app.PNG",
        content_type="image/png",
        data=MINIMAL_PNG,
    )
    assert result.content_type == "image/png"
    assert result.extension == ".png"
    assert result.sanitized_filename == "loan_app.png"
    assert result.storage_key is None


def test_valid_jpeg_upload() -> None:
    result = validate_upload(
        filename="screenshot.jpeg",
        content_type="image/jpeg",
        data=MINIMAL_JPEG,
    )
    assert result.content_type == "image/jpeg"
    assert result.extension == ".jpg"
    assert result.sanitized_filename == "screenshot.jpg"


# ---------------------------------------------------------------------------
# document_security: rejections (400 / 413 / 415)
# ---------------------------------------------------------------------------


def test_empty_file_rejected_400() -> None:
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload(filename="kfs.pdf", content_type="application/pdf", data=b"")
    assert exc.value.status_code == 400
    assert exc.value.code == "EMPTY_FILE"


def test_oversized_file_rejected_413() -> None:
    big = MINIMAL_PDF + b"0" * (2 * 1024 * 1024)
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload(
            filename="huge.pdf",
            content_type="application/pdf",
            data=big,
            max_upload_mb=1,
        )
    assert exc.value.status_code == 413
    assert exc.value.code == "PAYLOAD_TOO_LARGE"


def test_file_count_limits() -> None:
    validate_file_count(1)
    validate_file_count(5)
    with pytest.raises(DocumentValidationError) as exc0:
        validate_file_count(0)
    assert exc0.value.status_code == 400
    with pytest.raises(DocumentValidationError) as exc6:
        validate_file_count(6)
    assert exc6.value.status_code == 413


@pytest.mark.parametrize(
    "filename,content_type,data",
    [
        ("evil.exe", "application/octet-stream", b"MZ\x90\x00"),
        ("page.html", "text/html", b"<html><script>alert(1)</script></html>"),
        (
            "icon.svg",
            "image/svg+xml",
            b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        ),
        ("noext", "application/pdf", MINIMAL_PDF),
        ("kfs.pdf", "text/plain", MINIMAL_PDF),
        ("kfs.pdf", "image/png", MINIMAL_PDF),
    ],
)
def test_disallowed_extension_or_mime_rejected_415(
    filename: str, content_type: str, data: bytes
) -> None:
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload(filename=filename, content_type=content_type, data=data)
    assert exc.value.status_code == 415


@pytest.mark.parametrize(
    "filename,content_type,spoofed_bytes",
    [
        ("fake.pdf", "application/pdf", b"<html><body>not a pdf</body></html>"),
        ("fake.pdf", "application/pdf", b"<svg><script>alert(1)</script></svg>"),
        ("fake.pdf", "application/pdf", b"MZ\x90\x00executable"),
        ("fake.pdf", "application/pdf", b"\x7fELF\x02\x01\x01\x00"),
        ("fake.pdf", "application/pdf", b"PK\x03\x04ziparchive"),
        ("fake.pdf", "application/pdf", b"#!/bin/sh\necho pwned\n"),
        ("fake.pdf", "application/pdf", b"<?php echo 1; ?>"),
        ("fake.pdf", "application/pdf", b"plain text pretending to be pdf"),
        ("fake.png", "image/png", MINIMAL_JPEG),
        ("fake.jpg", "image/jpeg", MINIMAL_PNG),
    ],
)
def test_magic_byte_spoofing_rejected_415(
    filename: str, content_type: str, spoofed_bytes: bytes
) -> None:
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload(
            filename=filename, content_type=content_type, data=spoofed_bytes
        )
    assert exc.value.status_code == 415


def test_pdf_malformed_header_or_missing_eof_rejected() -> None:
    with pytest.raises(DocumentValidationError) as exc1:
        validate_upload(
            filename="bad.pdf",
            content_type="application/pdf",
            data=b"%PDF-9.9\n%%EOF\n",
        )
    assert exc1.value.status_code == 415
    assert exc1.value.code == "INVALID_PDF_HEADER"

    with pytest.raises(DocumentValidationError) as exc2:
        validate_upload(
            filename="truncated.pdf",
            content_type="application/pdf",
            data=b"%PDF-1.4\n1 0 obj << >> endobj\n",
        )
    assert exc2.value.status_code == 415
    assert exc2.value.code == "INVALID_PDF_STRUCTURE"


@pytest.mark.parametrize(
    "active_token",
    [b"/JavaScript (app.alert(1))", b"/JS (alert(1))", b"/Launch << /F (cmd.exe) >>"],
)
def test_pdf_dangerous_active_content_rejected(active_token: bytes) -> None:
    payload = b"%PDF-1.4\n1 0 obj << " + active_token + b" >> endobj\n%%EOF\n"
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload(
            filename="evil.pdf", content_type="application/pdf", data=payload
        )
    assert exc.value.status_code == 415
    assert exc.value.code == "UNSAFE_PDF_CONTENT"


def test_pdf_benign_text_json_not_false_positive() -> None:
    payload = b"%PDF-1.4\n% benign note about JSON format\n%%EOF\n"
    result = validate_upload(
        filename="ok.pdf", content_type="application/pdf", data=payload
    )
    assert result.content_type == "application/pdf"


# ---------------------------------------------------------------------------
# document_security: path traversal & sanitization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_name",
    [
        "../../etc/passwd.pdf",
        "..\\..\\Windows\\System32\\kfs.pdf",
        "%2e%2e%2f%2e%2e%2fsecret.pdf",
        "dir/sub/../../kfs\x00.pdf",
        "../../../../.pdf",
    ],
)
def test_sanitize_filename_prevents_path_traversal(raw_name: str) -> None:
    safe = sanitize_filename(raw_name, fallback_ext=".pdf")
    assert ".." not in safe
    assert "/" not in safe
    assert "\\" not in safe
    assert "\x00" not in safe
    assert safe.endswith(".pdf")


def test_build_storage_key_rejects_traversal_ids() -> None:
    with pytest.raises(DocumentValidationError):
        build_storage_key("../other", "doc_1", "kfs.pdf")
    with pytest.raises(DocumentValidationError):
        build_storage_key("case_1", "doc/../../etc", "kfs.pdf")

    key = build_storage_key("case_01", "doc_02", "../../kfs report.pdf")
    assert key == "cases/case_01/documents/doc_02/kfs_report.pdf"


def test_normalize_content_type() -> None:
    assert normalize_content_type("Application/PDF; charset=UTF-8") == "application/pdf"
    assert normalize_content_type(None) == ""


def test_document_validation_error_envelope() -> None:
    err = DocumentValidationError(
        415, "MAGIC_BYTE_MISMATCH", "Bad header", {"ext": ".pdf"}
    )
    env = err.to_error_envelope(request_id="req_123")
    assert env == {
        "error": {
            "code": "MAGIC_BYTE_MISMATCH",
            "message": "Bad header",
            "details": {"ext": ".pdf"},
            "request_id": "req_123",
        }
    }


# ---------------------------------------------------------------------------
# redaction
# ---------------------------------------------------------------------------


def test_redact_text_masks_sensitive_patterns() -> None:
    sample = (
        "Bearer eyJhbGciOiJIUzI1NiJ9.secret.sig "
        "Cookie: ttc_session=abc123SECRET; "
        "GEMINI_API_KEY=AIzaSyDummyKey1234567890123456 "
        "PAN ABCDE1234F Aadhaar 1234 5678 9012 "
        "Email borrower@example.com Phone +91 9876543210 "
        "Account No: 12345678901234"
    )
    redacted = redact_text(sample)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "abc123SECRET" not in redacted
    assert "AIzaSyDummyKey1234567890123456" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "1234 5678 9012" not in redacted
    assert "borrower@example.com" not in redacted
    assert "9876543210" not in redacted
    assert "12345678901234" not in redacted
    assert "1234" in redacted  # last 4 digits preserved


def test_redact_text_masks_raw_statement_line() -> None:
    line = "2026-10-01  IMPS TRANSFER TO LENDER FEE DEBIT  1500.00 DR"
    assert redact_text(line) == "[REDACTED_STATEMENT_LINE]"


def test_redact_headers_and_data() -> None:
    headers = {
        "Authorization": "Bearer secret-token",
        "Cookie": "ttc_session=xyz",
        "X-Case-Session": "tok_123",
        "X-API-Key": "k_secret",
        "Content-Type": "application/json",
    }
    clean_headers = redact_headers(headers)
    assert clean_headers["Authorization"] == "[REDACTED]"
    assert clean_headers["Cookie"] == "[REDACTED]"
    assert clean_headers["X-Case-Session"] == "[REDACTED]"
    assert clean_headers["X-API-Key"] == "[REDACTED]"
    assert clean_headers["Content-Type"] == "application/json"

    nested = {
        "case_id": "case_01",
        "raw_token": "super-secret",
        "account_number": "987654321098",
        "notes": ["Contact test@bank.in", b"raw-bytes"],
    }
    clean = redact_data(nested)
    assert clean["case_id"] == "case_01"
    assert clean["raw_token"] == "[REDACTED]"
    assert clean["account_number"] == "XXXXXXXX1098"
    assert "test@bank.in" not in clean["notes"][0]
    assert clean["notes"][1] == "[REDACTED_BYTES:9]"
    assert mask_account_number("1234567890") == "XXXXXX7890"


# ---------------------------------------------------------------------------
# rate_limit
# ---------------------------------------------------------------------------


def test_token_bucket_rate_limiter_deterministic() -> None:
    now = [100.0]
    limiter = TokenBucketRateLimiter(
        RateLimitRule(requests=2, window_seconds=60.0),
        now_fn=lambda: now[0],
    )

    d1 = limiter.check("sess_1")
    d2 = limiter.check("sess_1")
    d3 = limiter.check("sess_1")
    assert d1.allowed is True and d1.remaining == 1
    assert d2.allowed is True and d2.remaining == 0
    assert d3.allowed is False and d3.retry_after_seconds >= 1

    # Different key has independent bucket
    d_other = limiter.check("sess_2")
    assert d_other.allowed is True

    # Advance 30s -> refills 1 token
    now[0] += 30.0
    d4 = limiter.check("sess_1")
    assert d4.allowed is True


def test_multi_tier_rate_limiter_ai_tier() -> None:
    now = [0.0]
    limiter = MultiTierRateLimiter(now_fn=lambda: now[0])
    for _ in range(5):
        assert limiter.check("ai", "sess_a").allowed is True
    blocked = limiter.check("ai", "sess_a")
    assert blocked.allowed is False
    assert blocked.limit == 5
