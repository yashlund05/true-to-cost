"""Live Gemini smoke test for Phase 6A.1 drafting (skipped without GEMINI_API_KEY)."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

from backend.app.config import get_config
from backend.app.draft import PHASE6_MANDATORY_FOOTER, draft_letters
from backend.tests.test_draft import _approve_rule, _seed_golden_case


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY not set")
def test_live_draft_golden_all_five_r1() -> None:
    cfg = get_config()
    store, audit, case = _seed_golden_case()
    r1_all = [f for f in case.findings if f.rule_id == "R1"]
    assert len(r1_all) == 5
    _approve_rule(store, audit, case.case_id, r1_all)
    loaded = store.get_case(case.case_id)
    assert loaded is not None

    result = draft_letters(
        loaded,
        config=cfg,
        letter_date="2026-12-19",
        bank_filing_date="2026-12-19",
    )

    reason_codes = [
        n for n in result.notes if n.startswith(("gemini_rejected:", "gemini_timeout", "gemini_error", "gemini_invalid_json"))
    ]
    print(f"LIVE DRAFT RESULT: drafted_by={result.drafted_by} reason_codes={reason_codes}")

    assert result.drafted_by in {"gemini", "template"}
    assert result.claimed_amount == Decimal("26720.00")
    assert PHASE6_MANDATORY_FOOTER in result.bank_letter
    assert PHASE6_MANDATORY_FOOTER in result.rbi_draft
    for forbidden in ("15.89", "20.53"):
        assert forbidden not in result.bank_letter
        assert forbidden not in result.rbi_draft
