"""Tests for date utilities, cash-flow construction, and amortization schedules."""

from __future__ import annotations

import math
from datetime import date

import pytest
from app.engine.cashflows import (
    build_amortization_schedule,
    build_cash_flows,
    calculate_net_disbursed_amount,
    calculate_reducing_balance_emi,
    validate_cash_flows,
)
from app.engine.dates import (
    add_months,
    build_monthly_due_dates,
    days_between,
    parse_iso_date,
)


class TestDates:
    def test_parse_iso_date_valid(self) -> None:
        assert parse_iso_date("2026-11-05") == date(2026, 11, 5)
        assert parse_iso_date(date(2026, 11, 5)) == date(2026, 11, 5)

    @pytest.mark.parametrize(
        "bad_value",
        ["2026/11/05", "05-11-2026", "2026-13-01", "", "2026-11-05T00:00:00Z", 12345],
    )
    def test_parse_iso_date_invalid(self, bad_value: object) -> None:
        with pytest.raises(ValueError):
            parse_iso_date(bad_value)  # type: ignore[arg-type]

    def test_add_months_clamps_month_end_and_leap_year(self) -> None:
        assert add_months("2024-01-31", 1) == date(2024, 2, 29)  # Leap year
        assert add_months("2026-01-31", 1) == date(2026, 2, 28)  # Non-leap year
        assert add_months("2026-11-30", 3) == date(2027, 2, 28)
        assert add_months("2026-03-15", -2) == date(2026, 1, 15)
        assert add_months("2026-05-10", 0) == date(2026, 5, 10)

    def test_add_months_rejects_bool_or_float(self) -> None:
        with pytest.raises(ValueError):
            add_months("2026-01-01", True)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            add_months("2026-01-01", 1.5)  # type: ignore[arg-type]

    def test_days_between(self) -> None:
        assert days_between("2026-11-05", "2026-12-05") == 30
        assert days_between("2026-12-05", "2026-11-05") == -30
        assert days_between(date(2026, 11, 5), date(2026, 11, 5)) == 0

    def test_build_monthly_due_dates(self) -> None:
        dates = build_monthly_due_dates("2026-12-05", 3)
        assert dates == [date(2026, 12, 5), date(2027, 1, 5), date(2027, 2, 5)]
        with pytest.raises(ValueError):
            build_monthly_due_dates("2026-12-05", 0)


class TestValidateCashFlows:
    def test_valid_vector(self) -> None:
        result = validate_cash_flows([10000, -5500, -5500])
        assert result == [10000.0, -5500.0, -5500.0]

    @pytest.mark.parametrize(
        "bad_flows",
        [
            [],
            [10000],
            [10000, 500, 500],
            [-10000, -500, -500],
            [0, 0, 0],
            [10000, math.nan, -500],
            [10000, math.inf, -500],
            [10000, -math.inf, -500],
            [10000, True, -500],
            ["1000", "-600", "-600"],
            "not-a-vector",
        ],
    )
    def test_invalid_vectors_raise_value_error(self, bad_flows: object) -> None:
        with pytest.raises(ValueError):
            validate_cash_flows(bad_flows)  # type: ignore[arg-type]


class TestNetDisbursedAmount:
    def test_case_a_disclosed_and_actual(self) -> None:
        disclosed_net = calculate_net_disbursed_amount(500000, [6000])
        assert disclosed_net == 494000.0

        actual_net = calculate_net_disbursed_amount(
            500000,
            [6000],
            undisclosed_debits=[4000, 11800, 6420, 2500, 2000],
        )
        assert actual_net == 467280.0

    def test_rejects_non_positive_principal_or_negative_fees_or_exhausted_net(
        self,
    ) -> None:
        with pytest.raises(ValueError):
            calculate_net_disbursed_amount(0, [100])
        with pytest.raises(ValueError):
            calculate_net_disbursed_amount(-10000, [100])
        with pytest.raises(ValueError):
            calculate_net_disbursed_amount(10000, [-50])
        with pytest.raises(ValueError):
            calculate_net_disbursed_amount(10000, [6000], undisclosed_debits=[4000])
        with pytest.raises(ValueError):
            calculate_net_disbursed_amount(10000, [12000])


class TestReducingBalanceEmiAndCashFlows:
    def test_rbi_annex_exact_pmt(self) -> None:
        pmt = calculate_reducing_balance_emi(20000, 15.0, 24)
        assert abs(pmt - 969.732961) < 1e-6

    def test_case_a_exact_pmt(self) -> None:
        pmt = calculate_reducing_balance_emi(500000, 13.99, 36)
        assert abs(pmt - 17086.39) < 0.01

    def test_zero_interest_emi(self) -> None:
        assert calculate_reducing_balance_emi(12000, 0.0, 12) == pytest.approx(1000.0)

    def test_invalid_emi_inputs(self) -> None:
        with pytest.raises(ValueError):
            calculate_reducing_balance_emi(0, 12.0, 12)
        with pytest.raises(ValueError):
            calculate_reducing_balance_emi(10000, -1.0, 12)
        with pytest.raises(ValueError):
            calculate_reducing_balance_emi(10000, 12.0, 0)
        with pytest.raises(ValueError):
            calculate_reducing_balance_emi(10000, 12.0, True)  # type: ignore[arg-type]

    def test_build_cash_flows_with_recurring_and_extra_charges(self) -> None:
        flows = build_cash_flows(
            100000,
            10000,
            3,
            recurring_fees_per_period=250,
            extra_period_charges={2: 500},
        )
        assert flows == [100000.0, -10250.0, -10750.0, -10250.0]

    def test_build_cash_flows_rejects_invalid_period_or_tenure(self) -> None:
        with pytest.raises(ValueError):
            build_cash_flows(100000, 10000, 0)
        with pytest.raises(ValueError):
            build_cash_flows(100000, 10000, 3, extra_period_charges={4: 100})
        with pytest.raises(ValueError):
            build_cash_flows(100000, 10000, 3, recurring_fees_per_period=-10)

    def test_amortization_schedule_closes_to_zero(self) -> None:
        schedule = build_amortization_schedule(
            20000, 15.0, 24, first_due_date="2026-12-05"
        )
        assert len(schedule) == 24
        assert schedule[0]["due_date"] == "2026-12-05"
        assert schedule[-1]["closing_balance"] == 0.0
        total_principal = sum(float(row["principal_component_inr"]) for row in schedule)  # type: ignore[arg-type]
        assert total_principal == pytest.approx(20000.0, abs=1e-6)

    @pytest.mark.parametrize("tenure_months", [240, 360])
    def test_long_tenure_amortization_closes_to_zero(self, tenure_months: int) -> None:
        schedule = build_amortization_schedule(5_000_000, 9.5, tenure_months)
        assert len(schedule) == tenure_months
        # Absolute 1e-9 clamp in build_amortization_schedule leaves ~1.7e-7 float drift on Rs 50L
        assert schedule[-1]["closing_balance"] == pytest.approx(0.0, abs=1e-6)
        total_principal = sum(float(row["principal_component_inr"]) for row in schedule)  # type: ignore[arg-type]
        assert total_principal == pytest.approx(5_000_000.0, abs=1e-4)

    def test_emi_overflow_fallback_and_extreme_value_error(self) -> None:
        pmt = calculate_reducing_balance_emi(10000, 10000, 1200)
        assert math.isfinite(pmt)
        assert pmt == pytest.approx(10000 * (100.0 / 12.0), rel=1e-12)
        with pytest.raises(ValueError):
            calculate_reducing_balance_emi(1e308, 1e10, 1200)

    def test_build_cash_flows_rejects_non_mapping_extra_charges(self) -> None:
        with pytest.raises(ValueError):
            build_cash_flows(1000, 100, 12, extra_period_charges=[(1, 10)])  # type: ignore[arg-type]

    def test_build_cash_flows_normalizes_negative_zero_to_positive_zero(self) -> None:
        flows = build_cash_flows(1000, 0, 3, extra_period_charges={3: 1000})
        assert flows == [1000.0, 0.0, 0.0, -1000.0]
        assert math.copysign(1.0, flows[1]) == 1.0
        assert math.copysign(1.0, flows[2]) == 1.0
