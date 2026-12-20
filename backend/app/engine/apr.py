"""Deterministic APR & monthly IRR engine for True-To-Cost (ADR-004).

Fixed convention:
- Basis: IRR on net disbursed amount, monthly cash flows.
- Primary (RBI-compliant): Effective annualisation ``((1 + r_m) ** 12 - 1) * 100``.
- Secondary (display comparison only): Nominal ``12 * r_m * 100`` explicitly labelled ``"nominal"``.
- Solver tolerance: ``1e-10`` (bracketed bisection + safeguarded Newton-Raphson refinement).
- Zero LLM/Gemini calls. Zero hardcoded outputs. Stdlib only.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .cashflows import (
    build_cash_flows,
    calculate_net_disbursed_amount,
    validate_cash_flows,
)

APR_CONVENTION = "EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10"
DEFAULT_TOLERANCE = 1e-10
DEFAULT_MAX_ITERATIONS = 200
_MIN_RATE = -0.999999999


@dataclass(frozen=True)
class APRResult:
    """Structured deterministic APR computation result."""

    monthly_irr: float
    apr_effective_pct: float
    apr_nominal_pct: float
    convention: str
    iterations: int
    residual: float
    converged: bool
    cash_flows: list[float]
    effective_annual_used: bool = True
    nominal_label: str = "nominal"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary."""
        return {
            "monthly_irr": self.monthly_irr,
            "apr_effective_pct": self.apr_effective_pct,
            "apr_nominal_pct": self.apr_nominal_pct,
            "convention": self.convention,
            "iterations": self.iterations,
            "residual": self.residual,
            "converged": self.converged,
            "cash_flows": list(self.cash_flows),
            "effective_annual_used": self.effective_annual_used,
            "nominal_label": self.nominal_label,
        }


def npv(rate: float, cash_flows: Sequence[float]) -> float:
    """Evaluate ``sum(cf_t / (1 + rate)^t)`` for finite ``rate > -1.0``."""
    if (
        isinstance(rate, bool)
        or not isinstance(rate, (int, float))
        or not math.isfinite(rate)
        or rate <= -1.0
    ):
        raise ValueError(f"Discount rate must be a finite number > -1.0, got {rate!r}")
    one_plus_r = 1.0 + rate
    total = 0.0
    discount = 1.0
    for t, cf in enumerate(cash_flows):
        if t == 0:
            total += cf
        else:
            discount *= one_plus_r
            if not math.isfinite(discount):
                break
            if discount == 0.0:
                if cf == 0.0:
                    continue
                return math.copysign(math.inf, cf)
            total += cf / discount
            if not math.isfinite(total):
                return total
    return total


def npv_derivative(rate: float, cash_flows: Sequence[float]) -> float:
    """Evaluate first derivative ``d/dr NPV(r) = sum(-t * cf_t / (1 + rate)^(t+1))``."""
    if (
        isinstance(rate, bool)
        or not isinstance(rate, (int, float))
        or not math.isfinite(rate)
        or rate <= -1.0
    ):
        raise ValueError(f"Discount rate must be a finite number > -1.0, got {rate!r}")
    one_plus_r = 1.0 + rate
    total = 0.0
    discount = one_plus_r  # (1 + r)^1
    for t in range(1, len(cash_flows)):
        discount *= one_plus_r  # (1 + r)^(t+1)
        if not math.isfinite(discount):
            break
        cf = cash_flows[t]
        if discount == 0.0:
            if cf == 0.0:
                continue
            return math.copysign(math.inf, -cf)
        total -= (t * cf) / discount
        if not math.isfinite(total):
            return total
    return total


def _find_sign_bracket(
    cash_flows: Sequence[float],
) -> tuple[float, float, float, float]:
    """Find a sign-change bracket ``(lo, hi, f_lo, f_hi)`` around a root ``r_m > -1``."""
    f0 = npv(0.0, cash_flows)
    if f0 == 0.0:
        return 0.0, 0.0, 0.0, 0.0

    # For standard borrower loans [+net, -emi, -emi, ...]:
    # - Total repayments > net  => f(0) < 0  => root r_m > 0
    # - Total repayments < net  => f(0) > 0  => root r_m in (-1, 0)
    if f0 < 0.0:
        lo = 0.0
        f_lo = f0
        hi = 0.01
        for _ in range(80):
            f_hi = npv(hi, cash_flows)
            if f_hi > 0.0:
                return lo, hi, f_lo, f_hi
            if f_hi == 0.0:
                return hi, hi, 0.0, 0.0
            lo = hi
            f_lo = f_hi
            hi *= 2.0
            if hi > 1e6:
                break
        # Fallback: scan downward in case of non-standard cash flows.
        hi = 0.0
        f_hi = f0
        for step in (
            0.01,
            0.05,
            0.1,
            0.25,
            0.5,
            0.75,
            0.9,
            0.95,
            0.99,
            0.999,
            0.9999,
            _MIN_RATE * -1.0,
        ):
            lo = -step
            f_lo = npv(lo, cash_flows)
            if math.isfinite(f_lo) and f_lo * f_hi < 0.0:
                return lo, hi, f_lo, f_hi
    else:
        hi = 0.0
        f_hi = f0
        for step in (
            0.01,
            0.05,
            0.1,
            0.25,
            0.5,
            0.75,
            0.9,
            0.95,
            0.99,
            0.999,
            0.9999,
            0.999999,
            -_MIN_RATE,
        ):
            lo = -step
            f_lo = npv(lo, cash_flows)
            if math.isfinite(f_lo) and f_lo < 0.0:
                return lo, hi, f_lo, f_hi
            if f_lo == 0.0:
                return lo, lo, 0.0, 0.0
        # Fallback: scan upward in case of non-standard cash flows.
        lo = 0.0
        f_lo = f0
        hi = 0.01
        for _ in range(80):
            f_hi = npv(hi, cash_flows)
            if f_hi < 0.0:
                return lo, hi, f_lo, f_hi
            if f_hi == 0.0:
                return hi, hi, 0.0, 0.0
            lo = hi
            f_lo = f_hi
            hi *= 2.0
            if hi > 1e6:
                break

    raise ValueError(
        "Unable to bracket a valid monthly IRR root for the provided cash flows "
        "(no sign change found in (-1, +inf))"
    )


def calculate_monthly_irr(
    cash_flows: Sequence[float],
    *,
    tolerance: float = DEFAULT_TOLERANCE,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
) -> tuple[float, int, float, bool]:
    """Solve ``NPV(r_m, cash_flows) = 0`` using bracketed bisection + safeguarded Newton-Raphson.

    Returns ``(monthly_irr, iterations, residual, converged)``.
    """
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not math.isfinite(tolerance)
        or tolerance <= 0.0
    ):
        raise ValueError(
            f"tolerance must be a finite positive float, got {tolerance!r}"
        )
    if (
        isinstance(max_iterations, bool)
        or not isinstance(max_iterations, int)
        or max_iterations < 1
    ):
        raise ValueError(
            f"max_iterations must be a positive integer, got {max_iterations!r}"
        )

    flows = validate_cash_flows(cash_flows)

    # Count non-zero sign transitions; >1 may yield multiple real IRR roots
    # (Descartes' rule of signs). Standard borrower loans [+N, -E1..-En] have exactly 1.
    sign_changes = 0
    prev_sign = 0
    for cf in flows:
        if cf == 0.0:
            continue
        cur_sign = 1 if cf > 0.0 else -1
        if prev_sign != 0 and cur_sign != prev_sign:
            sign_changes += 1
        prev_sign = cur_sign
    if sign_changes > 1:
        raise ValueError(
            "Ambiguous cash-flow series with multiple sign changes may have multiple IRR roots; "
            "provide a standard single-sign-change loan cash-flow vector."
        )

    scale = max(abs(cf) for cf in flows)
    # Scale-aware residual target ensures large INR principals (e.g. Rs 5,00,000)
    # converge cleanly to IEEE-754 double precision while keeping tolerance <= 1e-10.
    f_tol = max(tolerance, 1e-14 * scale)

    lo, hi, f_lo, _f_hi = _find_sign_bracket(flows)
    if lo == hi:
        if not math.isfinite(lo) or lo <= -1.0:
            raise ValueError(
                f"Computed monthly IRR must be finite and > -1.0, got {lo!r}"
            )
        return lo, 0, npv(lo, flows), True

    # Initialize estimate at midpoint of bracket.
    r = 0.5 * (lo + hi)
    f = npv(r, flows)
    iterations = 0
    converged = False

    for iterations in range(1, max_iterations + 1):
        if abs(f) <= f_tol and (hi - lo) <= tolerance:
            converged = True
            break

        # Update bracket strictly preserving sign change.
        if (f_lo < 0.0 and f < 0.0) or (f_lo > 0.0 and f > 0.0):
            lo = r
            f_lo = f
        else:
            hi = r

        df = npv_derivative(r, flows)
        candidate: float | None = None
        if math.isfinite(df) and abs(df) > 1e-18:
            newton_r = r - f / df
            if lo < newton_r < hi:
                candidate = newton_r

        if candidate is None:
            candidate = 0.5 * (lo + hi)

        step = abs(candidate - r)
        r = candidate
        f = npv(r, flows)

        if abs(f) <= f_tol and (step <= tolerance or (hi - lo) <= tolerance):
            converged = True
            break

    # Final polish: if bracket closed within tolerance, verify residual is finite.
    if not converged and (hi - lo) <= tolerance and abs(f) <= f_tol * 10.0:
        converged = True

    if not math.isfinite(r) or r <= -1.0:
        raise ValueError(f"Computed monthly IRR must be finite and > -1.0, got {r!r}")

    return r, iterations, f, converged


def calculate_apr(
    cash_flows: Sequence[float],
    *,
    tolerance: float = DEFAULT_TOLERANCE,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
) -> APRResult:
    """Compute effective and nominal APR from canonical monthly borrower cash flows.

    Primary (RBI-compliant, ADR-004): ``apr_effective_pct = ((1 + r_m) ** 12 - 1) * 100``
    Secondary (comparison only): ``apr_nominal_pct = 12 * r_m * 100`` (labelled ``"nominal"``)
    """
    flows = validate_cash_flows(cash_flows)
    monthly_irr, iterations, residual, converged = calculate_monthly_irr(
        flows,
        tolerance=tolerance,
        max_iterations=max_iterations,
    )
    try:
        apr_effective_pct = ((1.0 + monthly_irr) ** 12 - 1.0) * 100.0
    except OverflowError as exc:
        raise ValueError(
            f"Effective APR overflowed for monthly_irr={monthly_irr!r}"
        ) from exc
    if not math.isfinite(apr_effective_pct):
        raise ValueError(f"Effective APR is not finite for monthly_irr={monthly_irr!r}")
    apr_nominal_pct = 12.0 * monthly_irr * 100.0

    return APRResult(
        monthly_irr=monthly_irr,
        apr_effective_pct=apr_effective_pct,
        apr_nominal_pct=apr_nominal_pct,
        convention=APR_CONVENTION,
        iterations=iterations,
        residual=residual,
        converged=converged,
        cash_flows=flows,
    )


def calculate_disclosed_fee_apr(
    principal_inr: float,
    emi_inr: float,
    tenure_months: int,
    *,
    disclosed_upfront_fees: Sequence[float] | None = None,
    recurring_fees_per_period: float = 0.0,
    tolerance: float = DEFAULT_TOLERANCE,
) -> APRResult:
    """Compute APR from sanctioned principal, disclosed upfront fees, EMI, and tenure."""
    net_disbursed = calculate_net_disbursed_amount(
        principal_inr, disclosed_upfront_fees
    )
    flows = build_cash_flows(
        net_disbursed,
        emi_inr,
        tenure_months,
        recurring_fees_per_period=recurring_fees_per_period,
    )
    return calculate_apr(flows, tolerance=tolerance)
