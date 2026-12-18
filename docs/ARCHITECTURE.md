# True-To-Cost — System Architecture

> **Core Principle:** *Gemini reads. Code calculates. You approve.*  
> **Document Status:** Stage A Frozen Specification (2026-12-18)  
> **Owner:** AGENT-02 (System Architecture)  
> **Related ADRs:** ADR-004 (Revised: Effective APR Convention), ADR-005 (Single Cloud Run Deployable), ADR-006 (Configurable Gemini Model IDs), ADR-007 (Backend 403 Approval Gate), ADR-008 (Dev Fallback Separation), ADR-009 (Frozen `AppConfig` owned by AGENT-06), ADR-010 (Contract-Freeze Checkpoint), ADR-011 (Separate Release Gates)

---

## 1. Architectural Overview

**True-To-Cost** is a single-deployable web application that audits retail loan agreements (Key Fact Statements, bank statements, and loan app marketing screenshots) against RBI KFS disclosure guidelines and Reserve Bank Integrated Ombudsman Scheme (RB-IOS) maintainability rules.

### 1.1 High-Level Design Principles
1. **Strict Separation of Responsibilities**
   - **Gemini API (Multimodal LLM)** performs *reading* (unstructured-to-structured extraction with source provenance) and *drafting* (formal borrower correspondence grounded strictly in approved findings).
   - **Deterministic Python Financial Engine** performs *every* calculation (`compute_apr`, fee reconciliation, variance checks, R1–R7 rule evaluation, and RB-IOS eligibility dating). The LLM is **never** permitted to compute or override APR, fees, or eligibility dates.
   - **Human Borrower** provides explicit per-finding approval via backend-enforced `POST /api/cases/{id}/approvals`. Draft generation is blocked with HTTP `403 Forbidden` unless at least one finding is approved and the borrower explicitly confirms the approval gate.
2. **Single Deployable Service**
   - One Cloud Run container runs **FastAPI** (Python) serving both `/api/*` REST endpoints and the compiled static **React / Vite / Tailwind CSS / shadcn/ui** SPA from `frontend/dist/`.
   - Eliminates cross-origin complexity in production and keeps cold starts, deployment pipelines, and IAM boundaries minimal.
3. **Production vs. Development Fallback Separation**
   - Production uses Google Cloud **Firestore**, **private GCS**, **Secret Manager**, and **Cloud Logging**.
   - Local development and offline demos support an explicit, feature-flagged in-memory / local-disk fallback (`STORAGE_MODE=local`, `DEMO_FALLBACK_ENABLED=true`) that **must** surface a visible UI banner and response header/field badge so demo/fallback mode is never mistaken for live persistence or live Gemini extraction.

---

## 2. Technology Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | React, Vite, TypeScript, Tailwind CSS, shadcn/ui | 4-screen borrower journey (Upload, Reading, Findings, Approve & Draft) + Audit Drawer |
| **Backend API** | FastAPI (Python 3.12+ container target; 3.14 local), Uvicorn, Pydantic v2 | Request validation, auth/session enforcement, upload hygiene, orchestration, static SPA serving |
| **AI / Multimodal** | Google Gemini API (`google-genai` SDK) | Parallel extraction (KFS, Statement, Screenshot), genuine `compute_apr` function-calling round-trip, grounded complaint drafting |
| **Financial Engine** | Pure Python deterministic modules | Monthly IRR solver (`tol=1e-10`; primary **effective APR** `((1+r_m)^12 - 1)*100`, optional `12*r_m*100` labelled nominal separately), net disbursal reconciliation, R1–R7 rules engine, RB-IOS 2026 evaluator |
| **Metadata Store** | Google Cloud Firestore (Native mode) | Case records, `extraction_version` snapshots, findings, approvals, drafts, audit events, tool call traces |
| **Object Store** | Google Cloud Storage (private bucket, uniform access) | Uploaded PDFs/images and optional rendered artifacts; short-lived V4 signed URLs only |
| **Secrets** | Google Cloud Secret Manager | `GEMINI_API_KEY`, `SESSION_SECRET` injected at Cloud Run runtime |
| **Observability** | Google Cloud Logging (structured JSON) | Request correlation IDs, latency, tool-call status, redacted operational logs |
| **Deployment** | Google Cloud Run (`min-instances=1`, `cpu=2`, `mem=1Gi`, `timeout=120s`) | Single multi-stage Docker container running as non-root user on `$PORT` (default `8080`) |

---

## 3. Component Architecture

```mermaid
flowchart TB
    subgraph Client["Browser (React + Vite + Tailwind + shadcn/ui)"]
        UI1["Screen 1: Upload"]
        UI2["Screen 2: Reading & Verify"]
        UI3["Screen 3: Findings & APR"]
        UI4["Screen 4: Approve & Draft"]
        Drawer["Audit & Tool-Call Drawer"]
    end

    subgraph CloudRun["Cloud Run — Single Container (FastAPI, non-root, :8080)"]
        SPA["Static File Router\n(serves frontend/dist)"]
        API["FastAPI REST Layer\n(/api/* + Auth + Rate Limit)"]
        UploadVal["Upload Validator\n(size, MIME, magic bytes, SHA-256)"]
        Orch["Case Orchestrator\n(extraction, analysis, approval gate)"]
        Engine["Deterministic Python Engine\n• compute_apr (effective (1+r_m)^12-1, tol=1e-10)\n• R1–R7 rules\n• RB-IOS 2026 eligibility"]
        Redact["Log Redaction Middleware\n(structured JSON, PII stripped)"]
    end

    subgraph GCP["Google Cloud Platform (Production)"]
        Gemini["Gemini API\n(configurable model IDs in config.py)"]
        FS[("Firestore\nCases, Findings, Approvals,\nDrafts, AuditEvents, ToolCallTraces")]
        GCS[("Private GCS Bucket\nEncrypted uploaded docs\n(V4 signed URLs)")]
        SM["Secret Manager\nGEMINI_API_KEY, SESSION_SECRET"]
        Logs["Cloud Logging"]
    end

    subgraph DevFallback["Local Dev / Offline Fallback (Explicitly Badged)"]
        Mem[("In-Memory / Local Store\nSTORAGE_MODE=local")]
        Sample[("data/synthetic/*\nDEMO_FALLBACK_ENABLED=true")]
    end

    Client <-->|"HTTPS / Same-Origin JSON + Cookie"| API
    Client -->|"Static Assets"| SPA
    API --> UploadVal
    API --> Orch
    API --> Redact --> Logs
    Orch --> Engine
    Orch <-->|"Multimodal Extraction, Tool Round-Trip, Drafting"| Gemini
    UploadVal --> GCS
    Orch <--> FS
    SM -.->|"Runtime Env Injection"| CloudRun

    API -.->|"Dev Only (Badged)"| Mem
    Orch -.->|"Fallback Only (Badged)"| Sample
```

### 3.1 Key Backend Module Boundaries (Target for Stage B)

| Module Path (Stage B) | Responsibility | Must NOT Do |
|---|---|---|
| `backend/app/config.py` | **AGENT-06 (`backend-api`, ADR-009):** Frozen `AppConfig` interface — env parsing, configurable Gemini model IDs, limits, feature flags, consumed by all agents | Hardcode secrets or unconfigurable model strings |
| `backend/app/security.py` | CSPRNG session tokens (`secrets.token_urlsafe(32)`), SHA-256 hashed server-side storage, expiry/revocation, case-ownership checks, CSRF/origin checks, rate limiter | Treat unguessable `case_id` as auth or trust client-supplied `user_id` |
| `backend/app/storage/` | Abstract repository interface with `firestore_gcs.py` (prod) and `local_memory.py` (dev) | Mix dev fallback silently into prod paths |
| `backend/app/validation.py` | Magic-byte inspection, MIME allowlist, size limit (`MAX_UPLOAD_MB`), filename sanitization | Execute or inline-render untrusted uploads |
| `backend/app/finance/` | Fixed APR IRR solver (`apr_effective_pct = ((1 + r_m)^12 - 1) * 100`, `tol=1e-10`; optional `apr_nominal_pct = 12 * r_m * 100` labelled nominal separately), charge reconciliation, R1–R7 evaluator, deterministic RB-IOS 2026 eligibility | Call Gemini or substitute nominal APR for effective APR |
| `backend/app/ai/` | Prompt loader (`backend/app/prompts/*.md`), Gemini client wrapper, `compute_apr` tool round-trip handler | Persist unvalidated model JSON or override Python engine outputs |
| `backend/app/audit.py` | Append-only hash-chained `AuditEvent` (`sequence_no`, `prev_hash`, `event_hash`) and `ToolCallTrace` writers + log redaction helper (fail-closed on audit write failure) | Silently swallow audit write errors or log raw PII/tokens/account numbers |
| `backend/app/main.py` | FastAPI app factory, 10 frozen `/api/*` routes, error handlers, static SPA mount | Leak stack traces or internal errors to clients |

---

## 4. Core Sequence Diagrams

### 4.1 End-to-End Case Flow (Upload → Extract → Analyze → Approve → Draft)

```mermaid
sequenceDiagram
    actor B as Borrower
    participant FE as React SPA
    participant API as FastAPI (Cloud Run)
    participant GCS as Private GCS
    participant FS as Firestore
    participant G as Gemini API
    participant PY as Python Financial Engine

    B->>FE: Start audit / upload docs
    FE->>API: POST /api/cases
    API->>FS: Create case + owner session binding
    API-->>FE: 201 Created {case_id, session}

    FE->>API: POST /api/cases/{id}/documents (multipart)
    API->>API: Validate size (413), MIME & magic bytes (415)
    API->>GCS: Put encrypted object (private path)
    API->>FS: Record document metadata + AuditEvent
    API-->>FE: 201 Created {documents[]}

    FE->>API: POST /api/cases/{id}/extract
    par Parallel multimodal extraction
        API->>G: KFS PDF/Image + kfs_extraction.md
        API->>G: Statement PDF + statement_extraction.md
        API->>G: Screenshot + screenshot_extraction.md
    end
    G-->>API: Structured JSON + SourceRefs
    API->>FS: Save Extraction (extraction_version 1) + AuditEvent
    API-->>FE: 200 OK {extraction, warnings, mode}

    B->>FE: Review / edit extracted fields
    FE->>API: PATCH /api/cases/{id}/extraction
    API->>FS: Save Extraction (extraction_version N+1) + AuditEvent
    API-->>FE: 200 OK {extraction}

    FE->>API: POST /api/cases/{id}/analyze
    API->>PY: Evaluate R1–R7, hidden charges, RB-IOS eligibility
    API->>G: Trigger compute_apr function-calling round-trip
    G-->>API: function_call: compute_apr(args)
    API->>PY: Execute compute_apr (effective APR (1+r_m)^12-1, tol=1e-10)
    PY-->>API: {apr_effective_pct, apr_nominal_pct, monthly_irr, iterations, converged}
    API->>G: function_response: compute_apr(result)
    G-->>API: Grounded narrative summary (no math override)
    API->>FS: Save Analysis + Findings + ToolCallTrace + AuditEvent
    API-->>FE: 200 OK {analysis, findings, tool_call_traces}

    Note over FE,API: Approval Gate (ADR-007)
    FE->>API: POST /api/cases/{id}/draft (before approval)
    API-->>FE: 403 Forbidden {error: APPROVAL_REQUIRED}

    B->>FE: Explicitly approve findings & confirm
    FE->>API: POST /api/cases/{id}/approvals
    API->>FS: Record Approval + AuditEvent
    API-->>FE: 200 OK {approval, approved_finding_ids}

    FE->>API: POST /api/cases/{id}/draft
    API->>API: Verify approval exists & matches requested findings
    API->>G: Grounded draft prompt (approved findings only)
    G-->>API: Bank grievance / RB-IOS draft + disclaimer
    API->>FS: Save Draft + AuditEvent
    API-->>FE: 201 Created {draft}
```

### 4.2 Genuine `compute_apr` Function-Calling Round-Trip

The application **never** fakes a tool call or asks the model to perform IRR arithmetic directly. Every analysis executes a real Gemini function-calling cycle:

```mermaid
sequenceDiagram
    participant Orch as Backend Orchestrator
    participant G as Gemini API
    participant Val as Schema Validator
    participant PY as Python compute_apr Engine
    participant Trace as ToolCallTrace Store

    Orch->>G: Send sanitized cash-flow facts + FunctionDeclaration("compute_apr")
    G-->>Orch: Response with function_call {id, name: "compute_apr", args}
    Orch->>Val: Validate args against Pydantic schema (types, bounds, finite floats)
    alt Invalid args or unexpected function name
        Val-->>Orch: ValidationError
        Orch->>Trace: Log ToolCallTrace(status="validation_failed")
        Orch->>PY: Execute canonical cash flows from verified Extraction
    else Valid args
        Orch->>PY: Execute compute_apr(net_disbursed, cash_flows, tol=1e-10)
        PY-->>Orch: {monthly_irr, apr_effective_pct, apr_nominal_pct, iterations, converged}
        Orch->>Trace: Log ToolCallTrace(call_id, request, response, duration_ms, status="ok")
    end
    Orch->>G: Send function_response {id, name: "compute_apr", response: authoritative_result}
    G-->>Orch: Final concise explanation citing exact returned APR
    Orch->>Orch: Assert model output does not contradict authoritative_result
```

---

## 5. Production vs. Development Fallback Separation

| Concern | Production (`APP_ENV=production`) | Local Dev / Offline Demo (`APP_ENV=development`) |
|---|---|---|
| **Metadata Persistence** | Cloud Firestore Native mode (`FIRESTORE_DATABASE`) | In-memory store with optional local JSON dump (`STORAGE_MODE=local`) |
| **Document Storage** | Private GCS bucket (`GCS_BUCKET`), uniform access | Ephemeral local temp directory per case |
| **Secrets** | Cloud Secret Manager injected via Cloud Run | Local `.env` (never committed; `.env.example` holds placeholders) |
| **Gemini API** | Live Gemini API using `GEMINI_MODEL_EXTRACTION` & `GEMINI_MODEL_DRAFTING` | Live Gemini API when `GEMINI_API_KEY` set; deterministic fixture fallback only when `DEMO_FALLBACK_ENABLED=true` |
| **Fallback Visibility** | Fallback disabled by default (`DEMO_FALLBACK_ENABLED=false`) | Every response includes `"mode": "live" \| "demo_fallback"` and UI displays a persistent badge when not `live` |
| **Logging** | Structured JSON to Cloud Logging (PII redacted) | Structured JSON to stdout (PII redacted) |
| **CORS** | Strict allowlist (`CORS_ORIGINS`); same-origin in single-container prod | Explicit localhost dev origins only (e.g., `http://localhost:5173`) |

---

## 6. Reliability & Non-Functional Architecture

- **Latency Targets:**
  - `GET /api/health`: `< 100 ms`
  - `POST /api/cases/{id}/extract`: Parallelized across KFS, Statement, and Screenshot calls with per-call timeout (`45 s`) and single bounded retry on transient `429/503`.
  - `POST /api/cases/{id}/analyze`: Deterministic engine `< 50 ms`; full Gemini round-trip target `< 12 s`.
- **Stateless Compute:** All session state is backed by opaque CSPRNG tokens (`secrets.token_urlsafe(32)`) verified against server-side `SHA-256` `token_hash` records in Firestore (`CaseSession`) via constant-time `hmac.compare_digest`, enabling safe horizontal scaling on Cloud Run.
- **Graceful Degradation:** If one document in a multi-document upload fails OCR/extraction, the API returns partial results with explicit per-document `warnings[]` rather than crashing the case.
- **Single-Source-of-Truth API:** All frontend and backend integrations must strictly follow [API_SPECIFICATION.md](file:///C:/Users/ARYAN%20-%20AYUSH/OneDrive/Desktop/loan/docs/API_SPECIFICATION.md) and [DATA_MODEL.md](file:///C:/Users/ARYAN%20-%20AYUSH/OneDrive/Desktop/loan/docs/DATA_MODEL.md).
