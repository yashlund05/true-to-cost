"""Unit tests for the Phase 3 async case store interface and MemoryStore adapter."""

from __future__ import annotations

import asyncio
import logging

import pytest
from app.config import clear_config_cache
from app.schemas import KFS, CaseRecord, CaseSession, CaseStatus, Extraction
from app.store import (
    AsyncCaseStore,
    InMemoryCaseStore,
    LocalJsonCaseStore,
    MemoryStore,
    StorageBackendError,
    get_store,
    reset_async_store,
)


@pytest.mark.asyncio
async def test_memory_store_protocol_and_lifecycle() -> None:
    sync_backend = InMemoryCaseStore()
    store = MemoryStore(backend=sync_backend)
    assert isinstance(store, AsyncCaseStore)

    created = await store.create_case(is_sample=False)
    assert created.case_id.startswith("case_")
    assert created.is_sample is False
    assert created.status == CaseStatus.CREATED.value

    doc = await store.add_document(
        created.case_id,
        "kfs",
        "kfs.pdf",
        "application/pdf",
        b"%PDF-1.4\nhello",
    )
    assert doc.kind == "kfs"
    assert doc.size_bytes == len(b"%PDF-1.4\nhello")

    fetched_doc = await store.get_document(created.case_id, "kfs")
    assert fetched_doc is not None
    assert fetched_doc.data == b"%PDF-1.4\nhello"

    extraction = Extraction(
        kfs=KFS(lender_name="Meridian FinServe Ltd.", principal_amount_inr=500000.0)
    )
    updated = await store.save_extraction(created.case_id, extraction, fallback=False)
    assert updated.extraction is not None
    assert updated.extraction.kfs.principal_amount_inr == 500000.0
    assert updated.fallback is False
    assert updated.status == CaseStatus.EXTRACTED.value

    # Verify visibility in the underlying sync CaseStore used by /analyze
    sync_case = sync_backend.get_case(created.case_id)
    assert sync_case is not None
    assert sync_case.latest_extraction is not None
    assert sync_case.latest_extraction.kfs.principal_amount_inr == 500000.0

    final = await store.set_status(created.case_id, CaseStatus.ANALYZED.value)
    assert final.status == CaseStatus.ANALYZED.value


@pytest.mark.asyncio
async def test_memory_store_unknown_case_and_concurrency() -> None:
    store = MemoryStore()
    assert await store.get_case("case_missing") is None
    assert await store.get_document("case_missing", "kfs") is None

    with pytest.raises(KeyError):
        await store.add_document(
            "case_missing", "kfs", "a.pdf", "application/pdf", b"%PDF-1.4"
        )

    case = await store.create_case(is_sample=True)
    await asyncio.gather(
        store.add_document(
            case.case_id, "kfs", "kfs.pdf", "application/pdf", b"%PDF-1.4"
        ),
        store.add_document(
            case.case_id, "statement", "stmt.pdf", "application/pdf", b"%PDF-1.4"
        ),
        store.add_document(
            case.case_id, "screenshot", "shot.png", "image/png", b"\x89PNG\r\n\x1a\n"
        ),
    )
    loaded = await store.get_case(case.case_id)
    assert loaded is not None
    assert set(loaded.documents.keys()) == {"kfs", "statement", "screenshot"}
    assert loaded.is_sample is True


def test_get_store_singleton_and_firestore_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.delenv("STORE", raising=False)
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("GCS_BUCKET", "")

    s1 = get_store()
    s2 = get_store()
    assert s1 is s2

    monkeypatch.setenv("STORE", "firestore")
    with pytest.raises(StorageBackendError, match="GCS_BUCKET"):
        get_store()

    reset_async_store()
    clear_config_cache()


def test_local_json_store_logs_warning_and_skips_corrupt_case_file(
    tmp_path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = LocalJsonCaseStore(tmp_path)
    token_hash = "deadbeef" * 8
    valid_session = CaseSession(
        session_id="sess_valid",
        case_id="case_valid_01",
        token_hash=token_hash,
        expires_at="2027-01-01T00:00:00Z",
    )
    store.create_case(
        CaseRecord(
            case_id="case_valid_01",
            expires_at="2027-01-01T00:00:00Z",
            sessions=[valid_session],
        )
    )
    (tmp_path / "cases" / "case_corrupt.json").write_text("{not valid json", encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="app.store"):
        found = store.find_session_by_token_hash(token_hash)

    assert found is not None
    assert found.session_id == "sess_valid"
    store_warnings = [
        r for r in caplog.records if r.name == "app.store" and r.levelno == logging.WARNING
    ]
    assert len(store_warnings) == 1
    msg = store_warnings[0].getMessage()
    assert "case_corrupt.json" in msg
    assert "JSONDecodeError" in msg
    assert token_hash not in caplog.text
    assert "{not valid json" not in caplog.text
