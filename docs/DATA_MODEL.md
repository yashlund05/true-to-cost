# True-To-Cost — Data Model Specification

> **Document Status:** Stage A Frozen Specification (2026-12-18)  
> **Owner:** AGENT-02 (System Architecture)  
> **Target Implementation:** Pydantic v2 models (`backend/app/models.py`) + TypeScript interfaces (`frontend/src/types/api.ts`)  
> **Note:** Monetary values are expressed in **INR** (`float` rounded to 2 decimals for display; full precision internally in the solver). Dates use ISO-8601 (`YYYY-MM-DD`); timestamps use UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`).

---

## 1. Enumerations

| Enum | Values |
|---|---|
| `CaseStatus` | `CREATED`, `DOCUMENTS_UPLOADED`, `EXTRACTED`, `EXTRACTION_VERIFIED`, `ANALYZED`, `APPROVED`, `DRAFTED` |
| `DocumentType` | `kfs`, `statement`, `screenshot` |
| `ExecutionMode` | `live`, `demo_fallback` |
| `ConsentStatus` | `CONFIRMED`, `NOT_FOUND`, `DISPUTED`, `UNKNOWN` |
| `FindingSeverity` | `HIGH`, `MEDIUM`, `LOW`, `INFO` |
| `DraftType` | `bank_grievance`, `rbi_ombudsman` |
| `EligibilityStatus` | `ELIGIBLE`, `NOT_YET_ELIGIBLE`, `INELIGIBLE`, `NEEDS_MORE_INFORMATION` |
| `DraftMode` | `READY_TO_FILE`, `PRELIMINARY_DRAFT` |
| `FindingLifecycle` | `ACTIVE`, `SUPERSEDED` |
| `ApplicableTimelineSource` | `DEFAULT_30D`, `RBI_GUIDELINE`, `NPCI_GUIDELINE`, `CARD_NETWORK`, `UNKNOWN` |
| `REResponseStatus` | `NONE`, `INTERIM`, `REPLY_RECEIVED` |
| `BankResponseStatus` | `NONE`, `PENDING`, `REPLIED`, `REJECTED`, `PARTIAL` |
| `ToolCallStatus` | `ok`, `validation_failed`, `error`, `timeout` |

---

## 2. Core Pydantic-Equivalent Entity Specs

### 2.1 `SourceRef`
Exact provenance pointer back to the uploaded document. The model must **never** fabricate page numbers or bounding boxes; omit optional fields when uncertain.

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `document_id` | `str` | Yes | ID of source uploaded document |
| `doc_type` | `DocumentType` | Yes | `kfs`, `statement`, or `screenshot` |
| `page` | `int \| None` | No | 1-indexed page number (`>= 1`) |
| `quote` | `str \| None` | No | Verbatim snippet from source (max 500 chars) |
| `bbox` | `list[float] \| None` | No | Normalized `[ymin, xmin, ymax, xmax]` in `0.0..1.0` (len 4) |
| `confidence` | `float \| None` | No | Extraction confidence in `0.0..1.0` |

### 2.2 `FeeItem`
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `label` | `str` | Yes | Normalized fee name (e.g., `Processing Fee`, `Documentation Fee`) |
| `amount_inr` | `float` | Yes | `>= 0.0` |
| `payable_to` | `str \| None` | No | `lender`, `third_party`, or `unknown` |
| `timing` | `str \| None` | No | `upfront`, `deducted_from_disbursal`, `recurring`, `other` |
| `source_ref` | `SourceRef \| None` | No | Provenance pointer |

### 2.3 `KFS` (Key Fact Statement Extraction)
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `lender_name` | `str \| None` | No | Regulated entity / lender name |
| `borrower_name` | `str \| None` | No | Borrower display name |
| `loan_account_masked` | `str \| None` | No | Masked ID only (e.g., `XXXX-4821`) |
| `principal_amount_inr` | `float \| None` | No | Sanctioned principal (`> 0`) |
| `net_disbursed_amount_inr` | `float \| None` | No | Principal minus upfront deductions |
| `tenure_months` | `int \| None` | No | Loan tenure in months (`>= 1`) |
| `interest_rate_pct` | `float \| None` | No | Stated annual nominal interest rate (`>= 0`) |
| `interest_type` | `str \| None` | No | `fixed`, `floating`, or `hybrid` |
| `disclosed_apr_pct` | `float \| None` | No | APR disclosed in KFS (e.g., `14.84`) |
| `emi_amount_inr` | `float \| None` | No | Equated monthly/periodic installment (`> 0`) |
| `first_emi_date` | `str \| None` | No | ISO date `YYYY-MM-DD` |
| `upfront_fees` | `list[FeeItem]` | Yes | Default `[]` |
| `recurring_fees` | `list[FeeItem]` | Yes | Default `[]` |
| `cooling_off_days` | `int \| None` | No | Look-up / cooling-off period in days |
| `grievance_officer` | `str \| None` | No | Name / email / phone of GRO |
| `nodal_officer` | `str \| None` | No | Principal Nodal Officer details |
| `source_refs` | `list[SourceRef]` | Yes | Default `[]` |

### 2.4 `StatementTransaction` & `Statement`
**`StatementTransaction`:**

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `tx_date` | `str` | Yes | ISO date `YYYY-MM-DD` |
| `description` | `str` | Yes | Raw/redacted narrative |
| `debit_inr` | `float` | Yes | `>= 0.0` |
| `credit_inr` | `float` | Yes | `>= 0.0` |
| `balance_inr` | `float \| None` | No | Running balance if present |
| `category` | `str \| None` | No | `disbursal`, `emi`, `fee`, `insurance`, `doc_fee`, `other` |
| `is_suspicious_charge` | `bool` | Yes | Default `false` |
| `source_ref` | `SourceRef \| None` | No | Provenance pointer |

**`Statement`:**

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `bank_name` | `str \| None` | No | Bank issuing the statement |
| `account_id_masked` | `str \| None` | No | Masked only (e.g., `XXXXXX1234`) |
| `period_start` | `str \| None` | No | ISO date |
| `period_end` | `str \| None` | No | ISO date |
| `disbursal_date` | `str \| None` | No | Date loan proceeds credited |
| `disbursal_amount_inr` | `float \| None` | No | Actual net amount credited |
| `transactions` | `list[StatementTransaction]` | Yes | Default `[]` |
| `source_refs` | `list[SourceRef]` | Yes | Default `[]` |

### 2.5 `MarketingClaim` & `Screenshot`
**`MarketingClaim`:**

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `claim_text` | `str` | Yes | Verbatim claim (e.g., `"Zero hidden charges"`) |
| `claim_category` | `str` | Yes | `no_hidden_charges`, `zero_processing_fee`, `apr_promise`, `other` |
| `timestamp_text` | `str \| None` | No | Visible date/time on screenshot |
| `source_ref` | `SourceRef \| None` | No | Provenance pointer |

**`Screenshot`:**

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `app_or_platform` | `str \| None` | No | App or lender website name |
| `claims` | `list[MarketingClaim]` | Yes | Default `[]` |
| `source_refs` | `list[SourceRef]` | Yes | Default `[]` |

### 2.6 `GrievanceContext`
Used by the deterministic RB-IOS, 2026 maintainability evaluator. Exact field names mirror `docs/COMPLAINT_ELIGIBILITY_SPEC.md`.

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `approached_re_first` | `bool \| None` | Yes | Has borrower lodged a written complaint directly with the RE? |
| `initial_grievance_date` | `str \| None` | No | ISO date `YYYY-MM-DD` (required if `approached_re_first = true`) |
| `applicable_timeline_source` | `ApplicableTimelineSource` | No | Default `DEFAULT_30D` |
| `applicable_wait_days` | `int \| None` | No | Default `30`; effective wait is `max(30, applicable_wait_days)` |
| `re_response_status` | `REResponseStatus \| None` | No | `NONE`, `INTERIM`, or `REPLY_RECEIVED` |
| `re_last_communication_date` | `str \| None` | No | ISO date of most recent RE written communication |
| `borrower_satisfied` | `bool \| None` | No | Required if `re_response_status == "REPLY_RECEIVED"` |
| `evaluation_date` | `str \| None` | No | ISO date used for deterministic day-count math (defaults to server UTC date) |
| `within_limitation_act` | `bool \| None` | No | Whether initial RE complaint was within Limitation Act, 1963 period |
| `pending_or_decided_elsewhere` | `bool \| None` | No | Pending before or decided by Ombudsman/court/tribunal/arbitrator |
| `filed_by_advocate` | `bool \| None` | No | Filed through an advocate who is not personally the aggrieved party |
| `subject_exclusion_flagged` | `bool \| None` | No | Commercial judgment, vendor/outsourcing, employee dispute, or outside RBI purview |
| `addressed_directly_to_ombudsman` | `bool \| None` | No | Addressed directly to RBI Ombudsman (not merely CC/endorsement) |
| `has_mandatory_details` | `bool \| None` | No | Identity, RE name, loan ref, facts, and relief sought present |
| `pre_july_2026_legacy_filing` | `bool` | No | Default `false`; `true` only if Ombudsman complaint was received prior to July 1, 2026 |

### 2.7 `Extraction`
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `extraction_version` | `int` | Yes | Monotonic integer starting at `1`; incremented on every material `PATCH /extraction` |
| `kfs` | `KFS` | Yes | Extracted KFS data |
| `statement` | `Statement` | Yes | Extracted Statement data |
| `screenshot` | `Screenshot` | Yes | Extracted Screenshot data |
| `grievance_context` | `GrievanceContext` | Yes | Borrower complaint history |
| `user_confirmed` | `bool` | Yes | True once borrower confirms Screen 2 |
| `modified_fields` | `list[str]` | Yes | Dot-paths edited via `PATCH /extraction` |
| `extracted_at` | `str` | Yes | UTC ISO timestamp |
| `warnings` | `list[str]` | Yes | Partial extraction or OCR caveats |

### 2.8 `Finding`
Represents a single deterministic audit finding (rules `R1`–`R7`).

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `finding_id` | `str` | Yes | Unique ID scoped to case (e.g., `fnd_R1`) |
| `case_id` | `str` | Yes | Owning case ID (prevents cross-case approval injection) |
| `analysis_version` | `int` | Yes | Links finding to the exact `Analysis` version |
| `rule_id` | `str` | Yes | `R1` through `R7` |
| `title` | `str` | Yes | Short human-readable title |
| `severity` | `FindingSeverity` | Yes | `HIGH`, `MEDIUM`, `LOW`, `INFO` |
| `consent_status` | `ConsentStatus` | Yes | **`CONFIRMED` \| `NOT_FOUND` \| `DISPUTED` \| `UNKNOWN`** |
| `lifecycle_status` | `FindingLifecycle` | Yes | `ACTIVE` or `SUPERSEDED` (set on re-analysis or material extraction edit) |
| `stale` | `bool` | Yes | Default `false`; `true` when invalidated by newer `extraction_version` / `analysis_version` |
| `amount_impact_inr` | `float \| None` | No | Quantified charge difference if applicable |
| `summary` | `str` | Yes | Objective, non-legal-conclusion explanation |
| `regulatory_basis` | `str \| None` | No | Verified reference key (e.g., `RBI_KFS_2024`) |
| `source_refs` | `list[SourceRef]` | Yes | Supporting provenance |
| `approved` | `bool` | Yes | Derived from latest valid non-stale `Approval` |

### 2.9 `EligibilityDecision` (Deterministic RB-IOS 2026)
Computed **exclusively** by the deterministic Python engine — **never** by Gemini. Exact field names mirror `docs/COMPLAINT_ELIGIBILITY_SPEC.md`.

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `eligibility_status` | `EligibilityStatus` | Yes | `ELIGIBLE` \| `NOT_YET_ELIGIBLE` \| `INELIGIBLE` \| `NEEDS_MORE_INFORMATION` |
| `draft_mode` | `DraftMode` | Yes | `READY_TO_FILE` \| `PRELIMINARY_DRAFT` |
| `reason` | `str` | Yes | Plain-English explanation of the deterministic result |
| `supporting_evidence` | `list[str]` | Yes | Field paths / `SourceRef` IDs supporting the decision |
| `relevant_dates` | `dict[str, str \| int \| None]` | Yes | `evaluation_date`, `initial_grievance_date`, `applicable_wait_days`, `wait_expiry_date`, `re_last_communication_date`, `anchor_date_90d`, `filing_deadline_date`, `days_until_wait_expiry`, `days_until_filing_deadline` |
| `rule_applied` | `str` | Yes | Exact rule ID from `docs/COMPLAINT_ELIGIBILITY_SPEC.md` |

### 2.10 `Analysis`
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `analysis_version` | `int` | Yes | Monotonic integer starting at `1`; incremented on every re-analysis |
| `extraction_version` | `int` | Yes | Exact `Extraction.extraction_version` analyzed |
| `stale` | `bool` | Yes | Default `false`; `true` once a newer `extraction_version` or `analysis_version` exists |
| `apr_convention` | `str` | Yes | Fixed: `"EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10"` |
| `disclosed_apr_pct` | `float \| None` | No | From KFS |
| `apr_effective_pct` | `float \| None` | No | **Primary RBI-compliant APR:** `((1 + r_m)^12 - 1) * 100` |
| `apr_nominal_pct` | `float \| None` | No | **Optional comparison only:** `12 * r_m * 100` (must be labelled "nominal" separately; never substituted for effective APR) |
| `apr_variance_bps` | `int \| None` | No | `(apr_effective_pct - disclosed_apr_pct) * 100` rounded to integer bps |
| `monthly_irr` | `float \| None` | No | Raw solved monthly IRR `r_m` |
| `net_disbursed_inr` | `float \| None` | No | Actual net amount received |
| `total_undisclosed_charges_inr` | `float` | Yes | Sum of identified undisclosed charges (`>= 0`) |
| `cash_flows_inr` | `list[float]` | Yes | Canonical cash-flow vector passed to solver |
| `solver_converged` | `bool` | Yes | True if IRR converged within `1e-10` |
| `solver_iterations` | `int` | Yes | Iteration count |
| `eligibility` | `EligibilityDecision` | Yes | Deterministic RB-IOS 2026 decision |
| `ai_summary` | `str \| None` | No | Grounded narrative returned after `compute_apr` round-trip |
| `analyzed_at` | `str` | Yes | UTC ISO timestamp |

### 2.11 `Approval`
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `approval_id` | `str` | Yes | Unique ID |
| `case_id` | `str` | Yes | Owning case ID |
| `analysis_version` | `int` | Yes | Must match active `Analysis.analysis_version` |
| `stale` | `bool` | Yes | Default `false`; set `true` (`SUPERSEDED`) when extraction/analysis version increments |
| `approved_finding_ids` | `list[str]` | Yes | Non-empty for drafting to pass 403 gate |
| `rejected_finding_ids` | `list[str]` | Yes | Findings explicitly excluded |
| `confirmed_accuracy` | `bool` | Yes | Must be `true` |
| `borrower_name` | `str \| None` | No | Optional display name for letter signature |
| `approved_at` | `str` | Yes | UTC ISO timestamp |

### 2.12 `Draft`
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `draft_id` | `str` | Yes | Unique ID |
| `draft_type` | `DraftType` | Yes | `bank_grievance` or `rbi_ombudsman` |
| `analysis_version` | `int` | Yes | Active `analysis_version` at draft creation |
| `eligibility_status` | `EligibilityStatus` | Yes | Deterministic RB-IOS 2026 eligibility banner |
| `draft_mode` | `DraftMode` | Yes | `READY_TO_FILE` or `PRELIMINARY_DRAFT` |
| `subject` | `str` | Yes | Formal letter/complaint subject |
| `body_markdown` | `str` | Yes | Draft content containing only approved findings |
| `approved_finding_ids` | `list[str]` | Yes | Exact subset of active `Approval.approved_finding_ids` used |
| `evidence_refs` | `list[SourceRef]` | Yes | Exact provenance `SourceRef` records cited in the draft |
| `approval_id` | `str` | Yes | Binding reference to `Approval` |
| `disclaimer` | `str` | Yes | Mandatory non-legal-advice disclaimer |
| `created_at` | `str` | Yes | UTC ISO timestamp |

### 2.13 `AuditEvent` (Append-Only SHA-256 Hash Chain)
Append-only operational trail displayed in the Audit Drawer.

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `event_id` | `str` | Yes | Unique ID |
| `case_id` | `str` | Yes | Owning case |
| `sequence_no` | `int` | Yes | Strictly monotonic per case (`1, 2, 3, ...`) |
| `event_type` | `str` | Yes | e.g., `CASE_CREATED`, `DOC_UPLOADED`, `EXTRACTION_COMPLETED`, `EXTRACTION_EDITED`, `ANALYSIS_COMPLETED`, `APPROVAL_RECORDED`, `APPROVAL_SUPERSEDED`, `DRAFT_BLOCKED_403`, `DRAFT_CREATED` |
| `actor_id` | `str` | Yes | Redacted actor identifier (e.g., `session_hash_prefix`, `engine_v1`, model ID) |
| `actor_type` | `str` | Yes | `borrower`, `system`, `python_engine`, `gemini` |
| `summary` | `str` | Yes | Redacted human-readable event summary |
| `metadata` | `dict` | Yes | Non-PII structured details |
| `prev_hash` | `str` | Yes | `event_hash` of `sequence_no - 1` (`"0" * 64` for genesis event `sequence_no = 1`) |
| `event_hash` | `str` | Yes | `SHA-256(canonical_json(event_fields_without_event_hash) + prev_hash)` |
| `timestamp` | `str` | Yes | UTC ISO timestamp |

**Hash-Chain Verification Rule:** Recompute `event_hash` sequentially from `sequence_no = 1..N` checking `event[i].prev_hash == event[i-1].event_hash`. Any gap or mismatch indicates tampering.  
**Fail-Closed Behavior:** If persisting an `AuditEvent` fails on a state-mutating endpoint (especially `approvals` or `draft`), the operation **MUST fail closed** (abort/return `500 Internal Server Error`) rather than succeeding unlogged.

### 2.14 `CaseSession` (Hashed Server-Side Token Record)
| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `session_id` | `str` | Yes | Unique ID |
| `case_id` | `str` | Yes | Explicitly bound case ID |
| `token_hash` | `str` | Yes | `SHA-256` hex digest of CSPRNG token (`secrets.token_urlsafe(32)`); **raw token never stored** |
| `created_at` | `str` | Yes | UTC ISO timestamp |
| `expires_at` | `str` | Yes | UTC ISO timestamp (default `created_at + 24h`) |
| `revoked_at` | `str \| None` | No | Set upon logout/revocation; non-null immediately rejects with `401` |

### 2.15 `ToolCallTrace`
Records every Gemini function-calling round-trip for transparency and auditing.

| Field | Type | Required | Constraints / Description |
|---|---|---|---|
| `trace_id` | `str` | Yes | Unique ID |
| `call_id` | `str` | Yes | Gemini-assigned function call ID |
| `tool_name` | `str` | Yes | `compute_apr` |
| `status` | `ToolCallStatus` | Yes | `ok`, `validation_failed`, `error`, `timeout` |
| `model_id` | `str` | Yes | Exact configured model ID used |
| `args_json` | `dict` | Yes | Validated arguments emitted by model |
| `result_json` | `dict` | Yes | Authoritative output from Python engine |
| `duration_ms` | `int` | Yes | Engine execution latency |
| `timestamp` | `str` | Yes | UTC ISO timestamp |

---

## 3. Firestore Collection Layout (Production)

```text
cases/{case_id}                              # Case header: title, status, mode, owner_hash, created_at, updated_at
  ├── documents/{document_id}                # Document metadata, sha256, gcs_path (NO raw bytes)
  ├── extractions/{extraction_version}       # Versioned Extraction snapshots (1, 2, ...)
  ├── analyses/{analysis_version}            # Versioned Analysis summaries
  ├── sessions/{session_id}                  # Hashed CaseSession records (SHA-256 token_hash only)
  ├── findings/{finding_id}                  # R1–R7 Finding records with consent_status
  ├── approvals/{approval_id}                # Explicit borrower Approval records
  ├── drafts/{draft_id}                      # Generated Draft documents
  ├── audit_events/{event_id}                # Append-only AuditEvent timeline
  └── tool_call_traces/{trace_id}            # Genuine compute_apr ToolCallTrace logs
```

- **TTL / Retention:** Cases include an `expires_at` timestamp (default 30 days in production, 24 hours for `case_sample_*`) compatible with Firestore TTL policies.

---

## 4. Private GCS Object Path Convention

```text
gs://{GCS_BUCKET}/cases/{case_id}/documents/{document_id}/{sanitized_filename}
```

- **Bucket Policy:** Uniform bucket-level access, public access prevention **enforced**, encryption at rest (Google-managed or CMEK).
- **Access Pattern:** Backend service account writes objects; read previews (if needed by UI) use **short-lived V4 signed URLs** (TTL `<= 5 minutes`) issued only after passing case-ownership auth checks.
- **Never** trust client-supplied filenames for object paths; use UUID/ULID `document_id` and strip path separators / special characters.
