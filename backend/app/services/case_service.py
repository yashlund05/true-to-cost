"""Case orchestration service for True-To-Cost.

Integrates:
- `document_security`: upload size, extension, MIME, magic-byte, and path hygiene
- `security.approval_gate`: ADR-007 5-condition HTTP 403 approval gate
- `extract` & `ai.fallback`: multimodal Gemini extraction / explicit demo fallback
- `engine.cashflows` & `engine.apr`: deterministic effective/nominal APR (tol=1e-10)
- `ai.function_calling`: genuine `compute_apr` round-trip when live Gemini configured
- `rules`: deterministic R1–R7 findings with `SourceRef` provenance
- `eligibility`: deterministic RB-IOS 2026 16-rule maintainability evaluator
- `draft`: approval-gated template drafting + post-generation traceability validator
- `documents.pdf_export` & `documents.docx_export`: PDF/DOCX downloads
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.ai.fallback import load_demo_fallback_extraction
from app.ai.function_calling import run_compute_apr_roundtrip
from app.ai.gemini_client import GeminiClient, GeminiUnavailableError
from app.audit import AuditLogger
from app.config import AppConfig
from app.dependencies import (
    generate_session_token,
    hash_session_token,
    make_expiry_iso,
    token_hash_prefix,
)
from app.document_security import (
    DocumentValidationError,
    build_storage_key,
    validate_file_count,
    validate_upload,
)
from app.documents.docx_export import export_draft_docx
from app.documents.pdf_export import export_draft_pdf
from app.draft import DraftBlockedError, DraftTraceabilityError, generate_draft
from app.eligibility import evaluate_eligibility
from app.engine.apr import calculate_apr, calculate_disclosed_fee_apr
from app.engine.cashflows import build_cash_flows, calculate_net_disbursed_amount
from app.extract import DocumentInput, extract_case_documents
from app.rules import compute_total_undisclosed_charges, evaluate_rules
from app.schemas import (
    APR_CONVENTION,
    KFS,
    Analysis,
    Approval,
    CaseRecord,
    CaseSession,
    CaseStatus,
    DocumentRecord,
    DocumentType,
    Draft,
    DraftType,
    ExecutionMode,
    Extraction,
    Finding,
    FindingLifecycle,
    GrievanceContext,
    Screenshot,
    Statement,
    ToolCallTrace,
    utc_now_iso,
)
from app.security.approval_gate import ApprovalGateError, enforce_approval_gate
from app.store import CaseStore

logger = logging.getLogger(__name__)


def _deep_merge_dict(
    base: dict[str, Any], patch: dict[str, Any], prefix: str
) -> tuple[dict[str, Any], list[str]]:
    merged = dict(base)
    modified: list[str] = []
    for k, v in patch.items():
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            sub_merged, sub_mod = _deep_merge_dict(merged[k], v, path)
            merged[k] = sub_merged
            modified.extend(sub_mod)
        elif merged.get(k) != v:
            merged[k] = v
            modified.append(path)
    return merged, modified


def _build_analysis_and_findings(
    *,
    case: CaseRecord,
    extraction: Extraction,
    analysis_version: int,
    include_ai_summary: bool,
    config: AppConfig,
) -> tuple[Analysis, list[Finding], list[ToolCallTrace]]:
    kfs = extraction.kfs
    statement = extraction.statement

    principal = float(kfs.principal_amount_inr or 0.0)
    emi = float(kfs.emi_amount_inr or 0.0)
    tenure = int(kfs.tenure_months or 0)
    disclosed_upfront_list = [float(f.amount_inr) for f in kfs.upfront_fees]

    actual_net = float(
        statement.disbursal_amount_inr
        or kfs.net_disbursed_amount_inr
        or calculate_net_disbursed_amount(principal, disclosed_upfront_list)
        if principal > 0
        else 0.0
    )

    actual_apr_result = None
    disclosed_apr_effective: float | None = kfs.disclosed_apr_pct
    disclosed_apr_nominal: float | None = None
    cash_flows: list[float] = []
    tool_traces: list[ToolCallTrace] = []
    ai_summary: str | None = None

    if principal > 0 and emi > 0 and tenure > 0 and actual_net > 0:
        # Compute disclosed effective/nominal APR from KFS upfront fees when possible
        disclosed_res = calculate_disclosed_fee_apr(
            principal_inr=principal,
            emi_inr=emi,
            tenure_months=tenure,
            disclosed_upfront_fees=disclosed_upfront_list,
        )
        disclosed_apr_effective = round(disclosed_res.apr_effective_pct, 2)
        disclosed_apr_nominal = round(disclosed_res.apr_nominal_pct, 2)

        # First pass of R1–R7 to quantify undisclosed statement fee debits (R1/R2)
        # so the true effective APR reflects all undisclosed charges deducted around disbursal.
        prelim_findings = evaluate_rules(
            case_id=case.case_id,
            extraction=extraction,
            analysis_version=analysis_version,
            actual_apr_result=None,
            disclosed_apr_effective_pct=disclosed_apr_effective,
        )
        prelim_undisclosed = compute_total_undisclosed_charges(prelim_findings)
        if 0.0 < prelim_undisclosed < actual_net:
            actual_net = actual_net - prelim_undisclosed

        cash_flows = build_cash_flows(actual_net, emi, tenure)
        actual_apr_result = calculate_apr(cash_flows)

        # Genuine Gemini function-calling round-trip ONLY when live key is configured
        if (
            include_ai_summary
            and config.gemini_configured
            and config.gemini_model_extraction
        ):
            try:
                client = GeminiClient(config)
                rt = run_compute_apr_roundtrip(
                    case_id=case.case_id,
                    net_disbursed_amount=actual_net,
                    cash_flows=cash_flows,
                    tenure_months=tenure,
                    principal_amount=principal,
                    upfront_fees_inr=max(0.0, principal - actual_net),
                    disclosed_apr_pct=disclosed_apr_effective,
                    gemini_client=client,
                    config=config,
                )
                actual_apr_result = rt.apr_result
                ai_summary = rt.ai_summary
                tool_traces.append(rt.tool_call_trace)
            except (OSError, RuntimeError, TypeError, ValueError) as exc:
                # Honest fallback: keep authoritative Python engine output, no fake live trace
                logger.warning("APR tool round-trip failed: %s", type(exc).__name__)
                ai_summary = None

    findings = evaluate_rules(
        case_id=case.case_id,
        extraction=extraction,
        analysis_version=analysis_version,
        actual_apr_result=actual_apr_result,
        disclosed_apr_effective_pct=disclosed_apr_effective,
    )
    total_undisclosed = compute_total_undisclosed_charges(findings)
    eligibility = evaluate_eligibility(extraction.grievance_context)

    apr_eff_pct = (
        round(actual_apr_result.apr_effective_pct, 2) if actual_apr_result else None
    )
    apr_nom_pct = (
        round(actual_apr_result.apr_nominal_pct, 2) if actual_apr_result else None
    )
    variance_bps: int | None = None
    if apr_eff_pct is not None and disclosed_apr_effective is not None:
        variance_bps = round((apr_eff_pct - disclosed_apr_effective) * 100)

    analysis = Analysis(
        analysis_version=analysis_version,
        extraction_version=extraction.extraction_version,
        stale=False,
        apr_convention=APR_CONVENTION,
        disclosed_apr_pct=kfs.disclosed_apr_pct,
        disclosed_apr_effective_pct=disclosed_apr_effective,
        disclosed_apr_nominal_pct=disclosed_apr_nominal,
        apr_effective_pct=apr_eff_pct,
        apr_nominal_pct=apr_nom_pct,
        apr_variance_bps=variance_bps,
        monthly_irr=actual_apr_result.monthly_irr if actual_apr_result else None,
        net_disbursed_inr=round(actual_net, 2) if actual_net > 0 else None,
        total_undisclosed_charges_inr=round(total_undisclosed, 2),
        cash_flows_inr=cash_flows,
        solver_converged=actual_apr_result.converged if actual_apr_result else False,
        solver_iterations=actual_apr_result.iterations if actual_apr_result else 0,
        eligibility=eligibility,
        ai_summary=ai_summary,
    )
    return analysis, findings, tool_traces


class CaseService:
    """High-level orchestration across store, audit, security, engine, AI, and drafting."""

    def __init__(self, store: CaseStore, audit: AuditLogger, config: AppConfig) -> None:
        self._store = store
        self._audit = audit
        self._config = config

    def create_case(
        self, *, title: str | None = None, borrower_note: str | None = None
    ) -> tuple[CaseRecord, str, str]:
        case_id = f"case_{uuid.uuid4().hex[:16]}"
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        expires_at = make_expiry_iso(self._config.session_ttl_hours)

        session = CaseSession(
            session_id=f"sess_{uuid.uuid4().hex[:12]}",
            case_id=case_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        mode = (
            ExecutionMode.live
            if self._config.gemini_configured
            else ExecutionMode.demo_fallback
        )
        case = CaseRecord(
            case_id=case_id,
            title=title or "Loan Cost Audit",
            borrower_note=borrower_note,
            status=CaseStatus.CREATED,
            mode=mode,
            expires_at=make_expiry_iso(self._config.case_retention_days * 24),
            sessions=[session],
        )
        self._store.create_case(case)
        self._audit.log_event(
            case_id=case_id,
            event_type="CASE_CREATED",
            actor_id=token_hash_prefix(token_hash),
            actor_type="borrower",
            summary="New loan-audit case created.",
            metadata={
                "storage_mode": self._store.storage_mode,
                "durable": self._store.durable,
            },
        )
        return case, raw_token, expires_at

    def upload_documents(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        items: list[tuple[str | None, str | None, bytes, DocumentType]],
    ) -> list[DocumentRecord]:
        try:
            validate_file_count(
                len(items), max_files=self._config.max_files_per_request
            )
        except DocumentValidationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            ) from exc

        # Validate every item before writing anything. This keeps a mixed
        # valid/invalid request atomic from the case user's perspective and
        # avoids orphaned storage objects when a later file fails validation.
        prepared: list[tuple[str, Any, bytes, DocumentType]] = []
        for filename, content_type, data, dtype in items:
            doc_id = f"doc_{uuid.uuid4().hex[:14]}"
            try:
                validated = validate_upload(
                    filename=filename,
                    content_type=content_type,
                    data=data,
                    max_upload_mb=self._config.max_upload_mb,
                    case_id=case.case_id,
                    document_id=doc_id,
                )
            except DocumentValidationError as exc:
                raise HTTPException(
                    status_code=exc.status_code,
                    detail={
                        "code": exc.code,
                        "message": exc.message,
                        "details": exc.details,
                    },
                ) from exc

            prepared.append((doc_id, validated, data, dtype))

        uploaded: list[DocumentRecord] = []
        for doc_id, validated, data, dtype in prepared:

            storage_key = self._store.put_document_bytes(
                case.case_id,
                doc_id,
                validated.sanitized_filename,
                data,
                validated.content_type,
            )
            # Enforce normalized storage key hygiene for cloud paths
            _ = build_storage_key(case.case_id, doc_id, validated.sanitized_filename)
            record = DocumentRecord(
                document_id=doc_id,
                doc_type=dtype,
                original_filename=validated.sanitized_filename,
                content_type=validated.content_type,
                size_bytes=validated.size_bytes,
                sha256=validated.sha256,
                storage_backend=self._store.storage_mode,
                storage_key=storage_key,
            )
            case.documents.append(record)
            uploaded.append(record)

        if case.status == CaseStatus.CREATED:
            case.status = CaseStatus.DOCUMENTS_UPLOADED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="DOC_UPLOADED",
            actor_id=token_hash_prefix(session.token_hash),
            actor_type="borrower",
            summary=f"Uploaded {len(uploaded)} document(s).",
            metadata={
                "document_ids": [d.document_id for d in uploaded],
                "doc_types": [d.doc_type.value for d in uploaded],
            },
        )
        return uploaded

    def extract_case(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        document_ids: list[str] | None = None,
        force_reextract: bool = False,
    ) -> tuple[CaseRecord, Extraction, list[str], int]:
        if not case.documents:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "NO_DOCUMENTS",
                    "message": "Upload at least one document before running extraction.",
                    "details": {},
                },
            )

        selected_docs = case.documents
        if document_ids:
            wanted = set(document_ids)
            selected_docs = [d for d in case.documents if d.document_id in wanted]
            if not selected_docs:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "UNKNOWN_DOCUMENT_IDS",
                        "message": "None of the specified document_ids belong to this case.",
                        "details": {},
                    },
                )

        if case.latest_extraction is not None and not force_reextract:
            ext = case.latest_extraction
            return case, ext, list(ext.warnings), 0

        doc_inputs: list[DocumentInput] = []
        for d in selected_docs:
            raw = self._store.get_document_bytes(d.storage_key)
            if raw is None:
                continue
            doc_inputs.append(
                DocumentInput(
                    document_id=d.document_id,
                    doc_type=d.doc_type,
                    filename=d.original_filename,
                    content_type=d.content_type,
                    data=raw,
                )
            )

        try:
            result = extract_case_documents(
                case_id=case.case_id,
                documents=doc_inputs,
                config=self._config,
            )
        except GeminiUnavailableError as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "GEMINI_UNAVAILABLE",
                    "message": str(exc),
                    "details": {},
                },
            ) from exc

        next_version = (
            (case.latest_extraction.extraction_version + 1)
            if case.latest_extraction
            else 1
        )
        extraction = result.extraction.model_copy(
            update={"extraction_version": next_version}
        )

        case.extractions.append(extraction)
        case.mode = result.mode
        case.status = CaseStatus.EXTRACTED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="EXTRACTION_COMPLETED",
            actor_id=self._config.gemini_model_extraction
            if result.is_live_gemini
            else "demo_fallback",
            actor_type="gemini" if result.is_live_gemini else "system",
            summary=f"Extraction v{next_version} completed (mode={result.mode.value}).",
            metadata={
                "extraction_version": next_version,
                "mode": result.mode.value,
                "is_live_gemini": result.is_live_gemini,
                "fallback_used": result.fallback_used,
                "warnings_count": len(result.warnings),
                "injection_signals_count": len(result.injection_signals),
            },
        )
        return case, extraction, list(result.warnings), result.elapsed_ms

    def patch_extraction(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        expected_extraction_version: int,
        kfs_patch: dict[str, Any] | None,
        statement_patch: dict[str, Any] | None,
        screenshot_patch: dict[str, Any] | None,
        grievance_patch: dict[str, Any] | None,
        user_confirmed: bool | None,
    ) -> tuple[CaseRecord, Extraction, int | None, list[str], list[str]]:
        current = case.latest_extraction
        if current is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "NO_EXTRACTION",
                    "message": "Run extraction before editing extraction fields.",
                    "details": {},
                },
            )

        if current.extraction_version != expected_extraction_version:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "STALE_EXTRACTION_VERSION",
                    "message": (
                        f"Expected extraction_version {expected_extraction_version}, "
                        f"but current version is {current.extraction_version}."
                    ),
                    "details": {
                        "current_extraction_version": current.extraction_version
                    },
                },
            )

        modified_fields: list[str] = []
        new_kfs = current.kfs
        new_stmt = current.statement
        new_shot = current.screenshot
        new_griev = current.grievance_context

        if kfs_patch is not None:
            merged, mods = _deep_merge_dict(
                current.kfs.model_dump(mode="json"), kfs_patch, "kfs"
            )
            new_kfs = KFS.model_validate(merged)
            modified_fields.extend(mods)
        if statement_patch is not None:
            merged, mods = _deep_merge_dict(
                current.statement.model_dump(mode="json"), statement_patch, "statement"
            )
            new_stmt = Statement.model_validate(merged)
            modified_fields.extend(mods)
        if screenshot_patch is not None:
            merged, mods = _deep_merge_dict(
                current.screenshot.model_dump(mode="json"),
                screenshot_patch,
                "screenshot",
            )
            new_shot = Screenshot.model_validate(merged)
            modified_fields.extend(mods)
        if grievance_patch is not None:
            merged, mods = _deep_merge_dict(
                current.grievance_context.model_dump(mode="json"),
                grievance_patch,
                "grievance_context",
            )
            new_griev = GrievanceContext.model_validate(merged)
            modified_fields.extend(mods)

        next_version = current.extraction_version + 1
        updated = Extraction(
            extraction_version=next_version,
            kfs=new_kfs,
            statement=new_stmt,
            screenshot=new_shot,
            grievance_context=new_griev,
            user_confirmed=current.user_confirmed
            if user_confirmed is None
            else user_confirmed,
            modified_fields=sorted(set(current.modified_fields + modified_fields)),
            extracted_at=utc_now_iso(),
            warnings=list(current.warnings),
        )
        case.extractions.append(updated)

        # Invalidate dependent analyses, findings, and approvals on material edits
        invalidated_analysis_version: int | None = None
        invalidated_approvals: list[str] = []
        if modified_fields:
            if case.analyses:
                latest_a = case.analyses[-1]
                if not latest_a.stale:
                    invalidated_analysis_version = latest_a.analysis_version
                for a in case.analyses:
                    a.stale = True
            for f in case.findings:
                f.stale = True
                f.lifecycle_status = FindingLifecycle.SUPERSEDED
                f.approved = False
            for appr in case.approvals:
                if not appr.stale:
                    appr.stale = True
                    invalidated_approvals.append(appr.approval_id)

        case.status = CaseStatus.EXTRACTION_VERIFIED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="EXTRACTION_EDITED",
            actor_id=token_hash_prefix(session.token_hash),
            actor_type="borrower",
            summary=f"Extraction updated to v{next_version} ({len(modified_fields)} field(s) modified).",
            metadata={
                "extraction_version": next_version,
                "modified_fields": modified_fields,
                "invalidated_analysis_version": invalidated_analysis_version,
            },
        )
        if invalidated_approvals:
            self._audit.log_event(
                case_id=case.case_id,
                event_type="APPROVAL_SUPERSEDED",
                actor_id="system",
                actor_type="system",
                summary=f"Superseded {len(invalidated_approvals)} prior approval(s) after extraction edit.",
                metadata={"invalidated_approvals": invalidated_approvals},
            )

        return (
            case,
            updated,
            invalidated_analysis_version,
            invalidated_approvals,
            modified_fields,
        )

    def analyze_case(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        include_ai_summary: bool = True,
    ) -> tuple[CaseRecord, Analysis, list[Finding], list[ToolCallTrace]]:
        extraction = case.latest_extraction
        if extraction is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "NO_EXTRACTION",
                    "message": "Run extraction before analyzing the case.",
                    "details": {},
                },
            )

        next_analysis_version = (
            (case.latest_analysis.analysis_version + 1) if case.latest_analysis else 1
        )

        # Supersede prior analyses, findings, and approvals
        for a in case.analyses:
            a.stale = True
        for f in case.findings:
            f.stale = True
            f.lifecycle_status = FindingLifecycle.SUPERSEDED
            f.approved = False
        superseded_approvals: list[str] = []
        for appr in case.approvals:
            if not appr.stale:
                appr.stale = True
                superseded_approvals.append(appr.approval_id)

        analysis, new_findings, new_traces = _build_analysis_and_findings(
            case=case,
            extraction=extraction,
            analysis_version=next_analysis_version,
            include_ai_summary=include_ai_summary,
            config=self._config,
        )
        case.analyses.append(analysis)
        case.findings.extend(new_findings)
        case.tool_call_traces.extend(new_traces)
        case.status = CaseStatus.ANALYZED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="ANALYSIS_COMPLETED",
            actor_id="python_engine_v1",
            actor_type="python_engine",
            summary=f"Analysis v{next_analysis_version} completed with {len(new_findings)} active finding(s).",
            metadata={
                "analysis_version": next_analysis_version,
                "extraction_version": extraction.extraction_version,
                "apr_effective_pct": analysis.apr_effective_pct,
                "apr_nominal_pct": analysis.apr_nominal_pct,
                "total_undisclosed_charges_inr": analysis.total_undisclosed_charges_inr,
                "eligibility_status": analysis.eligibility.eligibility_status.value,
                "tool_call_traces_added": len(new_traces),
            },
        )
        if superseded_approvals:
            self._audit.log_event(
                case_id=case.case_id,
                event_type="APPROVAL_SUPERSEDED",
                actor_id="system",
                actor_type="system",
                summary=f"Superseded {len(superseded_approvals)} prior approval(s) due to re-analysis.",
                metadata={"invalidated_approvals": superseded_approvals},
            )

        return case, analysis, new_findings, new_traces

    def approve_findings(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        approved_finding_ids: list[str],
        rejected_finding_ids: list[str],
        confirmed_accuracy: bool,
        borrower_name: str | None = None,
    ) -> tuple[CaseRecord, Approval]:
        analysis = case.latest_analysis
        if analysis is None or analysis.stale:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "NO_ACTIVE_ANALYSIS",
                    "message": "Run analysis on the latest extraction before approving findings.",
                    "details": {},
                },
            )

        if not confirmed_accuracy:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "CONFIRMATION_REQUIRED",
                    "message": "Borrower must explicitly confirm accuracy of findings.",
                    "details": {},
                },
            )

        active_findings = {
            f.finding_id: f
            for f in case.findings
            if f.analysis_version == analysis.analysis_version
            and not f.stale
            and f.lifecycle_status == FindingLifecycle.ACTIVE
        }
        requested_all = set(approved_finding_ids) | set(rejected_finding_ids)
        unknown = sorted(requested_all - set(active_findings.keys()))
        if unknown:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "UNKNOWN_FINDING_IDS",
                    "message": "Approval contains unknown or superseded finding IDs.",
                    "details": {"unknown_finding_ids": unknown},
                },
            )

        overlap = sorted(set(approved_finding_ids) & set(rejected_finding_ids))
        if overlap:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "CONFLICTING_APPROVAL",
                    "message": "A finding cannot be both approved and rejected.",
                    "details": {"overlap_finding_ids": overlap},
                },
            )

        approved_dedup = list(dict.fromkeys(approved_finding_ids))
        rejected_dedup = list(dict.fromkeys(rejected_finding_ids))

        # Mark prior approvals superseded
        for prev in case.approvals:
            prev.stale = True

        approval = Approval(
            approval_id=f"appr_{uuid.uuid4().hex[:14]}",
            case_id=case.case_id,
            analysis_version=analysis.analysis_version,
            stale=False,
            approved_finding_ids=approved_dedup,
            rejected_finding_ids=rejected_dedup,
            confirmed_accuracy=True,
            borrower_name=borrower_name,
        )
        case.approvals.append(approval)

        approved_set = set(approved_dedup)
        for f in case.findings:
            if f.finding_id in active_findings:
                f.approved = f.finding_id in approved_set

        case.status = CaseStatus.APPROVED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="APPROVAL_RECORDED",
            actor_id=token_hash_prefix(session.token_hash),
            actor_type="borrower",
            summary=f"Recorded approval for {len(approved_dedup)} finding(s).",
            metadata={
                "approval_id": approval.approval_id,
                "analysis_version": analysis.analysis_version,
                "approved_count": len(approved_dedup),
                "rejected_count": len(rejected_dedup),
            },
        )
        return case, approval

    def draft_complaint(
        self,
        *,
        case: CaseRecord,
        session: CaseSession,
        draft_type: DraftType,
        finding_ids: list[str],
        tone: str = "formal_borrower",
    ) -> tuple[CaseRecord, Draft]:
        analysis = case.latest_analysis
        extraction = case.latest_extraction
        approval = case.latest_approval

        # Strict ADR-007 5-condition HTTP 403 approval gate
        try:
            enforce_approval_gate(
                case_id=case.case_id,
                active_analysis_version=(
                    analysis.analysis_version
                    if (analysis is not None and not analysis.stale)
                    else None
                ),
                requested_finding_ids=finding_ids,
                approval=approval,
                case_findings=case.findings,
            )
        except ApprovalGateError as exc:
            self._audit.log_event(
                case_id=case.case_id,
                event_type="DRAFT_BLOCKED_403",
                actor_id=token_hash_prefix(session.token_hash),
                actor_type="borrower",
                summary=f"Draft blocked by HTTP 403 approval gate: {exc.message}",
                metadata={"reason_codes": exc.details.get("reason_codes", [])},
            )
            raise HTTPException(
                status_code=403,
                detail={
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            ) from exc

        if analysis is None or extraction is None or approval is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "DRAFT_PREREQUISITES_MISSING",
                    "message": "Extraction, analysis, and approval are required before drafting.",
                    "details": {},
                },
            )
        eligibility = evaluate_eligibility(extraction.grievance_context)

        try:
            draft = generate_draft(
                case_id=case.case_id,
                draft_type=draft_type,
                finding_ids=finding_ids,
                extraction=extraction,
                analysis=analysis,
                all_findings=case.findings,
                approval=approval,
                eligibility=eligibility,
                tone=tone,
            )
        except DraftBlockedError as exc:
            self._audit.log_event(
                case_id=case.case_id,
                event_type="DRAFT_BLOCKED_403",
                actor_id=token_hash_prefix(session.token_hash),
                actor_type="borrower",
                summary=f"Draft blocked by draft engine: {exc}",
                metadata={},
            )
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "APPROVAL_REQUIRED",
                    "message": str(exc),
                    "details": {},
                },
            ) from exc
        except DraftTraceabilityError as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "DRAFT_TRACEABILITY_FAILED",
                    "message": str(exc),
                    "details": {"violations": exc.violations},
                },
            ) from exc

        case.drafts.append(draft)
        case.status = CaseStatus.DRAFTED
        self._store.save_case(case)

        self._audit.log_event(
            case_id=case.case_id,
            event_type="DRAFT_CREATED",
            actor_id=token_hash_prefix(session.token_hash),
            actor_type="system",
            summary=f"Generated {draft.draft_type.value} draft ({draft.draft_mode.value}).",
            metadata={
                "draft_id": draft.draft_id,
                "draft_type": draft.draft_type.value,
                "analysis_version": draft.analysis_version,
                "eligibility_status": draft.eligibility_status.value,
                "draft_mode": draft.draft_mode.value,
                "approved_finding_count": len(draft.approved_finding_ids),
            },
        )
        return case, draft

    def load_sample_case(
        self, *, case_key: str = "case_a"
    ) -> tuple[CaseRecord, str, str]:
        if not self._config.demo_fallback_enabled:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "DEMO_FALLBACK_DISABLED",
                    "message": "Demo sample cases are disabled in this environment.",
                    "details": {},
                },
            )
        if case_key != "case_a":
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "UNKNOWN_SAMPLE_KEY",
                    "message": f"Unknown sample case key '{case_key}'.",
                    "details": {"available_keys": ["case_a"]},
                },
            )

        case_id = f"case_sample_{uuid.uuid4().hex[:12]}"
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        expires_at = make_expiry_iso(self._config.sample_retention_hours)

        session = CaseSession(
            session_id=f"sess_{uuid.uuid4().hex[:12]}",
            case_id=case_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        # Load synthetic Case A extraction (visibly badged demo_fallback)
        fb = load_demo_fallback_extraction(
            config=self._config, fallback_reason="sample_case_a"
        )
        extraction = fb.extraction.model_copy(update={"extraction_version": 1})

        # Seed real synthetic document metadata from data/synthetic if present
        syn_dir: Path = self._config.resolve_synthetic_data_dir()
        doc_specs = [
            ("kfs.pdf", DocumentType.kfs, "application/pdf"),
            ("statement.pdf", DocumentType.statement, "application/pdf"),
            ("app_screenshot.png", DocumentType.screenshot, "image/png"),
        ]
        documents: list[DocumentRecord] = []
        for fname, dtype, mime in doc_specs:
            fpath = syn_dir / fname
            if fpath.is_file():
                raw = fpath.read_bytes()
                doc_id = f"doc_{uuid.uuid4().hex[:12]}"
                import hashlib

                storage_key = self._store.put_document_bytes(
                    case_id, doc_id, fname, raw, mime
                )
                documents.append(
                    DocumentRecord(
                        document_id=doc_id,
                        doc_type=dtype,
                        original_filename=fname,
                        content_type=mime,
                        size_bytes=len(raw),
                        sha256=hashlib.sha256(raw).hexdigest(),
                        storage_backend=self._store.storage_mode,
                        storage_key=storage_key,
                    )
                )

        case = CaseRecord(
            case_id=case_id,
            title="Sample Case A — Personal Loan Audit",
            status=CaseStatus.EXTRACTED,
            mode=ExecutionMode.demo_fallback,
            synthetic_badge="SYNTHETIC — FOR DEMO",
            case_key=case_key,
            expires_at=expires_at,
            documents=documents,
            extractions=[extraction],
            sessions=[session],
        )

        # Run REAL Python APR engine + REAL R1–R7 rules + REAL RB-IOS 2026 eligibility
        analysis, findings, _ = _build_analysis_and_findings(
            case=case,
            extraction=extraction,
            analysis_version=1,
            include_ai_summary=False,
            config=self._config,
        )
        case.analyses.append(analysis)
        case.findings.extend(findings)
        case.status = CaseStatus.ANALYZED

        self._store.create_case(case)
        self._audit.log_event(
            case_id=case_id,
            event_type="SAMPLE_CASE_LOADED",
            actor_id="demo_fallback",
            actor_type="system",
            summary="Loaded synthetic Case A with deterministic Python APR & R1–R7 analysis.",
            metadata={
                "case_key": case_key,
                "mode": "demo_fallback",
                "findings_count": len(findings),
            },
        )
        return case, raw_token, expires_at

    def export_draft_file(
        self,
        *,
        case: CaseRecord,
        draft_id: str,
        fmt: str,
    ) -> tuple[bytes, str, str]:
        target: Draft | None = next(
            (d for d in case.drafts if d.draft_id == draft_id), None
        )
        if target is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "DRAFT_NOT_FOUND",
                    "message": f"Draft '{draft_id}' was not found in this case.",
                    "details": {},
                },
            )
        ext = case.latest_extraction
        analysis = case.latest_analysis
        lender = ext.kfs.lender_name if ext else None
        acct = ext.kfs.loan_account_masked if ext else None
        approved_findings = [
            f for f in case.findings if f.finding_id in set(target.approved_finding_ids)
        ]
        elig = analysis.eligibility if analysis else None

        fmt_lower = fmt.strip().lower()
        if fmt_lower == "pdf":
            data = export_draft_pdf(
                target,
                case_title=case.title,
                lender_name=lender,
                masked_account_id=acct,
                findings=approved_findings,
                eligibility=elig,
            )
            return (
                data,
                "application/pdf",
                f"true-to-cost-{target.draft_type.value}.pdf",
            )
        if fmt_lower == "docx":
            data = export_draft_docx(
                target,
                case_title=case.title,
                lender_name=lender,
                masked_account_id=acct,
                findings=approved_findings,
                eligibility=elig,
            )
            return (
                data,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                f"true-to-cost-{target.draft_type.value}.docx",
            )
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_FORMAT",
                "message": "Export format must be 'pdf' or 'docx'.",
                "details": {},
            },
        )
