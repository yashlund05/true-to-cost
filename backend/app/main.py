"""FastAPI application for True-To-Cost (single deployable service).

Implements all 10 frozen endpoints (docs/API_SPECIFICATION.md):
1.  POST  /api/cases
2.  POST  /api/cases/{case_id}/documents
3.  POST  /api/cases/{case_id}/extract
4.  PATCH /api/cases/{case_id}/extraction
5.  POST  /api/cases/{case_id}/analyze
6.  POST  /api/cases/{case_id}/approvals
7.  POST  /api/cases/{case_id}/draft        (ADR-007 5-condition HTTP 403 gate)
8.  GET   /api/cases/{case_id}
9.  POST  /api/sample
10. GET   /api/health

Plus:
- POST /api/cases/{case_id}/auth/revoke
- GET  /api/cases/{case_id}/drafts/{draft_id}/download?format=pdf|docx
- Static SPA serving from `frontend/dist` when present
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app import __version__
from app.audit import AuditLogger, AuditWriteError, verify_audit_chain
from app.config import AppConfig, get_config
from app.dependencies import (
    authenticate_case_owner,
    enforce_rate_limit,
    get_app_config,
    get_audit_logger,
    get_rate_limiter,
    get_store,
    init_store,
    token_hash_prefix,
)
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ApproveRequest,
    ApproveResponse,
    CaseDetailResponse,
    CaseRecord,
    CaseSession,
    CreateCaseRequest,
    CreateCaseResponse,
    DocumentMetadataResponse,
    DocumentRecord,
    DocumentType,
    DraftRequest,
    DraftResponse,
    ErrorDetail,
    ErrorEnvelope,
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    PatchExtractionRequest,
    PatchExtractionResponse,
    SampleCaseRequest,
    SampleCaseResponse,
    UploadDocumentsResponse,
)
from app.security.rate_limit import MultiTierRateLimiter
from app.security.redaction import redact_text
from app.services.case_service import CaseService
from app.store import CaseStore, StorageBackendError

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")


def _error_response(
    status_code: int,
    code: str,
    message: str,
    request: Request,
    details: dict | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code=code,
            message=message,
            details=details or {},
            request_id=_request_id(request),
        )
    )
    return JSONResponse(
        status_code=status_code, content=envelope.model_dump(), headers=headers
    )


def _set_session_cookie(response: Response, token: str, config: AppConfig) -> None:
    response.set_cookie(
        key=config.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=config.is_production,
        max_age=config.session_ttl_hours * 3600,
    )


def _doc_to_response(doc: DocumentRecord) -> DocumentMetadataResponse:
    return DocumentMetadataResponse(
        document_id=doc.document_id,
        doc_type=doc.doc_type,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        size_bytes=doc.size_bytes,
        sha256=doc.sha256,
        storage_backend=doc.storage_backend,
        uploaded_at=doc.uploaded_at,
    )


def _get_case_service(
    store: Annotated[CaseStore, Depends(get_store)],
    audit: Annotated[AuditLogger, Depends(get_audit_logger)],
    cfg: Annotated[AppConfig, Depends(get_app_config)],
) -> CaseService:
    return CaseService(store=store, audit=audit, config=cfg)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        req_id = f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    config = get_config()
    init_store(config)
    yield


def create_app() -> FastAPI:
    config = get_config()
    app = FastAPI(
        title="True-To-Cost API",
        version=__version__,
        description="Gemini reads. Code calculates. You approve.",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Case-Session"],
    )

    # This inline route set is the sole production API implementation. The
    # legacy modules under app.routes are intentionally not mounted because
    # mounting them would create duplicate handlers with different contracts.
    # ------------------------------------------------------------------
    # Exception Handlers (Standard ErrorEnvelope, zero leaked traces)
    # ------------------------------------------------------------------

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", f"HTTP_{exc.status_code}"))
            message = str(exc.detail.get("message", "Request failed."))
            details = (
                exc.detail.get("details")
                if isinstance(exc.detail.get("details"), dict)
                else {}
            )
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(exc.detail)
            details = {}
        return _error_response(
            exc.status_code, code, message, request, details, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        return _error_response(
            422,
            "VALIDATION_ERROR",
            "Request payload failed schema validation.",
            request,
            {"errors": exc.errors()},
        )

    @app.exception_handler(AuditWriteError)
    async def audit_error_handler(request: Request, exc: AuditWriteError):
        return _error_response(
            500,
            "AUDIT_PERSISTENCE_FAILED",
            "Operation aborted because mandatory audit logging failed.",
            request,
        )

    @app.exception_handler(StorageBackendError)
    async def storage_error_handler(request: Request, exc: StorageBackendError):
        return _error_response(
            502,
            "STORAGE_ERROR",
            "Configured storage backend returned an error.",
            request,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.error(
            "unhandled_request_error request_id=%s method=%s path=%s error=%s",
            _request_id(request),
            request.method,
            request.url.path,
            redact_text(str(exc))[:240],
        )
        return _error_response(
            500,
            "INTERNAL_ERROR",
            "An unexpected internal error occurred.",
            request,
        )

    # ------------------------------------------------------------------
    # 10 Frozen Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health(
        cfg: Annotated[AppConfig, Depends(get_app_config)],
        store: Annotated[CaseStore, Depends(get_store)],
    ) -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=cfg.app_version,
            app_env=cfg.app_env,
            storage_mode=store.storage_mode,
            durable=store.durable,
            gemini_configured=cfg.gemini_configured,
            demo_fallback_enabled=cfg.demo_fallback_enabled,
        )

    @app.post(
        "/api/cases", response_model=CreateCaseResponse, status_code=201, tags=["cases"]
    )
    def create_case(
        request: Request,
        response: Response,
        cfg: Annotated[AppConfig, Depends(get_app_config)],
        store: Annotated[CaseStore, Depends(get_store)],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
        payload: CreateCaseRequest | None = None,
    ) -> CreateCaseResponse:
        enforce_rate_limit(request, "general", limiter)
        req = payload or CreateCaseRequest()
        case, raw_token, expires_at = svc.create_case(
            title=req.title,
            borrower_note=req.borrower_note,
        )
        _set_session_cookie(response, raw_token, cfg)
        return CreateCaseResponse(
            case_id=case.case_id,
            status=case.status,
            mode=case.mode,
            storage_mode=store.storage_mode,
            created_at=case.created_at,
            session_token=raw_token,
            expires_at=expires_at,
        )

    @app.post(
        "/api/sample",
        response_model=SampleCaseResponse,
        status_code=201,
        tags=["cases"],
    )
    def load_sample(
        request: Request,
        response: Response,
        cfg: Annotated[AppConfig, Depends(get_app_config)],
        store: Annotated[CaseStore, Depends(get_store)],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
        payload: SampleCaseRequest | None = None,
    ) -> SampleCaseResponse:
        enforce_rate_limit(request, "sample", limiter)
        req = payload or SampleCaseRequest()
        case, raw_token, expires_at = svc.load_sample_case(case_key=req.case_key)
        _set_session_cookie(response, raw_token, cfg)
        return SampleCaseResponse(
            case_id=case.case_id,
            status=case.status,
            mode=case.mode,
            storage_mode=store.storage_mode,
            synthetic_badge=case.synthetic_badge or "SYNTHETIC — FOR DEMO",
            case_key=case.case_key or req.case_key,
            session_token=raw_token,
            expires_at=expires_at,
        )

    @app.get("/api/cases/{case_id}", response_model=CaseDetailResponse, tags=["cases"])
    def get_case(
        case_id: str,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        store: Annotated[CaseStore, Depends(get_store)],
    ) -> CaseDetailResponse:
        case, _ = auth
        return CaseDetailResponse(
            case_id=case.case_id,
            title=case.title,
            status=case.status,
            mode=case.mode,
            storage_mode=store.storage_mode,
            synthetic_badge=case.synthetic_badge,
            created_at=case.created_at,
            updated_at=case.updated_at,
            documents=[_doc_to_response(d) for d in case.documents],
            extraction=case.latest_extraction,
            analysis=case.latest_analysis,
            findings=case.findings,
            approval=case.latest_approval,
            drafts=case.drafts,
            audit_events=case.audit_events,
            tool_call_traces=case.tool_call_traces,
        )

    @app.post(
        "/api/cases/{case_id}/documents",
        response_model=UploadDocumentsResponse,
        status_code=201,
        tags=["documents"],
    )
    async def upload_documents(
        case_id: str,
        request: Request,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        cfg: Annotated[AppConfig, Depends(get_app_config)],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
        file: Annotated[list[UploadFile], File(...)],
        doc_type: Annotated[list[DocumentType], Form(...)],
    ) -> UploadDocumentsResponse:
        case, session = auth
        enforce_rate_limit(
            request,
            "upload",
            limiter,
            session_key=token_hash_prefix(session.token_hash),
        )
        if len(doc_type) == 1 and len(file) > 1:
            types = [doc_type[0]] * len(file)
        elif len(doc_type) == len(file):
            types = list(doc_type)
        else:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "DOC_TYPE_COUNT_MISMATCH",
                    "message": "Provide one doc_type per uploaded file (or a single doc_type).",
                    "details": {},
                },
            )

        items: list[tuple[str | None, str | None, bytes, DocumentType]] = []
        for upload_file, dtype in zip(file, types):
            raw = await upload_file.read(cfg.max_upload_bytes + 1)
            items.append((upload_file.filename, upload_file.content_type, raw, dtype))

        uploaded = svc.upload_documents(case=case, session=session, items=items)
        return UploadDocumentsResponse(
            case_id=case_id,
            status=case.status,
            documents=[_doc_to_response(d) for d in uploaded],
        )

    @app.post(
        "/api/cases/{case_id}/extract",
        response_model=ExtractResponse,
        tags=["pipeline"],
    )
    def extract_documents(
        case_id: str,
        request: Request,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
        payload: ExtractRequest | None = None,
    ) -> ExtractResponse:
        case, session = auth
        enforce_rate_limit(
            request, "ai", limiter, session_key=token_hash_prefix(session.token_hash)
        )
        req = payload or ExtractRequest()
        updated_case, extraction, warnings, elapsed_ms = svc.extract_case(
            case=case,
            session=session,
            document_ids=req.document_ids,
            force_reextract=req.force_reextract,
        )
        return ExtractResponse(
            case_id=case_id,
            status=updated_case.status,
            mode=updated_case.mode,
            extraction=extraction,
            warnings=warnings,
            elapsed_ms=elapsed_ms,
        )

    @app.patch(
        "/api/cases/{case_id}/extraction",
        response_model=PatchExtractionResponse,
        tags=["pipeline"],
    )
    def patch_extraction(
        case_id: str,
        payload: PatchExtractionRequest,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
    ) -> PatchExtractionResponse:
        case, session = auth
        (
            updated_case,
            extraction,
            invalidated_analysis_version,
            invalidated_approvals,
            modified_fields,
        ) = svc.patch_extraction(
            case=case,
            session=session,
            expected_extraction_version=payload.expected_extraction_version,
            kfs_patch=payload.kfs,
            statement_patch=payload.statement,
            screenshot_patch=payload.screenshot,
            grievance_patch=payload.grievance_context,
            user_confirmed=payload.user_confirmed,
        )
        return PatchExtractionResponse(
            case_id=case_id,
            status=updated_case.status,
            extraction_version=extraction.extraction_version,
            invalidated_analysis_version=invalidated_analysis_version,
            invalidated_approvals=invalidated_approvals,
            extraction=extraction,
            modified_fields=modified_fields,
        )

    @app.post(
        "/api/cases/{case_id}/analyze",
        response_model=AnalyzeResponse,
        tags=["pipeline"],
    )
    def analyze_case(
        case_id: str,
        request: Request,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
        payload: AnalyzeRequest | None = None,
    ) -> AnalyzeResponse:
        case, session = auth
        enforce_rate_limit(
            request, "ai", limiter, session_key=token_hash_prefix(session.token_hash)
        )
        req = payload or AnalyzeRequest()
        updated_case, analysis, findings, traces = svc.analyze_case(
            case=case,
            session=session,
            include_ai_summary=req.include_ai_summary,
        )
        return AnalyzeResponse(
            case_id=case_id,
            status=updated_case.status,
            mode=updated_case.mode,
            analysis_version=analysis.analysis_version,
            analysis=analysis,
            findings=findings,
            tool_call_traces=traces,
        )

    @app.get("/api/cases/{case_id}/audit", tags=["audit"])
    def get_case_audit(
        case_id: str,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
    ) -> dict[str, object]:
        """Return an authenticated case's append-only audit history and chain status."""
        case, _ = auth
        chain_valid, error = verify_audit_chain(case.audit_events)
        return {
            "case_id": case_id,
            "events": [event.model_dump(mode="json") for event in case.audit_events],
            "chain_valid": chain_valid,
            "error": error,
        }

    @app.post(
        "/api/cases/{case_id}/approvals",
        response_model=ApproveResponse,
        tags=["pipeline"],
    )
    def approve_findings(
        case_id: str,
        payload: ApproveRequest,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
    ) -> ApproveResponse:
        case, session = auth
        updated_case, approval = svc.approve_findings(
            case=case,
            session=session,
            approved_finding_ids=payload.approved_finding_ids,
            rejected_finding_ids=payload.rejected_finding_ids,
            confirmed_accuracy=payload.confirmed_accuracy,
            borrower_name=payload.borrower_name,
        )
        return ApproveResponse(
            case_id=case_id,
            status=updated_case.status,
            approval=approval,
        )

    @app.post(
        "/api/cases/{case_id}/draft",
        response_model=DraftResponse,
        status_code=201,
        tags=["pipeline"],
    )
    def generate_case_draft(
        case_id: str,
        request: Request,
        payload: DraftRequest,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        limiter: Annotated[MultiTierRateLimiter, Depends(get_rate_limiter)],
    ) -> DraftResponse:
        case, session = auth
        enforce_rate_limit(
            request, "ai", limiter, session_key=token_hash_prefix(session.token_hash)
        )
        updated_case, draft = svc.draft_complaint(
            case=case,
            session=session,
            draft_type=payload.draft_type,
            finding_ids=payload.finding_ids,
            tone=payload.tone,
        )
        return DraftResponse(
            case_id=case_id,
            status=updated_case.status,
            mode=updated_case.mode,
            draft=draft,
        )

    # ------------------------------------------------------------------
    # Additional Safe Endpoints (Revocation & PDF/DOCX Draft Export)
    # ------------------------------------------------------------------

    @app.get("/api/cases/{case_id}/drafts/{draft_id}/download", tags=["exports"])
    def download_draft(
        case_id: str,
        draft_id: str,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        svc: Annotated[CaseService, Depends(_get_case_service)],
        format: str = Query(default="pdf", pattern="^(pdf|docx)$"),
    ) -> Response:
        case, _ = auth
        data, media_type, filename = svc.export_draft_file(
            case=case, draft_id=draft_id, fmt=format
        )
        return Response(
            content=data,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.post("/api/cases/{case_id}/auth/revoke", tags=["auth"])
    def revoke_case_session(
        case_id: str,
        response: Response,
        auth: Annotated[
            tuple[CaseRecord, CaseSession], Depends(authenticate_case_owner)
        ],
        store: Annotated[CaseStore, Depends(get_store)],
        audit: Annotated[AuditLogger, Depends(get_audit_logger)],
        cfg: Annotated[AppConfig, Depends(get_app_config)],
    ) -> dict[str, str]:
        _, session = auth
        store.revoke_session(case_id, session.token_hash)
        audit.log_event(
            case_id=case_id,
            event_type="SESSION_REVOKED",
            actor_id=token_hash_prefix(session.token_hash),
            actor_type="borrower",
            summary="Session token revoked.",
            metadata={},
        )
        response.delete_cookie(cfg.session_cookie_name)
        return {"status": "revoked", "case_id": case_id}

    # ------------------------------------------------------------------
    # Static SPA Serving (Cloud Run single-container deployment)
    # ------------------------------------------------------------------
    static_dir = config.resolve_static_dir()
    if static_dir.exists() and (static_dir / "index.html").exists():
        index_html = static_dir / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "NOT_FOUND",
                        "message": "API endpoint not found.",
                        "details": {},
                    },
                )
            resolved_static = static_dir.resolve()
            candidate = (static_dir / full_path).resolve()
            if (
                full_path
                and candidate.is_relative_to(resolved_static)
                and candidate.is_file()
            ):
                return FileResponse(candidate)
            return FileResponse(index_html)

    return app


app = create_app()
