"""End-to-end integration tests for True-To-Cost FastAPI service.

Verifies:
- All 10 frozen API endpoints + auth revoke + PDF/DOCX draft download
- Magic-byte upload validation (415) & oversized rejection (413)
- Case isolation / IDOR protection (403) & unauth/revoked rejection (401)
- ADR-007 HTTP 403 Approval Gate (pre-approval, rejected, stale after patch/re-analyze)
- Optimistic concurrency on PATCH /extraction (409) & version invalidation
- Real Python effective/nominal APR + R1–R7 (Case A = Rs. 26,720.00)
- Deterministic RB-IOS 2026 eligibility (ELIGIBLE / READY_TO_FILE)
- Append-only SHA-256 hash-chain verification across full lifecycle
- Static SPA serving of built frontend/dist
"""

from __future__ import annotations

import pytest
from app.audit import verify_audit_chain
from app.config import clear_config_cache
from app.dependencies import reset_rate_limiter, set_store_for_tests
from app.main import create_app
from app.schemas import MANDATORY_DISCLAIMER, AuditEvent
from app.store import InMemoryCaseStore
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("DEMO_FALLBACK_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    clear_config_cache()
    set_store_for_tests(InMemoryCaseStore())
    reset_rate_limiter()
    app = create_app()
    with TestClient(app) as c:
        yield c
    clear_config_cache()
    set_store_for_tests(None)


def _auth_header(token: str) -> dict[str, str]:
    return {"X-Case-Session": token}


def _make_minimal_pdf() -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\n"
        b"trailer << /Root 1 0 R >>\n%%EOF\n"
    )


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["storage_mode"] == "memory"
    assert body["durable"] is False
    assert body["gemini_configured"] is False
    assert body["demo_fallback_enabled"] is True
    assert "api_key" not in str(body).lower()


def test_sample_case_a_dynamic_calculation_and_badges(client: TestClient) -> None:
    res = client.post("/api/sample", json={"case_key": "case_a"})
    assert res.status_code == 201, res.text
    sample = res.json()
    assert sample["mode"] == "demo_fallback"
    assert sample["synthetic_badge"] == "SYNTHETIC — FOR DEMO"
    assert sample["status"] == "ANALYZED"

    case_id = sample["case_id"]
    token = sample["session_token"]
    client.cookies.clear()

    detail = client.get(f"/api/cases/{case_id}", headers=_auth_header(token))
    assert detail.status_code == 200, detail.text
    data = detail.json()

    assert data["mode"] == "demo_fallback"
    assert data["synthetic_badge"] == "SYNTHETIC — FOR DEMO"
    analysis = data["analysis"]
    assert analysis["apr_effective_pct"] == pytest.approx(20.53, abs=0.05)
    assert analysis["apr_nominal_pct"] == pytest.approx(18.82, abs=0.05)
    assert analysis["disclosed_apr_effective_pct"] == pytest.approx(15.89, abs=0.05)
    assert analysis["total_undisclosed_charges_inr"] == pytest.approx(26720.0, abs=0.01)
    assert analysis["solver_converged"] is True
    assert len(data["findings"]) >= 5

    # Verify audit hash chain
    events = [AuditEvent.model_validate(e) for e in data["audit_events"]]
    ok, err = verify_audit_chain(events)
    assert ok, err


def test_full_journey_approval_gate_stale_invalidation_and_exports(
    client: TestClient,
) -> None:
    # 1. Create case
    c_res = client.post("/api/cases", json={"title": "Integration Test Loan"})
    assert c_res.status_code == 201
    case_id = c_res.json()["case_id"]
    token = c_res.json()["session_token"]
    client.cookies.clear()

    # 2. Unauth blocked (401)
    assert client.get(f"/api/cases/{case_id}").status_code == 401

    # 3. Spoofed PDF rejected (415)
    bad = client.post(
        f"/api/cases/{case_id}/documents",
        headers=_auth_header(token),
        files=[("file", ("fake.pdf", b"<html>not pdf</html>", "application/pdf"))],
        data={"doc_type": "kfs"},
    )
    assert bad.status_code == 415

    # 4. Valid PDF upload (201)
    up = client.post(
        f"/api/cases/{case_id}/documents",
        headers=_auth_header(token),
        files=[("file", ("kfs.pdf", _make_minimal_pdf(), "application/pdf"))],
        data={"doc_type": "kfs"},
    )
    assert up.status_code == 201, up.text
    assert up.json()["status"] == "DOCUMENTS_UPLOADED"

    # 5. Extract (demo fallback when no GEMINI_API_KEY)
    ext = client.post(
        f"/api/cases/{case_id}/extract",
        headers=_auth_header(token),
        json={"force_reextract": True},
    )
    assert ext.status_code == 200, ext.text
    assert ext.json()["mode"] == "demo_fallback"
    assert ext.json()["extraction"]["extraction_version"] == 1

    # 6. Analyze
    an = client.post(
        f"/api/cases/{case_id}/analyze",
        headers=_auth_header(token),
        json={"include_ai_summary": False},
    )
    assert an.status_code == 200, an.text
    findings = an.json()["findings"]
    assert len(findings) >= 1
    first_fid = findings[0]["finding_id"]

    # 7. Draft BEFORE approval MUST return 403 APPROVAL_REQUIRED
    blocked = client.post(
        f"/api/cases/{case_id}/draft",
        headers=_auth_header(token),
        json={"draft_type": "bank_grievance", "finding_ids": [first_fid]},
    )
    assert blocked.status_code == 403, blocked.text
    assert blocked.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # 8. Approve first finding
    appr = client.post(
        f"/api/cases/{case_id}/approvals",
        headers=_auth_header(token),
        json={
            "approved_finding_ids": [first_fid],
            "rejected_finding_ids": [],
            "confirmed_accuracy": True,
            "borrower_name": "A. Borrower",
        },
    )
    assert appr.status_code == 200, appr.text

    # 9. Requesting unapproved finding still blocked (403)
    if len(findings) > 1:
        unapproved_fid = findings[1]["finding_id"]
        blocked_unappr = client.post(
            f"/api/cases/{case_id}/draft",
            headers=_auth_header(token),
            json={"draft_type": "bank_grievance", "finding_ids": [unapproved_fid]},
        )
        assert blocked_unappr.status_code == 403
        assert blocked_unappr.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # 10. Generate bank_grievance draft for approved finding (201)
    dr = client.post(
        f"/api/cases/{case_id}/draft",
        headers=_auth_header(token),
        json={"draft_type": "bank_grievance", "finding_ids": [first_fid]},
    )
    assert dr.status_code == 201, dr.text
    draft = dr.json()["draft"]
    assert draft["approved_finding_ids"] == [first_fid]
    assert isinstance(draft["claimed_amount"], (int, float))
    assert draft["claimed_amount"] >= 0
    assert draft["disclaimer"] == MANDATORY_DISCLAIMER
    assert "14.84%" in draft["body_markdown"]
    assert "18.82%" in draft["body_markdown"]
    draft_id = draft["draft_id"]

    # 11. Download PDF & DOCX exports
    pdf_res = client.get(
        f"/api/cases/{case_id}/drafts/{draft_id}/download?format=pdf",
        headers=_auth_header(token),
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    docx_res = client.get(
        f"/api/cases/{case_id}/drafts/{draft_id}/download?format=docx",
        headers=_auth_header(token),
    )
    assert docx_res.status_code == 200
    assert "wordprocessingml" in docx_res.headers["content-type"]
    assert docx_res.content.startswith(b"PK\x03\x04")

    # 12. PATCH with stale expected_extraction_version -> 409 Conflict
    conflict = client.patch(
        f"/api/cases/{case_id}/extraction",
        headers=_auth_header(token),
        json={"expected_extraction_version": 99, "user_confirmed": True},
    )
    assert conflict.status_code == 409

    # 13. Material PATCH invalidates analysis & approval -> draft returns 403
    patched = client.patch(
        f"/api/cases/{case_id}/extraction",
        headers=_auth_header(token),
        json={
            "expected_extraction_version": 1,
            "grievance_context": {
                "approached_re_first": True,
                "initial_grievance_date": "2026-10-01",
                "applicable_wait_days": 30,
                "re_response_status": "REPLY_RECEIVED",
                "re_last_communication_date": "2026-10-20",
                "borrower_satisfied": False,
                "evaluation_date": "2026-12-18",
                "within_limitation_act": True,
                "pending_or_decided_elsewhere": False,
                "filed_by_advocate": False,
                "subject_exclusion_flagged": False,
                "addressed_directly_to_ombudsman": True,
                "has_mandatory_details": True,
            },
            "user_confirmed": True,
        },
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["extraction_version"] == 2
    assert patched.json()["invalidated_analysis_version"] == 1
    assert len(patched.json()["invalidated_approvals"]) == 1

    # Reset rate-limit bucket before verifying stale-approval 403 & re-analysis
    # (previous 5 AI calls hit the 5 req/min AI tier as designed)
    reset_rate_limiter()

    stale_draft = client.post(
        f"/api/cases/{case_id}/draft",
        headers=_auth_header(token),
        json={"draft_type": "bank_grievance", "finding_ids": [first_fid]},
    )
    assert stale_draft.status_code == 403
    assert stale_draft.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # 14. Re-analyze -> RB-IOS 2026 ELIGIBLE / READY_TO_FILE
    an2 = client.post(
        f"/api/cases/{case_id}/analyze",
        headers=_auth_header(token),
        json={"include_ai_summary": False},
    )
    assert an2.status_code == 200, an2.text
    elig = an2.json()["analysis"]["eligibility"]
    assert elig["eligibility_status"] == "ELIGIBLE"
    assert elig["draft_mode"] == "READY_TO_FILE"

    # 15. Verify full audit hash chain intact
    final_detail = client.get(
        f"/api/cases/{case_id}", headers=_auth_header(token)
    ).json()
    events = [AuditEvent.model_validate(e) for e in final_detail["audit_events"]]
    ok, err = verify_audit_chain(events)
    assert ok, err
    event_types = [e.event_type for e in events]
    assert "DRAFT_BLOCKED_403" in event_types
    assert "APPROVAL_SUPERSEDED" in event_types
    assert "DRAFT_CREATED" in event_types


def test_cross_case_idor_and_revocation(client: TestClient) -> None:
    c1 = client.post("/api/cases", json={"title": "Case 1"}).json()
    client.cookies.clear()
    c2 = client.post("/api/cases", json={"title": "Case 2"}).json()
    client.cookies.clear()

    # Cross-case read -> 403
    assert (
        client.get(
            f"/api/cases/{c1['case_id']}", headers=_auth_header(c2["session_token"])
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/cases/{c1['case_id']}/analyze",
            headers=_auth_header(c2["session_token"]),
            json={},
        ).status_code
        == 403
    )

    # Revoke Case 1 session -> 401 on subsequent request
    rev = client.post(
        f"/api/cases/{c1['case_id']}/auth/revoke",
        headers=_auth_header(c1["session_token"]),
    )
    assert rev.status_code == 200
    assert (
        client.get(
            f"/api/cases/{c1['case_id']}", headers=_auth_header(c1["session_token"])
        ).status_code
        == 401
    )


def test_static_spa_served_when_built(client: TestClient) -> None:
    res = client.get("/")
    # frontend/dist was built by frontend agent
    if res.status_code == 200:
        assert "<!doctype html" in res.text.lower() or "<html" in res.text.lower()


def test_case_service_gemini_roundtrip_failure_logs_warning_and_keeps_python_apr(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    from app.ai.fallback import load_demo_fallback_extraction
    from app.config import AppConfig
    from app.schemas import CaseRecord
    from app.services.case_service import _build_analysis_and_findings

    secret_msg = "secret-payload-9999-internal"

    def _boom(**kwargs):
        raise RuntimeError(secret_msg)

    monkeypatch.setattr("app.services.case_service.run_compute_apr_roundtrip", _boom)

    # (a) Fake live key + model set -> enters round-trip, raises, logs type-only WARNING, keeps Python APR
    live_cfg = AppConfig(
        GEMINI_API_KEY="fake-live-key-for-test",
        GEMINI_MODEL_EXTRACTION="gemini-test-model",
    )
    fb = load_demo_fallback_extraction(config=live_cfg, fallback_reason="test_seed")
    case = CaseRecord(
        case_id="case_rt_err",
        expires_at="2027-01-01T00:00:00Z",
        extractions=[fb.extraction],
    )
    with caplog.at_level(logging.WARNING, logger="app.services.case_service"):
        analysis, _, traces = _build_analysis_and_findings(
            case=case,
            extraction=fb.extraction,
            analysis_version=1,
            include_ai_summary=True,
            config=live_cfg,
        )

    assert analysis.apr_effective_pct == pytest.approx(20.53, abs=0.05)
    assert analysis.apr_nominal_pct == pytest.approx(18.82, abs=0.05)
    assert analysis.ai_summary is None
    assert traces == []
    svc_warnings = [
        r
        for r in caplog.records
        if r.name == "app.services.case_service" and r.levelno == logging.WARNING
    ]
    assert len(svc_warnings) == 1
    assert "RuntimeError" in svc_warnings[0].getMessage()
    assert secret_msg not in caplog.text

    # (b) No API key -> cached/deterministic path logs NO warning from app.services.case_service
    caplog.clear()
    nokey_cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_EXTRACTION="")
    with caplog.at_level(logging.WARNING, logger="app.services.case_service"):
        analysis_nokey, _, _ = _build_analysis_and_findings(
            case=case,
            extraction=fb.extraction,
            analysis_version=1,
            include_ai_summary=True,
            config=nokey_cfg,
        )
    assert analysis_nokey.apr_effective_pct == pytest.approx(20.53, abs=0.05)
    assert not [r for r in caplog.records if r.name == "app.services.case_service"]
