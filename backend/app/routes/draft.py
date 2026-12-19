"""Phase 6A router for approvals, gated draft generation, and hash-chained audit.

Unmounted in ``main.py`` to avoid colliding with existing inline routes; see Final
Report for the one-line Person 1 integration request. Tests mount this router on a
bare FastAPI app using dependency overrides.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.approvals import ApprovalGateException, record_approval, verify_chain
from app.audit import AuditLogger
from app.config import AppConfig, get_config
from app.draft import InvalidBorrowerInputError, draft_letters
from app.store import CaseStore

router = APIRouter(prefix="/api", tags=["draft"])


def get_sync_store() -> CaseStore:
    """FastAPI dependency returning the shared synchronous ``CaseStore``."""
    from app.dependencies import get_store

    return get_store(get_config())


def get_audit_logger_dep(
    store: Annotated[CaseStore, Depends(get_sync_store)],
) -> AuditLogger:
    """FastAPI dependency returning an ``AuditLogger`` bound to ``store``."""
    return AuditLogger(store)


def get_draft_config() -> AppConfig:
    """FastAPI dependency returning ``AppConfig``."""
    return get_config()


class ApprovalDecisionBody(BaseModel):
    """Request body for ``POST /api/cases/{case_id}/approvals``."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(min_length=1, max_length=128)
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=500)


class DraftLettersBody(BaseModel):
    """Request body for ``POST /api/cases/{case_id}/draft``.

    Accepts optional borrower details and dates only; ignores any approval data
    supplied by callers because approvals are derived strictly from the store.
    Borrower details are validated and substituted strictly post-guard and are
    never sent to Gemini, logged, or persisted.
    """

    model_config = ConfigDict(extra="ignore")

    borrower_name: str | None = None
    borrower_address: str | None = None
    borrower_contact: str | None = None
    letter_date: str | None = None
    bank_filing_date: str | None = None
    bank_reply_date: str | None = None


@router.post("/cases/{case_id}/approvals", status_code=200)
def submit_approval(
    case_id: str,
    body: ApprovalDecisionBody,
    store: Annotated[CaseStore, Depends(get_sync_store)],
    audit_logger: Annotated[AuditLogger, Depends(get_audit_logger_dep)],
) -> dict[str, Any]:
    try:
        event = record_approval(
            store,
            audit_logger,
            case_id,
            finding_id=body.finding_id,
            decision=body.decision,
            note=body.note,
        )
    except ApprovalGateException as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return {
        "case_id": case_id,
        "finding_id": body.finding_id,
        "decision": body.decision,
        "event_id": event.event_id,
        "event_hash": event.event_hash,
        "analysis_hash": event.metadata.get("analysis_hash"),
    }


@router.post("/cases/{case_id}/draft", status_code=200)
def create_draft_letters(
    case_id: str,
    store: Annotated[CaseStore, Depends(get_sync_store)],
    cfg: Annotated[AppConfig, Depends(get_draft_config)],
    body: DraftLettersBody | None = None,
) -> dict[str, Any]:
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "CASE_NOT_FOUND", "message": "Case not found."},
        )

    req = body or DraftLettersBody()
    try:
        result = draft_letters(
            case,
            config=cfg,
            borrower_name=req.borrower_name,
            borrower_address=req.borrower_address,
            borrower_contact=req.borrower_contact,
            letter_date=req.letter_date,
            bank_filing_date=req.bank_filing_date,
            bank_reply_date=req.bank_reply_date,
        )
    except ApprovalGateException as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    except InvalidBorrowerInputError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc

    return {
        "case_id": case_id,
        "bank_letter": result.bank_letter,
        "rbi_draft": result.rbi_draft,
        "placeholders": result.placeholders,
        "notes": result.notes,
        "drafted_by": result.drafted_by,
        "claimed_amount": f"{result.claimed_amount:.2f}",
    }


@router.get("/cases/{case_id}/audit", status_code=200)
def get_case_audit(
    case_id: str,
    store: Annotated[CaseStore, Depends(get_sync_store)],
) -> dict[str, Any]:
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "CASE_NOT_FOUND", "message": "Case not found."},
        )

    chain_valid, error = verify_chain(case.audit_events)
    return {
        "case_id": case_id,
        "events": [e.model_dump(mode="json") for e in case.audit_events],
        "chain_valid": chain_valid,
        "error": error,
    }
