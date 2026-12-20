"""Unit tests for Phase 6A borrower approvals & hash-chained audit (backend/app/approvals.py)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from app.approvals import (
    APPROVAL_DECISION_EVENT,
    ApprovalGateException,
    get_approved_findings,
    record_approval,
    verify_chain,
)
from app.audit import AuditLogger
from app.schemas import (
    Analysis,
    CaseRecord,
    ConsentStatus,
    DraftMode,
    EligibilityDecision,
    EligibilityStatus,
    Finding,
    FindingSeverity,
)
from app.store import InMemoryCaseStore


def _make_store_and_case(
    *, with_analysis: bool = True
) -> tuple[InMemoryCaseStore, AuditLogger, str]:
    store = InMemoryCaseStore()
    audit = AuditLogger(store)
    case_id = "case_appr_01"
    analyses = (
        [
            Analysis(
                analysis_version=1,
                extraction_version=1,
                disclosed_apr_pct=14.84,
                disclosed_apr_nominal_pct=14.84,
                apr_nominal_pct=18.82,
                net_disbursed_inr=467280.0,
                total_undisclosed_charges_inr=26720.0,
                cash_flows_inr=[467280.0] + [-17086.0] * 36,
                solver_converged=True,
                eligibility=EligibilityDecision(
                    eligibility_status=EligibilityStatus.NOT_YET_ELIGIBLE,
                    draft_mode=DraftMode.PRELIMINARY_DRAFT,
                    reason="Not approached yet.",
                    rule_applied="RULE_01",
                ),
            )
        ]
        if with_analysis
        else []
    )
    findings = (
        [
            Finding(
                finding_id="fnd_R1_aaa",
                case_id=case_id,
                analysis_version=1,
                rule_id="R1",
                title="Doc fee",
                severity=FindingSeverity.MEDIUM,
                consent_status=ConsentStatus.NOT_FOUND,
                amount_impact_inr=4000.0,
                summary="Doc fee debit.",
            ),
            Finding(
                finding_id="fnd_R1_bbb",
                case_id=case_id,
                analysis_version=1,
                rule_id="R1",
                title="Insurance fee",
                severity=FindingSeverity.HIGH,
                consent_status=ConsentStatus.NOT_FOUND,
                amount_impact_inr=11800.0,
                summary="Insurance debit.",
            ),
        ]
        if with_analysis
        else []
    )
    store.create_case(
        CaseRecord(
            case_id=case_id,
            expires_at="2027-01-01T00:00:00Z",
            analyses=analyses,
            findings=findings,
        )
    )
    return store, audit, case_id


def test_approve_reject_reapprove_latest_decision_wins() -> None:
    store, audit, case_id = _make_store_and_case()

    record_approval(
        store,
        audit,
        case_id,
        finding_id="fnd_R1_aaa",
        decision="approve",
        note="Looks valid",
    )
    case = store.get_case(case_id)
    assert case is not None
    assert [f.finding_id for f in get_approved_findings(case)] == ["fnd_R1_aaa"]

    # Approve then reject -> 0 approved -> 403 APPROVAL_REQUIRED
    record_approval(
        store,
        audit,
        case_id,
        finding_id="fnd_R1_aaa",
        decision="reject",
        note="Changed mind",
    )
    case = store.get_case(case_id)
    assert case is not None
    with pytest.raises(ApprovalGateException) as exc_info:
        get_approved_findings(case)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "APPROVAL_REQUIRED"

    # Re-approve -> allowed and audited
    record_approval(
        store,
        audit,
        case_id,
        finding_id="fnd_R1_aaa",
        decision="approve",
        note="Confirmed",
    )
    case = store.get_case(case_id)
    assert case is not None
    assert [f.finding_id for f in get_approved_findings(case)] == ["fnd_R1_aaa"]

    decision_events = [
        e for e in case.audit_events if e.event_type == APPROVAL_DECISION_EVENT
    ]
    assert len(decision_events) == 3
    ok, err = verify_chain(case.audit_events)
    assert ok is True
    assert err is None


def test_validation_errors_404_409_422() -> None:
    store, audit, case_id = _make_store_and_case(with_analysis=True)

    with pytest.raises(ApprovalGateException) as e404:
        record_approval(
            store, audit, "no-such-case", finding_id="fnd_R1_aaa", decision="approve"
        )
    assert e404.value.status_code == 404

    with pytest.raises(ApprovalGateException) as e422_fid:
        record_approval(
            store, audit, case_id, finding_id="fnd_UNKNOWN", decision="approve"
        )
    assert e422_fid.value.status_code == 422

    with pytest.raises(ApprovalGateException) as e422_note:
        record_approval(
            store,
            audit,
            case_id,
            finding_id="fnd_R1_aaa",
            decision="approve",
            note="x" * 501,
        )
    assert e422_note.value.status_code == 422

    store2, audit2, case2 = _make_store_and_case(with_analysis=False)
    with pytest.raises(ApprovalGateException) as e409:
        record_approval(
            store2, audit2, case2, finding_id="fnd_R1_aaa", decision="approve"
        )
    assert e409.value.status_code == 409


def test_note_pii_masked_and_tamper_detection() -> None:
    store, audit, case_id = _make_store_and_case()
    raw_note = "Call me at 9876543210, PAN ABCDE1234F, Aadhaar 1234 5678 9012"
    evt = record_approval(
        store,
        audit,
        case_id,
        finding_id="fnd_R1_aaa",
        decision="approve",
        note=raw_note,
    )

    stored_note = evt.metadata["note"]
    for secret in ("9876543210", "ABCDE1234F", "1234 5678 9012"):
        assert secret not in stored_note
    assert evt.metadata["note_hash"]
    assert evt.metadata["analysis_hash"]

    case = store.get_case(case_id)
    assert case is not None
    assert verify_chain(case.audit_events) == (True, None)

    # Tampering with a single stored event breaks verification
    tampered = list(case.audit_events)
    tampered[0] = tampered[0].model_copy(update={"summary": "Tampered summary"})
    ok, err = verify_chain(tampered)
    assert ok is False
    assert err is not None


def test_staleness_analysis_changed_raises_409() -> None:
    store, audit, case_id = _make_store_and_case()
    record_approval(store, audit, case_id, finding_id="fnd_R1_aaa", decision="approve")

    case = store.get_case(case_id)
    assert case is not None
    # Mutate stored analysis amount without re-approving
    case.analyses[-1] = case.analyses[-1].model_copy(
        update={"total_undisclosed_charges_inr": 99999.0}
    )
    store.save_case(case)

    reloaded = store.get_case(case_id)
    assert reloaded is not None
    with pytest.raises(ApprovalGateException) as exc_info:
        get_approved_findings(reloaded)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "ANALYSIS_CHANGED"


def test_concurrent_approvals_preserve_valid_hash_chain() -> None:
    store, audit, case_id = _make_store_and_case()

    def _worker(i: int) -> None:
        fid = "fnd_R1_aaa" if i % 2 == 0 else "fnd_R1_bbb"
        dec = "approve" if i % 3 != 0 else "reject"
        record_approval(
            store, audit, case_id, finding_id=fid, decision=dec, note=f"step {i}"
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(_worker, range(12)))

    case = store.get_case(case_id)
    assert case is not None
    assert len(case.audit_events) == 12
    ok, err = verify_chain(case.audit_events)
    assert ok is True
    assert err is None
