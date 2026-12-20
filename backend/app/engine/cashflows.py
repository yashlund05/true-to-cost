"""Pure deterministic cash-flow construction and reducing-balance helpers.

All calculations use Python stdlib only — zero LLM/Gemini dependencies.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from .dates import add_months, parse_iso_date


def _ensure_finite_number(value: Any, name: str) -> float:
    """Validate that ``value`` is a finite real number (rejects booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(  # noqa: TRY004 - public validation contract uses ValueError
            f"{name} must be a finite number, got {type(value).__name__}"
        )
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return num


def validate_cash_flows(cash_flows: Sequence[float]) -> list[float]:
    """Validate a borrower cash-flow vector for monthly IRR computation.

    Requirements:
    - Non-empty sequence with at least 2 periods (t=0 and at least one subsequent period).
    - Every element must be a finite real number (booleans rejected).
    - Must contain at least one positive cash flow (inflow) and one negative cash flow (outflow).
    """
    if isinstance(cash_flows, (str, bytes)) or not isinstance(cash_flows, Sequence):
        raise ValueError(  # noqa: TRY004 - public validation contract uses ValueError
            "cash_flows must be a sequence of finite numbers"
        )
    if len(cash_flows) < 2:
        raise ValueError(
            "cash_flows must contain at least 2 entries (disbursal at t=0 and >=1 repayment)"
        )

    cleaned = [
        _ensure_finite_number(cf, f"cash_flows[{idx}]")
        for idx, cf in enumerate(cash_flows)
    ]
    has_positive = any(cf > 0.0 for cf in cleaned)
    has_negative = any(cf < 0.0 for cf in cleaned)
    if not has_positive or not has_negative:
        raise ValueError(
            "cash_flows must contain at least one positive inflow and one negative outflow to compute IRR"
        )
    return cleaned


def calculate_net_disbursed_amount(
    principal_inr: float,
    upfront_fees: Sequence[float] | None = None,
    *,
    undisclosed_debits: Sequence[float] | None = None,
) -> float:
    """Compute net disbursed proceeds received by the borrower at t=0.

    ``net = principal_inr - sum(upfront_fees) - sum(undisclosed_debits)``

    Raises ``ValueError`` if principal is non-positive, any fee is negative,
    or the resulting net disbursed amount is non-positive.
    """
    principal = _ensure_finite_number(principal_inr, "principal_inr")
    if principal <= 0.0:
        raise ValueError(f"principal_inr must be positive, got {principal_inr!r}")

    total_upfront = 0.0
    if upfront_fees is not None:
        if isinstance(upfront_fees, (str, bytes)) or not isinstance(
            upfront_fees, Sequence
        ):
            raise ValueError("upfront_fees must be a sequence of non-negative numbers")
        for idx, fee in enumerate(upfront_fees):
            val = _ensure_finite_number(fee, f"upfront_fees[{idx}]")
            if val < 0.0:
                raise ValueError(f"upfront_fees[{idx}] cannot be negative, got {fee!r}")
            total_upfront += val

    total_undisclosed = 0.0
    if undisclosed_debits is not None:
        if isinstance(undisclosed_debits, (str, bytes)) or not isinstance(
            undisclosed_debits, Sequence
        ):
            raise ValueError(
                "undisclosed_debits must be a sequence of non-negative numbers"
            )
        for idx, debit in enumerate(undisclosed_debits):
            val = _ensure_finite_number(debit, f"undisclosed_debits[{idx}]")
            if val < 0.0:
                raise ValueError(
                    f"undisclosed_debits[{idx}] cannot be negative, got {debit!r}"
                )
            total_undisclosed += val

    net = principal - total_upfront - total_undisclosed
    if net <= 0.0:
        raise ValueError(
            f"Net disbursed amount must be positive; got {net:.2f} "
            f"(principal={principal:.2f}, upfront_fees={total_upfront:.2f}, undisclosed_debits={total_undisclosed:.2f})"
        )
    return net


def calculate_reducing_balance_emi(
    principal_inr: float,
    annual_nominal_rate_pct: float,
    tenure_months: int,
) -> float:
    """Compute exact unrounded reducing-balance monthly instalment (PMT).

    Handles zero-interest loans exactly (``principal / tenure_months``).
    """
    principal = _ensure_finite_number(principal_inr, "principal_inr")
    if principal <= 0.0:
        raise ValueError(f"principal_inr must be positive, got {principal_inr!r}")

    rate_pct = _ensure_finite_number(annual_nominal_rate_pct, "annual_nominal_rate_pct")
    if rate_pct < 0.0:
        raise ValueError(
            f"annual_nominal_rate_pct cannot be negative, got {annual_nominal_rate_pct!r}"
        )

    if (
        isinstance(tenure_months, bool)
        or not isinstance(tenure_months, int)
        or tenure_months < 1
    ):
        raise ValueError(
            f"tenure_months must be a positive integer, got {tenure_months!r}"
        )

    if rate_pct == 0.0:
        return principal / tenure_months

    monthly_rate = (rate_pct / 100.0) / 12.0
    try:
        factor = (1.0 + monthly_rate) ** tenure_months
        result = principal * monthly_rate * factor / (factor - 1.0)
    except OverflowError:
        denom = 1.0 - (1.0 + monthly_rate) ** (-tenure_months)
        result = principal * monthly_rate / denom
    if not math.isfinite(result):
        raise ValueError(
            f"EMI calculation overflowed for principal={principal!r}, "
            f"annual_nominal_rate_pct={rate_pct!r}, tenure_months={tenure_months!r}"
        )
    return result


def build_cash_flows(
    net_disbursed_inr: float,
    emi_inr: float,
    tenure_months: int,
    *,
    recurring_fees_per_period: float = 0.0,
    extra_period_charges: Mapping[int, float] | None = None,
) -> list[float]:
    """Build canonical monthly borrower cash-flow vector ``[+N_net, -E_1, ..., -E_n]``.

    Sign convention (borrower perspective):
    - ``t = 0``: positive inflow (net disbursed proceeds received by borrower).
    - ``t = 1..tenure_months``: negative outflows (EMI + recurring fee + any extra charge).
    """
    net = _ensure_finite_number(net_disbursed_inr, "net_disbursed_inr")
    if net <= 0.0:
        raise ValueError(
            f"net_disbursed_inr must be positive, got {net_disbursed_inr!r}"
        )

    emi = _ensure_finite_number(emi_inr, "emi_inr")
    if emi < 0.0:
        raise ValueError(f"emi_inr cannot be negative, got {emi_inr!r}")

    if (
        isinstance(tenure_months, bool)
        or not isinstance(tenure_months, int)
        or tenure_months < 1
    ):
        raise ValueError(
            f"tenure_months must be a positive integer, got {tenure_months!r}"
        )

    recurring = _ensure_finite_number(
        recurring_fees_per_period, "recurring_fees_per_period"
    )
    if recurring < 0.0:
        raise ValueError(
            f"recurring_fees_per_period cannot be negative, got {recurring_fees_per_period!r}"
        )

    validated_extras: dict[int, float] = {}
    if extra_period_charges is not None:
        if not isinstance(extra_period_charges, Mapping):
            raise ValueError(
                "extra_period_charges must be a mapping of period int to non-negative amount"
            )
        for period, amount in extra_period_charges.items():
            if (
                isinstance(period, bool)
                or not isinstance(period, int)
                or not (1 <= period <= tenure_months)
            ):
                raise ValueError(
                    f"extra_period_charges period must be an integer in 1..{tenure_months}, got {period!r}"
                )
            amt = _ensure_finite_number(amount, f"extra_period_charges[{period}]")
            if amt < 0.0:
                raise ValueError(
                    f"extra_period_charges[{period}] cannot be negative, got {amount!r}"
                )
            validated_extras[period] = amt

    flows: list[float] = [net]
    for period in range(1, tenure_months + 1):
        outflow = emi + recurring + validated_extras.get(period, 0.0)
        flows.append(0.0 if outflow == 0.0 else -outflow)

    return validate_cash_flows(flows)


def build_amortization_schedule(
    principal_inr: float,
    annual_nominal_rate_pct: float,
    tenure_months: int,
    *,
    emi_inr: float | None = None,
    first_due_date: date | str | None = None,
) -> list[dict[str, float | int | str | None]]:
    """Build a monthly reducing-balance amortization schedule.

    If ``emi_inr`` is omitted, uses the exact unrounded PMT from
    ``calculate_reducing_balance_emi``.
    """
    principal = _ensure_finite_number(principal_inr, "principal_inr")
    if principal <= 0.0:
        raise ValueError(f"principal_inr must be positive, got {principal_inr!r}")

    rate_pct = _ensure_finite_number(annual_nominal_rate_pct, "annual_nominal_rate_pct")
    if rate_pct < 0.0:
        raise ValueError(
            f"annual_nominal_rate_pct cannot be negative, got {annual_nominal_rate_pct!r}"
        )

    if (
        isinstance(tenure_months, bool)
        or not isinstance(tenure_months, int)
        or tenure_months < 1
    ):
        raise ValueError(
            f"tenure_months must be a positive integer, got {tenure_months!r}"
        )

    scheduled_emi = (
        calculate_reducing_balance_emi(principal, rate_pct, tenure_months)
        if emi_inr is None
        else _ensure_finite_number(emi_inr, "emi_inr")
    )
    if scheduled_emi <= 0.0:
        raise ValueError(f"emi_inr must be positive, got {scheduled_emi!r}")

    start_due = parse_iso_date(first_due_date) if first_due_date is not None else None
    monthly_rate = (rate_pct / 100.0) / 12.0

    schedule: list[dict[str, float | int | str | None]] = []
    balance = principal
    for period in range(1, tenure_months + 1):
        opening = balance
        interest = opening * monthly_rate
        principal_component = scheduled_emi - interest
        closing = opening - principal_component
        if abs(closing) < 1e-9:
            closing = 0.0
        due_str = (
            add_months(start_due, period - 1).isoformat()
            if start_due is not None
            else None
        )
        schedule.append(
            {
                "period": period,
                "due_date": due_str,
                "opening_balance": opening,
                "interest_inr": interest,
                "principal_component_inr": principal_component,
                "emi_inr": scheduled_emi,
                "closing_balance": closing,
            }
        )
        balance = closing

    return schedule
