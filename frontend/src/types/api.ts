export type CaseStatus =
  | 'CREATED'
  | 'DOCUMENTS_UPLOADED'
  | 'EXTRACTED'
  | 'EXTRACTION_VERIFIED'
  | 'ANALYZED'
  | 'APPROVED'
  | 'DRAFTED';

export type DocumentType = 'kfs' | 'statement' | 'screenshot';

export type ExecutionMode = 'live' | 'demo_fallback';

export type ConsentStatus = 'CONFIRMED' | 'NOT_FOUND' | 'DISPUTED' | 'UNKNOWN';

export type FindingSeverity = 'HIGH' | 'MEDIUM' | 'LOW' | 'INFO';

export type DraftType = 'bank_grievance' | 'rbi_ombudsman';

export type EligibilityStatus =
  | 'ELIGIBLE'
  | 'NOT_YET_ELIGIBLE'
  | 'INELIGIBLE'
  | 'NEEDS_MORE_INFORMATION';

export type DraftMode = 'READY_TO_FILE' | 'PRELIMINARY_DRAFT';

export type FindingLifecycle = 'ACTIVE' | 'SUPERSEDED';

export type ApplicableTimelineSource =
  | 'DEFAULT_30D'
  | 'RBI_GUIDELINE'
  | 'NPCI_GUIDELINE'
  | 'CARD_NETWORK'
  | 'UNKNOWN';

export type REResponseStatus = 'NONE' | 'INTERIM' | 'REPLY_RECEIVED';

export type ToolCallStatus = 'ok' | 'validation_failed' | 'error' | 'timeout';

export const MANDATORY_LEGAL_DISCLAIMER =
  "This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    request_id?: string;
  };
}

export interface SourceRef {
  document_id: string;
  doc_type: DocumentType;
  page?: number | null;
  quote?: string | null;
  bbox?: number[] | null;
  confidence?: number | null;
}

export interface FeeItem {
  label: string;
  amount_inr: number;
  payable_to?: string | null;
  timing?: string | null;
  source_ref?: SourceRef | null;
}

export interface KFS {
  lender_name?: string | null;
  borrower_name?: string | null;
  loan_account_masked?: string | null;
  principal_amount_inr?: number | null;
  net_disbursed_amount_inr?: number | null;
  tenure_months?: number | null;
  interest_rate_pct?: number | null;
  interest_type?: string | null;
  disclosed_apr_pct?: number | null;
  emi_amount_inr?: number | null;
  first_emi_date?: string | null;
  upfront_fees: FeeItem[];
  recurring_fees: FeeItem[];
  cooling_off_days?: number | null;
  grievance_officer?: string | null;
  nodal_officer?: string | null;
  source_refs: SourceRef[];
}

export interface StatementTransaction {
  tx_date: string;
  description: string;
  debit_inr: number;
  credit_inr: number;
  balance_inr?: number | null;
  category?: string | null;
  is_suspicious_charge: boolean;
  source_ref?: SourceRef | null;
}

export interface Statement {
  bank_name?: string | null;
  account_id_masked?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  disbursal_date?: string | null;
  disbursal_amount_inr?: number | null;
  transactions: StatementTransaction[];
  source_refs: SourceRef[];
}

export interface MarketingClaim {
  claim_text: string;
  claim_category: string;
  timestamp_text?: string | null;
  source_ref?: SourceRef | null;
}

export interface Screenshot {
  app_or_platform?: string | null;
  claims: MarketingClaim[];
  source_refs: SourceRef[];
}

export interface GrievanceContext {
  approached_re_first: boolean | null;
  initial_grievance_date?: string | null;
  applicable_timeline_source: ApplicableTimelineSource;
  applicable_wait_days?: number | null;
  re_response_status?: REResponseStatus | null;
  re_last_communication_date?: string | null;
  borrower_satisfied?: boolean | null;
  evaluation_date?: string | null;
  within_limitation_act?: boolean | null;
  pending_or_decided_elsewhere?: boolean | null;
  filed_by_advocate?: boolean | null;
  subject_exclusion_flagged?: boolean | null;
  addressed_directly_to_ombudsman?: boolean | null;
  has_mandatory_details?: boolean | null;
  pre_july_2026_legacy_filing: boolean;
}

export interface Extraction {
  extraction_version: number;
  kfs: KFS;
  statement: Statement;
  screenshot: Screenshot;
  grievance_context: GrievanceContext;
  user_confirmed: boolean;
  modified_fields: string[];
  extracted_at: string;
  warnings: string[];
}

export interface DocumentRecord {
  document_id: string;
  doc_type: DocumentType;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  storage_backend?: string;
  uploaded_at: string;
}

export interface Finding {
  finding_id: string;
  case_id: string;
  analysis_version: number;
  rule_id: string;
  title: string;
  severity: FindingSeverity;
  consent_status: ConsentStatus;
  lifecycle_status: FindingLifecycle;
  stale: boolean;
  amount_impact_inr?: number | null;
  summary: string;
  regulatory_basis?: string | null;
  source_refs: SourceRef[];
  approved: boolean;
}

export interface EligibilityRelevantDates {
  evaluation_date?: string | null;
  initial_grievance_date?: string | null;
  applicable_wait_days?: number | null;
  wait_expiry_date?: string | null;
  re_last_communication_date?: string | null;
  anchor_date_90d?: string | null;
  filing_deadline_date?: string | null;
  days_until_wait_expiry?: number | null;
  days_until_filing_deadline?: number | null;
  [key: string]: string | number | null | undefined;
}

export interface EligibilityDecision {
  eligibility_status: EligibilityStatus;
  draft_mode: DraftMode;
  reason: string;
  supporting_evidence: string[];
  relevant_dates: EligibilityRelevantDates;
  rule_applied: string;
}

export interface Analysis {
  analysis_version: number;
  extraction_version: number;
  stale: boolean;
  apr_convention: string;
  disclosed_apr_pct?: number | null;
  disclosed_apr_effective_pct?: number | null;
  disclosed_apr_nominal_pct?: number | null;
  apr_effective_pct?: number | null;
  apr_nominal_pct?: number | null;
  apr_variance_bps?: number | null;
  monthly_irr?: number | null;
  net_disbursed_inr?: number | null;
  total_undisclosed_charges_inr: number;
  cash_flows_inr: number[];
  solver_converged: boolean;
  solver_iterations: number;
  eligibility: EligibilityDecision;
  ai_summary?: string | null;
  analyzed_at: string;
}

export interface Approval {
  approval_id: string;
  case_id: string;
  analysis_version: number;
  stale: boolean;
  approved_finding_ids: string[];
  rejected_finding_ids: string[];
  confirmed_accuracy: boolean;
  borrower_name?: string | null;
  approved_at: string;
}

export interface Draft {
  draft_id: string;
  draft_type: DraftType;
  analysis_version: number;
  eligibility_status: EligibilityStatus;
  draft_mode: DraftMode;
  subject: string;
  body_markdown: string;
  claimed_amount: number;
  approved_finding_ids: string[];
  evidence_refs: SourceRef[];
  approval_id: string;
  disclaimer: string;
  created_at: string;
}

export interface AuditEvent {
  event_id: string;
  case_id: string;
  sequence_no: number;
  event_type: string;
  actor_id: string;
  actor_type: string;
  summary: string;
  metadata: Record<string, unknown>;
  prev_hash: string;
  event_hash: string;
  timestamp: string;
}

export interface AuditResponse {
  case_id: string;
  events: AuditEvent[];
  chain_valid: boolean;
  error: string | null;
}

export interface ToolCallTrace {
  trace_id: string;
  call_id: string;
  tool_name: string;
  status: ToolCallStatus;
  model_id: string;
  args_json: Record<string, unknown>;
  result_json: Record<string, unknown>;
  duration_ms: number;
  timestamp: string;
}

export interface CaseDetailResponse {
  case_id: string;
  title?: string | null;
  status: CaseStatus;
  mode: ExecutionMode;
  storage_mode?: string;
  synthetic_badge?: string | null;
  created_at: string;
  updated_at: string;
  documents: DocumentRecord[];
  extraction: Extraction | null;
  analysis: Analysis | null;
  findings: Finding[];
  approval: Approval | null;
  drafts: Draft[];
  audit_events: AuditEvent[];
  tool_call_traces: ToolCallTrace[];
}

export interface CreateCaseResponse {
  case_id: string;
  status: CaseStatus;
  mode: ExecutionMode;
  storage_mode?: string;
  created_at: string;
  session_token?: string;
  expires_at: string;
}

export interface SampleCaseResponse {
  case_id: string;
  status: CaseStatus;
  mode: ExecutionMode;
  storage_mode?: string;
  synthetic_badge?: string;
  case_key: string;
  session_token?: string;
  expires_at: string;
}

export interface UploadDocumentsResponse {
  case_id: string;
  status: CaseStatus;
  documents: DocumentRecord[];
}

export interface ExtractResponse {
  case_id: string;
  status: CaseStatus;
  mode: ExecutionMode;
  extraction: Extraction;
  warnings: string[];
  elapsed_ms: number;
}

export interface PatchExtractionPayload {
  expected_extraction_version: number;
  kfs?: Partial<KFS>;
  statement?: Partial<Statement>;
  screenshot?: Partial<Screenshot>;
  grievance_context?: Partial<GrievanceContext>;
  user_confirmed?: boolean;
}

export interface PatchExtractionResponse {
  case_id: string;
  status: CaseStatus;
  extraction_version: number;
  invalidated_analysis_version?: number | null;
  invalidated_approvals?: string[];
  extraction: Extraction;
  modified_fields: string[];
}

export interface AnalyzeResponse {
  case_id: string;
  status: CaseStatus;
  mode: ExecutionMode;
  analysis_version: number;
  analysis: Analysis;
  findings: Finding[];
  tool_call_traces: ToolCallTrace[];
}

export interface ApprovalRequestPayload {
  approved_finding_ids: string[];
  rejected_finding_ids: string[];
  confirmed_accuracy: boolean;
  borrower_name?: string;
}

export interface ApprovalResponse {
  case_id: string;
  status: CaseStatus;
  approval: Approval;
}

export interface DraftRequestPayload {
  draft_type: DraftType;
  finding_ids: string[];
  tone?: 'formal_borrower';
}

export interface DraftResponse {
  case_id: string;
  status: CaseStatus;
  mode: ExecutionMode;
  draft: Draft;
}

export interface HealthResponse {
  status: string;
  version: string;
  app_env: string;
  storage_mode: string;
  durable?: boolean;
  gemini_configured: boolean;
  demo_fallback_enabled: boolean;
  timestamp: string;
}

export interface AuditResponse {
  case_id: string;
  events: AuditEvent[];
  chain_valid: boolean;
  error: string | null;
}
