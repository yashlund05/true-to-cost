"""Legacy Phase 3 routes kept for isolated compatibility tests.

The production application is defined exclusively in ``app.main`` and does not
mount this router, preventing duplicate endpoint implementations.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.config import get_config
from app.extract import REQUIRED_DOC_KINDS, ExtractionError, extract_case
from app.mask import mask_text
from app.store import AsyncCaseStore, StoredDocument, get_store

router = APIRouter(prefix="/api", tags=["cases"])

ALLOWED_KINDS: frozenset[str] = frozenset(REQUIRED_DOC_KINDS)
ALLOWED_MIMES: frozenset[str] = frozenset(
    {"application/pdf", "image/png", "image/jpeg"}
)

_MAGIC_PREFIXES: dict[str, bytes] = {
    "application/pdf": b"%PDF",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}

_SAMPLE_DOCS: tuple[tuple[str, str, str], ...] = (
    ("kfs", "kfs.pdf", "application/pdf"),
    ("statement", "statement.pdf", "application/pdf"),
    ("screenshot", "app_screenshot.png", "image/png"),
)


def get_case_store() -> AsyncCaseStore:
    """FastAPI dependency returning the cached singleton async case store."""
    return get_store()


def _doc_meta(doc: StoredDocument) -> dict[str, Any]:
    """Serialize document metadata only (never include raw bytes)."""
    return {
        "document_id": doc.document_id,
        "kind": doc.kind,
        "filename": doc.filename,
        "mime": doc.mime,
        "size_bytes": doc.size_bytes,
    }


def _has_valid_magic_bytes(mime: str, data: bytes) -> bool:
    prefix = _MAGIC_PREFIXES.get(mime)
    return prefix is not None and data.startswith(prefix)


@router.post("/cases", status_code=201)
async def create_case(
    store: Annotated[AsyncCaseStore, Depends(get_case_store)],
) -> dict[str, Any]:
    case = await store.create_case(is_sample=False)
    return {"case_id": case.case_id, "status": case.status}


@router.post("/cases/{case_id}/documents", status_code=201)
async def upload_document(
    case_id: str,
    store: Annotated[AsyncCaseStore, Depends(get_case_store)],
    kind: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
) -> dict[str, Any]:
    case = await store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")

    if kind not in ALLOWED_KINDS:
        raise HTTPException(
            status_code=422,
            detail="Invalid document kind. Must be one of: kfs, statement, screenshot.",
        )

    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_MIMES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported media type. Allowed: application/pdf, image/png, image/jpeg.",
        )

    cfg = get_config()
    raw = await file.read(cfg.max_upload_bytes + 1)
    if len(raw) > cfg.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {cfg.max_upload_mb} MB.",
        )

    if not _has_valid_magic_bytes(mime, raw):
        raise HTTPException(
            status_code=415,
            detail="File content does not match declared media type.",
        )

    filename = mask_text(file.filename or f"{kind}.bin")
    stored = await store.add_document(case_id, kind, filename, mime, raw)
    return {"case_id": case_id, "document": _doc_meta(stored)}


@router.post("/cases/{case_id}/extract", status_code=200)
async def run_extraction(
    case_id: str,
    store: Annotated[AsyncCaseStore, Depends(get_case_store)],
) -> dict[str, Any]:
    case = await store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")

    missing = [k for k in REQUIRED_DOC_KINDS if k not in case.documents]
    if missing:
        raise HTTPException(
            status_code=409,
            detail=f"All three documents are required before extraction. Missing: {', '.join(missing)}.",
        )

    try:
        extraction, fallback = await extract_case(case_id, store)
    except ExtractionError:
        raise HTTPException(
            status_code=502,
            detail="Document extraction service failed. Please retry.",
        ) from None

    updated = await store.get_case(case_id)
    return {
        "case_id": case_id,
        "status": updated.status if updated else case.status,
        "extraction": extraction.model_dump(mode="json"),
        "fallback": fallback,
    }


@router.get("/cases/{case_id}", status_code=200)
async def get_case(
    case_id: str,
    store: Annotated[AsyncCaseStore, Depends(get_case_store)],
) -> dict[str, Any]:
    case = await store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")

    return {
        "case_id": case.case_id,
        "status": case.status,
        "documents": [_doc_meta(doc) for doc in case.documents.values()],
        "extraction": case.extraction.model_dump(mode="json")
        if case.extraction
        else None,
        "fallback": case.fallback,
    }


@router.post("/sample", status_code=201)
async def create_sample_case(
    store: Annotated[AsyncCaseStore, Depends(get_case_store)],
) -> dict[str, Any]:
    cfg = get_config()
    synth_dir = cfg.resolve_synthetic_data_dir()

    case = await store.create_case(is_sample=True)
    docs_meta: list[dict[str, Any]] = []
    for kind, filename, mime in _SAMPLE_DOCS:
        path = synth_dir / filename
        if not path.is_file():
            raise HTTPException(
                status_code=500, detail=f"Sample fixture missing: {filename}"
            )
        stored = await store.add_document(
            case.case_id, kind, filename, mime, path.read_bytes()
        )
        docs_meta.append(_doc_meta(stored))

    updated = await store.get_case(case.case_id)
    return {
        "case_id": case.case_id,
        "status": updated.status if updated else case.status,
        "documents": docs_meta,
    }
