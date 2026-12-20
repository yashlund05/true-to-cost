"""Unit tests for strict Pydantic v2 schemas in app.schemas."""

from __future__ import annotations

import pytest
from app.schemas import (
    APR_CONVENTION,
    GENESIS_PREV_HASH,
    KFS,
    MANDATORY_DISCLAIMER,
    Analysis,
    ApplicableTimelineSource,
    Approval,
    AuditEvent,
    BankResponseStatus,
    CaseStatus,
    ConsentStatus,
    CreateCaseRequest,
    DocumentType,
    Draft,
    DraftMode,
    DraftType,
    EligibilityDecision,
    EligibilityStatus,
    ExecutionMode,
    Extraction,
    FeeItem,
    Finding,
    FindingLifecycle,
    FindingSeverity,
    GrievanceContext,
    MarketingClaim,
    REResponseStatus,
    Screenshot,
    SourceRef,
    Statement,
    StatementTransaction,
    ToolCallStatus,
    ToolCallTrace,
)
from pydantic import ValidationError


def test_constants_match_contract() -> None:
    assert APR_CONVENTION == "EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10"
    assert GENESIS_PREV_HASH == "0" * 64
    assert MANDATORY_DISCLAIMER == (
        "This application provides financial information and complaint-drafting assistance. "
        "It does not provide legal advice or guarantee a complaint's acceptance or outcome."
    )


def test_enum_parity_with_data_model() -> None:
    assert [e.value for e in CaseStatus] == [
        "CREATED",
        "DOCUMENTS_UPLOADED",
        "EXTRACTED",
        "EXTRACTION_VERIFIED",
        "ANALYZED",
        "APPROVED",
        "DRAFTED",
    ]
    assert [e.value for e in DocumentType] == ["kfs", "statement", "screenshot"]
    assert [e.value for e in ExecutionMode] == ["live", "demo_fallback"]
    assert [e.value for e in ConsentStatus] == [
        "CONFIRMED",
        "NOT_FOUND",
        "DISPUTED",
        "UNKNOWN",
    ]
    assert [e.value for e in FindingSeverity] == ["HIGH", "MEDIUM", "LOW", "INFO"]
    assert [e.value for e in DraftType] == ["bank_grievance", "rbi_ombudsman"]
    assert [e.value for e in EligibilityStatus] == [
        "ELIGIBLE",
        "NOT_YET_ELIGIBLE",
        "INELIGIBLE",
        "NEEDS_MORE_INFORMATION",
    ]
    assert [e.value for e in DraftMode] == ["READY_TO_FILE", "PRELIMINARY_DRAFT"]
    assert [e.value for e in FindingLifecycle] == ["ACTIVE", "SUPERSEDED"]
    assert [e.value for e in ApplicableTimelineSource] == [
        "DEFAULT_30D",
        "RBI_GUIDELINE",
        "NPCI_GUIDELINE",
        "CARD_NETWORK",
        "UNKNOWN",
    ]
    assert [e.value for e in REResponseStatus] == [
        "NONE",
        "INTERIM",
        "REPLY_RECEIVED",
    ]
    assert [e.value for e in BankResponseStatus] == [
        "NONE",
        "PENDING",
        "REPLIED",
        "REJECTED",
        "PARTIAL",
    ]
    assert [e.value for e in ToolCallStatus] == [
        "ok",
        "validation_failed",
        "error",
        "timeout",
    ]


def test_strict_model_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        SourceRef(
            document_id="doc_1",
            doc_type=DocumentType.kfs,
            unexpected_field="nope",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        CreateCaseRequest(title="Audit", extra_key=123)  # type: ignore[call-arg]


def test_source_ref_bbox_valid_and_invalid() -> None:
    valid = SourceRef(
        document_id="doc_1",
        doc_type=DocumentType.kfs,
        page=1,
        bbox=[0.1, 0.2, 0.8, 0.9],
        confidence=0.95,
    )
    assert valid.bbox == [0.1, 0.2, 0.8, 0.9]

    # Degenerate zero-area point/line is allowed when ymin == ymax or xmin == xmax.
    edge = SourceRef(
        document_id="doc_1",
        doc_type=DocumentType.kfs,
        bbox=[0.5, 0.5, 0.5, 0.5],
    )
    assert edge.bbox == [0.5, 0.5, 0.5, 0.5]

    with pytest.raises(ValidationError, match="exactly 4 floats"):
        SourceRef(document_id="doc_1", doc_type=DocumentType.kfs, bbox=[0.1, 0.2, 0.3])

    with pytest.raises(ValidationError, match="normalized in \\[0.0, 1.0\\]"):
        SourceRef(
            document_id="doc_1", doc_type=DocumentType.kfs, bbox=[-0.1, 0.2, 0.5, 0.6]
        )

    with pytest.raises(ValidationError, match="normalized in \\[0.0, 1.0\\]"):
        SourceRef(
            document_id="doc_1", doc_type=DocumentType.kfs, bbox=[0.1, 0.2, 1.2, 0.6]
        )

    with pytest.raises(ValidationError, match="ymin <= ymax and xmin <= xmax"):
        SourceRef(
            document_id="doc_1", doc_type=DocumentType.kfs, bbox=[0.8, 0.2, 0.1, 0.9]
        )

    with pytest.raises(ValidationError, match="ymin <= ymax and xmin <= xmax"):
        SourceRef(
            document_id="doc_1", doc_type=DocumentType.kfs, bbox=[0.1, 0.9, 0.8, 0.2]
        )


def test_core_entity_roundtrip() -> None:
    ref = SourceRef(
        document_id="doc_kfs",
        doc_type=DocumentType.kfs,
        page=1,
        quote="APR 14.84% p.a.",
        bbox=[0.1, 0.1, 0.2, 0.9],
        confidence=0.98,
    )
    extraction = Extraction(
        extraction_version=1,
        kfs=KFS(
            lender_name="Example Bank",
            principal_amount_inr=500000.0,
            net_disbursed_amount_inr=494000.0,
            tenure_months=36,
            disclosed_apr_pct=14.84,
            emi_amount_inr=17086.0,
            upfront_fees=[
                FeeItem(label="Processing Fee", amount_inr=6000.0, source_ref=ref)
            ],
            source_refs=[ref],
        ),
        statement=Statement(
            bank_name="Horizon Bank",
            account_id_masked="XXXX-4821",
            disbursal_amount_inr=494000.0,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-05",
                    description="DOC FEE",
                    debit_inr=4000.0,
                    is_suspicious_charge=True,
                )
            ],
        ),
        screenshot=Screenshot(
            app_or_platform="Meridian Instant",
            claims=[
                MarketingClaim(
                    claim_text="Zero hidden charges", claim_category="no_hidden_charges"
                )
            ],
        ),
        grievance_context=GrievanceContext(approached_re_first=True),
        user_confirmed=True,
    )
    assert Extraction.model_validate(extraction.model_dump(mode="json")) == extraction

    eligibility = EligibilityDecision(
        eligibility_status=EligibilityStatus.ELIGIBLE,
        draft_mode=DraftMode.READY_TO_FILE,
        reason="RE reply received and borrower dissatisfied.",
        supporting_evidence=["grievance_context.re_last_communication_date"],
        relevant_dates={"evaluation_date": "2026-12-19", "applicable_wait_days": 30},
        rule_applied="RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY",
    )
    analysis = Analysis(
        analysis_version=1,
        extraction_version=1,
        disclosed_apr_pct=14.84,
        disclosed_apr_effective_pct=15.89,
        disclosed_apr_nominal_pct=14.84,
        apr_effective_pct=20.53,
        apr_nominal_pct=18.82,
        apr_variance_bps=464,
        monthly_irr=0.015683,
        net_disbursed_inr=467280.0,
        total_undisclosed_charges_inr=26720.0,
        cash_flows_inr=[467280.0, -17086.0],
        solver_converged=True,
        solver_iterations=7,
        eligibility=eligibility,
    )
    assert Analysis.model_validate(analysis.model_dump(mode="json")) == analysis

    finding = Finding(
        finding_id="fnd_R1",
        case_id="case_1",
        analysis_version=1,
        rule_id="R1",
        title="APR Discrepancy",
        severity=FindingSeverity.HIGH,
        consent_status=ConsentStatus.CONFIRMED,
        amount_impact_inr=26720.0,
        summary="Effective APR exceeds disclosed KFS basis.",
        source_refs=[ref],
    )
    assert Finding.model_validate(finding.model_dump(mode="json")) == finding

    approval = Approval(
        approval_id="appr_1",
        case_id="case_1",
        analysis_version=1,
        approved_finding_ids=["fnd_R1"],
        confirmed_accuracy=True,
    )
    assert Approval.model_validate(approval.model_dump(mode="json")) == approval

    draft = Draft(
        draft_id="drft_1",
        draft_type=DraftType.bank_grievance,
        analysis_version=1,
        eligibility_status=EligibilityStatus.ELIGIBLE,
        draft_mode=DraftMode.READY_TO_FILE,
        subject="Discrepancy in APR",
        body_markdown="Dear Grievance Officer...",
        approved_finding_ids=["fnd_R1"],
        evidence_refs=[ref],
        approval_id="appr_1",
    )
    assert Draft.model_validate(draft.model_dump(mode="json")) == draft
    assert draft.disclaimer == MANDATORY_DISCLAIMER

    event = AuditEvent(
        event_id="evt_1",
        case_id="case_1",
        sequence_no=1,
        event_type="CASE_CREATED",
        actor_id="session_abc",
        actor_type="borrower",
        summary="Case created",
        prev_hash=GENESIS_PREV_HASH,
        event_hash="a" * 64,
    )
    assert AuditEvent.model_validate(event.model_dump(mode="json")) == event

    trace = ToolCallTrace(
        trace_id="tr_1",
        call_id="call_1",
        tool_name="compute_apr",
        status=ToolCallStatus.ok,
        model_id="gemini-2.5-flash",
        args_json={"net_disbursed_inr": 467280.0},
        result_json={"apr_effective_pct": 20.53},
        duration_ms=42,
    )
    assert ToolCallTrace.model_validate(trace.model_dump(mode="json")) == trace
