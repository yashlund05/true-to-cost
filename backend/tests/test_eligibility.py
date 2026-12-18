"""Unit tests for all 16 RB-IOS, 2026 eligibility rules (backend/app/eligibility.py)."""

from __future__ import annotations

from backend.app.eligibility import evaluate_eligibility
from backend.app.schemas import (
    ApplicableTimelineSource,
    DraftMode,
    EligibilityStatus,
    GrievanceContext,
    REResponseStatus,
)


def test_rule_01_legacy_pre_july_2026() -> None:
    ctx = GrievanceContext(pre_july_2026_legacy_filing=True)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_LEGACY_2021_TRANSITION"
    assert res.eligibility_status == EligibilityStatus.NEEDS_MORE_INFORMATION
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_02_excluded_forum() -> None:
    ctx = GrievanceContext(pending_or_decided_elsewhere=True)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R01_EXCLUDED_FORUM"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_03_excluded_subject() -> None:
    ctx = GrievanceContext(subject_exclusion_flagged=True)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R02_EXCLUDED_SUBJECT"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_04_excluded_advocate() -> None:
    ctx = GrievanceContext(filed_by_advocate=True)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R03_EXCLUDED_ADVOCATE"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_05_not_addressed_directly() -> None:
    ctx = GrievanceContext(addressed_directly_to_ombudsman=False)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R04_NOT_DIRECT"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_06_missing_mandatory_details() -> None:
    ctx = GrievanceContext(has_mandatory_details=False)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R05_MISSING_DETAILS"
    assert res.eligibility_status == EligibilityStatus.NEEDS_MORE_INFORMATION
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_07_approach_re_first() -> None:
    ctx = GrievanceContext(approached_re_first=False)
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R06_APPROACH_RE_FIRST"
    assert res.eligibility_status == EligibilityStatus.NOT_YET_ELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT


def test_rule_08_missing_core_info_and_bad_date() -> None:
    res = evaluate_eligibility(GrievanceContext(approached_re_first=None), evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R07_MISSING_CORE_INFO"
    assert res.eligibility_status == EligibilityStatus.NEEDS_MORE_INFORMATION

    bad_date = evaluate_eligibility(
        GrievanceContext(
            approached_re_first=True,
            initial_grievance_date="not-a-date",
            re_response_status=REResponseStatus.NONE,
        ),
        evaluation_date="2026-12-18",
    )
    assert bad_date.rule_applied == "RBIOS_2026_R07_MISSING_CORE_INFO"
    assert bad_date.eligibility_status == EligibilityStatus.NEEDS_MORE_INFORMATION


def test_rule_09_limitation_act() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2020-01-01",
        re_response_status=REResponseStatus.NONE,
        within_limitation_act=False,
    )
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R08_LIMITATION_ACT"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE


def test_rule_10_resolved_satisfied() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-12-01",
        re_response_status=REResponseStatus.REPLY_RECEIVED,
        re_last_communication_date="2026-12-10",
        borrower_satisfied=True,
    )
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R09_RESOLVED"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE


def test_rule_11_missing_reply_info() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-12-01",
        re_response_status=REResponseStatus.REPLY_RECEIVED,
        borrower_satisfied=False,
        re_last_communication_date=None,
    )
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R10_MISSING_REPLY_INFO"
    assert res.eligibility_status == EligibilityStatus.NEEDS_MORE_INFORMATION


def test_rule_12_worked_edge_case_dissatisfied_reply_before_30_days() -> None:
    """Borrower complains Dec 1, RE rejects Dec 10, eval Dec 18 -> ELIGIBLE immediately!
    Anchor date uses later date rule: max(2026-12-31, 2026-12-10) = 2026-12-31 -> deadline 2027-03-31.
    """
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-12-01",
        re_response_status=REResponseStatus.REPLY_RECEIVED,
        re_last_communication_date="2026-12-10",
        borrower_satisfied=False,
    )
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY"
    assert res.eligibility_status == EligibilityStatus.ELIGIBLE
    assert res.draft_mode == DraftMode.READY_TO_FILE
    assert res.relevant_dates["wait_expiry_date"] == "2026-12-31"
    assert res.relevant_dates["anchor_date_90d"] == "2026-12-31"
    assert res.relevant_dates["filing_deadline_date"] == "2027-03-31"


def test_rule_13_time_barred_reply() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-07-01",
        re_response_status=REResponseStatus.REPLY_RECEIVED,
        re_last_communication_date="2026-08-15",
        borrower_satisfied=False,
    )
    # anchor = max(2026-07-31, 2026-08-15) = 2026-08-15 -> deadline = 2026-11-13
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R12_TIME_BARRED_REPLY"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT
    assert res.relevant_dates["anchor_date_90d"] == "2026-08-15"
    assert res.relevant_dates["filing_deadline_date"] == "2026-11-13"


def test_rule_14_variable_waiting_period_longer_than_30_days() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-11-01",
        applicable_timeline_source=ApplicableTimelineSource.CARD_NETWORK,
        applicable_wait_days=60,
        re_response_status=REResponseStatus.INTERIM,
    )
    # 60 days from Nov 1 = Dec 31 -> on Dec 18, still NOT_YET_ELIGIBLE with 13 days remaining!
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R13_WAIT_PERIOD_ACTIVE"
    assert res.eligibility_status == EligibilityStatus.NOT_YET_ELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT
    assert res.relevant_dates["applicable_wait_days"] == 60
    assert res.relevant_dates["wait_expiry_date"] == "2026-12-31"
    assert res.relevant_dates["days_until_wait_expiry"] == 13


def test_rule_15_eligible_no_reply_after_wait_period() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-11-01",
        applicable_wait_days=30,
        re_response_status=REResponseStatus.NONE,
    )
    # wait expiry = 2026-12-01; eval = 2026-12-18 -> ELIGIBLE
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R14_ELIGIBLE_NO_REPLY"
    assert res.eligibility_status == EligibilityStatus.ELIGIBLE
    assert res.draft_mode == DraftMode.READY_TO_FILE


def test_rule_16_time_barred_no_reply() -> None:
    ctx = GrievanceContext(
        approached_re_first=True,
        initial_grievance_date="2026-07-01",
        applicable_wait_days=30,
        re_response_status=REResponseStatus.NONE,
    )
    # wait expiry = 2026-07-31; deadline = 2026-10-29; eval = 2026-12-18 -> INELIGIBLE
    res = evaluate_eligibility(ctx, evaluation_date="2026-12-18")
    assert res.rule_applied == "RBIOS_2026_R15_TIME_BARRED_NO_REPLY"
    assert res.eligibility_status == EligibilityStatus.INELIGIBLE
    assert res.draft_mode == DraftMode.PRELIMINARY_DRAFT
