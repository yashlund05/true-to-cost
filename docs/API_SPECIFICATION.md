# True-To-Cost — API Specification (FROZEN)

> **Status:** **FROZEN** — Stage A Contract (2026-12-18)  
> **Base Path:** `/api`  
> **Content-Type:** `application/json` (except `POST /api/cases/{id}/documents` which uses `multipart/form-data`)  
> **Owner:** AGENT-02 (System Architecture)  
> **Rule:** Frontend and backend MUST conform exactly to these 10 endpoints. Any modification requires the Contract-Change Procedure in Section 5.

---

## 1. Cross-Cutting Conventions

### 1.1 Authentication & Case Ownership
**An unguessable `case_id` is NOT authentication.** Every case uses explicit token-based ownership binding:
- When a client creates a case (`POST /api/cases` or `POST /api/sample`), the backend generates a CSPRNG token via **`secrets.token_urlsafe(32)`** (256 bits of entropy).
- **Server-side hashed storage only:** Store only `token_hash = SHA-256(raw_token)` on the case's session record in Firestore/store (with `created_at`, `expires_at` = 24h TTL, and `revoked_at` = `null`). The raw token is **never** persisted server-side.
- The raw token is returned once to the caller via `HttpOnly; SameSite=Lax; Secure` (in prod) cookie `ttc_session` (or `X-Case-Session` header for CLI/test clients).
- Every `/api/cases/{id}*` endpoint verifies:
  1. Token is present, hashes to an active stored session, is not expired, and has `revoked_at == null` → else **`401 Unauthorized`**.
  2. Authenticated session is explicitly bound to target `case_id` → else **`403 Forbidden`**.
- **Revocation:** Marking `revoked_at` immediately invalidates the session on the next request (`401`).
- `POST /api/cases`, `POST /api/sample`, and `GET /api/health` do not require a prior session.

### 1.2 Standard Error Envelope
All non-2xx responses use a consistent JSON body:

```json
{
  "error": {
    "code": "APPROVAL_REQUIRED",
    "message": "At least one finding must be approved before generating a draft.",
    "details": {},
    "request_id": "req_01J..."
  }
}
```

### 1.3 Mode & Disclaimer Metadata
- Case-returning endpoints include `"mode": "live" | "demo_fallback"` so the UI can badge fallback data unambiguously (ADR-008).
- Draft responses include the mandatory legal disclaimer verbatim:
  > *"This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome."*

### 1.4 Common HTTP Status Codes
| Status | Meaning |
|---|---|
| `200 OK` | Request succeeded |
| `201 Created` | Resource created (`cases`, `documents`, `draft`, `sample`) |
| `400 Bad Request` | Malformed request or invalid state transition (e.g., analyzing before extraction) |
| `401 Unauthorized` | Missing, malformed, or expired session credential |
| `403 Forbidden` | IDOR / wrong case owner, **OR** approval gate blocked on `POST /api/cases/{id}/draft` |
| `404 Not Found` | Unknown `case_id` (returned only after auth check where safe to avoid enumeration) |
| `409 Conflict` | Concurrent state conflict (e.g., stale `extraction_version`) |
| `413 Payload Too Large` | File exceeds `MAX_UPLOAD_MB` (default `10 MB`) or total case quota exceeded |
| `415 Unsupported Media Type` | Disallowed extension, `Content-Type`, or magic-byte signature mismatch |
| `422 Unprocessable Entity` | Pydantic schema validation failure |
| `429 Too Many Requests` | Rate limit exceeded (`Retry-After` header included) |
| `500 Internal Server Error` | Unexpected server error (sanitized, no stack trace) |
| `502 Bad Gateway` / `504 Gateway Timeout` | Upstream Gemini/storage failure or timeout |

---

## 2. Frozen Endpoint Summary (10 Endpoints)

| # | Method | Path | Auth Required | Purpose |
|---|---|---|---|---|
| 1 | `POST` | `/api/cases` | No | Create a new empty loan-audit case and bind session |
| 2 | `POST` | `/api/cases/{id}/documents` | Yes (Owner) | Upload KFS, statement, and/or app screenshot files |
| 3 | `POST` | `/api/cases/{id}/extract` | Yes (Owner) | Run parallel multimodal Gemini extraction |
| 4 | `PATCH` | `/api/cases/{id}/extraction` | Yes (Owner) | Save borrower-reviewed/corrected extraction fields |
| 5 | `POST` | `/api/cases/{id}/analyze` | Yes (Owner) | Run deterministic engine + `compute_apr` tool round-trip |
| 6 | `POST` | `/api/cases/{id}/approvals` | Yes (Owner) | Record explicit per-finding borrower approval |
| 7 | `POST` | `/api/cases/{id}/draft` | Yes (Owner + Approved) | Generate bank grievance / RB-IOS draft (**403 gate**) |
| 8 | `GET` | `/api/cases/{id}` | Yes (Owner) | Fetch full case state, audit events, and tool traces |
| 9 | `POST` | `/api/sample` | No | Load synthetic Case A demo case (explicitly badged) |
| 10 | `GET` | `/api/health` | No | Liveness/readiness probe for Cloud Run |

---

## 3. Detailed Endpoint Contracts

### 3.1 `POST /api/cases`
Create a new audit case.

- **Request Body** (optional JSON):
```json
{
  "title": "Personal Loan Audit — Example",
  "borrower_note": "Optional user note (max 500 chars)"
}
```
- **Response `201 Created`**:
```json
{
  "case_id": "case_01J...",
  "status": "CREATED",
  "mode": "live",
  "created_at": "2026-12-19T03:30:00Z",
  "session_token": "<opaque-csprng-token-if-header-mode>",
  "expires_at": "2026-12-20T03:30:00Z"
}
```
*(Sets `Set-Cookie: ttc_session=...; HttpOnly; SameSite=Lax; Secure` in production.)*
- **Errors:** `422`, `429`, `500`.

---

### 3.2 `POST /api/cases/{id}/documents`
Upload one or more loan documents (`multipart/form-data`).

- **Allowed `doc_type` values:** `kfs`, `statement`, `screenshot`.
- **Allowed MIME / Magic Bytes:**
  - `application/pdf` (`%PDF-`)
  - `image/png` (`89 50 4E 47`)
  - `image/jpeg` (`FF D8 FF`)
- **Size Limit:** `MAX_UPLOAD_MB` (default `10 MB` per file, max 5 files per request).
- **Form Fields:**
  - `file`: Binary file (repeatable or paired with `doc_types`)
  - `doc_type`: `kfs` | `statement` | `screenshot`
- **Response `201 Created`**:
```json
{
  "case_id": "case_01J...",
  "status": "DOCUMENTS_UPLOADED",
  "documents": [
    {
      "document_id": "doc_01J...",
      "doc_type": "kfs",
      "original_filename": "kfs_sanitized.pdf",
      "content_type": "application/pdf",
      "size_bytes": 184320,
      "sha256": "a1b2c3...",
      "storage_backend": "gcs",
      "uploaded_at": "2026-12-19T03:31:00Z"
    }
  ]
}
```
- **Errors:** `401`, `403` (IDOR), `404`, `413` (size limit exceeded), `415` (bad MIME or magic-byte mismatch), `422`, `429`, `500`.

---

### 3.3 `POST /api/cases/{id}/extract`
Trigger parallel multimodal extraction across uploaded documents.

- **Request Body** (optional):
```json
{
  "document_ids": ["doc_01J..."],
  "force_reextract": false
}
```
- **Response `200 OK`**:
```json
{
  "case_id": "case_01J...",
  "status": "EXTRACTED",
  "mode": "live",
  "extraction": { "...": "See DATA_MODEL.md Extraction schema" },
  "warnings": [],
  "elapsed_ms": 4820
}
```
- **Errors:** `400` (no documents uploaded), `401`, `403` (IDOR), `404`, `429`, `502`, `504`.

---

### 3.4 `PATCH /api/cases/{id}/extraction`
Save borrower-edited or confirmed extraction fields before analysis.

> **VERSIONING & STALE INVALIDATION:** Any material edit increments `extraction_version` monotonically (`N -> N+1`). If a prior `Analysis` or `Approval` existed against the older `extraction_version`, dependent findings and approvals are marked **`SUPERSEDED` / `stale: true`** and the case returns to `EXTRACTION_VERIFIED` until re-analyzed and re-approved.

- **Request Body**:
```json
{
  "expected_extraction_version": 1,
  "kfs": { "...": "partial or full KFS fields" },
  "statement": { "...": "partial or full Statement fields" },
  "screenshot": { "...": "partial or full Screenshot fields" },
  "grievance_context": {
    "approached_re_first": true,
    "initial_grievance_date": "2026-10-01",
    "applicable_timeline_source": "DEFAULT_30D",
    "applicable_wait_days": 30,
    "re_response_status": "REPLY_RECEIVED",
    "re_last_communication_date": "2026-10-20",
    "borrower_satisfied": false
  },
  "user_confirmed": true
}
```
- **Response `200 OK`**:
```json
{
  "case_id": "case_01J...",
  "status": "EXTRACTION_VERIFIED",
  "extraction_version": 2,
  "invalidated_analysis_version": 1,
  "invalidated_approvals": ["appr_01J..."],
  "extraction": { "...": "updated Extraction with extraction_version = 2" },
  "modified_fields": ["kfs.disclosed_apr_pct", "grievance_context.initial_grievance_date"]
}
```
- **Errors:** `400`, `401`, `403` (IDOR), `404`, `409` (`expected_extraction_version` mismatch), `422`.

---

### 3.5 `POST /api/cases/{id}/analyze`
Execute deterministic Python financial engine (R1–R7, primary RBI-compliant **effective APR** `((1 + r_m)^12 - 1) * 100` with `tol=1e-10`; optional `apr_nominal_pct = 12 * r_m * 100` labelled nominal separately; deterministic RB-IOS 2026 eligibility check) and the genuine Gemini `compute_apr` function-calling round-trip.

Re-running analysis increments `analysis_version` (`M -> M+1`) and marks all findings and approvals from prior `analysis_version` as **`SUPERSEDED` / `stale: true`**.

- **Request Body** (optional):
```json
{
  "include_ai_summary": true
}
```
- **Response `200 OK`**:
```json
{
  "case_id": "case_01J...",
  "status": "ANALYZED",
  "mode": "live",
  "analysis_version": 1,
  "analysis": {
    "apr_convention": "EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10",
    "disclosed_apr_effective_pct": 15.89,
    "disclosed_apr_nominal_pct": 14.84,
    "apr_effective_pct": 20.53,
    "apr_nominal_pct": 18.82,
    "eligibility": {
      "eligibility_status": "ELIGIBLE",
      "draft_mode": "READY_TO_FILE",
      "reason": "RE issued final reply and borrower is dissatisfied; 90-day filing window remains open.",
      "supporting_evidence": ["grievance_context.re_last_communication_date", "grievance_context.borrower_satisfied"],
      "relevant_dates": {
        "evaluation_date": "2026-12-18",
        "initial_grievance_date": "2026-10-01",
        "applicable_wait_days": 30,
        "wait_expiry_date": "2026-10-31",
        "re_last_communication_date": "2026-10-20",
        "anchor_date_90d": "2026-10-31",
        "filing_deadline_date": "2027-01-29",
        "days_until_wait_expiry": 0,
        "days_until_filing_deadline": 42
      },
      "rule_applied": "RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY"
    }
  },
  "findings": [ { "...": "R1–R7 Finding objects" } ],
  "tool_call_traces": [ { "...": "compute_apr ToolCallTrace" } ]
}
```
*(Allowed `eligibility.eligibility_status`: `ELIGIBLE` | `NOT_YET_ELIGIBLE` | `INELIGIBLE` | `NEEDS_MORE_INFORMATION`; allowed `draft_mode`: `READY_TO_FILE` | `PRELIMINARY_DRAFT` — computed deterministically in Python, never by Gemini.)*
- **Errors:** `400` (missing extraction), `401`, `403` (IDOR), `404`, `429`, `502`, `504`.

---

### 3.6 `POST /api/cases/{id}/approvals`
Record explicit borrower approval (or rejection) of individual findings. Required before calling `POST /api/cases/{id}/draft`.

- **Request Body**:
```json
{
  "approved_finding_ids": ["fnd_R1", "fnd_R2", "fnd_R3"],
  "rejected_finding_ids": [],
  "confirmed_accuracy": true,
  "borrower_name": "Optional Display Name"
}
```
- **Response `200 OK`**:
```json
{
  "case_id": "case_01J...",
  "status": "APPROVED",
  "approval": {
    "approval_id": "appr_01J...",
    "analysis_version": 1,
    "approved_finding_ids": ["fnd_R1", "fnd_R2", "fnd_R3"],
    "rejected_finding_ids": [],
    "confirmed_accuracy": true,
    "approved_at": "2026-12-19T03:40:00Z"
  }
}
```
- **Errors:** `400` (no analysis exists, or unknown `finding_id`, or `confirmed_accuracy` is false), `401`, `403` (IDOR), `404`, `422`.

---

### 3.7 `POST /api/cases/{id}/draft`
Generate a bank grievance letter or RB-IOS 2026 complaint draft using **only** approved findings and verified case data.

> **HARD SERVICE-LAYER APPROVAL GATE (ADR-007):**  
> The backend service layer **MUST** reject with **`403 Forbidden`** (`error.code = "APPROVAL_REQUIRED"`) under ALL of the following conditions:
> **(a)** Zero approved findings exist (`approved_finding_ids` empty or `confirmed_accuracy != true`).  
> **(b)** Any requested `finding_id` belongs to another case (cross-case injection / IDOR).  
> **(c)** Any requested `finding_id` is **rejected** or **`SUPERSEDED` (`stale: true`)**.  
> **(d)** The latest approval belongs to an earlier **`analysis_version`** (stale approval after re-analysis or extraction edit).  
> **(e)** The request attempts to include any **unapproved** finding.

- **Request Body**:
```json
{
  "draft_type": "bank_grievance",
  "finding_ids": ["fnd_R1", "fnd_R2", "fnd_R3"],
  "tone": "formal_borrower"
}
```
*(Allowed `draft_type`: `bank_grievance` | `rbi_ombudsman`.)*
- **Response `201 Created`**:
```json
{
  "case_id": "case_01J...",
  "status": "DRAFTED",
  "mode": "live",
  "draft": {
    "draft_id": "drft_01J...",
    "draft_type": "bank_grievance",
    "analysis_version": 1,
    "eligibility_status": "ELIGIBLE",
    "draft_mode": "READY_TO_FILE",
    "subject": "Request for Clarification and Refund of Undisclosed Loan Charges",
    "body_markdown": "...",
    "approved_finding_ids": ["fnd_R1", "fnd_R2", "fnd_R3"],
    "evidence_refs": [ { "document_id": "doc_01J...", "doc_type": "kfs", "page": 1 } ],
    "approval_id": "appr_01J...",
    "disclaimer": "This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.",
    "created_at": "2026-12-19T03:42:00Z"
  }
}
```
- **Errors:** `400`, `401`, `403` (**`APPROVAL_REQUIRED`** or IDOR), `404`, `422`, `429`, `502`, `504`.

---

### 3.8 `GET /api/cases/{id}`
Retrieve the full state of a case including documents, extraction, analysis, findings, approval, drafts, audit events, and tool call traces.

- **Response `200 OK`**:
```json
{
  "case_id": "case_01J...",
  "title": "Personal Loan Audit",
  "status": "ANALYZED",
  "mode": "live",
  "created_at": "2026-12-19T03:30:00Z",
  "updated_at": "2026-12-19T03:38:00Z",
  "documents": [],
  "extraction": {},
  "analysis": {},
  "findings": [],
  "approval": null,
  "drafts": [],
  "audit_events": [],
  "tool_call_traces": []
}
```
- **Errors:** `401`, `403` (IDOR), `404`.

---

### 3.9 `POST /api/sample`
Provision a pre-seeded synthetic **Case A** demo case (`SYNTHETIC — FOR DEMO`) using `data/synthetic/*` and bind a fresh session cookie.

- **Request Body** (optional):
```json
{
  "case_key": "case_a"
}
```
- **Response `201 Created`**:
```json
{
  "case_id": "case_sample_01J...",
  "status": "EXTRACTED",
  "mode": "demo_fallback",
  "synthetic_badge": "SYNTHETIC — FOR DEMO",
  "case_key": "case_a",
  "expires_at": "2026-12-20T03:30:00Z"
}
```
- **Errors:** `403` (if `DEMO_FALLBACK_ENABLED=false` in strict production), `404` (unknown `case_key`), `429`, `500`.

---

### 3.10 `GET /api/health`
Health and readiness endpoint for Cloud Run probes. **Never** exposes secrets, API keys, or internal host details.

- **Response `200 OK`**:
```json
{
  "status": "ok",
  "version": "0.1.0",
  "app_env": "production",
  "storage_mode": "firestore_gcs",
  "gemini_configured": true,
  "demo_fallback_enabled": false,
  "timestamp": "2026-12-19T03:30:00Z"
}
```

---

## 4. State Transition Matrix

```text
CREATED
  └─[POST /documents]──► DOCUMENTS_UPLOADED
                           └─[POST /extract]──► EXTRACTED
                                                  ├─[PATCH /extraction]──► EXTRACTION_VERIFIED
                                                  └─[POST /analyze]──────► ANALYZED
EXTRACTION_VERIFIED
  └─[POST /analyze]──────────────────────────────► ANALYZED
ANALYZED
  └─[POST /approvals]────────────────────────────► APPROVED
APPROVED
  └─[POST /draft]────────────────────────────────► DRAFTED
```
- Calling `POST /draft` in any state prior to `APPROVED` (or after a new `ANALYZED` revision invalidates an older approval) **MUST** fail with `403 Forbidden` (`APPROVAL_REQUIRED`).

---

## 5. Contract-Change Procedure
Because this specification is **FROZEN** at the end of Stage A:
1. Any agent proposing a change must post a `[CONTRACT-CHANGE]` message on the swarm board (or open a change proposal in `docs/DECISION_LOG.md`) stating: endpoint, exact diff, reason, and impact on backend/frontend/tests.
2. No breaking field rename or removal may be implemented until both backend and frontend owners acknowledge the change.
3. Update `docs/API_SPECIFICATION.md` and `docs/DATA_MODEL.md` first, then update Pydantic schemas and TypeScript interfaces in the same integration commit.
