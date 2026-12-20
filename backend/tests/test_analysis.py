"""Unit tests for case analysis orchestration (backend/app/analysis.py)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from app.analysis import run_analysis, run_analysis_full
from app.config import AppConfig
from app.schemas import (
    KFS,
    CaseRecord,
    DocumentType,
    Extraction,
    FeeItem,
    MarketingClaim,
    Screenshot,
    SourceRef,
    Statement,
    StatementTransaction,
)

SYNTH_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"
GOLDEN_PATH = SYNTH_DIR / "golden.json"
CACHED_PATH = SYNTH_DIR / "cached_extraction.json"


def _load_golden_extraction() -> Extraction:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    kfs_raw = data["extracted"]["kfs"]
    stmt_raw = data["extracted"]["statement"]
    scr_raw = data["extracted"]["screenshot"]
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
            transactions=[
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
                for chg in stmt_raw["undisclosed_debits"]
            ],
        ),
        screenshot=Screenshot(
            app_or_platform=scr_raw["app_name"],
            claims=[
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
            ],
        ),
    )


def _load_cached_extraction_as_schema() -> Extraction:
    raw = json.loads(CACHED_PATH.read_text(encoding="utf-8"))
    kfs_r = raw["kfs"]
    stmt_r = raw["statement"]
    scr_r = raw["screenshot"]
    gro = kfs_r["grievance_officer"]

    return Extraction(
        kfs=KFS(
            lender_name=kfs_r["lender"]["value"],
            borrower_name=kfs_r["borrower"]["value"],
            principal_amount_inr=kfs_r["principal"]["value"],
            tenure_months=kfs_r["tenure_months"]["value"],
            interest_rate_pct=kfs_r["rate_pa"]["value"],
            disclosed_apr_pct=kfs_r["disclosed_apr"]["value"],
            emi_amount_inr=kfs_r["emi"]["value"],
            first_emi_date=kfs_r["first_emi_date"]["value"],
            upfront_fees=[
                FeeItem(label=f["name"], amount_inr=f["total_amount"])
                for f in kfs_r["fees"]
            ],
            cooling_off_days=kfs_r["cooling_off_days"]["value"],
            grievance_officer=f"{gro['name']} ({gro['email']}, {gro['phone']})",
        ),
        statement=Statement(
            bank_name=stmt_r["bank_name"],
            account_id_masked=stmt_r["account_masked"],
            disbursal_date=stmt_r["disbursal"]["date"],
            disbursal_amount_inr=stmt_r["disbursal"]["amount"],
            transactions=[
                StatementTransaction(
                    tx_date=d["date"],
                    description=d["narration"],
                    debit_inr=d["amount"],
                    category="emi" if d.get("category") == "emi" else "fee",
                    source_ref=SourceRef(
                        document_id="doc-statement",
                        doc_type=DocumentType.statement,
                        page=d["source"]["page"],
                        quote=d["source"]["quote"],
                    ),
                )
                for d in stmt_r["debits"]
            ],
        ),
        screenshot=Screenshot(
            app_or_platform=scr_r["app_name"],
            claims=[
                MarketingClaim(
                    claim_text=c["text"],
                    claim_category=c.get("normalized", "other"),
                    source_ref=SourceRef(
                        document_id="doc-screenshot",
                        doc_type=DocumentType.screenshot,
                        page=c["source"]["page"],
                        quote=c["source"]["quote"],
                    ),
                )
                for c in scr_r["claims"]
            ],
        ),
    )


def _make_case(extraction: Extraction | None) -> CaseRecord:
    return CaseRecord(
        case_id="case_golden",
        expires_at="2027-01-01T00:00:00Z",
        extractions=[extraction] if extraction is not None else [],
    )


def test_run_analysis_golden_case_numbers_and_findings() -> None:
    case = _make_case(_load_golden_extraction())
    outcome = run_analysis_full(case, include_explainer=False)
    analysis = outcome.analysis

    assert analysis.disclosed_apr_nominal_pct == pytest.approx(14.84, abs=0.01)
    assert analysis.apr_nominal_pct == pytest.approx(18.82, abs=0.01)
    assert analysis.disclosed_apr_effective_pct == pytest.approx(15.89, abs=0.01)
    assert analysis.apr_effective_pct == pytest.approx(20.53, abs=0.01)
    assert analysis.total_undisclosed_charges_inr == pytest.approx(26720.0, abs=0.01)
    assert analysis.solver_converged is True

    rule_ids = {f.rule_id for f in outcome.findings}
    assert {"R1", "R3", "R4", "R6"}.issubset(rule_ids)
    assert len([f for f in outcome.findings if f.rule_id == "R1"]) == 5


def test_run_analysis_cached_extraction_matches_meridian_debits() -> None:
    case = _make_case(_load_cached_extraction_as_schema())
    outcome = run_analysis_full(case, include_explainer=False)

    assert outcome.analysis.total_undisclosed_charges_inr == pytest.approx(
        26720.0, abs=0.01
    )
    r1_findings = [f for f in outcome.findings if f.rule_id == "R1"]
    assert len(r1_findings) == 5  # Aligned with golden.json (5 Meridian debits)


def test_cached_and_golden_r1_debit_sets_identical() -> None:
    """Regression test: fail loudly if cached_extraction.json drifts from golden.json."""
    golden_outcome = run_analysis_full(
        _make_case(_load_golden_extraction()), include_explainer=False
    )
    cached_outcome = run_analysis_full(
        _make_case(_load_cached_extraction_as_schema()), include_explainer=False
    )

    golden_r1 = Counter(
        (f.rule_id, round(f.amount_impact_inr or 0.0, 2))
        for f in golden_outcome.findings
        if f.rule_id == "R1"
    )
    cached_r1 = Counter(
        (f.rule_id, round(f.amount_impact_inr or 0.0, 2))
        for f in cached_outcome.findings
        if f.rule_id == "R1"
    )
    assert cached_r1 == golden_r1


def test_run_analysis_explainer_failure_does_not_fail_analysis() -> None:
    class FailingModels:
        def generate_content(self, **kwargs: Any) -> Any:
            raise RuntimeError("Explainer outage")

    cfg = AppConfig(GEMINI_API_KEY="fake-key", GEMINI_MODEL_DRAFTING="gemini-test-pro")
    case = _make_case(_load_golden_extraction())

    outcome = run_analysis_full(
        case,
        config=cfg,
        explainer_client=SimpleNamespace(models=FailingModels()),
        include_explainer=True,
    )

    assert outcome.explainer_status == "unavailable"
    assert outcome.analysis.ai_summary is None
    assert outcome.tool_calls == []
    assert outcome.analysis.apr_nominal_pct == pytest.approx(18.82, abs=0.01)
    assert outcome.analysis.apr_effective_pct == pytest.approx(20.53, abs=0.01)
    assert outcome.analysis.total_undisclosed_charges_inr == pytest.approx(
        26720.0, abs=0.01
    )
    assert len(outcome.findings) > 0


def test_run_analysis_wrapper_and_missing_extraction() -> None:
    case = _make_case(_load_golden_extraction())
    analysis = run_analysis(case, include_explainer=False)
    assert analysis.total_undisclosed_charges_inr == pytest.approx(26720.0, abs=0.01)

    empty_case = _make_case(None)
    with pytest.raises(ValueError, match="no extraction"):
        run_analysis(empty_case)
