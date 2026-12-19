"""Live golden diff test for parallel Gemini extraction (skipped without GEMINI_API_KEY)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from app.config import get_config
from app.extract import extract_case
from app.store import MemoryStore

_SYNTHETIC_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"


@pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY"),
    reason="GEMINI_API_KEY not set; skipping live golden extraction test",
)
@pytest.mark.asyncio
async def test_live_extract_matches_golden_financial_fields() -> None:
    golden = json.loads((_SYNTHETIC_DIR / "golden.json").read_text(encoding="utf-8"))
    cfg = get_config()
    assert cfg.gemini_model_extraction, "GEMINI_MODEL_EXTRACTION must be set for live test"

    store = MemoryStore()
    case = await store.create_case(is_sample=False)
    await store.add_document(
        case.case_id,
        "kfs",
        "kfs.pdf",
        "application/pdf",
        (_SYNTHETIC_DIR / "kfs.pdf").read_bytes(),
    )
    await store.add_document(
        case.case_id,
        "statement",
        "statement.pdf",
        "application/pdf",
        (_SYNTHETIC_DIR / "statement.pdf").read_bytes(),
    )
    await store.add_document(
        case.case_id,
        "screenshot",
        "app_screenshot.png",
        "image/png",
        (_SYNTHETIC_DIR / "app_screenshot.png").read_bytes(),
    )

    extraction, fallback = await extract_case(case.case_id, store)
    assert fallback is False

    exp_kfs = golden["extracted"]["kfs"]
    exp_stmt = golden["extracted"]["statement"]
    exp_shot = golden["extracted"]["screenshot"]

    # Financial fields diff (PII-masked fields excluded)
    assert extraction.kfs.principal_amount_inr == pytest.approx(exp_kfs["principal_inr"], rel=1e-3)
    assert extraction.kfs.tenure_months == exp_kfs["tenure_months"]
    assert extraction.kfs.interest_rate_pct == pytest.approx(exp_kfs["interest_rate_annual_pct"], abs=0.05)
    assert extraction.kfs.disclosed_apr_pct == pytest.approx(exp_kfs["disclosed_apr_pct"], abs=0.05)
    assert extraction.kfs.emi_amount_inr == pytest.approx(exp_kfs["emi_inr"], rel=1e-3)
    assert extraction.kfs.first_emi_date == exp_kfs["first_emi_date"]

    assert extraction.statement.disbursal_date == exp_stmt["disbursal_date"]
    assert extraction.statement.disbursal_amount_inr == pytest.approx(exp_stmt["disbursal_amount_inr"], rel=1e-3)
    assert len(extraction.screenshot.claims) >= 1
    assert any("zero hidden charges" in c.claim_text.lower() for c in extraction.screenshot.claims)
    assert exp_shot["marketing_claims"]
