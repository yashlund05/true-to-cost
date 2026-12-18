"""Secure document upload validation and storage-key sanitization.

Enforces (docs/SECURITY.md Section 1.4):
1. Size limit (`MAX_UPLOAD_MB`, default 10 MB per file; max 5 files per request) -> 413.
2. Extension & MIME type allowlist (`.pdf`, `.png`, `.jpg`, `.jpeg`) -> 415.
3. Magic-byte signature verification matching declared MIME type -> 415.
4. Basic PDF structural validation & rejection of spoofed/executable/active-script payloads -> 415.
5. Filename sanitization preventing path traversal + deterministic GCS/storage key generation.
6. SHA-256 checksum calculation.
"""

from __future__ import annotations

import hashlib
import os
import re
import urllib.parse
from dataclasses import dataclass
from typing import Any

DEFAULT_MAX_UPLOAD_MB = 10
DEFAULT_MAX_FILES_PER_REQUEST = 5
MAX_FILENAME_LENGTH = 100

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".png", ".jpg", ".jpeg"})
ALLOWED_MIME_TYPES: frozenset[str] = frozenset(
    {"application/pdf", "image/png", "image/jpeg"}
)

EXTENSION_TO_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

CANONICAL_EXTENSION_FOR_MIME: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

# Magic byte signatures
PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

# Header patterns for known disguised/malicious/executable files
_FORBIDDEN_HEADER_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"MZ", "Windows PE executable"),
    (b"\x7fELF", "ELF executable"),
    (b"\xca\xfe\xba\xbe", "Mach-O/Java class binary"),
    (b"\xfe\xed\xfa\xce", "Mach-O binary"),
    (b"\xfe\xed\xfa\xcf", "Mach-O binary"),
    (b"PK\x03\x04", "ZIP/Office archive"),
    (b"#!", "Shell script"),
)

_PDF_HEADER_RE = re.compile(rb"^%PDF-[12]\.[0-7]")
_PDF_DANGEROUS_TOKENS_RE = re.compile(
    rb"/(?:JavaScript|JS|Launch)\b"
)
_SAFE_FILENAME_CHAR_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SAFE_ID_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_MULTI_UNDERSCORE_RE = re.compile(r"_+")


class DocumentValidationError(Exception):
    """Structured upload validation error carrying HTTP status code and error envelope."""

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


@dataclass(frozen=True)
class ValidatedDocument:
    """Validated, sanitized metadata for an accepted upload."""

    sanitized_filename: str
    content_type: str
    extension: str
    size_bytes: int
    sha256: str
    storage_key: str | None = None


def normalize_content_type(content_type: str | None) -> str:
    """Strip parameters (e.g., `; charset=utf-8`) and lowercase a MIME type."""
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def compute_sha256(data: bytes) -> str:
    """Compute lowercase SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(original_filename: str | None, fallback_ext: str = ".bin") -> str:
    """Strip directory traversal segments and unsafe characters from a filename."""
    ext_clean = fallback_ext.lower() if fallback_ext.startswith(".") else f".{fallback_ext.lower()}"
    if not original_filename:
        return f"document{ext_clean}"

    # Remove null bytes and decode URL-encoded traversal sequences repeatedly.
    cleaned = original_filename.replace("\x00", "")
    for _ in range(2):
        unquoted = urllib.parse.unquote(cleaned)
        if unquoted == cleaned:
            break
        cleaned = unquoted

    # Discard both POSIX and Windows directory components.
    cleaned = cleaned.replace("\\", "/")
    basename = os.path.basename(cleaned.rstrip("/"))
    if not basename or basename in {".", ".."}:
        return f"document{ext_clean}"

    stem, _ = os.path.splitext(basename)
    stem = stem.replace("..", "_")
    stem = _SAFE_FILENAME_CHAR_RE.sub("_", stem)
    stem = _MULTI_UNDERSCORE_RE.sub("_", stem).strip("._-")
    if not stem:
        stem = "document"

    max_stem_len = max(1, MAX_FILENAME_LENGTH - len(ext_clean))
    stem = stem[:max_stem_len]
    return f"{stem}{ext_clean}"


def build_storage_key(case_id: str, document_id: str, sanitized_filename: str) -> str:
    """Build canonical private storage key: `cases/{case_id}/documents/{document_id}/{filename}`."""
    if not _SAFE_ID_SEGMENT_RE.match(case_id):
        raise DocumentValidationError(
            status_code=400,
            code="INVALID_CASE_ID",
            message="Invalid case identifier for storage path.",
        )
    if not _SAFE_ID_SEGMENT_RE.match(document_id):
        raise DocumentValidationError(
            status_code=400,
            code="INVALID_DOCUMENT_ID",
            message="Invalid document identifier for storage path.",
        )

    _, ext = os.path.splitext(sanitized_filename)
    safe_name = sanitize_filename(sanitized_filename, fallback_ext=ext or ".bin")
    if ".." in safe_name or "/" in safe_name or "\\" in safe_name or "\x00" in safe_name:
        raise DocumentValidationError(
            status_code=400,
            code="INVALID_FILENAME",
            message="Unsafe characters detected in filename.",
        )
    return f"cases/{case_id}/documents/{document_id}/{safe_name}"


def validate_file_count(
    file_count: int,
    max_files: int = DEFAULT_MAX_FILES_PER_REQUEST,
) -> None:
    """Ensure upload request contains between 1 and `max_files` files."""
    if file_count <= 0:
        raise DocumentValidationError(
            status_code=400,
            code="NO_FILES_PROVIDED",
            message="At least one document file must be uploaded.",
        )
    if file_count > max_files:
        raise DocumentValidationError(
            status_code=413,
            code="TOO_MANY_FILES",
            message=f"At most {max_files} files may be uploaded per request.",
            details={"file_count": file_count, "max_files": max_files},
        )


def _check_forbidden_payload(data: bytes) -> None:
    head = data[:64]
    for sig, label in _FORBIDDEN_HEADER_SIGNATURES:
        if head.startswith(sig):
            raise DocumentValidationError(
                status_code=415,
                code="UNSUPPORTED_MEDIA_TYPE",
                message=f"Rejected disallowed file signature ({label}).",
            )

    head_lower = data[:512].lstrip().lower()
    if (
        head_lower.startswith(b"<!doctype html")
        or head_lower.startswith(b"<html")
        or head_lower.startswith(b"<script")
        or head_lower.startswith(b"<svg")
        or head_lower.startswith(b"<?php")
        or head_lower.startswith(b"<?xml")
    ):
        raise DocumentValidationError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Active web/script content (HTML/SVG/XML/PHP) is not permitted.",
        )


def _validate_pdf_structure(data: bytes) -> None:
    if not data.startswith(PDF_MAGIC):
        raise DocumentValidationError(
            status_code=415,
            code="MAGIC_BYTE_MISMATCH",
            message="File content does not match declared PDF signature (%PDF-).",
        )

    if not _PDF_HEADER_RE.match(data[:16]):
        raise DocumentValidationError(
            status_code=415,
            code="INVALID_PDF_HEADER",
            message="PDF header version is malformed or unsupported.",
        )

    if b"%%EOF" not in data[-1024:] and b"%%EOF" not in data:
        raise DocumentValidationError(
            status_code=415,
            code="INVALID_PDF_STRUCTURE",
            message="PDF file appears truncated or structurally incomplete (missing %%EOF).",
        )

    if _PDF_DANGEROUS_TOKENS_RE.search(data):
        raise DocumentValidationError(
            status_code=415,
            code="UNSAFE_PDF_CONTENT",
            message="PDF contains disallowed active actions (/JavaScript, /JS, or /Launch).",
        )


def _verify_magic_bytes(data: bytes, mime_type: str) -> None:
    _check_forbidden_payload(data)

    if mime_type == "application/pdf":
        _validate_pdf_structure(data)
    elif mime_type == "image/png":
        if not data.startswith(PNG_MAGIC):
            raise DocumentValidationError(
                status_code=415,
                code="MAGIC_BYTE_MISMATCH",
                message="File content does not match declared PNG signature.",
            )
    elif mime_type == "image/jpeg":
        if not data.startswith(JPEG_MAGIC):
            raise DocumentValidationError(
                status_code=415,
                code="MAGIC_BYTE_MISMATCH",
                message="File content does not match declared JPEG signature.",
            )
    else:
        raise DocumentValidationError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message=f"Unsupported MIME type: {mime_type or 'unknown'}.",
        )


def validate_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_upload_mb: int = DEFAULT_MAX_UPLOAD_MB,
    case_id: str | None = None,
    document_id: str | None = None,
) -> ValidatedDocument:
    """Validate an uploaded document's size, extension, MIME type, magic bytes, and structure.

    Raises `DocumentValidationError` with HTTP status 400, 413, or 415 on rejection.
    """
    max_bytes = max_upload_mb * 1024 * 1024
    size_bytes = len(data)

    if size_bytes == 0:
        raise DocumentValidationError(
            status_code=400,
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
        )

    if size_bytes > max_bytes:
        raise DocumentValidationError(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"File exceeds maximum allowed size of {max_upload_mb} MB.",
            details={"size_bytes": size_bytes, "max_bytes": max_bytes},
        )

    # Reject missing/null-byte extension safely before sanitizing basename.
    raw_name = (filename or "").replace("\x00", "")
    raw_basename = os.path.basename(urllib.parse.unquote(raw_name).replace("\\", "/"))
    _, raw_ext = os.path.splitext(raw_basename)
    ext = raw_ext.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            status_code=415,
            code="UNSUPPORTED_EXTENSION",
            message=f"File extension '{ext or '(none)'}' is not allowed. Accepted: .pdf, .png, .jpg, .jpeg.",
        )

    mime = normalize_content_type(content_type)
    if mime not in ALLOWED_MIME_TYPES:
        raise DocumentValidationError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message=f"Content-Type '{mime or '(none)'}' is not allowed.",
        )

    expected_mime = EXTENSION_TO_MIME[ext]
    if mime != expected_mime:
        raise DocumentValidationError(
            status_code=415,
            code="MIME_EXTENSION_MISMATCH",
            message=f"Content-Type '{mime}' does not match file extension '{ext}'.",
        )

    _verify_magic_bytes(data, mime)

    canonical_ext = CANONICAL_EXTENSION_FOR_MIME[mime]
    safe_name = sanitize_filename(raw_name, fallback_ext=canonical_ext)
    digest = compute_sha256(data)

    storage_key: str | None = None
    if case_id is not None and document_id is not None:
        storage_key = build_storage_key(case_id, document_id, safe_name)

    return ValidatedDocument(
        sanitized_filename=safe_name,
        content_type=mime,
        extension=canonical_ext,
        size_bytes=size_bytes,
        sha256=digest,
        storage_key=storage_key,
    )
