"""Direct approval-gate and drafting tests for Phase 6A (no HTTP/router layer).

Tests ported from the retired unmounted ``backend/app/routes/draft.py`` router tests
to call ``app.approvals.record_approval`` and ``app.draft.draft_letters`` directly.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.approvals import ApprovalGateException, record_approval
from app.audit import AuditLogger
from app.config import AppConfig
from app.draft import InvalidBorrowerInputError, draft_letters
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


def _seed_case(store: InMemoryCaseStore, case_id: str = "case_gate_01", *, with_analysis: bool = True) -> None:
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
    _seed_case(store)
    cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_DRAFTING="")
    case = store.get_case("case_gate_01")
    assert case is not None

    with pytest.raises(ApprovalGateException) as exc_info:
        draft_letters(case, config=cfg)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "APPROVAL_REQUIRED"


def test_staleness_returns_409_analysis_changed() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store)
    cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_DRAFTING="")

    record_approval(store, audit, "case_gate_01", finding_id="fnd_R1_01", decision="approve")

    case = store.get_case("case_gate_01")
    assert case is not None
    case.analyses[-1] = case.analyses[-1].model_copy(update={"apr_nominal_pct": 19.50})
    store.save_case(case)

    reloaded = store.get_case("case_gate_01")
    assert reloaded is not None
    with pytest.raises(ApprovalGateException) as exc_info:
        draft_letters(reloaded, config=cfg)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "ANALYSIS_CHANGED"


def test_approved_route_returns_200_draft_payload() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_draft_ok")
    cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_DRAFTING="")

    record_approval(store, audit, "case_draft_ok", finding_id="fnd_R1_01", decision="approve")

    case = store.get_case("case_draft_ok")
    assert case is not None
    result = draft_letters(
        case,
        config=cfg,
        letter_date="2026-12-19",
        bank_filing_date="2026-12-19",
    )
    assert result.drafted_by == "template"
    assert result.claimed_amount == Decimal("4000.00")
    assert "Prepared with True-To-Cost. Not legal advice. No refund is promised." in result.bank_letter
    assert "2027-01-18" in result.rbi_draft  # 2026-12-19 + 30 days


def test_invalid_borrower_input_returns_422_and_valid_details_fill() -> None:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    _seed_case(store, "case_borr")
    cfg = AppConfig(GEMINI_API_KEY="", GEMINI_MODEL_DRAFTING="")

    # Zero approvals still returns 403 even with borrower input present
    case = store.get_case("case_borr")
    assert case is not None
    with pytest.raises(ApprovalGateException) as gate_exc:
        draft_letters(
            case,
            config=cfg,
            borrower_name="Aarav",
            letter_date="2026-12-19",
        )
    assert gate_exc.value.status_code == 403
    assert gate_exc.value.code == "APPROVAL_REQUIRED"

    record_approval(store, audit, "case_borr", finding_id="fnd_R1_01", decision="approve")
    case = store.get_case("case_borr")
    assert case is not None

    bad_payloads = [
        {"letter_date": "19-12-2026"},
        {"letter_date": "2035-01-01"},
        {"borrower_name": "A" * 81},
        {"borrower_address": "L1\nL2\nL3\nL4\nL5"},
        {"borrower_address": "X" * 241},
        {"borrower_contact": "C" * 121},
    ]
    for bad in bad_payloads:
        with pytest.raises(InvalidBorrowerInputError) as exc_info:
            draft_letters(case, config=cfg, **bad)
        assert exc_info.value.code == "INVALID_BORROWER_INPUT", f"Expected INVALID_BORROWER_INPUT for {bad}"

    result = draft_letters(
        case,
        config=cfg,
        borrower_name="Aarav Mehta\n",
        borrower_address="12 MG Road\nPune 411001",
        borrower_contact="aarav@example.invalid | +91-98765-00001",
        letter_date="2026-12-19",
        bank_filing_date="2026-12-19",
    )
    assert "Aarav Mehta" in result.bank_letter
    assert "12 MG Road\nPune 411001" in result.bank_letter
    assert "Contact:\naarav@example.invalid\n+91-98765-00001\n" in result.bank_letter
    assert "aarav@example.invalid or +91-98765-00001." in result.bank_letter
    assert "aarav@example.invalid | +91-98765-00001" not in result.bank_letter
    assert "to be verified" not in result.bank_letter.lower()
    assert "verify_legal_reference: confirm RBI KFS wording before sending" in result.notes
    assert "[BORROWER_NAME]" not in result.placeholders
    assert "[BORROWER_ADDRESS]" not in result.placeholders
    assert "[BORROWER_CONTACT]" not in result.placeholders
    assert "[BANK_DEADLINE]" not in result.placeholders
    assert "[RBI_DEADLINE]" not in result.placeholders
    assert "[BANK_REPLY_DATE]" in result.placeholders
