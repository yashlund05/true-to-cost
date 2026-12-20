"""Live golden diff test for parallel Gemini extraction (skipped without key or model ID)."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

import pytest
from app.config import get_config
from app.extract import extract_case
from app.store import MemoryStore

_SYNTHETIC_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def _financial_diffs(
    extraction: Any, exp_kfs: dict[str, Any], exp_stmt: dict[str, Any]
) -> list[str]:
    """Return field-by-field diff strings for numeric/date financial fields only (no PII/text)."""
    diffs: list[str] = []

    rel_checks = (
        (
            "kfs.principal_amount_inr",
            extraction.kfs.principal_amount_inr,
            exp_kfs["principal_inr"],
        ),
        ("kfs.emi_amount_inr", extraction.kfs.emi_amount_inr, exp_kfs["emi_inr"]),
        (
            "statement.disbursal_amount_inr",
            extraction.statement.disbursal_amount_inr,
            exp_stmt["disbursal_amount_inr"],
        ),
    )
    for name, actual, expected in rel_checks:
        if actual is None or not math.isclose(
            float(actual), float(expected), rel_tol=1e-3
        ):
            diffs.append(f"{name}: expected={expected} actual={actual}")

    abs_checks = (
        (
            "kfs.interest_rate_pct",
            extraction.kfs.interest_rate_pct,
            exp_kfs["interest_rate_annual_pct"],
        ),
        (
            "kfs.disclosed_apr_pct",
            extraction.kfs.disclosed_apr_pct,
            exp_kfs["disclosed_apr_pct"],
        ),
    )
    for name, actual, expected in abs_checks:
        if actual is None or not math.isclose(
            float(actual), float(expected), abs_tol=0.05
        ):
            diffs.append(f"{name}: expected={expected} actual={actual}")

    exact_checks = (
        ("kfs.tenure_months", extraction.kfs.tenure_months, exp_kfs["tenure_months"]),
        (
            "kfs.first_emi_date",
            extraction.kfs.first_emi_date,
            exp_kfs["first_emi_date"],
        ),
        (
            "statement.disbursal_date",
            extraction.statement.disbursal_date,
            exp_stmt["disbursal_date"],
        ),
    )
    for name, actual, expected in exact_checks:
        if actual != expected:
            diffs.append(f"{name}: expected={expected} actual={actual}")

    return diffs


@pytest.mark.asyncio
async def test_live_extract_matches_golden_financial_fields() -> None:
    if os.getenv("RUN_LIVE_GEMINI_TESTS", "").strip().lower() not in {
        "1",
        "true",
        "yes",
    }:
        pytest.skip("RUN_LIVE_GEMINI_TESTS is not enabled")
    cfg = get_config()
    if not cfg.gemini_configured:
        pytest.skip("GEMINI_API_KEY not set; skipping live golden extraction test")
    if not (cfg.gemini_model_extraction or "").strip():
        pytest.skip(
            "GEMINI_MODEL_EXTRACTION not set; skipping live golden extraction test"
        )

    golden = json.loads((_SYNTHETIC_DIR / "golden.json").read_text(encoding="utf-8"))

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
    print(f"LIVE EXTRACT: model={cfg.gemini_model_extraction} fallback={fallback}")
    assert fallback is False

    exp_kfs = golden["extracted"]["kfs"]
    exp_stmt = golden["extracted"]["statement"]
    exp_shot = golden["extracted"]["screenshot"]

    # Financial fields diff (PII-masked fields excluded)
    diffs = _financial_diffs(extraction, exp_kfs, exp_stmt)
    if diffs:
        print("FINANCIAL FIELD DIFFS:")
        for line in diffs:
            print(f"  - {line}")
    assert not diffs, "Golden financial field mismatches:\n" + "\n".join(diffs)

    assert len(extraction.screenshot.claims) >= 1
    assert any(
        "zero hidden charges" in c.claim_text.lower()
        for c in extraction.screenshot.claims
    )
    assert exp_shot["marketing_claims"]
