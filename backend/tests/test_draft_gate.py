"""Route & approval-gate tests for Phase 6A (backend/app/routes/draft.py)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app.approvals import record_approval
from app.audit import AuditLogger
from app.config import AppConfig
from app.routes.draft import (
    get_audit_logger_dep,
    get_draft_config,
    get_sync_store,
    router,
)
from app.schemas import (
    KFS,
    Analysis,
    CaseRecord,
    ConsentStatus,
    DraftMode,
    EligibilityDecision,
    EligibilityStatus,
    Extraction,
    FeeItem,
    Finding,
    FindingSeverity,
    Statement,
)
from app.store import InMemoryCaseStore
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _build_app(store: InMemoryCaseStore, audit: AuditLogger) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_DRAFTING="")
    app.dependency_overrides[get_sync_store] = lambda: store
    app.dependency_overrides[get_audit_logger_dep] = lambda: audit
    app.dependency_overrides[get_draft_config] = lambda: cfg
    return TestClient(app)


def _seed_case(
    store: InMemoryCaseStore,
    case_id: str = "case_gate_01",
    *,
    with_analysis: bool = True,
) -> None:
    extraction = Extraction(
        kfs=KFS(
            lender_name="Meridian FinServe Ltd.",
            loan_account_masked="XXXX-4821",
            principal_amount_inr=500000.0,
            tenure_months=36,
            emi_amount_inr=17086.0,
            disclosed_apr_pct=14.84,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=6000.0)],
            grievance_officer="Priya Nair",
        ),
        statement=Statement(disbursal_date="2026-11-05", disbursal_amount_inr=494000.0),
    )
    analyses = (
        [
            Analysis(
                analysis_version=1,
                extraction_version=1,
                disclosed_apr_pct=14.84,
                disclosed_apr_nominal_pct=14.84,
                apr_nominal_pct=18.82,
                disclosed_apr_effective_pct=15.89,
                apr_effective_pct=20.53,
                net_disbursed_inr=467280.0,
                total_undisclosed_charges_inr=26720.0,
                cash_flows_inr=[467280.0] + [-17086.0] * 36,
                solver_converged=True,
                eligibility=EligibilityDecision(
                    eligibility_status=EligibilityStatus.NOT_YET_ELIGIBLE,
                    draft_mode=DraftMode.PRELIMINARY_DRAFT,
                    reason="RE not approached.",
                    rule_applied="RULE_01",
                ),
            )
        ]
        if with_analysis
        else []
    )
    findings = (
        [
            Finding(
                finding_id="fnd_R1_01",
                case_id=case_id,
                analysis_version=1,
                rule_id="R1",
                title="Statement debit absent from KFS (Doc fee)",
                severity=FindingSeverity.MEDIUM,
                consent_status=ConsentStatus.NOT_FOUND,
                amount_impact_inr=4000.0,
                summary="Doc fee debit.",
            ),
            Finding(
                finding_id="fnd_R1_02",
                case_id=case_id,
                analysis_version=1,
                rule_id="R1",
                title="Statement debit absent from KFS (Insurance)",
                severity=FindingSeverity.HIGH,
                consent_status=ConsentStatus.NOT_FOUND,
                amount_impact_inr=11800.0,
                summary="Insurance debit.",
            ),
        ]
        if with_analysis
        else []
    )
    store.create_case(
        CaseRecord(
            case_id=case_id,
            expires_at="2027-01-01T00:00:00Z",
            extractions=[extraction],
            analyses=analyses,
            findings=findings,
        )
    )


def test_zero_approvals_returns_403_and_fake_body_ignored() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store)
    client = _build_app(store, audit)

    resp = client.post(
        "/api/cases/case_gate_01/draft",
        json={
            "approved": True,
            "approved_finding_ids": ["fnd_R1_01", "fnd_R1_02"],
            "approval": {"confirmed_accuracy": True},
        },
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "APPROVAL_REQUIRED"


def test_approve_then_reject_returns_403() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store)
    client = _build_app(store, audit)

    r1 = client.post(
        "/api/cases/case_gate_01/approvals",
        json={"finding_id": "fnd_R1_01", "decision": "approve", "note": "ok"},
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/api/cases/case_gate_01/approvals",
        json={"finding_id": "fnd_R1_01", "decision": "reject", "note": "not sure"},
    )
    assert r2.status_code == 200

    r3 = client.post("/api/cases/case_gate_01/draft")
    assert r3.status_code == 403
    assert r3.json()["detail"]["code"] == "APPROVAL_REQUIRED"


def test_staleness_returns_409_analysis_changed() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store)
    client = _build_app(store, audit)

    assert (
        client.post(
            "/api/cases/case_gate_01/approvals",
            json={"finding_id": "fnd_R1_01", "decision": "approve"},
        ).status_code
        == 200
    )

    case = store.get_case("case_gate_01")
    assert case is not None
    case.analyses[-1] = case.analyses[-1].model_copy(update={"apr_nominal_pct": 19.50})
    store.save_case(case)

    resp = client.post("/api/cases/case_gate_01/draft")
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "ANALYSIS_CHANGED"


def test_no_analysis_409_unknown_case_404_unknown_finding_422() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_no_ana", with_analysis=False)
    client = _build_app(store, audit)

    assert client.post("/api/cases/missing/draft").status_code == 404
    assert (
        client.post(
            "/api/cases/missing/approvals",
            json={"finding_id": "x", "decision": "approve"},
        ).status_code
        == 404
    )
    assert client.post("/api/cases/case_no_ana/draft").status_code == 409
    assert (
        client.post(
            "/api/cases/case_no_ana/approvals",
            json={"finding_id": "x", "decision": "approve"},
        ).status_code
        == 409
    )

    _seed_case(store, "case_ok", with_analysis=True)
    bad = client.post(
        "/api/cases/case_ok/approvals",
        json={"finding_id": "fnd_NOPE", "decision": "approve"},
    )
    assert bad.status_code == 422


def test_audit_endpoint_verifies_chain_and_concurrent_approvals() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_conc")
    client = _build_app(store, audit)

    def _submit(i: int) -> None:
        record_approval(
            store,
            audit,
            "case_conc",
            finding_id="fnd_R1_01" if i % 2 == 0 else "fnd_R1_02",
            decision="approve" if i % 3 != 0 else "reject",
            note=f"evt {i}",
        )

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(_submit, range(10)))

    resp = client.get("/api/cases/case_conc/audit")
    assert resp.status_code == 200
    data = resp.json()
    assert data["chain_valid"] is True
    assert data["error"] is None
    assert len(data["events"]) == 10
    assert client.get("/api/cases/unknown/audit").status_code == 404


def test_approved_route_returns_200_draft_payload() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_draft_ok")
    client = _build_app(store, audit)

    assert (
        client.post(
            "/api/cases/case_draft_ok/approvals",
            json={"finding_id": "fnd_R1_01", "decision": "approve"},
        ).status_code
        == 200
    )
    resp = client.post(
        "/api/cases/case_draft_ok/draft",
        json={"letter_date": "2026-12-19", "bank_filing_date": "2026-12-19"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["drafted_by"] == "template"
    assert body["claimed_amount"] == "4000.00"
    assert (
        "Prepared with True-To-Cost. Not legal advice. No refund is promised."
        in body["bank_letter"]
    )
    assert "2027-01-18" in body["rbi_draft"]  # 2026-12-19 + 30 days


def test_invalid_borrower_input_returns_422_and_valid_details_fill() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_borr")
    client = _build_app(store, audit)

    # Zero approvals still returns 403 even with borrower input present
    r_gate = client.post(
        "/api/cases/case_borr/draft",
        json={"borrower_name": "Aarav", "letter_date": "2026-12-19"},
    )
    assert r_gate.status_code == 403
    assert r_gate.json()["detail"]["code"] == "APPROVAL_REQUIRED"

    assert (
        client.post(
            "/api/cases/case_borr/approvals",
            json={"finding_id": "fnd_R1_01", "decision": "approve"},
        ).status_code
        == 200
    )

    bad_payloads = [
        {"letter_date": "19-12-2026"},
        {"letter_date": "2035-01-01"},
        {"borrower_name": "A" * 81},
        {"borrower_address": "L1\nL2\nL3\nL4\nL5"},
        {"borrower_address": "X" * 241},
        {"borrower_contact": "C" * 121},
    ]
    for bad in bad_payloads:
        resp = client.post("/api/cases/case_borr/draft", json=bad)
        assert resp.status_code == 422, f"Expected 422 for {bad}"
        assert resp.json()["detail"]["code"] == "INVALID_BORROWER_INPUT"

    ok_resp = client.post(
        "/api/cases/case_borr/draft",
        json={
            "borrower_name": "Aarav Mehta\n",
            "borrower_address": "12 MG Road\nPune 411001",
            "borrower_contact": "aarav@example.invalid | +91-98765-00001",
            "letter_date": "2026-12-19",
            "bank_filing_date": "2026-12-19",
        },
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert "Aarav Mehta" in body["bank_letter"]
    assert "12 MG Road\nPune 411001" in body["bank_letter"]
    assert "Contact:\naarav@example.invalid\n+91-98765-00001\n" in body["bank_letter"]
    assert "aarav@example.invalid or +91-98765-00001." in body["bank_letter"]
    assert "aarav@example.invalid | +91-98765-00001" not in body["bank_letter"]
    assert "to be verified" not in body["bank_letter"].lower()
    assert (
        "verify_legal_reference: confirm RBI KFS wording before sending"
        in body["notes"]
    )
    assert "[BORROWER_NAME]" not in body["placeholders"]
    assert "[BORROWER_ADDRESS]" not in body["placeholders"]
    assert "[BORROWER_CONTACT]" not in body["placeholders"]
    assert "[BANK_DEADLINE]" not in body["placeholders"]
    assert "[RBI_DEADLINE]" not in body["placeholders"]
    assert "[BANK_REPLY_DATE]" in body["placeholders"]
