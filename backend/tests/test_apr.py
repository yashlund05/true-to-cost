"""Exhaustive deterministic APR / IRR tests verified against ADR-004 and golden.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.engine.apr import (
    APR_CONVENTION,
    DEFAULT_TOLERANCE,
    calculate_apr,
    calculate_disclosed_fee_apr,
    calculate_monthly_irr,
    npv,
)
from backend.app.engine.cashflows import (
    build_cash_flows,
    calculate_net_disbursed_amount,
    calculate_reducing_balance_emi,
)

GOLDEN_PATH = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "golden.json"


def _load_golden() -> dict:
    with GOLDEN_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class TestFourBenchmarkScenarios:
    def test_rbi_annex_exact_unrounded_pmt(self) -> None:
        pmt = calculate_reducing_balance_emi(20000, 15.0, 24)
        assert abs(pmt - 969.732961) < 1e-6

        result = calculate_disclosed_fee_apr(
            principal_inr=20000,
            emi_inr=pmt,
            tenure_months=24,
            disclosed_upfront_fees=[240, 160],
        )

        assert result.converged is True
        assert result.convention == APR_CONVENTION
        assert result.effective_annual_used is True
        assert result.nominal_label == "nominal"
        assert result.monthly_irr == pytest.approx(0.014225461206, abs=1e-10)
        assert result.apr_effective_pct == pytest.approx(18.471560, abs=1e-5)
        assert result.apr_nominal_pct == pytest.approx(17.070553, abs=1e-5)
        assert abs(npv(result.monthly_irr, result.cash_flows)) <= 1e-9

    def test_rbi_annex_rounded_epi_970(self) -> None:
        result = calculate_disclosed_fee_apr(
            principal_inr=20000,
            emi_inr=970,
            tenure_months=24,
            disclosed_upfront_fees=[240, 160],
        )

        assert result.converged is True
        assert result.monthly_irr == pytest.approx(0.014249079113, abs=1e-10)
        assert result.apr_effective_pct == pytest.approx(18.504670, abs=1e-5)
        assert result.apr_nominal_pct == pytest.approx(17.098895, abs=1e-5)
        assert abs(npv(result.monthly_irr, result.cash_flows)) <= 1e-9

    def test_case_a_disclosed_and_actual_and_gap(self) -> None:
        disclosed_flows = build_cash_flows(494000, 17086, 36)
        actual_flows = build_cash_flows(467280, 17086, 36)

        disclosed = calculate_apr(disclosed_flows)
        actual = calculate_apr(actual_flows)

        assert disclosed.converged is True
        assert disclosed.monthly_irr == pytest.approx(0.012366696351, abs=1e-10)
        assert disclosed.apr_effective_pct == pytest.approx(15.892197, abs=1e-5)
        assert disclosed.apr_nominal_pct == pytest.approx(14.840036, abs=1e-5)

        assert actual.converged is True
        assert actual.monthly_irr == pytest.approx(0.015682878014, abs=1e-10)
        assert actual.apr_effective_pct == pytest.approx(20.530672, abs=1e-5)
        assert actual.apr_nominal_pct == pytest.approx(18.819454, abs=1e-5)

        effective_gap_pp = actual.apr_effective_pct - disclosed.apr_effective_pct
        nominal_gap_pp = actual.apr_nominal_pct - disclosed.apr_nominal_pct
        assert effective_gap_pp == pytest.approx(4.638474, abs=1e-5)
        assert nominal_gap_pp == pytest.approx(3.979418, abs=1e-5)
        assert disclosed_flows[0] - actual_flows[0] == 26720.0

    def test_matches_golden_json_fixture_directly(self) -> None:
        golden = _load_golden()

        # Verify APR convention metadata
        assert golden["apr_convention"]["tolerance"] == DEFAULT_TOLERANCE
        assert golden["apr_convention"]["effective_annual_used"] is True

        # Verify RBI reference benchmark from golden.json
        rbi = golden["rbi_reference_benchmark"]
        rbi_exact = calculate_disclosed_fee_apr(
            principal_inr=rbi["principal_inr"],
            emi_inr=rbi["exact_unrounded_pmt_inr"],
            tenure_months=rbi["tenure_months"],
            disclosed_upfront_fees=[
                rbi["upfront_fees_lender_inr"],
                rbi["upfront_fees_third_party_inr"],
            ],
        )
        assert rbi_exact.monthly_irr == pytest.approx(rbi["unrounded_monthly_irr"], abs=1e-8)
        assert rbi_exact.apr_effective_pct == pytest.approx(rbi["unrounded_apr_effective_pct"], abs=1e-4)
        assert rbi_exact.apr_nominal_pct == pytest.approx(rbi["unrounded_apr_nominal_pct"], abs=1e-4)

        rbi_rounded = calculate_disclosed_fee_apr(
            principal_inr=rbi["principal_inr"],
            emi_inr=rbi["published_rounded_epi_inr"],
            tenure_months=rbi["tenure_months"],
            disclosed_upfront_fees=[
                rbi["upfront_fees_lender_inr"],
                rbi["upfront_fees_third_party_inr"],
            ],
        )
        assert rbi_rounded.monthly_irr == pytest.approx(rbi["rounded_epi_monthly_irr"], abs=1e-10)
        assert rbi_rounded.apr_effective_pct == pytest.approx(rbi["rounded_epi_apr_effective_pct"], abs=1e-5)
        assert rbi_rounded.apr_nominal_pct == pytest.approx(rbi["rounded_epi_apr_nominal_pct"], abs=1e-5)

        # Verify Case A from golden.json
        apr_data = golden["apr_computation"]
        disclosed = calculate_apr(apr_data["disclosed_cash_flows"])
        actual = calculate_apr(apr_data["actual_cash_flows"])

        assert disclosed.monthly_irr == pytest.approx(apr_data["disclosed_monthly_irr"], abs=1e-10)
        assert disclosed.apr_effective_pct == pytest.approx(apr_data["disclosed_apr_effective_pct"], abs=1e-5)
        assert disclosed.apr_nominal_pct == pytest.approx(apr_data["disclosed_apr_nominal_pct"], abs=1e-5)
        assert round(disclosed.apr_effective_pct, 2) == apr_data["disclosed_apr_effective_display_pct"]
        assert round(disclosed.apr_nominal_pct, 2) == apr_data["disclosed_apr_nominal_display_pct"]

        assert actual.monthly_irr == pytest.approx(apr_data["calculated_monthly_irr"], abs=1e-10)
        assert actual.apr_effective_pct == pytest.approx(apr_data["calculated_apr_effective_pct"], abs=1e-5)
        assert actual.apr_nominal_pct == pytest.approx(apr_data["calculated_apr_nominal_pct"], abs=1e-5)
        assert round(actual.apr_effective_pct, 2) == apr_data["calculated_apr_effective_display_pct"]
        assert round(actual.apr_nominal_pct, 2) == apr_data["calculated_apr_nominal_display_pct"]

        assert (actual.apr_effective_pct - disclosed.apr_effective_pct) == pytest.approx(
            apr_data["apr_effective_gap_pp"], abs=1e-5
        )
        assert (actual.apr_nominal_pct - disclosed.apr_nominal_pct) == pytest.approx(
            apr_data["apr_nominal_gap_pp"], abs=1e-5
        )

        # Verify undisclosed debit sum matches Case A gap in net proceeds
        debits = [item["amount_inr"] for item in golden["extracted"]["statement"]["undisclosed_debits"]]
        assert sum(debits) == golden["extracted"]["statement"]["total_undisclosed_charges_inr"] == 26720.0
        kfs = golden["extracted"]["kfs"]
        net_actual = calculate_net_disbursed_amount(
            kfs["principal_inr"],
            [kfs["disclosed_processing_fee_inr"]],
            undisclosed_debits=debits,
        )
        assert net_actual == golden["extracted"]["statement"]["effective_net_proceeds_inr"] == 467280.0


class TestEdgeCasesAndValidation:
    def test_zero_interest_loan_no_fees(self) -> None:
        result = calculate_disclosed_fee_apr(principal_inr=12000, emi_inr=1000, tenure_months=12)
        assert result.converged is True
        assert result.monthly_irr == pytest.approx(0.0, abs=1e-12)
        assert result.apr_effective_pct == pytest.approx(0.0, abs=1e-10)
        assert result.apr_nominal_pct == pytest.approx(0.0, abs=1e-10)
        assert result.residual == pytest.approx(0.0, abs=1e-12)

    def test_zero_interest_loan_with_upfront_fee_has_positive_apr(self) -> None:
        # "0% interest" loan with Rs 1,200 upfront fee on Rs 12,000 over 12 months
        result = calculate_disclosed_fee_apr(
            principal_inr=12000,
            emi_inr=1000,
            tenure_months=12,
            disclosed_upfront_fees=[1200],
        )
        assert result.converged is True
        assert result.apr_effective_pct > 0.0
        assert result.apr_effective_pct > result.apr_nominal_pct
        assert abs(npv(result.monthly_irr, result.cash_flows)) <= 1e-9

    def test_different_tenures_and_high_cost_short_loan(self) -> None:
        # 3-month short loan: borrow 10,000 net, repay 4,000 x 3 = 12,000
        result = calculate_apr([10000, -4000, -4000, -4000])
        assert result.converged is True
        assert abs(npv(result.monthly_irr, result.cash_flows)) <= 1e-9
        assert result.apr_effective_pct > result.apr_nominal_pct

    def test_invalid_cash_flows_rejected(self) -> None:
        for bad in ([], [1000], [1000, 100, 100], [-1000, -100, -100]):
            with pytest.raises(ValueError):
                calculate_apr(bad)

    def test_invalid_solver_parameters_rejected(self) -> None:
        with pytest.raises(ValueError):
            calculate_monthly_irr([1000, -600, -600], tolerance=0.0)
        with pytest.raises(ValueError):
            calculate_monthly_irr([1000, -600, -600], tolerance=-1e-10)
        with pytest.raises(ValueError):
            calculate_monthly_irr([1000, -600, -600], max_iterations=0)

    def test_to_dict_contains_required_fields(self) -> None:
        result = calculate_apr([494000] + [-17086] * 36)
        payload = result.to_dict()
        expected_keys = {
            "monthly_irr",
            "apr_effective_pct",
            "apr_nominal_pct",
            "convention",
            "iterations",
            "residual",
            "converged",
            "cash_flows",
            "effective_annual_used",
            "nominal_label",
        }
        assert expected_keys.issubset(payload.keys())
        assert payload["nominal_label"] == "nominal"
        assert payload["effective_annual_used"] is True
        assert len(payload["cash_flows"]) == 37
