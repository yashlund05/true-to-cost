"""Phase 9 backend integration & API reliability tests (AGENT-03 / p9c-backend).

Verifies:
1. Frozen 10-endpoint registration, route uniqueness, and unmounted legacy routers
   (`app/routes/cases.py` and `app/routes/draft.py`).
2. Startup/shutdown lifespan, store dependency injection, and fail-closed invalid
   configuration (`STORAGE_MODE=gcp` / `firestore_gcs` without `GCS_BUCKET`).
3. Standard `ErrorEnvelope` consistency across 400, 401, 403, 404, 405, 415, 422.
4. Security headers (`X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`).
5. Async/sync call compatibility across `main.py`, `dependencies.py`, and `case_service.py`.
"""

from __future__ import annotations

import inspect
from collections import Counter

import pytest
from app.config import AppConfig, clear_config_cache
from app.dependencies import (
    get_store,
    init_store,
    reset_rate_limiter,
    set_store_for_tests,
)
from app.main import create_app
from app.schemas import ErrorEnvelope
from app.services.case_service import CaseService
from app.store import InMemoryCaseStore, StorageBackendError
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

FROZEN_10_ENDPOINTS: set[tuple[str, str]] = {
    ("POST", "/api/cases"),
    ("POST", "/api/cases/{case_id}/documents"),
    ("POST", "/api/cases/{case_id}/extract"),
    ("PATCH", "/api/cases/{case_id}/extraction"),
    ("POST", "/api/cases/{case_id}/analyze"),
    ("POST", "/api/cases/{case_id}/approvals"),
    ("POST", "/api/cases/{case_id}/draft"),
    ("GET", "/api/cases/{case_id}"),
    ("POST", "/api/sample"),
    ("GET", "/api/health"),
}

MINIMAL_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _assert_error_envelope(response, expected_status: int) -> ErrorEnvelope:
    assert response.status_code == expected_status, (
        f"Expected HTTP {expected_status}, got {response.status_code}: {response.text}"
    )
    envelope = ErrorEnvelope.model_validate(response.json())
    assert envelope.error.code
    assert envelope.error.message
    assert isinstance(envelope.error.details, dict)
    assert envelope.error.request_id.startswith("req_")
    assert response.headers.get("X-Request-ID") == envelope.error.request_id
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    return envelope


@pytest.fixture
def isolated_app(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    clear_config_cache()
    reset_rate_limiter()
    store = InMemoryCaseStore()
    set_store_for_tests(store)
    app = create_app()
    yield app, store
    app.dependency_overrides.clear()
    set_store_for_tests(None)
    reset_rate_limiter()
    clear_config_cache()


@pytest.fixture
def client(isolated_app):
    app, _ = isolated_app
    with TestClient(app) as tc:
        yield tc


# ------------------------------------------------------------------------------
# 1. Route registration, uniqueness, and unmounted router checks
# ------------------------------------------------------------------------------


def test_frozen_ten_endpoints_registered_without_duplicates(isolated_app):
    app, _ = isolated_app
    api_routes = [
        r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/")
    ]
    counter: Counter[tuple[str, str]] = Counter()
    for route in api_routes:
        for method in route.methods or set():
            if method in {"HEAD", "OPTIONS"}:
                continue
            counter[(method, route.path)] += 1

    duplicates = {k: v for k, v in counter.items() if v > 1}
    assert duplicates == {}, f"Duplicate API routes detected: {duplicates}"

    missing = FROZEN_10_ENDPOINTS - set(counter.keys())
    assert missing == set(), f"Missing frozen endpoints: {missing}"


def test_legacy_routers_are_not_mounted(isolated_app):
    app, _ = isolated_app
    api_routes = [r for r in app.routes if isinstance(r, APIRoute)]

    for route in api_routes:
        module_name = getattr(route.endpoint, "__module__", "")
        assert module_name != "app.routes.cases", (
            f"Unmounted router app.routes.cases leaked: {route.path}"
        )
        assert module_name != "app.routes.draft", (
            f"Unmounted router app.routes.draft leaked: {route.path}"
        )

    paths = {r.path for r in api_routes}
    assert "/api/cases/{case_id}/audit" in paths


# ------------------------------------------------------------------------------
# 2. Lifespan, store DI, and invalid configuration fail-closed
# ------------------------------------------------------------------------------


def test_lifespan_initializes_store_and_health_reports_mode(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["storage_mode"] == "memory"
    assert body["durable"] is False
    assert body["demo_fallback_enabled"] is True


def test_store_dependency_injection_override(isolated_app):
    app, _ = isolated_app
    custom_store = InMemoryCaseStore()
    app.dependency_overrides[get_store] = lambda: custom_store

    with TestClient(app) as tc:
        created = tc.post("/api/cases", json={"title": "DI override test"})
        assert created.status_code == 201
        case_id = created.json()["case_id"]
        assert custom_store.get_case(case_id) is not None


@pytest.mark.parametrize("storage_mode", ["gcp", "firestore_gcs"])
def test_invalid_gcp_config_without_bucket_fails_closed(
    storage_mode: str, monkeypatch: pytest.MonkeyPatch
):
    cfg = AppConfig(APP_ENV="production", STORAGE_MODE=storage_mode, GCS_BUCKET="")
    with pytest.raises(StorageBackendError, match="GCS_BUCKET"):
        init_store(cfg)

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STORAGE_MODE", storage_mode)
    monkeypatch.setenv("GCS_BUCKET", "")
    clear_config_cache()
    set_store_for_tests(None)
    try:
        app = create_app()
        with pytest.raises(StorageBackendError, match="GCS_BUCKET"), TestClient(app):
            pass
    finally:
        set_store_for_tests(None)
        clear_config_cache()


def test_sample_endpoint_blocked_when_demo_fallback_disabled(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "false")
    clear_config_cache()
    reset_rate_limiter()
    set_store_for_tests(InMemoryCaseStore())
    try:
        app = create_app()
        with TestClient(app) as tc:
            resp = tc.post("/api/sample", json={"case_key": "case_a"})
            env = _assert_error_envelope(resp, 403)
            assert env.error.code == "DEMO_FALLBACK_DISABLED"
    finally:
        set_store_for_tests(None)
        reset_rate_limiter()
        clear_config_cache()


# ------------------------------------------------------------------------------
# 3. ErrorEnvelope consistency across 400 / 401 / 403 / 404 / 405 / 415 / 422
# ------------------------------------------------------------------------------


def test_error_envelope_401_missing_and_invalid_token(client: TestClient):
    env_missing = _assert_error_envelope(client.get("/api/cases/case_missing"), 401)
    assert env_missing.error.code == "UNAUTHORIZED"

    env_invalid = _assert_error_envelope(
        client.get("/api/cases/case_missing", headers={"X-Case-Session": "bad-token"}),
        401,
    )
    assert env_invalid.error.code == "UNAUTHORIZED"


def test_error_envelope_403_cross_case_and_404_deleted_case(isolated_app):
    app, _ = isolated_app
    with TestClient(app) as tc:
        c1 = tc.post("/api/cases", json={"title": "Case 1"}).json()
        c2 = tc.post("/api/cases", json={"title": "Case 2"}).json()

        env_403 = _assert_error_envelope(
            tc.get(
                f"/api/cases/{c2['case_id']}",
                headers={"X-Case-Session": c1["session_token"]},
            ),
            403,
        )
        assert env_403.error.code == "FORBIDDEN"

        # Delete case behind valid session: store no longer resolves session -> 401 UNAUTHORIZED
        # (avoids leaking whether a deleted case ID previously existed).
        from app.dependencies import _STORE_INSTANCE

        assert _STORE_INSTANCE is not None
        case_obj = _STORE_INSTANCE.get_case(c1["case_id"])
        assert case_obj is not None
        _STORE_INSTANCE._cases.pop(c1["case_id"], None)  # type: ignore[attr-defined]

        env_deleted = _assert_error_envelope(
            tc.get(
                f"/api/cases/{c1['case_id']}",
                headers={"X-Case-Session": c1["session_token"]},
            ),
            401,
        )
        assert env_deleted.error.code == "UNAUTHORIZED"


def test_error_envelope_400_404_405_415_422(client: TestClient):
    created = client.post("/api/cases", json={"title": "Error envelope matrix"})
    assert created.status_code == 201
    case_id = created.json()["case_id"]
    headers = {"X-Case-Session": created.json()["session_token"]}

    # 400: extract with no documents
    env_400_ext = _assert_error_envelope(
        client.post(f"/api/cases/{case_id}/extract", headers=headers, json={}),
        400,
    )
    assert env_400_ext.error.code == "NO_DOCUMENTS"

    # 400: analyze with no extraction
    env_400_an = _assert_error_envelope(
        client.post(f"/api/cases/{case_id}/analyze", headers=headers, json={}),
        400,
    )
    assert env_400_an.error.code == "NO_EXTRACTION"

    # 404: unknown sample key
    env_404_sample = _assert_error_envelope(
        client.post("/api/sample", json={"case_key": "unknown_key"}), 404
    )
    assert env_404_sample.error.code == "UNKNOWN_SAMPLE_KEY"

    # 404: unknown draft download
    env_404_draft = _assert_error_envelope(
        client.get(
            f"/api/cases/{case_id}/drafts/draft_missing/download?format=pdf",
            headers=headers,
        ),
        404,
    )
    assert env_404_draft.error.code == "DRAFT_NOT_FOUND"

    # 404: unknown API route
    _assert_error_envelope(client.get("/api/nonexistent-endpoint"), 404)

    # 405: method not allowed
    env_405 = _assert_error_envelope(client.delete("/api/health"), 405)
    assert env_405.error.code == "HTTP_405"

    # 415: unsupported media type upload
    env_415 = _assert_error_envelope(
        client.post(
            f"/api/cases/{case_id}/documents",
            headers=headers,
            files=[("file", ("notes.txt", b"hello world", "text/plain"))],
            data={"doc_type": "kfs"},
        ),
        415,
    )
    assert env_415.error.code

    # 422: schema validation failure
    env_422_schema = _assert_error_envelope(
        client.post(
            f"/api/cases/{case_id}/approvals", headers=headers, json={"bad_field": 123}
        ),
        422,
    )
    assert env_422_schema.error.code == "VALIDATION_ERROR"

    # 422: doc_type count mismatch
    env_422_mismatch = _assert_error_envelope(
        client.post(
            f"/api/cases/{case_id}/documents",
            headers=headers,
            files=[
                ("file", ("a.pdf", MINIMAL_PDF, "application/pdf")),
                ("file", ("b.pdf", MINIMAL_PDF, "application/pdf")),
                ("file", ("c.pdf", MINIMAL_PDF, "application/pdf")),
            ],
            data={"doc_type": ["kfs", "statement"]},
        ),
        422,
    )
    assert env_422_mismatch.error.code == "DOC_TYPE_COUNT_MISMATCH"


# ------------------------------------------------------------------------------
# 4. Async/sync compatibility & full sample lifecycle check
# ------------------------------------------------------------------------------


def test_async_sync_endpoint_and_service_signatures(isolated_app):
    app, _ = isolated_app
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/"):
            if route.path == "/api/cases/{case_id}/documents":
                assert inspect.iscoroutinefunction(route.endpoint)
            else:
                assert not inspect.iscoroutinefunction(route.endpoint), (
                    f"Unexpected async route handler: {route.path}"
                )

    for name, method in inspect.getmembers(CaseService, predicate=inspect.isfunction):
        if name.startswith("_"):
            continue
        assert not inspect.iscoroutinefunction(method), (
            f"CaseService.{name} should remain sync"
        )


def test_sample_case_approval_gate_draft_download_and_revoke_lifecycle(
    client: TestClient,
):
    sample = client.post("/api/sample", json={"case_key": "case_a"})
    assert sample.status_code == 201
    case_id = sample.json()["case_id"]
    headers = {"X-Case-Session": sample.json()["session_token"]}

    detail = client.get(f"/api/cases/{case_id}", headers=headers)
    assert detail.status_code == 200
    findings = detail.json()["findings"]
    assert len(findings) > 0
    finding_ids = [f["finding_id"] for f in findings]

    # Draft before approval must return 403 ErrorEnvelope
    blocked = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": finding_ids},
    )
    _assert_error_envelope(blocked, 403)

    # Approve and draft
    appr = client.post(
        f"/api/cases/{case_id}/approvals",
        headers=headers,
        json={
            "approved_finding_ids": finding_ids,
            "rejected_finding_ids": [],
            "confirmed_accuracy": True,
            "borrower_name": "Test Borrower",
        },
    )
    assert appr.status_code == 200

    drafted = client.post(
        f"/api/cases/{case_id}/draft",
        headers=headers,
        json={"draft_type": "bank_grievance", "finding_ids": finding_ids},
    )
    assert drafted.status_code == 201
    draft_id = drafted.json()["draft"]["draft_id"]

    pdf_resp = client.get(
        f"/api/cases/{case_id}/drafts/{draft_id}/download?format=pdf", headers=headers
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    revoked = client.post(f"/api/cases/{case_id}/auth/revoke", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json() == {"status": "revoked", "case_id": case_id}

    after_revoke = client.get(f"/api/cases/{case_id}", headers=headers)
    env_revoked = _assert_error_envelope(after_revoke, 401)
    assert env_revoked.error.code == "SESSION_REVOKED"
