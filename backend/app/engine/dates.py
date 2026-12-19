"""Pure stdlib date utilities for True-To-Cost financial schedules.

Zero external dependencies. Strict ISO-8601 (YYYY-MM-DD) parsing.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
import re

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_iso_date(value: str | date) -> date:
    """Parse an ISO-8601 date string (``YYYY-MM-DD``) or return a ``date``."""
    if isinstance(value, datetime):
        raise ValueError(f"Expected ISO date string 'YYYY-MM-DD' or date, got datetime: {value!r}")
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"Expected ISO date string 'YYYY-MM-DD' or date, got {type(value).__name__}")
    text = value.strip()
    if not _ISO_DATE_RE.fullmatch(text):
        raise ValueError(f"Invalid ISO date format (expected YYYY-MM-DD): {value!r}")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date value: {value!r}") from exc


def add_months(start_date: date | str, months: int) -> date:
    """Add ``months`` calendar months to ``start_date``, clamping day to month end."""
    if isinstance(months, bool) or not isinstance(months, int):
        raise ValueError(f"months must be an integer, got {type(months).__name__}")
    base = parse_iso_date(start_date)
    total_months = (base.year * 12 + (base.month - 1)) + months
    target_year = total_months // 12
    target_month = (total_months % 12) + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    return date(target_year, target_month, min(base.day, last_day))


def days_between(start_date: date | str, end_date: date | str) -> int:
    """Return signed day count ``(end_date - start_date).days``."""
    start = parse_iso_date(start_date)
    end = parse_iso_date(end_date)
    return (end - start).days


def build_monthly_due_dates(first_due_date: date | str, tenure_months: int) -> list[date]:
    """Generate ``tenure_months`` monthly due dates starting at ``first_due_date``."""
    if isinstance(tenure_months, bool) or not isinstance(tenure_months, int) or tenure_months < 1:
        raise ValueError(f"tenure_months must be a positive integer, got {tenure_months!r}")
    start = parse_iso_date(first_due_date)
    return [add_months(start, offset) for offset in range(tenure_months)]
