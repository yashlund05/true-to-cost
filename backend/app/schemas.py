"""Strict Pydantic v2 schemas for True-To-Cost (DATA_MODEL.md & API_SPECIFICATION.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MANDATORY_DISCLAIMER = (
    "This application provides financial information and complaint-drafting assistance. "
    "It does not provide legal advice or guarantee a complaint's acceptance or outcome."
)

APR_CONVENTION = "EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10"
GENESIS_PREV_HASH = "0" * 64


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------------------
# Enumerations
# ------------------------------------------------------------------------------


class CaseStatus(str, Enum):
    CREATED = "CREATED"
    DOCUMENTS_UPLOADED = "DOCUMENTS_UPLOADED"
    EXTRACTED = "EXTRACTED"
    EXTRACTION_VERIFIED = "EXTRACTION_VERIFIED"
    ANALYZED = "ANALYZED"
    APPROVED = "APPROVED"
    DRAFTED = "DRAFTED"


class DocumentType(str, Enum):
    kfs = "kfs"
    statement = "statement"
    screenshot = "screenshot"


class ExecutionMode(str, Enum):
    live = "live"
    demo_fallback = "demo_fallback"


class ConsentStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    NOT_FOUND = "NOT_FOUND"
    DISPUTED = "DISPUTED"
    UNKNOWN = "UNKNOWN"


class FindingSeverity(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class DraftType(str, Enum):
    bank_grievance = "bank_grievance"
    rbi_ombudsman = "rbi_ombudsman"


class EligibilityStatus(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    NOT_YET_ELIGIBLE = "NOT_YET_ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    NEEDS_MORE_INFORMATION = "NEEDS_MORE_INFORMATION"


class DraftMode(str, Enum):
    READY_TO_FILE = "READY_TO_FILE"
    PRELIMINARY_DRAFT = "PRELIMINARY_DRAFT"


class FindingLifecycle(str, Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"


class ApplicableTimelineSource(str, Enum):
    DEFAULT_30D = "DEFAULT_30D"
    RBI_GUIDELINE = "RBI_GUIDELINE"
    NPCI_GUIDELINE = "NPCI_GUIDELINE"
    CARD_NETWORK = "CARD_NETWORK"
    UNKNOWN = "UNKNOWN"


class REResponseStatus(str, Enum):
    NONE = "NONE"
    INTERIM = "INTERIM"
    REPLY_RECEIVED = "REPLY_RECEIVED"


class BankResponseStatus(str, Enum):
    NONE = "NONE"
    PENDING = "PENDING"
    REPLIED = "REPLIED"
    REJECTED = "REJECTED"
    PARTIAL = "PARTIAL"


class ToolCallStatus(str, Enum):
    ok = "ok"
    validation_failed = "validation_failed"
    error = "error"
    timeout = "timeout"


# ------------------------------------------------------------------------------
# Core Entity Models
# ------------------------------------------------------------------------------


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class SourceRef(StrictModel):
    document_id: str
    doc_type: DocumentType
    page: int | None = Field(default=None, ge=1)
    quote: str | None = Field(default=None, max_length=500)
    bbox: list[float] | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, v: list[float] | None) -> list[float] | None:
        if v is None:
            return None
        if len(v) != 4:
            raise ValueError(
                "bbox must contain exactly 4 floats [ymin, xmin, ymax, xmax]"
            )
        if any(coord < 0.0 or coord > 1.0 for coord in v):
            raise ValueError("bbox coordinates must be normalized in [0.0, 1.0]")
        if v[0] > v[2] or v[1] > v[3]:
            raise ValueError("bbox must satisfy ymin <= ymax and xmin <= xmax")
        return v


class FeeItem(StrictModel):
    label: str
    amount_inr: float = Field(ge=0.0)
    payable_to: str | None = None
    timing: str | None = None
    source_ref: SourceRef | None = None


class KFS(StrictModel):
    lender_name: str | None = None
    borrower_name: str | None = None
    loan_account_masked: str | None = None
    principal_amount_inr: float | None = Field(default=None, gt=0.0)
    net_disbursed_amount_inr: float | None = Field(default=None, ge=0.0)
    tenure_months: int | None = Field(default=None, ge=1)
    interest_rate_pct: float | None = Field(default=None, ge=0.0)
    interest_type: str | None = None
    disclosed_apr_pct: float | None = Field(default=None, ge=0.0)
    emi_amount_inr: float | None = Field(default=None, gt=0.0)
    first_emi_date: str | None = None
    upfront_fees: list[FeeItem] = Field(default_factory=list)
    recurring_fees: list[FeeItem] = Field(default_factory=list)
    cooling_off_days: int | None = Field(default=None, ge=0)
    grievance_officer: str | None = None
    nodal_officer: str | None = None
    source_refs: list[SourceRef] = Field(default_factory=list)


class StatementTransaction(StrictModel):
    tx_date: str
    description: str
    debit_inr: float = Field(default=0.0, ge=0.0)
    credit_inr: float = Field(default=0.0, ge=0.0)
    balance_inr: float | None = None
    category: str | None = None
    is_suspicious_charge: bool = False
    source_ref: SourceRef | None = None


class Statement(StrictModel):
    bank_name: str | None = None
    account_id_masked: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    disbursal_date: str | None = None
    disbursal_amount_inr: float | None = Field(default=None, ge=0.0)
    transactions: list[StatementTransaction] = Field(default_factory=list)
    source_refs: list[SourceRef] = Field(default_factory=list)


class MarketingClaim(StrictModel):
    claim_text: str
    claim_category: str
    timestamp_text: str | None = None
    source_ref: SourceRef | None = None


class Screenshot(StrictModel):
    app_or_platform: str | None = None
    claims: list[MarketingClaim] = Field(default_factory=list)
    source_refs: list[SourceRef] = Field(default_factory=list)


class GrievanceContext(StrictModel):
    approached_re_first: bool | None = None
    initial_grievance_date: str | None = None
    applicable_timeline_source: ApplicableTimelineSource = (
        ApplicableTimelineSource.DEFAULT_30D
    )
    applicable_wait_days: int | None = Field(default=30, ge=0)
    re_response_status: REResponseStatus | None = None
    re_last_communication_date: str | None = None
    borrower_satisfied: bool | None = None
    evaluation_date: str | None = None
    within_limitation_act: bool | None = None
    pending_or_decided_elsewhere: bool | None = None
    filed_by_advocate: bool | None = None
    subject_exclusion_flagged: bool | None = None
    addressed_directly_to_ombudsman: bool | None = None
    has_mandatory_details: bool | None = None
    pre_july_2026_legacy_filing: bool = False


class Extraction(StrictModel):
    extraction_version: int = Field(default=1, ge=1)
    kfs: KFS = Field(default_factory=KFS)
    statement: Statement = Field(default_factory=Statement)
    screenshot: Screenshot = Field(default_factory=Screenshot)
    grievance_context: GrievanceContext = Field(default_factory=GrievanceContext)
    user_confirmed: bool = False
    modified_fields: list[str] = Field(default_factory=list)
    extracted_at: str = Field(default_factory=utc_now_iso)
    warnings: list[str] = Field(default_factory=list)


class Finding(StrictModel):
    finding_id: str
    case_id: str
    analysis_version: int = Field(ge=1)
    rule_id: str
    title: str
    severity: FindingSeverity
    consent_status: ConsentStatus
    lifecycle_status: FindingLifecycle = FindingLifecycle.ACTIVE
    stale: bool = False
    amount_impact_inr: float | None = None
    summary: str
    regulatory_basis: str | None = None
    source_refs: list[SourceRef] = Field(default_factory=list)
    approved: bool = False


class EligibilityDecision(StrictModel):
    eligibility_status: EligibilityStatus
    draft_mode: DraftMode
    reason: str
    supporting_evidence: list[str] = Field(default_factory=list)
    relevant_dates: dict[str, str | int | None] = Field(default_factory=dict)
    rule_applied: str


class Analysis(StrictModel):
    analysis_version: int = Field(ge=1)
    extraction_version: int = Field(ge=1)
    stale: bool = False
    apr_convention: str = APR_CONVENTION
    disclosed_apr_pct: float | None = None
    disclosed_apr_effective_pct: float | None = None
    disclosed_apr_nominal_pct: float | None = None
    apr_effective_pct: float | None = None
    apr_nominal_pct: float | None = None
    apr_variance_bps: int | None = None
    monthly_irr: float | None = None
    net_disbursed_inr: float | None = None
    total_undisclosed_charges_inr: float = Field(default=0.0, ge=0.0)
    cash_flows_inr: list[float] = Field(default_factory=list)
    solver_converged: bool = False
    solver_iterations: int = 0
    eligibility: EligibilityDecision
    ai_summary: str | None = None
    analyzed_at: str = Field(default_factory=utc_now_iso)


class Approval(StrictModel):
    approval_id: str
    case_id: str
    analysis_version: int = Field(ge=1)
    stale: bool = False
    approved_finding_ids: list[str] = Field(default_factory=list)
    rejected_finding_ids: list[str] = Field(default_factory=list)
    confirmed_accuracy: bool
    borrower_name: str | None = None
    approved_at: str = Field(default_factory=utc_now_iso)


class Draft(StrictModel):
    draft_id: str
    draft_type: DraftType
    analysis_version: int = Field(ge=1)
    eligibility_status: EligibilityStatus
    draft_mode: DraftMode
    subject: str
    body_markdown: str
    claimed_amount: float = Field(default=0.0, ge=0.0)
    approved_finding_ids: list[str] = Field(default_factory=list)
    evidence_refs: list[SourceRef] = Field(default_factory=list)
    approval_id: str
    disclaimer: str = MANDATORY_DISCLAIMER
    created_at: str = Field(default_factory=utc_now_iso)


class AuditEvent(StrictModel):
    event_id: str
    case_id: str
    sequence_no: int = Field(ge=1)
    event_type: str
    actor_id: str
    actor_type: Literal["borrower", "system", "python_engine", "gemini"]
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    prev_hash: str
    event_hash: str
    timestamp: str = Field(default_factory=utc_now_iso)


class CaseSession(StrictModel):
    session_id: str
    case_id: str
    token_hash: str
    created_at: str = Field(default_factory=utc_now_iso)
    expires_at: str
    revoked_at: str | None = None


class ToolCallTrace(StrictModel):
    trace_id: str
    call_id: str
    tool_name: str
    status: ToolCallStatus
    model_id: str
    args_json: dict[str, Any] = Field(default_factory=dict)
    result_json: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = Field(ge=0)
    timestamp: str = Field(default_factory=utc_now_iso)


class DocumentRecord(StrictModel):
    document_id: str
    doc_type: DocumentType
    original_filename: str
    content_type: str
    size_bytes: int = Field(ge=0)
    sha256: str
    storage_backend: str
    storage_key: str
    uploaded_at: str = Field(default_factory=utc_now_iso)


class CaseRecord(StrictModel):
    """Internal aggregate persisted by the store adapter."""

    case_id: str
    title: str = "Loan Cost Audit"
    borrower_note: str | None = None
    status: CaseStatus = CaseStatus.CREATED
    mode: ExecutionMode = ExecutionMode.live
    synthetic_badge: str | None = None
    case_key: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    expires_at: str
    documents: list[DocumentRecord] = Field(default_factory=list)
    extractions: list[Extraction] = Field(default_factory=list)
    analyses: list[Analysis] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    approvals: list[Approval] = Field(default_factory=list)
    drafts: list[Draft] = Field(default_factory=list)
    audit_events: list[AuditEvent] = Field(default_factory=list)
    tool_call_traces: list[ToolCallTrace] = Field(default_factory=list)
    sessions: list[CaseSession] = Field(default_factory=list)

    @property
    def latest_extraction(self) -> Extraction | None:
        return self.extractions[-1] if self.extractions else None

    @property
    def latest_analysis(self) -> Analysis | None:
        return self.analyses[-1] if self.analyses else None

    @property
    def latest_approval(self) -> Approval | None:
        return self.approvals[-1] if self.approvals else None


# ------------------------------------------------------------------------------
# Error Envelope
# ------------------------------------------------------------------------------


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


# ------------------------------------------------------------------------------
# API Request & Response Contracts (10 Frozen Endpoints)
# ------------------------------------------------------------------------------


class CreateCaseRequest(StrictModel):
    title: str | None = Field(default="Loan Cost Audit", max_length=160)
    borrower_note: str | None = Field(default=None, max_length=500)


class CreateCaseResponse(BaseModel):
    case_id: str
    status: CaseStatus
    mode: ExecutionMode
    storage_mode: str
    created_at: str
    session_token: str
    expires_at: str


class DocumentMetadataResponse(BaseModel):
    document_id: str
    doc_type: DocumentType
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    storage_backend: str
    uploaded_at: str


class UploadDocumentsResponse(BaseModel):
    case_id: str
    status: CaseStatus
    documents: list[DocumentMetadataResponse]


class ExtractRequest(StrictModel):
    document_ids: list[str] | None = None
    force_reextract: bool = False


class ExtractResponse(BaseModel):
    case_id: str
    status: CaseStatus
    mode: ExecutionMode
    extraction: Extraction
    warnings: list[str] = Field(default_factory=list)
    elapsed_ms: int = 0


class PatchExtractionRequest(StrictModel):
    expected_extraction_version: int = Field(ge=1)
    kfs: dict[str, Any] | None = None
    statement: dict[str, Any] | None = None
    screenshot: dict[str, Any] | None = None
    grievance_context: dict[str, Any] | None = None
    user_confirmed: bool | None = None


class PatchExtractionResponse(BaseModel):
    case_id: str
    status: CaseStatus
    extraction_version: int
    invalidated_analysis_version: int | None = None
    invalidated_approvals: list[str] = Field(default_factory=list)
    extraction: Extraction
    modified_fields: list[str] = Field(default_factory=list)


class AnalyzeRequest(StrictModel):
    include_ai_summary: bool = True


class AnalyzeResponse(BaseModel):
    case_id: str
    status: CaseStatus
    mode: ExecutionMode
    analysis_version: int
    analysis: Analysis
    findings: list[Finding]
    tool_call_traces: list[ToolCallTrace] = Field(default_factory=list)


class ApproveRequest(StrictModel):
    approved_finding_ids: list[str]
    rejected_finding_ids: list[str] = Field(default_factory=list)
    confirmed_accuracy: bool
    borrower_name: str | None = Field(default=None, max_length=120)


class ApproveResponse(BaseModel):
    case_id: str
    status: CaseStatus
    approval: Approval


class DraftRequest(StrictModel):
    draft_type: DraftType
    finding_ids: list[str]
    tone: str = Field(default="formal_borrower", max_length=40)


class DraftResponse(BaseModel):
    case_id: str
    status: CaseStatus
    mode: ExecutionMode
    draft: Draft


class CaseDetailResponse(BaseModel):
    case_id: str
    title: str
    status: CaseStatus
    mode: ExecutionMode
    storage_mode: str
    synthetic_badge: str | None = None
    created_at: str
    updated_at: str
    documents: list[DocumentMetadataResponse] = Field(default_factory=list)
    extraction: Extraction | None = None
    analysis: Analysis | None = None
    findings: list[Finding] = Field(default_factory=list)
    approval: Approval | None = None
    drafts: list[Draft] = Field(default_factory=list)
    audit_events: list[AuditEvent] = Field(default_factory=list)
    tool_call_traces: list[ToolCallTrace] = Field(default_factory=list)


class SampleCaseRequest(StrictModel):
    case_key: str = Field(default="case_a", max_length=40)


class SampleCaseResponse(BaseModel):
    case_id: str
    status: CaseStatus
    mode: ExecutionMode
    storage_mode: str
    synthetic_badge: str
    case_key: str
    session_token: str
    expires_at: str


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    app_env: str
    storage_mode: str
    durable: bool
    gemini_configured: bool
    demo_fallback_enabled: bool
    timestamp: str = Field(default_factory=utc_now_iso)
