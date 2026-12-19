"""Route tests for backend.app.routes.cases on a bare FastAPI app."""

from __future__ import annotations

import pytest
from app.config import clear_config_cache
from app.extract import ExtractionError
from app.routes.cases import get_case_store, router
from app.store import MemoryStore
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture()
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    store = MemoryStore()
    app.dependency_overrides[get_case_store] = lambda: store
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def test_create_upload_and_get_persists_state_without_bytes(client: TestClient) -> None:
    res = client.post("/api/cases")
    assert res.status_code == 201
    case_id = res.json()["case_id"]

    pdf_bytes = b"%PDF-1.4\n1 0 obj <<>> endobj\n%%EOF"
    up = client.post(
        f"/api/cases/{case_id}/documents",
        data={"kind": "kfs"},
        files={"file": ("kfs.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    assert up.json()["document"]["kind"] == "kfs"
    assert "data" not in up.json()["document"]

    fetched = client.get(f"/api/cases/{case_id}")
    assert fetched.status_code == 200
    body = fetched.json()
    assert body["case_id"] == case_id
    assert len(body["documents"]) == 1
    assert body["documents"][0]["kind"] == "kfs"
    assert body["documents"][0]["size_bytes"] == len(pdf_bytes)
    assert "data" not in body["documents"][0]
    assert body["extraction"] is None
    assert body["fallback"] is False


def test_status_codes_404_422_415_413_409_502(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 404 unknown case
    assert client.get("/api/cases/unknown").status_code == 404
    assert (
        client.post(
            "/api/cases/unknown/documents",
            data={"kind": "kfs"},
            files={"file": ("kfs.pdf", b"%PDF-1.4", "application/pdf")},
        ).status_code
        == 404
    )
    assert client.post("/api/cases/unknown/extract").status_code == 404

    case_id = client.post("/api/cases").json()["case_id"]

    # 422 bad kind
    res_422 = client.post(
        f"/api/cases/{case_id}/documents",
        data={"kind": "unknown_kind"},
        files={"file": ("kfs.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert res_422.status_code == 422

    # 415 bad declared MIME
    res_415_mime = client.post(
        f"/api/cases/{case_id}/documents",
        data={"kind": "kfs"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res_415_mime.status_code == 415

    # 415 magic-byte mismatch (declares PDF, sends HTML)
    res_415_magic = client.post(
        f"/api/cases/{case_id}/documents",
        data={"kind": "kfs"},
        files={"file": ("fake.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert res_415_magic.status_code == 415

    # 413 too large (> max_upload_bytes)
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    clear_config_cache()
    oversized = b"%PDF-1.4" + b"0" * (1024 * 1024 + 10)
    res_413 = client.post(
        f"/api/cases/{case_id}/documents",
        data={"kind": "kfs"},
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert res_413.status_code == 413
    monkeypatch.delenv("MAX_UPLOAD_MB", raising=False)
    clear_config_cache()

    # Upload 2 of 3 docs -> 409 on /extract
    assert (
        client.post(
            f"/api/cases/{case_id}/documents",
            data={"kind": "kfs"},
            files={"file": ("kfs.pdf", b"%PDF-1.4\nkfs", "application/pdf")},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/cases/{case_id}/documents",
            data={"kind": "statement"},
            files={"file": ("stmt.pdf", b"%PDF-1.4\nstmt", "application/pdf")},
        ).status_code
        == 201
    )
    assert client.post(f"/api/cases/{case_id}/extract").status_code == 409

    # Upload 3rd doc (JPEG magic bytes), force ExtractionError -> 502 safe message
    assert (
        client.post(
            f"/api/cases/{case_id}/documents",
            data={"kind": "screenshot"},
            files={"file": ("shot.jpg", b"\xff\xd8\xff\xe0jpeg", "image/jpeg")},
        ).status_code
        == 201
    )

    async def _boom(cid: str, st: object) -> None:
        raise ExtractionError("secret stack trace 234567890123")

    monkeypatch.setattr("app.routes.cases.extract_case", _boom)
    res_502 = client.post(f"/api/cases/{case_id}/extract")
    assert res_502.status_code == 502
    assert "234567890123" not in res_502.text
    assert "Traceback" not in res_502.text


def test_sample_to_extract_happy_path_cached_mode(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("USE_CACHED_EXTRACTION", "true")
    clear_config_cache()

    sample_res = client.post("/api/sample")
    assert sample_res.status_code == 201
    body = sample_res.json()
    case_id = body["case_id"]
    assert {d["kind"] for d in body["documents"]} == {"kfs", "statement", "screenshot"}

    ext_res = client.post(f"/api/cases/{case_id}/extract")
    assert ext_res.status_code == 200
    ext_body = ext_res.json()
    assert ext_body["fallback"] is True
    assert ext_body["extraction"]["kfs"]["principal_amount_inr"] == 500000.0

    get_res = client.get(f"/api/cases/{case_id}")
    assert get_res.status_code == 200
    assert get_res.json()["fallback"] is True
    assert get_res.json()["extraction"]["kfs"]["principal_amount_inr"] == 500000.0

    clear_config_cache()
