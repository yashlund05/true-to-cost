"""Unit tests for deterministic rules engine R1–R7 (backend/app/rules.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.engine.apr import calculate_apr
from app.engine.cashflows import build_cash_flows
from app.rules import (
    compute_total_undisclosed_charges,
    evaluate_rules,
    evaluate_rules_from_parts,
    normalize_fee_name,
)
from app.schemas import (
    KFS,
    Analysis,
    ConsentStatus,
    DocumentType,
    DraftMode,
    EligibilityDecision,
    EligibilityStatus,
    Extraction,
    FeeItem,
    MarketingClaim,
    Screenshot,
    SourceRef,
    Statement,
    StatementTransaction,
)

GOLDEN_PATH = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "golden.json"


def _load_case_a_extraction() -> Extraction:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    kfs_raw = data["extracted"]["kfs"]
    stmt_raw = data["extracted"]["statement"]
    scr_raw = data["extracted"]["screenshot"]

    txs = []
    for chg in stmt_raw["undisclosed_debits"]:
        txs.append(
            StatementTransaction(
                tx_date=chg["date"],
                description=chg["description"],
                debit_inr=chg["amount_inr"],
                category="doc_fee" if chg.get("is_doc_fee_example") else "fee",
                is_suspicious_charge=True,
                source_ref=SourceRef(
                    document_id=chg["source_ref"]["doc_id"],
                    doc_type=DocumentType.statement,
                    page=chg["source_ref"]["page"],
                    quote=chg["source_ref"]["quote"],
                ),
            )
        )

    claims = [
        MarketingClaim(
            claim_text=c["quote"],
            claim_category="no_hidden_charges",
            source_ref=SourceRef(
                document_id=c["source_ref"]["doc_id"],
                doc_type=DocumentType.screenshot,
                page=c["source_ref"]["page"],
                quote=c["quote"],
            ),
        )
        for c in scr_raw["marketing_claims"]
    ]

    gro = kfs_raw["grievance_officer"]
    return Extraction(
        kfs=KFS(
            lender_name=kfs_raw["lender_name"],
            borrower_name=kfs_raw["borrower_name"],
            loan_account_masked="XXXX-4821",
            principal_amount_inr=kfs_raw["principal_inr"],
            net_disbursed_amount_inr=kfs_raw["net_disbursed_kfs_inr"],
            tenure_months=kfs_raw["tenure_months"],
            interest_rate_pct=kfs_raw["interest_rate_annual_pct"],
            interest_type=kfs_raw["interest_rate_type"],
            disclosed_apr_pct=kfs_raw["disclosed_apr_pct"],
            emi_amount_inr=kfs_raw["emi_inr"],
            first_emi_date=kfs_raw["first_emi_date"],
            upfront_fees=[
                FeeItem(
                    label="Processing Fee",
                    amount_inr=kfs_raw["disclosed_processing_fee_inr"],
                    timing="deducted_from_disbursal",
                )
            ],
            cooling_off_days=kfs_raw["cooling_off_days"],
            grievance_officer=f"{gro['name']} ({gro['email']}, {gro['phone']})",
            source_refs=[
                SourceRef(
                    document_id=r["doc_id"],
                    doc_type=DocumentType.kfs,
                    page=r["page"],
                    quote=r["quote"],
                )
                for r in kfs_raw["source_refs"]
            ],
        ),
        statement=Statement(
            bank_name=stmt_raw["bank_name"],
            account_id_masked=stmt_raw["masked_account_id"],
            period_start=stmt_raw["period_start"],
            period_end=stmt_raw["period_end"],
            disbursal_date=stmt_raw["disbursal_date"],
            disbursal_amount_inr=stmt_raw["disbursal_amount_inr"],
            transactions=txs,
        ),
        screenshot=Screenshot(app_or_platform=scr_raw["app_name"], claims=claims),
    )


def test_case_a_dynamic_undisclosed_total_and_rules() -> None:
    extraction = _load_case_a_extraction()
    findings = evaluate_rules(
        case_id="case_a", extraction=extraction, analysis_version=1
    )

    total = compute_total_undisclosed_charges(findings)
    assert total == pytest.approx(26720.0, abs=0.01)

    rule_ids = {f.rule_id for f in findings}
    assert "R1" in rule_ids  # 5 undisclosed debits
    assert "R3" in rule_ids  # Zero hidden charges mismatch
    assert "R4" in rule_ids  # Effective APR gap 20.53% vs 15.89% = +4.64 pp > 0.5 pp
    assert "R6" in rule_ids  # Debits on Nov 5 & Nov 6 inside 3-day cooling-off
    assert "R7" not in rule_ids  # Grievance officer IS present in Case A

    r1_findings = [f for f in findings if f.rule_id == "R1"]
    assert len(r1_findings) == 5
    for f in r1_findings:
        assert f.consent_status == ConsentStatus.NOT_FOUND
        assert f.approved is False
        assert f.analysis_version == 1
        assert f.case_id == "case_a"
        assert (
            "fee not disclosed in the kfs; no explicit consent evidenced."
            in f.summary.lower()
        )
        assert "not proof that consent was never obtained" in f.summary.lower()
        assert len(f.source_refs) >= 1

    r4 = next(f for f in findings if f.rule_id == "R4")
    assert "20.53%" in r4.summary
    assert "15.89%" in r4.summary
    assert "18.82%" in r4.summary
    assert "14.84%" in r4.summary
    assert "nominal" in r4.summary.lower()


def test_deterministic_ordering_and_stable_ids() -> None:
    extraction = _load_case_a_extraction()
    first = evaluate_rules(case_id="case_a", extraction=extraction, analysis_version=1)
    second = evaluate_rules(case_id="case_a", extraction=extraction, analysis_version=1)

    assert [f.finding_id for f in first] == [f.finding_id for f in second]
    assert [f.rule_id for f in first] == sorted(f.rule_id for f in first)

    r1_amounts = [f.amount_impact_inr for f in first if f.rule_id == "R1"]
    assert r1_amounts == [11800.0, 6420.0, 4000.0, 2500.0, 2000.0]


def test_r2_overcharge_detected_when_debit_exceeds_kfs_fee() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            grievance_officer="Officer Name (gro@example.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="NACH DR PROCESSING FEE",
                    debit_inr=3500.0,
                    category="fee",
                    is_suspicious_charge=True,
                )
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_r2", extraction=extraction)
    r2 = [f for f in findings if f.rule_id == "R2"]
    assert len(r2) == 1
    assert r2[0].amount_impact_inr == pytest.approx(1500.0)
    assert compute_total_undisclosed_charges(findings) == pytest.approx(1500.0)


def test_disclosed_fee_charged_exact_amount_not_flagged() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            grievance_officer="Officer Name (gro@example.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="NACH DR / PROCESSING-FEE!",
                    debit_inr=2000.0,
                    category="fee",
                )
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_exact", extraction=extraction)
    assert findings == []


def test_disclosed_fee_charged_slightly_above_triggers_only_r2() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            grievance_officer="Officer Name (gro@example.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="NACH DR PROCESSING FEE",
                    debit_inr=2000.50,
                    category="fee",
                )
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_slight_over", extraction=extraction)
    assert [f.rule_id for f in findings] == ["R2"]
    assert findings[0].amount_impact_inr == pytest.approx(0.50)


def test_r5_net_disbursal_mismatch() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=200000,
            net_disbursed_amount_inr=195000,  # expected 196000
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=4000.0)],
            grievance_officer="Officer Name",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=194000,  # expected 196000 (diff 2000)
        ),
    )
    findings = evaluate_rules(case_id="case_r5", extraction=extraction)
    r5 = [f for f in findings if f.rule_id == "R5"]
    assert len(r5) == 1
    assert r5[0].amount_impact_inr == pytest.approx(2000.0)


def test_r6_before_disbursal_and_r7_missing_gro() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            cooling_off_days=3,
            grievance_officer="   ",  # missing / blank
        ),
        statement=Statement(
            disbursal_date="2026-11-10",
            disbursal_amount_inr=100000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-08",  # 2 days before disbursal
                    description="PRE-DISBURSAL ADMIN CHARGE",
                    debit_inr=1200.0,
                    category="fee",
                    is_suspicious_charge=True,
                )
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_r6_r7", extraction=extraction)
    rule_ids = {f.rule_id for f in findings}
    assert "R6" in rule_ids
    assert "R7" in rule_ids
    r6 = next(f for f in findings if f.rule_id == "R6")
    assert "before disbursal" in r6.summary.lower()
    r7 = next(f for f in findings if f.rule_id == "R7")
    assert r7.amount_impact_inr is None


def test_clean_case_triggers_zero_findings() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            cooling_off_days=3,
            grievance_officer="GRO Desk (gro@bank.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[],
        ),
    )
    findings = evaluate_rules(case_id="case_clean", extraction=extraction)
    assert findings == []


def test_refund_and_gst_on_disclosed_fee_not_flagged() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            grievance_officer="GRO Desk (gro@bank.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="GST ON PROCESSING FEE",
                    debit_inr=360.0,
                    category="fee",
                ),
                StatementTransaction(
                    tx_date="2026-11-11",
                    description="FEE REFUND REVERSAL",
                    debit_inr=0.0,
                    credit_inr=500.0,
                    category="refund",
                ),
                StatementTransaction(
                    tx_date="2026-11-12",
                    description="PROCESSING FEE REVERSAL",
                    debit_inr=500.0,
                    credit_inr=500.0,
                ),
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_gst_refund", extraction=extraction)
    assert findings == []


def test_inflated_gst_line_above_28_pct_is_flagged() -> None:
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Processing Fee", amount_inr=2000.0)],
            grievance_officer="GRO Desk (gro@bank.invalid)",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="GST ON PROCESSING FEE",
                    debit_inr=900.0,  # 45% of 2000 (> 28% max Indian GST slab)
                    category="fee",
                ),
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_inflated_gst", extraction=extraction)
    assert len(findings) == 1
    assert findings[0].rule_id == "R1"
    assert findings[0].amount_impact_inr == pytest.approx(900.0)


def test_missing_null_fields_no_crash_and_no_finding_when_gro_present() -> None:
    extraction = Extraction(
        kfs=KFS(grievance_officer="GRO Desk"),
        statement=Statement(),
        screenshot=Screenshot(),
    )
    findings = evaluate_rules(case_id="case_nulls", extraction=extraction)
    assert findings == []


def test_false_negative_different_fee_naming_documented() -> None:
    """Documents deterministic normalization behavior (no fuzzy matching).

    KFS discloses 'Documentation fee' while statement charges 'DOC CHARGES' —
    because 'doc charges' is neither the normalized label nor a listed exact
    keyword, it is treated as unmatched (R1) rather than fuzzy-matched.
    """
    assert (
        normalize_fee_name("Documentation Fee (Incl. GST)!")
        == "documentation fee incl gst"
    )
    extraction = Extraction(
        kfs=KFS(
            principal_amount_inr=100000,
            net_disbursed_amount_inr=98000,
            upfront_fees=[FeeItem(label="Documentation fee", amount_inr=2000.0)],
            grievance_officer="GRO Desk",
        ),
        statement=Statement(
            disbursal_date="2026-11-01",
            disbursal_amount_inr=98000,
            transactions=[
                StatementTransaction(
                    tx_date="2026-11-10",
                    description="NACH DR DOC CHARGES",
                    debit_inr=2000.0,
                    category="fee",
                )
            ],
        ),
    )
    findings = evaluate_rules(case_id="case_fn_doc", extraction=extraction)
    assert [f.rule_id for f in findings] == ["R1"]


def test_evaluate_rules_from_parts_reads_analysis_without_recomputing() -> None:
    extraction = _load_case_a_extraction()
    flows = build_cash_flows(467280.0, 17086.0, 36)
    apr_res = calculate_apr(flows)
    analysis = Analysis(
        analysis_version=2,
        extraction_version=1,
        disclosed_apr_pct=14.84,
        disclosed_apr_effective_pct=15.89,
        disclosed_apr_nominal_pct=14.84,
        apr_effective_pct=round(apr_res.apr_effective_pct, 2),
        apr_nominal_pct=round(apr_res.apr_nominal_pct, 2),
        monthly_irr=apr_res.monthly_irr,
        net_disbursed_inr=467280.0,
        total_undisclosed_charges_inr=26720.0,
        cash_flows_inr=flows,
        solver_converged=True,
        solver_iterations=apr_res.iterations,
        eligibility=EligibilityDecision(
            eligibility_status=EligibilityStatus.NOT_YET_ELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason="RE not approached yet.",
            rule_applied="RULE_01",
        ),
    )
    findings = evaluate_rules_from_parts(
        extraction.kfs,
        extraction.statement,
        extraction.screenshot,
        analysis,
        case_id="case_parts",
        analysis_version=2,
    )
    r4 = next(f for f in findings if f.rule_id == "R4")
    assert "20.53%" in r4.summary
    assert "15.89%" in r4.summary
    assert r4.analysis_version == 2
