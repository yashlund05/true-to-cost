"""Unit tests for Phase 3 parallel async extraction (backend.app.extract.extract_case)."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from app.config import AppConfig, clear_config_cache
from app.extract import (
    DocumentInput,
    ExtractionError,
    extract_case,
    extract_case_documents,
)
from app.schemas import KFS, DocumentType, Screenshot, SourceRef, Statement
from app.store import MemoryStore


class _FakeAsyncModels:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[dict[str, Any]] = []
        self.in_flight = 0
        self.max_in_flight = 0

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0.01)
            return await self._handler(model=model, contents=contents, config=config)
        finally:
            self.in_flight -= 1


class _FakeAsyncClient:
    def __init__(self, handler) -> None:
        self.aio = SimpleNamespace(models=_FakeAsyncModels(handler))


async def _seed_three_docs(
    store: MemoryStore,
    *,
    is_sample: bool,
    kfs_filename: str = "kfs.pdf",
) -> str:
    case = await store.create_case(is_sample=is_sample)
    await store.add_document(
        case.case_id, "kfs", kfs_filename, "application/pdf", b"%PDF-1.4\nkfs"
    )
    await store.add_document(
        case.case_id, "statement", "stmt.pdf", "application/pdf", b"%PDF-1.4\nstmt"
    )
    await store.add_document(
        case.case_id, "screenshot", "shot.png", "image/png", b"\x89PNG\r\n\x1a\nshot"
    )
    return case.case_id


@pytest.mark.asyncio
async def test_extract_case_parallel_model_temp_schema_and_pii_masking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "gemini-2.5-flash")
    monkeypatch.delenv("USE_CACHED_EXTRACTION", raising=False)
    clear_config_cache()

    store = MemoryStore()
    case_id = await _seed_three_docs(
        store,
        is_sample=False,
        kfs_filename="kfs_234567890123_ABCDE1234F_9876543210_00123456789012.pdf",
    )

    async def handler(*, model: str, contents: Any, config: Any) -> Any:
        schema_title = (config.response_json_schema or {}).get("title")
        if schema_title == "KFS":
            payload = KFS(
                lender_name="Meridian FinServe Ltd.",
                principal_amount_inr=500000.0,
                source_refs=[
                    SourceRef(
                        document_id="doc-kfs",
                        doc_type=DocumentType.kfs,
                        page=1,
                        quote="₹5,00,000.00",
                    )
                ],
            ).model_dump_json()
        elif schema_title == "Statement":
            payload = Statement(
                bank_name="Horizon Bank",
                account_id_masked="00123456789012",
                disbursal_amount_inr=494000.0,
                source_refs=[
                    SourceRef(
                        document_id="doc-stmt",
                        doc_type=DocumentType.statement,
                        page=1,
                        quote="494,000",
                    )
                ],
            ).model_dump_json()
        else:
            payload = Screenshot(
                app_or_platform="Meridian Instant",
                source_refs=[
                    SourceRef(
                        document_id="doc-shot",
                        doc_type=DocumentType.screenshot,
                        page=1,
                        quote="Zero hidden",
                    )
                ],
            ).model_dump_json()
        return SimpleNamespace(text=payload)

    fake_client = _FakeAsyncClient(handler)
    extraction, fallback = await extract_case(case_id, store, client=fake_client)

    assert fallback is False
    assert extraction.kfs.principal_amount_inr == 500000.0
    assert extraction.statement.account_id_masked == "XXXXXXXXXX9012"

    models_api = fake_client.aio.models
    assert len(models_api.calls) == 3
    assert models_api.max_in_flight == 3  # proves parallel asyncio.gather execution

    seen_schemas = {
        (c["config"].response_json_schema or {}).get("title") for c in models_api.calls
    }
    assert seen_schemas == {"KFS", "Statement", "Screenshot"}

    for call in models_api.calls:
        assert call["model"] == "gemini-2.5-flash"
        assert call["config"].temperature == 0
        text_parts = [p for p in call["contents"] if isinstance(p, str)]
        combined = " ".join(text_parts)
        assert "234567890123" not in combined
        assert "ABCDE1234F" not in combined
        assert "9876543210" not in combined
        assert "00123456789012" not in combined

    clear_config_cache()


@pytest.mark.asyncio
async def test_extract_case_retries_once_then_falls_back_for_sample(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "gemini-2.5-flash")
    monkeypatch.delenv("USE_CACHED_EXTRACTION", raising=False)
    clear_config_cache()

    store = MemoryStore()
    case_id = await _seed_three_docs(store, is_sample=True)

    async def failing_handler(*, model: str, contents: Any, config: Any) -> Any:
        raise TimeoutError("simulated timeout")

    fake_client = _FakeAsyncClient(failing_handler)
    extraction, fallback = await extract_case(case_id, store, client=fake_client)

    assert fallback is True
    assert extraction.kfs.principal_amount_inr == 500000.0
    # Each of the 3 docs attempted twice (initial + 1 retry) = 6 calls
    assert len(fake_client.aio.models.calls) == 6
    clear_config_cache()


@pytest.mark.asyncio
async def test_extract_case_never_returns_cached_for_non_sample(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "gemini-2.5-flash")
    monkeypatch.setenv("USE_CACHED_EXTRACTION", "true")
    clear_config_cache()

    store = MemoryStore()
    case_id = await _seed_three_docs(store, is_sample=False)

    async def failing_handler(*, model: str, contents: Any, config: Any) -> Any:
        raise ValueError("invalid model output")

    fake_client = _FakeAsyncClient(failing_handler)
    with pytest.raises(ExtractionError):
        await extract_case(case_id, store, client=fake_client)

    # Non-sample case must never have cached extraction saved
    loaded = await store.get_case(case_id)
    assert loaded is not None
    assert loaded.extraction is None
    assert loaded.fallback is False
    clear_config_cache()


def test_extract_case_documents_logs_type_only_on_unexpected_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_msg = "secret-pan-ABCDE1234F-boom"

    class _FakeSyncClient:
        is_configured = True

        def generate_json(self, **kwargs: Any) -> dict[str, Any]:
            raise RuntimeError(secret_msg)

    doc = DocumentInput(
        document_id="doc_kfs_err",
        doc_type=DocumentType.kfs,
        filename="kfs.pdf",
        content_type="application/pdf",
        data=b"%PDF-1.4\nkfs",
    )
    cfg = AppConfig(GEMINI_API_KEY="fake-key", GEMINI_MODEL_EXTRACTION="gemini-test-flash")

    with caplog.at_level(logging.WARNING, logger="app.extract"):
        result = extract_case_documents(
            case_id="case_extract_err",
            documents=[doc],
            config=cfg,
            gemini_client=_FakeSyncClient(),  # type: ignore[arg-type]
            allow_demo_fallback=False,
        )

    assert result.document_statuses["doc_kfs_err"] == "failed"
    extract_warnings = [
        r for r in caplog.records if r.name == "app.extract" and r.levelno == logging.WARNING
    ]
    assert len(extract_warnings) == 1
    msg = extract_warnings[0].getMessage()
    assert "RuntimeError" in msg
    assert "doc_kfs_err" in msg
    assert secret_msg not in caplog.text
