"""Strict pure service-layer HTTP 403 Approval Gate (ADR-007).

Rejects draft generation (`POST /api/cases/{id}/draft`) with HTTP 403
(`error.code = "APPROVAL_REQUIRED"`) under ALL 5 mandatory conditions:
  (a) Zero approved findings (`approval` missing, `approved_finding_ids` empty,
      `confirmed_accuracy != True`, or requested `finding_ids` empty).
  (b) Cross-case finding IDs (any requested `finding_id` belongs to another case).
  (c) Rejected or `SUPERSEDED` / `stale` findings requested.
  (d) Approval from an older `analysis_version` (or marked `stale=True`).
  (e) Unapproved / pending / unknown findings requested.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

APPROVAL_REQUIRED_CODE = "APPROVAL_REQUIRED"


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _enum_str(value: Any) -> str:
    if value is None:
        return ""
    return str(getattr(value, "value", value))


class ApprovalGateError(Exception):
    """Structured HTTP 403 error raised when the approval gate blocks drafting."""

    status_code: int = 403
    code: str = APPROVAL_REQUIRED_CODE

    def __init__(
        self,
        message: str,
        violations: list[dict[str, Any]],
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.violations = violations
        self.details: dict[str, Any] = {
            "reason_codes": sorted({v["code"] for v in violations}),
            "violations": violations,
            **(details or {}),
        }

    def to_error_envelope(self, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }
        if request_id is not None:
            payload["error"]["request_id"] = request_id
        return payload


@dataclass(frozen=True)
class ApprovalGateResult:
    """Result of evaluating all 5 approval-gate conditions."""

    allowed: bool
    approved_finding_ids: list[str] = field(default_factory=list)
    approval_id: str | None = None
    analysis_version: int | None = None
    violations: list[dict[str, Any]] = field(default_factory=list)
    error_detail: dict[str, Any] | None = None


def validate_approval_gate(
    *,
    case_id: str,
    active_analysis_version: int | None,
    requested_finding_ids: Iterable[str],
    approval: Any | None,
    case_findings: Iterable[Any],
    other_case_finding_ids: Iterable[str] | None = None,
) -> ApprovalGateResult:
    """Evaluate all 5 ADR-007 approval-gate conditions purely without side effects.

    Args:
        case_id: The target case ID being drafted for.
        active_analysis_version: Current active `Analysis.analysis_version`.
        requested_finding_ids: Finding IDs requested in `POST /api/cases/{id}/draft`.
        approval: Latest `Approval` record (dict or model), or None.
        case_findings: All `Finding` records associated with the case (dict or model).
            May also include findings from other cases if passed in a combined list;
            any finding whose `case_id != case_id` is treated as cross-case violation (b).
        other_case_finding_ids: Optional explicit set/list of finding IDs known to
            belong to other cases.
    """
    violations: list[dict[str, Any]] = []

    # Preserve order while deduplicating requested IDs.
    deduped_requested: list[str] = []
    seen_req: set[str] = set()
    for fid in requested_finding_ids:
        if fid not in seen_req:
            seen_req.add(fid)
            deduped_requested.append(fid)

    # Index findings by ID, separating own-case vs cross-case.
    own_findings_by_id: dict[str, Any] = {}
    cross_case_ids: set[str] = set(other_case_finding_ids or ())
    for finding in case_findings:
        fid = _get_field(finding, "finding_id")
        f_case_id = _get_field(finding, "case_id")
        if not fid:
            continue
        if f_case_id is not None and f_case_id != case_id:
            cross_case_ids.add(fid)
        else:
            own_findings_by_id[fid] = finding

    # Condition (a): zero approved findings or missing/unconfirmed approval.
    approval_id = _get_field(approval, "approval_id") if approval is not None else None
    approval_version = (
        _get_field(approval, "analysis_version") if approval is not None else None
    )
    approval_case_id = _get_field(approval, "case_id") if approval is not None else None
    approval_stale = (
        bool(_get_field(approval, "stale", False)) if approval is not None else False
    )
    confirmed_accuracy = (
        _get_field(approval, "confirmed_accuracy", False) is True
        if approval is not None
        else False
    )
    approved_ids_list = (
        list(_get_field(approval, "approved_finding_ids", []) or [])
        if approval is not None
        else []
    )
    rejected_ids_list = (
        list(_get_field(approval, "rejected_finding_ids", []) or [])
        if approval is not None
        else []
    )
    approved_set = set(approved_ids_list)
    rejected_set = set(rejected_ids_list)

    if approval is None:
        violations.append(
            {
                "condition": "a",
                "code": "NO_APPROVAL",
                "message": "No borrower approval record exists for this case.",
            }
        )
    else:
        if not confirmed_accuracy:
            violations.append(
                {
                    "condition": "a",
                    "code": "ACCURACY_NOT_CONFIRMED",
                    "message": "Borrower accuracy confirmation is required before drafting.",
                }
            )
        if not approved_set:
            violations.append(
                {
                    "condition": "a",
                    "code": "ZERO_APPROVED_FINDINGS",
                    "message": "At least one finding must be approved before generating a draft.",
                }
            )
        if approval_case_id is not None and approval_case_id != case_id:
            violations.append(
                {
                    "condition": "b",
                    "code": "CROSS_CASE_APPROVAL",
                    "message": "Approval record belongs to a different case.",
                }
            )

        # Condition (d): approval from older analysis_version or marked stale.
        if (
            active_analysis_version is None
            or approval_version != active_analysis_version
            or approval_stale
        ):
            violations.append(
                {
                    "condition": "d",
                    "code": "STALE_APPROVAL_VERSION",
                    "message": (
                        "Approval is stale or belongs to an earlier analysis version; "
                        "re-approval of the current analysis is required."
                    ),
                    "approval_analysis_version": approval_version,
                    "active_analysis_version": active_analysis_version,
                    "approval_stale": approval_stale,
                }
            )

    if not deduped_requested:
        violations.append(
            {
                "condition": "a",
                "code": "NO_FINDINGS_REQUESTED",
                "message": "Draft request must specify at least one approved finding ID.",
            }
        )

    # Check each requested finding against conditions (b), (c), (d), and (e).
    for fid in deduped_requested:
        # (b) Cross-case finding ID injection
        if fid in cross_case_ids:
            violations.append(
                {
                    "condition": "b",
                    "code": "CROSS_CASE_FINDING",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' belongs to a different case.",
                }
            )
            continue

        # (c) Explicitly rejected in approval record
        if fid in rejected_set:
            violations.append(
                {
                    "condition": "c",
                    "code": "REJECTED_FINDING",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' was explicitly rejected by the borrower.",
                }
            )
            continue

        finding = own_findings_by_id.get(fid)
        if finding is None:
            # (e) Unknown / unapproved finding
            violations.append(
                {
                    "condition": "e",
                    "code": "UNKNOWN_OR_UNAPPROVED_FINDING",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' does not exist in this case or is not approved.",
                }
            )
            continue

        # (c) SUPERSEDED or stale finding
        lifecycle = _enum_str(_get_field(finding, "lifecycle_status", "ACTIVE")).upper()
        is_stale = bool(_get_field(finding, "stale", False))
        if lifecycle == "SUPERSEDED" or is_stale:
            violations.append(
                {
                    "condition": "c",
                    "code": "SUPERSEDED_FINDING",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' is superseded or stale and cannot be drafted.",
                }
            )
            continue

        # (d) Finding from older analysis_version
        f_version = _get_field(finding, "analysis_version")
        if (
            active_analysis_version is not None
            and f_version is not None
            and f_version != active_analysis_version
        ):
            violations.append(
                {
                    "condition": "d",
                    "code": "STALE_FINDING_VERSION",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' belongs to an older analysis version.",
                }
            )
            continue

        # (e) Unapproved / pending finding requested
        if fid not in approved_set:
            violations.append(
                {
                    "condition": "e",
                    "code": "UNAPPROVED_FINDING",
                    "finding_id": fid,
                    "message": f"Finding '{fid}' has not been approved by the borrower.",
                }
            )

    if violations:
        message = (
            "Draft generation blocked: explicit borrower approval of all requested "
            "current findings is required."
        )
        error_detail = {
            "status_code": 403,
            "code": APPROVAL_REQUIRED_CODE,
            "message": message,
            "details": {
                "reason_codes": sorted({v["code"] for v in violations}),
                "violations": violations,
            },
        }
        return ApprovalGateResult(
            allowed=False,
            approved_finding_ids=[],
            approval_id=approval_id,
            analysis_version=active_analysis_version,
            violations=violations,
            error_detail=error_detail,
        )

    return ApprovalGateResult(
        allowed=True,
        approved_finding_ids=deduped_requested,
        approval_id=approval_id,
        analysis_version=active_analysis_version,
        violations=[],
        error_detail=None,
    )


def enforce_approval_gate(
    *,
    case_id: str,
    active_analysis_version: int | None,
    requested_finding_ids: Iterable[str],
    approval: Any | None,
    case_findings: Iterable[Any],
    other_case_finding_ids: Iterable[str] | None = None,
) -> list[str]:
    """Enforce the ADR-007 approval gate, raising `ApprovalGateError` (HTTP 403) on failure."""
    result = validate_approval_gate(
        case_id=case_id,
        active_analysis_version=active_analysis_version,
        requested_finding_ids=requested_finding_ids,
        approval=approval,
        case_findings=case_findings,
        other_case_finding_ids=other_case_finding_ids,
    )
    if not result.allowed:
        if result.error_detail is None:
            raise ApprovalGateError(
                message="Draft generation is blocked because approval validation failed.",
                violations=result.violations,
            )
        raise ApprovalGateError(
            message=result.error_detail["message"],
            violations=result.violations,
        )
    return result.approved_finding_ids
