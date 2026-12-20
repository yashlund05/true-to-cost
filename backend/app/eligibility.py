"""Deterministic RB-IOS, 2026 complaint eligibility & maintainability engine.

Implements ALL 16 rules from ``docs/COMPLAINT_ELIGIBILITY_SPEC.md`` verbatim:
1.  RBIOS_LEGACY_2021_TRANSITION
2.  RBIOS_2026_R01_EXCLUDED_FORUM
3.  RBIOS_2026_R02_EXCLUDED_SUBJECT
4.  RBIOS_2026_R03_EXCLUDED_ADVOCATE
5.  RBIOS_2026_R04_NOT_DIRECT
6.  RBIOS_2026_R05_MISSING_DETAILS
7.  RBIOS_2026_R06_APPROACH_RE_FIRST
8.  RBIOS_2026_R07_MISSING_CORE_INFO
9.  RBIOS_2026_R08_LIMITATION_ACT
10. RBIOS_2026_R09_RESOLVED
11. RBIOS_2026_R10_MISSING_REPLY_INFO
12. RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY
13. RBIOS_2026_R12_TIME_BARRED_REPLY
14. RBIOS_2026_R13_WAIT_PERIOD_ACTIVE
15. RBIOS_2026_R14_ELIGIBLE_NO_REPLY
16. RBIOS_2026_R15_TIME_BARRED_NO_REPLY

Core rule: Eligibility and maintainability are evaluated EXCLUSIVELY by
deterministic Python code. Gemini NEVER decides eligibility or overrides dates.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from .engine.dates import parse_iso_date
from .schemas import (
    DraftMode,
    EligibilityDecision,
    EligibilityStatus,
    GrievanceContext,
    REResponseStatus,
)

DEFAULT_WAIT_DAYS = 30
FILING_WINDOW_DAYS = 90
RBI_CMS_URL = "https://cms.rbi.org.in"


def _safe_parse_iso(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return parse_iso_date(value)
    except (ValueError, TypeError):
        return None


def _base_dates(
    eval_date: date, effective_wait_days: int
) -> dict[str, str | int | None]:
    return {
        "evaluation_date": eval_date.isoformat(),
        "initial_grievance_date": None,
        "applicable_wait_days": effective_wait_days,
        "wait_expiry_date": None,
        "re_last_communication_date": None,
        "anchor_date_90d": None,
        "filing_deadline_date": None,
        "days_until_wait_expiry": None,
        "days_until_filing_deadline": None,
    }


def evaluate_eligibility(
    context: GrievanceContext,
    *,
    evaluation_date: date | str | None = None,
) -> EligibilityDecision:
    """Evaluate RB-IOS, 2026 maintainability strictly top-to-bottom."""
    raw_eval = evaluation_date or context.evaluation_date
    eval_date = _safe_parse_iso(raw_eval) if isinstance(raw_eval, str) else raw_eval
    if eval_date is None:
        eval_date = datetime.now(UTC).date()

    # Effective waiting period is NEVER hardcoded to flat 30 days when a longer
    # RBI, NPCI, or card-network guideline timeline applies.
    effective_wait_days = max(
        DEFAULT_WAIT_DAYS, context.applicable_wait_days or DEFAULT_WAIT_DAYS
    )
    relevant_dates = _base_dates(eval_date, effective_wait_days)

    initial_dt = _safe_parse_iso(context.initial_grievance_date)
    last_comm_dt = _safe_parse_iso(context.re_last_communication_date)
    if initial_dt is not None:
        relevant_dates["initial_grievance_date"] = initial_dt.isoformat()
    if last_comm_dt is not None:
        relevant_dates["re_last_communication_date"] = last_comm_dt.isoformat()

    # Rule 1: Legacy pre-July-2026 filing transition note
    if context.pre_july_2026_legacy_filing:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.NEEDS_MORE_INFORMATION,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Complaints already received prior to July 1, 2026 remain governed by "
                "RB-IOS, 2021 (replaced for new filings on July 1, 2026 by RB-IOS, 2026). "
                "Please verify the applicable legacy timeline separately."
            ),
            supporting_evidence=["grievance_context.pre_july_2026_legacy_filing=true"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_LEGACY_2021_TRANSITION",
        )

    # Rule 2: Pending or decided in another forum
    if context.pending_or_decided_elsewhere is True:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "The same grievance is indicated as pending before or already decided by "
                "an Ombudsman, court, tribunal, or arbitrator, which appears excluded under "
                "RB-IOS, 2026."
            ),
            supporting_evidence=["grievance_context.pending_or_decided_elsewhere=true"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R01_EXCLUDED_FORUM",
        )

    # Rule 3: Excluded subject matter
    if context.subject_exclusion_flagged is True:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Subject matter is flagged under excluded categories (commercial judgment, "
                "vendor/outsourcing contract, employee dispute, internal policy, or outside "
                "RBI purview)."
            ),
            supporting_evidence=["grievance_context.subject_exclusion_flagged=true"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R02_EXCLUDED_SUBJECT",
        )

    # Rule 4: Filed by advocate who is not personally aggrieved
    if context.filed_by_advocate is True:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Complaint is indicated as submitted through an advocate who is not "
                "personally the aggrieved party, which appears non-maintainable under "
                "RB-IOS, 2026."
            ),
            supporting_evidence=["grievance_context.filed_by_advocate=true"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R03_EXCLUDED_ADVOCATE",
        )

    # Rule 5: Not addressed directly to the RBI Ombudsman
    if context.addressed_directly_to_ombudsman is False:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Complaint is not addressed directly to the RBI Ombudsman (for example, "
                "merely marked in CC/endorsement)."
            ),
            supporting_evidence=[
                "grievance_context.addressed_directly_to_ombudsman=false"
            ],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R04_NOT_DIRECT",
        )

    # Rule 6: Missing mandatory complaint details
    if context.has_mandatory_details is False:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.NEEDS_MORE_INFORMATION,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Mandatory complaint details (complainant identity, Regulated Entity name, "
                "loan reference, facts, or relief sought) are marked incomplete."
            ),
            supporting_evidence=["grievance_context.has_mandatory_details=false"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R05_MISSING_DETAILS",
        )

    # Rule 7: Must approach Regulated Entity (RE) first
    if context.approached_re_first is False:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.NOT_YET_ELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "Borrower has not yet lodged a formal written complaint directly with the "
                "Regulated Entity (RE). Please send the Bank Grievance Letter first."
            ),
            supporting_evidence=["grievance_context.approached_re_first=false"],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R06_APPROACH_RE_FIRST",
        )

    # Rule 8: Missing core complaint inputs
    if (
        context.approached_re_first is None
        or initial_dt is None
        or context.re_response_status is None
    ):
        missing: list[str] = []
        if context.approached_re_first is None:
            missing.append("approached_re_first")
        if initial_dt is None:
            missing.append("initial_grievance_date")
        if context.re_response_status is None:
            missing.append("re_response_status")
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.NEEDS_MORE_INFORMATION,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                f"Required complaint metadata missing or invalid ({', '.join(missing)}); "
                "cannot evaluate RB-IOS, 2026 maintainability deterministically."
            ),
            supporting_evidence=[f"missing:{field}" for field in missing],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R07_MISSING_CORE_INFO",
        )

    # Compute deterministic RB-IOS, 2026 date arithmetic
    wait_expiry_dt = initial_dt + timedelta(days=effective_wait_days)
    anchor_dt = (
        max(wait_expiry_dt, last_comm_dt)
        if last_comm_dt is not None
        else wait_expiry_dt
    )
    filing_deadline_dt = anchor_dt + timedelta(days=FILING_WINDOW_DAYS)

    wait_period_elapsed = eval_date > wait_expiry_dt
    within_90_day_window = eval_date <= filing_deadline_dt
    days_until_wait_expiry = max(0, (wait_expiry_dt - eval_date).days)
    days_until_filing_deadline = max(0, (filing_deadline_dt - eval_date).days)

    relevant_dates.update(
        {
            "evaluation_date": eval_date.isoformat(),
            "initial_grievance_date": initial_dt.isoformat(),
            "applicable_wait_days": effective_wait_days,
            "wait_expiry_date": wait_expiry_dt.isoformat(),
            "re_last_communication_date": last_comm_dt.isoformat()
            if last_comm_dt
            else None,
            "anchor_date_90d": anchor_dt.isoformat(),
            "filing_deadline_date": filing_deadline_dt.isoformat(),
            "days_until_wait_expiry": days_until_wait_expiry,
            "days_until_filing_deadline": days_until_filing_deadline,
        }
    )

    # Rule 9: Limitation Act, 1963 bar
    if context.within_limitation_act is False:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                "The initial complaint to the Regulated Entity appears to fall outside the "
                "Limitation Act, 1963 period."
            ),
            supporting_evidence=[
                "grievance_context.within_limitation_act=false",
                f"grievance_context.initial_grievance_date={initial_dt.isoformat()}",
            ],
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R08_LIMITATION_ACT",
        )

    evidence = [
        "grievance_context.approached_re_first=true",
        f"grievance_context.initial_grievance_date={initial_dt.isoformat()}",
        f"grievance_context.applicable_timeline_source={context.applicable_timeline_source.value}",
        f"grievance_context.applicable_wait_days={effective_wait_days}",
        f"grievance_context.re_response_status={context.re_response_status.value}",
    ]
    if last_comm_dt is not None:
        evidence.append(
            f"grievance_context.re_last_communication_date={last_comm_dt.isoformat()}"
        )

    # Reply-received branch (Rules 10–13)
    if context.re_response_status == REResponseStatus.REPLY_RECEIVED:
        # Rule 10: Borrower satisfied -> resolved / ineligible
        if context.borrower_satisfied is True:
            evidence.append("grievance_context.borrower_satisfied=true")
            return EligibilityDecision(
                eligibility_status=EligibilityStatus.INELIGIBLE,
                draft_mode=DraftMode.PRELIMINARY_DRAFT,
                reason=(
                    "Borrower marked the Regulated Entity's reply as satisfactory; no "
                    "unresolved escalation is indicated."
                ),
                supporting_evidence=evidence,
                relevant_dates=relevant_dates,
                rule_applied="RBIOS_2026_R09_RESOLVED",
            )

        # Rule 11: Missing satisfaction flag or last communication date
        if context.borrower_satisfied is None or last_comm_dt is None:
            missing_reply: list[str] = []
            if context.borrower_satisfied is None:
                missing_reply.append("borrower_satisfied")
            if last_comm_dt is None:
                missing_reply.append("re_last_communication_date")
            return EligibilityDecision(
                eligibility_status=EligibilityStatus.NEEDS_MORE_INFORMATION,
                draft_mode=DraftMode.PRELIMINARY_DRAFT,
                reason=(
                    f"Missing or invalid reply metadata ({', '.join(missing_reply)}) needed "
                    "to apply the RB-IOS, 2026 90-day later-date filing rule."
                ),
                supporting_evidence=evidence + [f"missing:{m}" for m in missing_reply],
                relevant_dates=relevant_dates,
                rule_applied="RBIOS_2026_R10_MISSING_REPLY_INFO",
            )

        evidence.append("grievance_context.borrower_satisfied=false")

        # Rule 12: Dissatisfied reply inside 90-day window (no need to wait full 30 days!)
        if within_90_day_window:
            return EligibilityDecision(
                eligibility_status=EligibilityStatus.ELIGIBLE,
                draft_mode=DraftMode.READY_TO_FILE,
                reason=(
                    "Borrower is dissatisfied with the Regulated Entity's reply and need not "
                    "wait for any remaining waiting period to expire. Based on the inputs "
                    f"provided, the complaint appears eligible to file at {RBI_CMS_URL} by "
                    f"{filing_deadline_dt.isoformat()} (anchored to later date "
                    f"{anchor_dt.isoformat()}). Final maintainability is determined solely "
                    "by the RBI Ombudsman."
                ),
                supporting_evidence=evidence,
                relevant_dates=relevant_dates,
                rule_applied="RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY",
            )

        # Rule 13: Dissatisfied reply past 90-day filing deadline
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.INELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                f"Appears past the 90-day filing deadline ({filing_deadline_dt.isoformat()}, "
                f"anchored to the later relevant date {anchor_dt.isoformat()})."
            ),
            supporting_evidence=evidence,
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R12_TIME_BARRED_REPLY",
        )

    # No final reply branch: NONE or INTERIM (Rules 14–16)
    # Rule 14: Waiting period still active
    if not wait_period_elapsed:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.NOT_YET_ELIGIBLE,
            draft_mode=DraftMode.PRELIMINARY_DRAFT,
            reason=(
                f"Applicable waiting period ({effective_wait_days} days; "
                f"{days_until_wait_expiry} day(s) remaining until {wait_expiry_dt.isoformat()}) "
                "has not elapsed and no final reply has been received from the Regulated Entity."
            ),
            supporting_evidence=evidence,
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R13_WAIT_PERIOD_ACTIVE",
        )

    # Rule 15: Waiting period elapsed, within 90-day window
    if within_90_day_window:
        return EligibilityDecision(
            eligibility_status=EligibilityStatus.ELIGIBLE,
            draft_mode=DraftMode.READY_TO_FILE,
            reason=(
                f"Applicable waiting period ({effective_wait_days} days) elapsed on "
                f"{wait_expiry_dt.isoformat()} without final resolution. Based on the inputs "
                f"provided, the complaint appears eligible to file at {RBI_CMS_URL} by "
                f"{filing_deadline_dt.isoformat()} (anchored to {anchor_dt.isoformat()}). "
                "Final maintainability is determined solely by the RBI Ombudsman."
            ),
            supporting_evidence=evidence,
            relevant_dates=relevant_dates,
            rule_applied="RBIOS_2026_R14_ELIGIBLE_NO_REPLY",
        )

    # Rule 16: Waiting period elapsed, past 90-day filing window
    return EligibilityDecision(
        eligibility_status=EligibilityStatus.INELIGIBLE,
        draft_mode=DraftMode.PRELIMINARY_DRAFT,
        reason=(
            f"Appears past the 90-day filing deadline ({filing_deadline_dt.isoformat()}, "
            f"anchored to {anchor_dt.isoformat()})."
        ),
        supporting_evidence=evidence,
        relevant_dates=relevant_dates,
        rule_applied="RBIOS_2026_R15_TIME_BARRED_NO_REPLY",
    )
