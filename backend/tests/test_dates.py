"""Standalone unit and cross-module tests for backend/app/engine/dates.py."""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime

import pytest
from app.engine.dates import (
    add_months,
    build_monthly_due_dates,
    calculate_bank_deadline,
    calculate_complaint_deadlines,
    calculate_rbi_deadline,
    days_between,
    parse_iso_date,
)
from app.rules import evaluate_rules
from app.schemas import (
    KFS,
    Extraction,
    Statement,
    StatementTransaction,
)


def test_complaint_deadlines_anchor_rbi_window_to_later_date() -> None:
    assert calculate_bank_deadline("2026-12-01").isoformat() == "2026-12-31"
    assert (
        calculate_rbi_deadline("2026-12-01", "2027-01-05").isoformat() == "2027-04-05"
    )
    deadlines = calculate_complaint_deadlines("2026-12-01", "2027-01-05")
    assert deadlines.bank_deadline.isoformat() == "2026-12-31"
    assert deadlines.rbi_deadline.isoformat() == "2027-04-05"


class TestParseIsoDate:
    """Strict ISO-8601 (YYYY-MM-DD) parsing and rejection tests."""

    def test_valid_iso_string_and_date_passthrough(self) -> None:
        assert parse_iso_date("2026-11-05") == date(2026, 11, 5)
        assert parse_iso_date("  2026-11-05  ") == date(2026, 11, 5)
        original = date(2024, 2, 29)
        assert parse_iso_date(original) == original
        assert parse_iso_date(original) is original

    @pytest.mark.parametrize(
        "bad_value",
        [
            datetime(2026, 11, 5, 12, 30, 0),
            datetime(2026, 11, 5, 12, 30, 0, tzinfo=UTC),
            "2026-W01-1",
            "2026-1-5",
            "2026/11/05",
            "2026-11-05T00:00:00Z",
            "2026-02-29",
            "2026-13-01",
            "",
            "   ",
            None,
            12345,
        ],
    )
    def test_rejects_invalid_dates_and_datetime(self, bad_value: object) -> None:
        with pytest.raises(ValueError):
            parse_iso_date(bad_value)  # type: ignore[arg-type]


class TestAddMonths:
    """Calendar-month arithmetic, clamping, leap years, and bounds."""

    def test_year_boundary_crossings(self) -> None:
        assert add_months("2026-12-31", 1) == date(2027, 1, 31)
        assert add_months("2027-01-31", -1) == date(2026, 12, 31)
        assert add_months("2026-01-31", -2) == date(2025, 11, 30)

    def test_month_end_clamping_and_century_leap_rules(self) -> None:
        assert add_months("2024-01-31", 1) == date(2024, 2, 29)  # Leap year
        assert add_months("2026-01-31", 1) == date(2026, 2, 28)  # Non-leap year
        assert add_months("2100-01-31", 1) == date(2100, 2, 28)  # Century non-leap
        assert add_months("2000-01-31", 1) == date(2000, 2, 29)  # 400-year leap

    def test_leap_day_plus_12_and_48_months(self) -> None:
        assert add_months("2024-02-29", 12) == date(2025, 2, 28)
        assert add_months("2024-02-29", 48) == date(2028, 2, 29)

    @pytest.mark.parametrize("bad_months", [True, False, 1.5, "1", None])
    def test_rejects_bool_and_non_int_months(self, bad_months: object) -> None:
        with pytest.raises(ValueError):
            add_months("2026-01-31", bad_months)  # type: ignore[arg-type]

    def test_out_of_range_year_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            add_months("9999-12-01", 1)
        with pytest.raises(ValueError):
            add_months("0001-01-01", -1)


class TestDaysBetween:
    """Signed day delta across leap days, directions, and mixed inputs."""

    def test_leap_day_vs_non_leap_day(self) -> None:
        assert days_between("2024-02-28", "2024-03-01") == 2
        assert days_between("2026-02-28", "2026-03-01") == 1

    def test_negative_zero_and_mixed_inputs(self) -> None:
        assert days_between("2026-12-05", "2026-11-05") == -30
        assert days_between(date(2026, 11, 5), "2026-11-05") == 0
        assert days_between("2026-11-05", date(2026, 12, 5)) == 30

    def test_rejects_datetime(self) -> None:
        naive = datetime(2026, 11, 5, 0, 0, 0)
        aware = datetime(2026, 11, 5, 0, 0, 0, tzinfo=UTC)
        with pytest.raises(ValueError):
            days_between(naive, "2026-11-10")
        with pytest.raises(ValueError):
            days_between("2026-11-05", aware)


class TestBuildMonthlyDueDates:
    """Schedule anchoring, monotonicity, and tenure validation."""

    def test_twelve_month_schedule_no_month_end_drift(self) -> None:
        due_dates = build_monthly_due_dates("2026-01-31", 12)
        assert due_dates == [
            date(2026, 1, 31),
            date(2026, 2, 28),
            date(2026, 3, 31),
            date(2026, 4, 30),
            date(2026, 5, 31),
            date(2026, 6, 30),
            date(2026, 7, 31),
            date(2026, 8, 31),
            date(2026, 9, 30),
            date(2026, 10, 31),
            date(2026, 11, 30),
            date(2026, 12, 31),
        ]
        assert len(set(due_dates)) == 12
        assert all(earlier < later for earlier, later in itertools.pairwise(due_dates))

    def test_single_month_tenure(self) -> None:
        assert build_monthly_due_dates("2024-02-29", 1) == [date(2024, 2, 29)]

    @pytest.mark.parametrize("bad_tenure", [0, -1, True, False, 1.5])
    def test_rejects_invalid_tenure_months(self, bad_tenure: object) -> None:
        with pytest.raises(ValueError):
            build_monthly_due_dates("2026-01-31", bad_tenure)  # type: ignore[arg-type]


class TestRulesR6DateIntegration:
    """Cross-module check: R6 cooling-off date boundaries via rules.evaluate_rules."""

    def test_r6_leap_day_cooling_off_and_malformed_tx_date(self) -> None:
        extraction = Extraction(
            kfs=KFS(
                cooling_off_days=3,
                grievance_officer="GRO Test",
            ),
            statement=Statement(
                disbursal_date="2024-02-28",
                transactions=[
                    # Day +2 across leap day (2024-02-29) -> inside 3-day cooling-off
                    StatementTransaction(
                        tx_date="2024-03-01",
                        description="Platform fee",
                        debit_inr=500.0,
                        category="fee",
                    ),
                    # Day +3 -> inclusive boundary (inside 3-day cooling-off)
                    StatementTransaction(
                        tx_date="2024-03-02",
                        description="Admin charge",
                        debit_inr=300.0,
                        category="fee",
                    ),
                    # Day +4 -> outside 3-day cooling-off
                    StatementTransaction(
                        tx_date="2024-03-03",
                        description="Late verification fee",
                        debit_inr=200.0,
                        category="fee",
                    ),
                    # Malformed ISO week date -> must be safely ignored by _safe_parse_date
                    StatementTransaction(
                        tx_date="2024-W09-3",
                        description="Malformed date charge",
                        debit_inr=150.0,
                        category="fee",
                    ),
                ],
            ),
        )

        findings = evaluate_rules(case_id="case_dates_r6", extraction=extraction)
        r6 = [f for f in findings if f.rule_id == "R6"]
        assert len(r6) == 1
        assert r6[0].amount_impact_inr == pytest.approx(800.0)
        assert (
            "2 charge(s) debited within the 3-day cooling-off period" in r6[0].summary
        )
