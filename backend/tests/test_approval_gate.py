"""Exhaustive unit tests for the ADR-007 5-condition HTTP 403 approval gate."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from app.security.approval_gate import (
    APPROVAL_REQUIRED_CODE,
    ApprovalGateError,
    enforce_approval_gate,
    validate_approval_gate,
)


def _make_finding(
    finding_id: str,
    *,
    case_id: str = "case_A",
    analysis_version: int = 2,
    lifecycle_status: str = "ACTIVE",
    stale: bool = False,
) -> dict:
    return {
        "finding_id": finding_id,
        "case_id": case_id,
        "analysis_version": analysis_version,
        "lifecycle_status": lifecycle_status,
        "stale": stale,
    }


def _make_approval(
    *,
    case_id: str = "case_A",
    analysis_version: int = 2,
    approved_finding_ids: list[str] | None = None,
    rejected_finding_ids: list[str] | None = None,
    confirmed_accuracy: bool = True,
    stale: bool = False,
    approval_id: str = "appr_01",
) -> dict:
    return {
        "approval_id": approval_id,
        "case_id": case_id,
        "analysis_version": analysis_version,
        "approved_finding_ids": ["fnd_R1", "fnd_R2"]
        if approved_finding_ids is None
        else approved_finding_ids,
        "rejected_finding_ids": []
        if rejected_finding_ids is None
        else rejected_finding_ids,
        "confirmed_accuracy": confirmed_accuracy,
        "stale": stale,
    }


def test_happy_path_all_requested_approved() -> None:
    findings = [
        _make_finding("fnd_R1"),
        _make_finding("fnd_R2"),
        _make_finding("fnd_R3"),
    ]
    approval = _make_approval(approved_finding_ids=["fnd_R1", "fnd_R2"])

    approved_ids = enforce_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1", "fnd_R2"],
        approval=approval,
        case_findings=findings,
    )
    assert approved_ids == ["fnd_R1", "fnd_R2"]


def test_happy_path_subset_and_dedup() -> None:
    findings = [_make_finding("fnd_R1"), _make_finding("fnd_R2")]
    approval = _make_approval(approved_finding_ids=["fnd_R1", "fnd_R2"])

    approved_ids = enforce_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1", "fnd_R1"],
        approval=approval,
        case_findings=findings,
    )
    assert approved_ids == ["fnd_R1"]


# Condition (a): zero approved findings / missing approval / unconfirmed accuracy
def test_condition_a_no_approval_record() -> None:
    with pytest.raises(ApprovalGateError) as exc:
        enforce_approval_gate(
            case_id="case_A",
            active_analysis_version=2,
            requested_finding_ids=["fnd_R1"],
            approval=None,
            case_findings=[_make_finding("fnd_R1")],
        )
    assert exc.value.status_code == 403
    assert exc.value.code == APPROVAL_REQUIRED_CODE
    assert "NO_APPROVAL" in exc.value.details["reason_codes"]


def test_condition_a_empty_approved_list() -> None:
    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=_make_approval(approved_finding_ids=[]),
        case_findings=[_make_finding("fnd_R1")],
    )
    assert result.allowed is False
    assert "ZERO_APPROVED_FINDINGS" in result.error_detail["details"]["reason_codes"]


def test_condition_a_accuracy_not_confirmed() -> None:
    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=_make_approval(confirmed_accuracy=False),
        case_findings=[_make_finding("fnd_R1")],
    )
    assert result.allowed is False
    assert "ACCURACY_NOT_CONFIRMED" in result.error_detail["details"]["reason_codes"]


def test_condition_a_empty_requested_findings() -> None:
    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=[],
        approval=_make_approval(),
        case_findings=[_make_finding("fnd_R1")],
    )
    assert result.allowed is False
    assert "NO_FINDINGS_REQUESTED" in result.error_detail["details"]["reason_codes"]


# Condition (b): cross-case finding IDs
def test_condition_b_cross_case_finding_via_case_findings() -> None:
    findings = [
        _make_finding("fnd_R1", case_id="case_A"),
        _make_finding("fnd_OTHER", case_id="case_B"),
    ]
    approval = _make_approval(approved_finding_ids=["fnd_R1", "fnd_OTHER"])

    with pytest.raises(ApprovalGateError) as exc:
        enforce_approval_gate(
            case_id="case_A",
            active_analysis_version=2,
            requested_finding_ids=["fnd_R1", "fnd_OTHER"],
            approval=approval,
            case_findings=findings,
        )
    assert exc.value.status_code == 403
    assert "CROSS_CASE_FINDING" in exc.value.details["reason_codes"]


def test_condition_b_cross_case_finding_via_explicit_set() -> None:
    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_B1"],
        approval=_make_approval(approved_finding_ids=["fnd_R1"]),
        case_findings=[_make_finding("fnd_R1")],
        other_case_finding_ids={"fnd_B1"},
    )
    assert result.allowed is False
    assert "CROSS_CASE_FINDING" in result.error_detail["details"]["reason_codes"]


# Condition (c): rejected or SUPERSEDED / stale findings
def test_condition_c_rejected_finding() -> None:
    findings = [_make_finding("fnd_R1"), _make_finding("fnd_R2")]
    approval = _make_approval(
        approved_finding_ids=["fnd_R1"],
        rejected_finding_ids=["fnd_R2"],
    )

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1", "fnd_R2"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "REJECTED_FINDING" in result.error_detail["details"]["reason_codes"]


def test_condition_c_superseded_finding() -> None:
    findings = [_make_finding("fnd_R1", lifecycle_status="SUPERSEDED")]
    approval = _make_approval(approved_finding_ids=["fnd_R1"])

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "SUPERSEDED_FINDING" in result.error_detail["details"]["reason_codes"]


def test_condition_c_stale_flag_on_finding() -> None:
    findings = [_make_finding("fnd_R1", stale=True)]
    approval = _make_approval(approved_finding_ids=["fnd_R1"])

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "SUPERSEDED_FINDING" in result.error_detail["details"]["reason_codes"]


# Condition (d): approval from older analysis_version or stale approval
def test_condition_d_older_analysis_version_approval() -> None:
    findings = [_make_finding("fnd_R1", analysis_version=2)]
    approval = _make_approval(analysis_version=1, approved_finding_ids=["fnd_R1"])

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "STALE_APPROVAL_VERSION" in result.error_detail["details"]["reason_codes"]


def test_condition_d_stale_approval_flag() -> None:
    findings = [_make_finding("fnd_R1", analysis_version=2)]
    approval = _make_approval(
        analysis_version=2, stale=True, approved_finding_ids=["fnd_R1"]
    )

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "STALE_APPROVAL_VERSION" in result.error_detail["details"]["reason_codes"]


# Condition (e): unapproved / pending / unknown findings requested
def test_condition_e_unapproved_finding() -> None:
    findings = [_make_finding("fnd_R1"), _make_finding("fnd_R3")]
    approval = _make_approval(approved_finding_ids=["fnd_R1"])

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_R1", "fnd_R3"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert "UNAPPROVED_FINDING" in result.error_detail["details"]["reason_codes"]


def test_condition_e_unknown_finding() -> None:
    findings = [_make_finding("fnd_R1")]
    approval = _make_approval(approved_finding_ids=["fnd_R1"])

    result = validate_approval_gate(
        case_id="case_A",
        active_analysis_version=2,
        requested_finding_ids=["fnd_NONEXISTENT"],
        approval=approval,
        case_findings=findings,
    )
    assert result.allowed is False
    assert (
        "UNKNOWN_OR_UNAPPROVED_FINDING"
        in result.error_detail["details"]["reason_codes"]
    )


def test_supports_dataclass_objects_and_error_envelope() -> None:
    @dataclass
    class FindingObj:
        finding_id: str
        case_id: str
        analysis_version: int
        lifecycle_status: str = "ACTIVE"
        stale: bool = False

    @dataclass
    class ApprovalObj:
        approval_id: str
        case_id: str
        analysis_version: int
        approved_finding_ids: list[str]
        rejected_finding_ids: list[str]
        confirmed_accuracy: bool
        stale: bool = False

    findings = [FindingObj("fnd_R1", "case_X", 1)]
    approval = ApprovalObj("appr_1", "case_X", 1, ["fnd_R1"], [], True)

    assert enforce_approval_gate(
        case_id="case_X",
        active_analysis_version=1,
        requested_finding_ids=["fnd_R1"],
        approval=approval,
        case_findings=findings,
    ) == ["fnd_R1"]

    with pytest.raises(ApprovalGateError) as exc:
        enforce_approval_gate(
            case_id="case_X",
            active_analysis_version=1,
            requested_finding_ids=["fnd_R2"],
            approval=approval,
            case_findings=findings,
        )
    env = exc.value.to_error_envelope(request_id="req_99")
    assert env["error"]["code"] == "APPROVAL_REQUIRED"
    assert env["error"]["request_id"] == "req_99"
