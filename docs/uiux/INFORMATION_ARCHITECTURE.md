# True-To-Cost — Information Architecture

> **Mantra:** *Gemini reads. Code calculates. You approve.*

---

## 1. Global Application Shell

Every view shares a restrained, persistent shell:

1. **Top Navigation Bar (`56px` height):**
   - Brand mark + title (`True-To-Cost`) + compact subtitle (`Gemini reads. Code calculates. You approve.`)
   - Live **Mode / Storage Badge** (driven strictly by `/api/health` and active case `mode` — `DEMO FALLBACK` when active, `LIVE` otherwise)
   - Active Case ID chip (masked/truncated) + **"New Case"** reset trigger
   - **Audit Trail** button opening the right-hand Audit Drawer (shows event count & chain integrity dot)
2. **4-Step Horizontal Stepper Bar (shown when a case is active):**
   - `1. Upload` → `2. Reading & Review` → `3. Findings & Maths` → `4. Approve & Draft`
   - Reflects real backend `CaseStatus` progression (`CREATED` → `DOCUMENTS_UPLOADED` → `EXTRACTED`/`EXTRACTION_VERIFIED` → `ANALYZED` → `APPROVED` → `DRAFTED`).
   - Steps with stale analysis show an amber indicatordot.
3. **Primary Workspace (`<main>`):** Full-width structured view within `max-w-7xl`.
4. **Persistent Legal Disclaimer Footer:**
   - Verbatim mandatory notice on every screen:
     *"This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome."*

---

## 2. Screen & Drawer Hierarchy

| View | Purpose | Backing Endpoints |
|---|---|---|
| **Step 1: Welcome / Upload** | Create a new case, upload 3 document types (KFS, Bank Statement, App Screenshot) with client + server validation, or load synthetic Case A. | `GET /api/health`, `POST /api/cases`, `POST /api/cases/{id}/documents`, `POST /api/sample` |
| **Step 2: Reading & Editable Extraction** | Trigger Gemini extraction, inspect per-document extracted fields with confidence & `SourceRef`, edit/confirm fields (versioned optimistic concurrency), trigger deterministic analysis. | `POST /api/cases/{id}/extract`, `PATCH /api/cases/{id}/extraction`, `POST /api/cases/{id}/analyze` |
| **Step 3: Findings & Cash-Flow Proof** | Compare **Effective APR** vs Disclosed Effective APR (+ pp/bps gap), view separately labelled **nominal** APR, inspect R1–R7 findings with consent status, view monthly cash-flow table & IRR equation. | `GET /api/cases/{id}`, `POST /api/cases/{id}/analyze` |
| **Step 4: Approve, Draft & Eligibility** | Per-finding approve/reject controls, mandatory accuracy checkbox, HTTP 403-enforced drafting gate, Bank Grievance Letter preview/copy/download, 15-field `GrievanceContext` form for RB-IOS 2026 maintainability, RBI Draft (`READY_TO_FILE` vs `PRELIMINARY_DRAFT`). | `PATCH /api/cases/{id}/extraction`, `POST /api/cases/{id}/analyze`, `POST /api/cases/{id}/approvals`, `POST /api/cases/{id}/draft` |
| **Evidence Drawer (Slide-Over)** | Triggered from any `SourceRef` chip in Steps 2–4. Displays document type, page, exact verbatim quote, normalized bbox metadata, and confidence score. | Uses `SourceRef` from `GET /api/cases/{id}` |
| **Audit Drawer (Slide-Over)** | Accessible from top bar on any active case. Displays append-only hash-chained `AuditEvent[]` timeline, chain integrity verification indicator, `ToolCallTrace[]` (`compute_apr` args/results/duration), and mode metadata. | `GET /api/cases/{id}` |

---

## 3. State & Persistence Model

- **Session Auth:** Raw `session_token` from `POST /api/cases` or `POST /api/sample` is stored in `sessionStorage` keyed by `ttc_session_token` (and sent via `X-Case-Session` header alongside `credentials: 'include'` for cookie compatibility).
- **Active Case Pointer:** `case_id` stored in `sessionStorage` so page reloads hydrate directly from `GET /api/cases/{id}` — no mock fallback on refresh.
- **No Hardcoded Case A Numbers:** Every metric, finding, quote, date, and charge displayed in the UI comes strictly from backend API responses.
