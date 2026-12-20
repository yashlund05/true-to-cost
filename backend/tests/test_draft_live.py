"""Live Gemini smoke test for Phase 6A.1 drafting (skipped without key or model ID)."""

from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path

import pytest
from app.analysis import run_analysis_full
from app.approvals import record_approval
from app.audit import AuditLogger
from app.config import get_config
from app.draft import PHASE6_MANDATORY_FOOTER, draft_letters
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
from app.store import InMemoryCaseStore

_GOLDEN_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "synthetic" / "golden.json"
)


def _seed_golden_case() -> tuple[InMemoryCaseStore, AuditLogger, CaseRecord]:
    data = json.loads(_GOLDEN_PATH.read_text(encoding="utf-8"))
    kfs_raw = data["extracted"]["kfs"]
    stmt_raw = data["extracted"]["statement"]
    scr_raw = data["extracted"]["screenshot"]
    gro = kfs_raw["grievance_officer"]

    txs = [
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
    ]

    extraction = Extraction(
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
            transactions=txs,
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

    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    case = CaseRecord(
        case_id="case_golden_live",
        expires_at="2027-01-01T00:00:00Z",
        extractions=[extraction],
    )
    outcome = run_analysis_full(case, include_explainer=False)
    case.analyses.append(outcome.analysis)
    case.findings.extend(outcome.findings)
    store.create_case(case)
    return store, audit, case


def test_live_draft_golden_all_five_r1() -> None:
    if os.getenv("RUN_LIVE_GEMINI_TESTS", "").strip().lower() not in {
        "1",
        "true",
        "yes",
    }:
        pytest.skip("RUN_LIVE_GEMINI_TESTS is not enabled")
    cfg = get_config()
    if not cfg.gemini_configured:
        pytest.skip("GEMINI_API_KEY not set; skipping live draft test")
    if not (cfg.gemini_model_drafting or "").strip():
        pytest.skip("GEMINI_MODEL_DRAFTING not set; skipping live draft test")

    store, audit, case = _seed_golden_case()
    r1_all = [f for f in case.findings if f.rule_id == "R1"]
    assert len(r1_all) == 5
    for finding in r1_all:
        record_approval(
            store,
            audit,
            case.case_id,
            finding_id=finding.finding_id,
            decision="approve",
        )
    loaded = store.get_case(case.case_id)
    assert loaded is not None

    result = draft_letters(
        loaded,
        config=cfg,
        letter_date="2026-12-19",
        bank_filing_date="2026-12-19",
    )

    reason_codes = [
        n
        for n in result.notes
        if n.startswith(
            (
                "gemini_rejected:",
                "gemini_timeout",
                "gemini_error",
                "gemini_invalid_json",
            )
        )
    ]
    print(
        f"LIVE DRAFT: model={cfg.gemini_model_drafting} "
        f"drafted_by={result.drafted_by} reason_codes={reason_codes}"
    )

    assert result.drafted_by in {"gemini", "template"}
    assert result.claimed_amount == Decimal("26720.00")
    assert PHASE6_MANDATORY_FOOTER in result.bank_letter
    assert PHASE6_MANDATORY_FOOTER in result.rbi_draft
    for forbidden in ("15.89", "20.53"):
        assert forbidden not in result.bank_letter
        assert forbidden not in result.rbi_draft
