"""Standalone unit and cross-module tests for backend/app/engine/dates.py."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.engine.dates import (
    BANK_WAIT_DAYS,
    RBI_FILING_WINDOW_DAYS,
    add_months,
    bank_deadline,
    build_monthly_due_dates,
    days_between,
    parse_iso_date,
    rbi_deadline,
)
from app.rules import evaluate_rules
from app.schemas import (
    Extraction,
    KFS,
    Statement,
    StatementTransaction,
)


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
            datetime(2026, 11, 5, 12, 30, 0, tzinfo=timezone.utc),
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
        aware = datetime(2026, 11, 5, 0, 0, 0, tzinfo=timezone.utc)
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
        assert all(earlier < later for earlier, later in zip(due_dates, due_dates[1:]))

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
        assert "2 charge(s) debited within the 3-day cooling-off period" in r6[0].summary


class TestDeadlines:
    """Single source of truth tests for RB-IOS 2026 30/90-day deadlines."""

    def test_constants(self) -> None:
        assert BANK_WAIT_DAYS == 30
        assert RBI_FILING_WINDOW_DAYS == 90

    @pytest.mark.parametrize(
        ("filed", "reply", "expected_bank", "expected_rbi"),
        [
            ("2026-11-20", None, date(2026, 12, 20), date(2027, 3, 20)),
            ("2026-11-20", "2026-12-05", date(2026, 12, 20), date(2027, 3, 20)),
            ("2026-11-20", "2026-12-25", date(2026, 12, 20), date(2027, 3, 25)),
            ("2028-01-15", None, date(2028, 2, 14), date(2028, 5, 14)),
        ],
    )
    def test_four_golden_cases(
        self,
        filed: str,
        reply: str | None,
        expected_bank: date,
        expected_rbi: date,
    ) -> None:
        assert bank_deadline(filed) == expected_bank
        assert rbi_deadline(filed, reply) == expected_rbi

    def test_reply_boundaries_and_before_filing(self) -> None:
        filed = "2026-11-20"
        # Reply earlier than filing + 30 -> anchored to filing + 30
        assert rbi_deadline(filed, "2026-12-05") == date(2027, 3, 20)
        # Reply exactly on filing + 30 -> anchored to filing + 30
        assert rbi_deadline(filed, "2026-12-20") == date(2027, 3, 20)
        # Reply after filing + 30 -> anchored to reply
        assert rbi_deadline(filed, "2026-12-25") == date(2027, 3, 25)
        # Reply None -> anchored to filing + 30
        assert rbi_deadline(filed, None) == date(2027, 3, 20)
        # Reply earlier than filing date does not break max rule
        assert rbi_deadline(filed, "2026-11-10") == date(2027, 3, 20)

    def test_accepts_date_objects_and_month_end_and_leap_year(self) -> None:
        assert bank_deadline(date(2026, 11, 20)) == date(2026, 12, 20)
        assert rbi_deadline(date(2026, 11, 20), date(2026, 12, 25)) == date(2027, 3, 25)
        # Month-end crossing
        assert bank_deadline("2026-01-31") == date(2026, 3, 2)
        assert rbi_deadline("2026-01-31") == date(2026, 5, 31)
        # Leap-year crossing over 2028-02-29
        assert bank_deadline("2028-01-15") == date(2028, 2, 14)
        assert rbi_deadline("2028-01-15") == date(2028, 5, 14)

    def test_weekends_are_not_shifted(self) -> None:
        bank_sun = bank_deadline("2026-11-20")
        assert bank_sun == date(2026, 12, 20)
        assert bank_sun.weekday() == 6  # Sunday
        rbi_sat = rbi_deadline("2026-11-20")
        assert rbi_sat == date(2027, 3, 20)
        assert rbi_sat.weekday() == 5  # Saturday
        rbi_sun = rbi_deadline("2028-01-15")
        assert rbi_sun == date(2028, 5, 14)
        assert rbi_sun.weekday() == 6  # Sunday

    @pytest.mark.parametrize(
        "bad_value",
        [
            datetime(2026, 11, 20, 12, 0, 0),
            "20-11-2026",
            "2026-02-29",
            "",
            "   ",
            None,
            12345,
        ],
    )
    def test_invalid_inputs_raise_value_error(self, bad_value: object) -> None:
        with pytest.raises(ValueError):
            bank_deadline(bad_value)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            rbi_deadline(bad_value)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        "bad_reply",
        [
            datetime(2026, 12, 5, 12, 0, 0),
            "05-12-2026",
            "2026-02-29",
            "",
            "   ",
            12345,
        ],
    )
    def test_invalid_reply_date_raises_value_error(self, bad_reply: object) -> None:
        with pytest.raises(ValueError):
            rbi_deadline("2026-11-20", bad_reply)  # type: ignore[arg-type]

    def test_build_letter_facts_matches_deadline_functions(self) -> None:
        from app.draft import build_letter_facts
        from app.schemas import CaseRecord, ConsentStatus, Finding, FindingSeverity

        case = CaseRecord(
            case_id="case_dl_match",
            expires_at="2027-01-01T00:00:00Z",
            extractions=[
                Extraction(
                    kfs=KFS(lender_name="Meridian", loan_account_masked="XXXX-4821"),
                    statement=Statement(),
                )
            ],
        )
        findings = [
            Finding(
                finding_id="fnd_R1_01",
                case_id="case_dl_match",
                analysis_version=1,
                rule_id="R1",
                title="Doc fee",
                severity=FindingSeverity.MEDIUM,
                consent_status=ConsentStatus.NOT_FOUND,
                amount_impact_inr=4000.0,
                summary="Doc fee.",
            )
        ]
        for filed, reply in [
            ("2026-11-20", None),
            ("2026-11-20", "2026-12-05"),
            ("2026-11-20", "2026-12-25"),
            ("2028-01-15", None),
        ]:
            facts = build_letter_facts(
                case,
                findings,
                letter_date="2026-12-19",
                bank_filing_date=filed,
                bank_reply_date=reply,
            )
            assert facts.bank_deadline == bank_deadline(filed).isoformat()
            assert facts.rbi_deadline == rbi_deadline(filed, reply).isoformat()
