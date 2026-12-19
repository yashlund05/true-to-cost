"""Tests verifying honest AppConfig.gemini_configured semantics (BUG-10)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import AppConfig, clear_config_cache
from app.dependencies import init_store
from app.main import create_app

_MINIMAL_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
_DUMMY_KEY = "test-placeholder-not-real-key"
_DUMMY_MODEL = "gemini-test-extraction-model"
_DUMMY_DRAFT_MODEL = "gemini-test-drafting-model"


@pytest.fixture(autouse=True)
def _isolate_config_cache() -> Iterator[None]:
    clear_config_cache()
    yield
    clear_config_cache()


@pytest.mark.parametrize(
    ("api_key", "extraction_model", "drafting_model", "expected"),
    [
        (_DUMMY_KEY, _DUMMY_MODEL, "", True),
        (_DUMMY_KEY, _DUMMY_MODEL, _DUMMY_DRAFT_MODEL, True),
        (_DUMMY_KEY, "", "", False),
        (_DUMMY_KEY, "", _DUMMY_DRAFT_MODEL, False),
        ("", _DUMMY_MODEL, "", False),
        ("your-gemini-api-key-here", _DUMMY_MODEL, "", False),
        ("   ", _DUMMY_MODEL, "", False),
        (_DUMMY_KEY, "   ", "", False),
        ("   ", "   ", "", False),
    ],
)
def test_gemini_configured_requires_key_and_extraction_model(
    api_key: str,
    extraction_model: str,
    drafting_model: str,
    expected: bool,
) -> None:
    cfg = AppConfig(
        GEMINI_API_KEY=api_key,
        GEMINI_MODEL_EXTRACTION=extraction_model,
        GEMINI_MODEL_DRAFTING=drafting_model,
    )
    assert cfg.gemini_configured is expected


def test_health_endpoint_matches_gemini_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "true")

    # Key only, no extraction model -> must report False honestly
    monkeypatch.setenv("GEMINI_API_KEY", _DUMMY_KEY)
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "")
    clear_config_cache()
    app_key_only = create_app()
    init_store(AppConfig(STORAGE_MODE="memory", DEMO_FALLBACK_ENABLED=True))
    with TestClient(app_key_only) as client:
        res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["gemini_configured"] is False
    assert body["demo_fallback_enabled"] is True

    # Key + extraction model -> reports True
    monkeypatch.setenv("GEMINI_API_KEY", _DUMMY_KEY)
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", _DUMMY_MODEL)
    clear_config_cache()
    app_full = create_app()
    with TestClient(app_full) as client:
        res2 = client.get("/api/health")
    assert res2.status_code == 200
    assert res2.json()["gemini_configured"] is True


def test_extract_key_without_model_demo_fallback_disabled_returns_502(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("GEMINI_API_KEY", _DUMMY_KEY)
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "false")
    clear_config_cache()

    app = create_app()
    with TestClient(app) as client:
        created = client.post("/api/cases", json={"title": "Key Only No Model Test"})
        assert created.status_code == 201
        case_id = created.json()["case_id"]
        headers = {"X-Case-Session": created.json()["session_token"]}

        uploaded = client.post(
            f"/api/cases/{case_id}/documents",
            files=[("file", ("kfs.pdf", _MINIMAL_PDF, "application/pdf"))],
            data={"doc_type": "kfs"},
            headers=headers,
        )
        assert uploaded.status_code == 201

        extracted = client.post(
            f"/api/cases/{case_id}/extract",
            json={"force_reextract": False},
            headers=headers,
        )
        assert extracted.status_code == 502
        err = extracted.json()["error"]
        assert err["code"] == "GEMINI_UNAVAILABLE"


def test_extract_key_without_model_demo_fallback_enabled_uses_demo_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("GEMINI_API_KEY", _DUMMY_KEY)
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTION", "")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "true")
    clear_config_cache()

    syn_kfs = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "kfs.pdf"
    pdf_bytes = syn_kfs.read_bytes() if syn_kfs.is_file() else _MINIMAL_PDF

    app = create_app()
    with TestClient(app) as client:
        created = client.post("/api/cases", json={"title": "Key Only Fallback Test"})
        assert created.status_code == 201
        case_id = created.json()["case_id"]
        headers = {"X-Case-Session": created.json()["session_token"]}

        uploaded = client.post(
            f"/api/cases/{case_id}/documents",
            files=[("file", ("kfs.pdf", pdf_bytes, "application/pdf"))],
            data={"doc_type": "kfs"},
            headers=headers,
        )
        assert uploaded.status_code == 201

        extracted = client.post(
            f"/api/cases/{case_id}/extract",
            json={"force_reextract": False},
            headers=headers,
        )
        assert extracted.status_code == 200
        body = extracted.json()
        assert body["mode"] == "demo_fallback"
        assert any("DEMO FALLBACK" in w for w in body.get("warnings", []))
