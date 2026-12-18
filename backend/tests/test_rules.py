"""Unit tests for deterministic rules engine R1–R7 (backend/app/rules.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.rules import compute_total_undisclosed_charges, evaluate_rules
from backend.app.schemas import (
    ConsentStatus,
    DocumentType,
    Extraction,
    FeeItem,
    KFS,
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
    findings = evaluate_rules(case_id="case_a", extraction=extraction, analysis_version=1)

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
        assert "not proof that consent was never obtained" in f.summary.lower()
        assert len(f.source_refs) >= 1

    r4 = next(f for f in findings if f.rule_id == "R4")
    assert "20.53%" in r4.summary
    assert "15.89%" in r4.summary
    assert "nominal" in r4.summary.lower()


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
