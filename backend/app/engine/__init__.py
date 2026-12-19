"""True-To-Cost deterministic financial engine (ADR-004).

Zero Gemini/LLM dependencies. Pure Python stdlib only.
"""

from .apr import (
    APR_CONVENTION,
    DEFAULT_MAX_ITERATIONS,
    DEFAULT_TOLERANCE,
    APRResult,
    calculate_apr,
    calculate_disclosed_fee_apr,
    calculate_monthly_irr,
    npv,
    npv_derivative,
)
from .cashflows import (
    build_amortization_schedule,
    build_cash_flows,
    calculate_net_disbursed_amount,
    calculate_reducing_balance_emi,
    validate_cash_flows,
)
from .dates import (
    add_months,
    build_monthly_due_dates,
    days_between,
    parse_iso_date,
)

__all__ = [
    "APR_CONVENTION",
    "DEFAULT_MAX_ITERATIONS",
    "DEFAULT_TOLERANCE",
    "APRResult",
    "add_months",
    "build_amortization_schedule",
    "build_cash_flows",
    "build_monthly_due_dates",
    "calculate_apr",
    "calculate_disclosed_fee_apr",
    "calculate_monthly_irr",
    "calculate_net_disbursed_amount",
    "calculate_reducing_balance_emi",
    "days_between",
    "npv",
    "npv_derivative",
    "parse_iso_date",
    "validate_cash_flows",
]
