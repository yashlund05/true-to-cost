"""Pure stdlib date utilities for True-To-Cost financial schedules.

Zero external dependencies. Strict ISO-8601 (YYYY-MM-DD) parsing.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BANK_REPLY_WINDOW_DAYS = 30
RBI_FILING_WINDOW_DAYS = 90


@dataclass(frozen=True)
class ComplaintDeadlines:
    """Deterministic lender-response and RBI-filing deadlines."""

    bank_deadline: date
    rbi_deadline: date


def parse_iso_date(value: str | date) -> date:
    """Parse an ISO-8601 date string (``YYYY-MM-DD``) or return a ``date``."""
    if isinstance(value, datetime):
        raise ValueError(  # noqa: TRY004 - callers rely on one validation exception type
            f"Expected ISO date string 'YYYY-MM-DD' or date, got datetime: {value!r}"
        )
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(  # noqa: TRY004 - callers rely on one validation exception type
            f"Expected ISO date string 'YYYY-MM-DD' or date, got {type(value).__name__}"
        )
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
        raise ValueError(  # noqa: TRY004 - callers rely on one validation exception type
            f"months must be an integer, got {type(months).__name__}"
        )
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


def build_monthly_due_dates(
    first_due_date: date | str, tenure_months: int
) -> list[date]:
    """Generate ``tenure_months`` monthly due dates starting at ``first_due_date``."""
    if (
        isinstance(tenure_months, bool)
        or not isinstance(tenure_months, int)
        or tenure_months < 1
    ):
        raise ValueError(
            f"tenure_months must be a positive integer, got {tenure_months!r}"
        )
    start = parse_iso_date(first_due_date)
    return [add_months(start, offset) for offset in range(tenure_months)]


def calculate_bank_deadline(
    bank_filing_date: date | str,
    response_window_days: int = BANK_REPLY_WINDOW_DAYS,
) -> date:
    """Return the lender-response deadline after a borrower grievance is filed."""
    if isinstance(response_window_days, bool) or not isinstance(
        response_window_days, int
    ):
        raise ValueError("response_window_days must be an integer")  # noqa: TRY004
    if response_window_days < 0:
        raise ValueError("response_window_days must be non-negative")
    return parse_iso_date(bank_filing_date) + timedelta(days=response_window_days)


def calculate_rbi_deadline(
    bank_filing_date: date | str,
    bank_reply_date: date | str | None = None,
    *,
    response_window_days: int = BANK_REPLY_WINDOW_DAYS,
    filing_window_days: int = RBI_FILING_WINDOW_DAYS,
) -> date:
    """Return the RBI filing deadline anchored to the later bank deadline/reply."""
    if isinstance(filing_window_days, bool) or not isinstance(filing_window_days, int):
        raise ValueError("filing_window_days must be an integer")  # noqa: TRY004
    if filing_window_days < 0:
        raise ValueError("filing_window_days must be non-negative")
    bank_due = calculate_bank_deadline(bank_filing_date, response_window_days)
    reply = parse_iso_date(bank_reply_date) if bank_reply_date is not None else bank_due
    return max(bank_due, reply) + timedelta(days=filing_window_days)


def calculate_complaint_deadlines(
    bank_filing_date: date | str,
    bank_reply_date: date | str | None = None,
    *,
    response_window_days: int = BANK_REPLY_WINDOW_DAYS,
    filing_window_days: int = RBI_FILING_WINDOW_DAYS,
) -> ComplaintDeadlines:
    """Return both deterministic deadlines used by complaint drafting."""
    bank_due = calculate_bank_deadline(bank_filing_date, response_window_days)
    rbi_due = calculate_rbi_deadline(
        bank_filing_date,
        bank_reply_date,
        response_window_days=response_window_days,
        filing_window_days=filing_window_days,
    )
    return ComplaintDeadlines(bank_deadline=bank_due, rbi_deadline=rbi_due)
