"""Unit tests for complaint drafting, traceability validator, and PDF/DOCX exports."""

from __future__ import annotations

from io import BytesIO

from docx import Document
import pytest

from backend.app.documents import export_draft_docx, export_draft_pdf
from backend.app.draft import (
    DraftBlockedError,
    DraftTraceabilityError,
    generate_draft,
    validate_draft_traceability,
)
from backend.app.eligibility import evaluate_eligibility
from backend.app.schemas import (
    Analysis,
    Approval,
    ConsentStatus,
    DocumentType,
    DraftMode,
    DraftType,
    EligibilityStatus,
    Extraction,
    FeeItem,
    Finding,
    FindingSeverity,
    GrievanceContext,
    KFS,
    MANDATORY_DISCLAIMER,
    REResponseStatus,
    SourceRef,
    Statement,
    StatementTransaction,
)


def _sample_case(eligible: bool = False):
    gctx = (
        GrievanceContext(
            approached_re_first=True,
            initial_grievance_date="2026-11-01",
            re_response_status=REResponseStatus.NONE,
        )
        if eligible
        else GrievanceContext(approached_re_first=False)
    )
    extraction = Extraction(
        kfs=KFS(
            lender_name="Meridian FinServe Ltd.",
            borrower_name="Aarav Mehta",
            loan_account_masked="XXXX-4821",
            principal_amount_inr=500000.0,
            net_disbursed_amount_inr=494000.0,
            disclosed_apr_pct=14.84,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=6000.0)],
            grievance_officer="Priya Nair (grievance@meridian-demo.invalid)",
        ),
        statement=Statement(
            bank_name="Horizon National Bank",
            account_id_masked="XXXX-XXXX-4821",
            disbursal_date="2026-11-05",
            disbursal_amount_inr=494000.0,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-05",
                    description="NACH DR / MFSL DOC & FILE FEE",
                    debit_inr=4000.0,
                    category="doc_fee",
                    is_suspicious_charge=True,
                    source_ref=SourceRef(
                        document_id="doc-statement",
                        doc_type=DocumentType.statement,
                        page=1,
                        quote="05 Nov 2026 | DOC FEE | 4,000.00",
                    ),
                )
            ],
        ),
        grievance_context=gctx,
    )
    eligibility = evaluate_eligibility(gctx, evaluation_date="2026-12-18")
    analysis = Analysis(
        analysis_version=1,
        extraction_version=1,
        disclosed_apr_pct=14.84,
        disclosed_apr_effective_pct=15.89,
        apr_effective_pct=20.53,
        apr_nominal_pct=18.82,
        apr_variance_bps=464,
        net_disbursed_inr=490000.0,
        total_undisclosed_charges_inr=4000.0,
        solver_converged=True,
        eligibility=eligibility,
    )
    findings = [
        Finding(
            finding_id="fnd_R1_01",
            case_id="case_test",
            analysis_version=1,
            rule_id="R1",
            title="Statement debit absent from KFS (DOC & FILE FEE)",
            severity=FindingSeverity.MEDIUM,
            consent_status=ConsentStatus.NOT_FOUND,
            amount_impact_inr=4000.0,
            summary=(
                "Statement debit of Rs. 4,000.00 on 2026-11-05 was not located in the KFS. "
                "No record of explicit consent for this charge was found (NOT_FOUND)."
            ),
            source_refs=[
                SourceRef(
                    document_id="doc-statement",
                    doc_type=DocumentType.statement,
                    page=1,
                    quote="05 Nov 2026 | DOC FEE | 4,000.00",
                )
            ],
            approved=True,
        ),
        Finding(
            finding_id="fnd_R4_01",
            case_id="case_test",
            analysis_version=1,
            rule_id="R4",
            title="APR Discrepancy",
            severity=FindingSeverity.HIGH,
            consent_status=ConsentStatus.CONFIRMED,
            amount_impact_inr=4000.0,
            summary="Calculated effective APR (20.53%) differs from KFS effective APR (15.89%).",
            approved=False,
        ),
    ]
    approval = Approval(
        approval_id="apr_001",
        case_id="case_test",
        analysis_version=1,
        approved_finding_ids=["fnd_R1_01"],
        rejected_finding_ids=["fnd_R4_01"],
        confirmed_accuracy=True,
        borrower_name="Aarav Mehta",
    )
    return extraction, analysis, eligibility, findings, approval


def test_draft_blocked_without_approval_or_unapproved_finding() -> None:
    extraction, analysis, eligibility, findings, approval = _sample_case()

    with pytest.raises(DraftBlockedError):
        generate_draft(
            case_id="case_test",
            draft_type=DraftType.bank_grievance,
            finding_ids=["fnd_R1_01"],
            extraction=extraction,
            analysis=analysis,
            all_findings=findings,
            approval=None,
            draft_date="2026-12-18",
        )

    with pytest.raises(DraftBlockedError):
        generate_draft(
            case_id="case_test",
            draft_type=DraftType.bank_grievance,
            finding_ids=["fnd_R4_01"],  # NOT approved
            extraction=extraction,
            analysis=analysis,
            all_findings=findings,
            approval=approval,
            draft_date="2026-12-18",
        )


def test_bank_grievance_draft_contains_only_approved_and_disclaimer() -> None:
    extraction, analysis, eligibility, findings, approval = _sample_case(eligible=False)
    draft = generate_draft(
        case_id="case_test",
        draft_type=DraftType.bank_grievance,
        finding_ids=["fnd_R1_01"],
        extraction=extraction,
        analysis=analysis,
        all_findings=findings,
        approval=approval,
        draft_date="2026-12-18",
    )
    assert "fnd_R1_01" in draft.body_markdown
    assert "fnd_R4_01" not in draft.body_markdown
    assert MANDATORY_DISCLAIMER in draft.body_markdown
    assert draft.disclaimer == MANDATORY_DISCLAIMER
    assert draft.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rbi_ombudsman_preliminary_vs_ready_to_file_banners() -> None:
    ext_p, ana_p, elig_p, fnd_p, app_p = _sample_case(eligible=False)
    drf_p = generate_draft(
        case_id="case_test",
        draft_type=DraftType.rbi_ombudsman,
        finding_ids=["fnd_R1_01"],
        extraction=ext_p,
        analysis=ana_p,
        all_findings=fnd_p,
        approval=app_p,
        eligibility=elig_p,
        draft_date="2026-12-18",
    )
    assert drf_p.eligibility_status == EligibilityStatus.NOT_YET_ELIGIBLE
    assert drf_p.draft_mode == DraftMode.PRELIMINARY_DRAFT
    assert "PRELIMINARY DRAFT — DO NOT FILE YET" in drf_p.body_markdown

    ext_r, ana_r, elig_r, fnd_r, app_r = _sample_case(eligible=True)
    drf_r = generate_draft(
        case_id="case_test",
        draft_type=DraftType.rbi_ombudsman,
        finding_ids=["fnd_R1_01"],
        extraction=ext_r,
        analysis=ana_r,
        all_findings=fnd_r,
        approval=app_r,
        eligibility=elig_r,
        draft_date="2026-12-18",
    )
    assert drf_r.eligibility_status == EligibilityStatus.ELIGIBLE
    assert drf_r.draft_mode == DraftMode.READY_TO_FILE
    assert "READY-TO-FILE DRAFT" in drf_r.body_markdown


def test_traceability_validator_blocks_hallucinations() -> None:
    extraction, analysis, eligibility, findings, approval = _sample_case()
    approved_only = [f for f in findings if f.finding_id == "fnd_R1_01"]

    bad_text = (
        "Complaint referencing fnd_R9_99 for Rs. 99,999.00 at 42.50% on 2029-01-01. "
        "Your complaint has been filed with RBI.\n"
        f"{MANDATORY_DISCLAIMER}"
    )
    violations = validate_draft_traceability(
        bad_text,
        draft_date="2026-12-18",
        extraction=extraction,
        analysis=analysis,
        eligibility=eligibility,
        approved_findings=approved_only,
    )
    assert any("fnd_R9_99" in v for v in violations)
    assert any("99,999.00" in v for v in violations)
    assert any("42.50%" in v for v in violations)
    assert any("2029-01-01" in v for v in violations)
    assert any("filed with rbi" in v.lower() for v in violations)


def test_pdf_and_docx_export_produce_valid_files() -> None:
    extraction, analysis, eligibility, findings, approval = _sample_case(eligible=False)
    draft = generate_draft(
        case_id="case_test",
        draft_type=DraftType.rbi_ombudsman,
        finding_ids=["fnd_R1_01"],
        extraction=extraction,
        analysis=analysis,
        all_findings=findings,
        approval=approval,
        eligibility=eligibility,
        draft_date="2026-12-18",
    )

    pdf_bytes = export_draft_pdf(
        draft,
        case_title="Meridian Case A",
        lender_name="Meridian FinServe Ltd.",
        masked_account_id="XXXX-4821",
        findings=findings,
        eligibility=eligibility,
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000

    docx_bytes = export_draft_docx(
        draft,
        case_title="Meridian Case A",
        lender_name="Meridian FinServe Ltd.",
        masked_account_id="XXXX-4821",
        findings=findings,
        eligibility=eligibility,
    )
    assert docx_bytes[:2] == b"PK"  # valid zip/OOXML
    parsed = Document(BytesIO(docx_bytes))
    full_text = "\n".join(p.text for p in parsed.paragraphs)
    assert "fnd_R1_01" in full_text
    assert MANDATORY_DISCLAIMER in full_text
