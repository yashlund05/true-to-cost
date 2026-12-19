"""Pure stdlib date utilities for True-To-Cost financial schedules.

Zero external dependencies. Strict ISO-8601 (YYYY-MM-DD) parsing.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

BANK_WAIT_DAYS = 30
RBI_FILING_WINDOW_DAYS = 90


def parse_iso_date(value: str | date) -> date:
    """Parse an ISO-8601 date string (``YYYY-MM-DD``) or return a ``date``."""
    if isinstance(value, datetime):
        raise ValueError(f"Expected ISO date string 'YYYY-MM-DD' or date, got datetime: {value!r}")  # noqa: TRY004  # contract: invalid input type raises ValueError (pinned in test_dates.py)
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"Expected ISO date string 'YYYY-MM-DD' or date, got {type(value).__name__}")  # noqa: TRY004  # contract: invalid input type raises ValueError (pinned in test_dates.py)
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
        raise ValueError(f"months must be an integer, got {type(months).__name__}")  # noqa: TRY004  # contract: invalid input type raises ValueError (pinned in test_dates.py)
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


def bank_deadline(filed_date: date | str) -> date:
    """Return the 30-day Regulated Entity response deadline (``filed_date + 30 days``).

    Rule (RB-IOS 2026, AS_OF 2026-12-19): calendar-day addition with no weekend or
    holiday shifting, as recorded in ``docs/COMPLAINT_ELIGIBILITY_SPEC.md`` and
    ``docs/regulatory_facts.md``.
    """
    return parse_iso_date(filed_date) + timedelta(days=BANK_WAIT_DAYS)


def rbi_deadline(
    filed_date: date | str,
    reply_date: date | str | None = None,
) -> date:
    """Return the 90-day RBI Ombudsman filing deadline.

    Rule (RB-IOS 2026, AS_OF 2026-12-19): ``max(reply_date, filed_date + 30 days) + 90 days``
    (or ``(filed_date + 30 days) + 90 days`` when ``reply_date`` is ``None``). Calendar-day
    addition with no weekend or holiday shifting, as recorded in
    ``docs/COMPLAINT_ELIGIBILITY_SPEC.md`` and ``docs/regulatory_facts.md``.
    """
    wait_expiry = bank_deadline(filed_date)
    anchor = max(wait_expiry, parse_iso_date(reply_date)) if reply_date is not None else wait_expiry
    return anchor + timedelta(days=RBI_FILING_WINDOW_DAYS)
