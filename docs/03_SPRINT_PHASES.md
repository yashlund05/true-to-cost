# True-To-Cost — Sprint Phased Build Plan & Alignment Status

> **Principle:** *Gemini reads. Code calculates. You approve.*
> **Target:** Ship full working app + P1 upgrades + README by **17:30 IST (Sat 19 Dec 2026)**.
> **Authoritative Baseline (`main`):** [GEMINI.md](../GEMINI.md) · [DECISION_LOG.md](./DECISION_LOG.md) (ADR-001..ADR-011) · [API_SPECIFICATION.md](./API_SPECIFICATION.md) · [DATA_MODEL.md](./DATA_MODEL.md) · [FINAL_PROJECT_REPORT.md](./FINAL_PROJECT_REPORT.md)
> **Earlier Collaborator Plans (Historical Context):** [00_MASTER_PLAN.md](./00_MASTER_PLAN.md) · [01_BUILD_DAY_PROMPTS.md](./prompts/01_BUILD_DAY_PROMPTS.md)

> [!IMPORTANT]
> **Conflict Resolution & Alignment (2026-12-19):**
> 1. **APR Convention (ADR-004):** Primary RBI-compliant APR is **effective annualisation** `((1 + r_m)^12 - 1) * 100` (`15.89% → 20.53%` for Case A; `18.47%` unrounded / `18.50%` rounded for RBI Annex B/C). **Nominal `12 * r_m * 100`** (`14.84% → 18.82%` for Case A; `17.07%` unrounded for RBI Annex B/C) is retained **separately and explicitly labelled `"nominal"`** — never substituted for effective APR.
> 2. **Module Mapping:** This plan now reflects the actual implemented module paths on `main` (e.g., `security/redaction.py` instead of `mask.py`, `ai/function_calling.py` instead of `explain.py`, `ai/fallback.py` loading `data/synthetic/golden.json` instead of `cached_extraction.json`).
> 3. **Repo Hygiene:** Tracked `data/synthetic/_tools/__pycache__/solve_case.cpython-310.pyc` has been removed from Git.
> 4. **Current Status:** Phases 1–8 are **implemented and locally verified** (`148 passed, 0 failed` in `pytest`; `frontend` production build PASS; independent `CONDITIONAL GO` verdict). Remaining items are external gates (**Docker Desktop** for Gate 2, **`gcloud` + Cloud Run + live `GEMINI_API_KEY`** for Gate 3).

---

## Alignment Summary

| Phase | Window (IST) | Status on `main` | Key Implemented Paths |
|---|---|---|---|
| **Phase 1** | 09:15–10:15 | **DONE (Local)** | `backend/app/{config,schemas,main}.py`, `frontend/`, `Dockerfile`, `.gitignore`, `.env.example` |
| **Phase 2** | 10:15–11:15 | **DONE (Local)** | `backend/app/engine/{apr,cashflows,dates}.py`, `backend/tests/test_{apr,cashflows}.py` (**40 passed**) |
| **Phase 3** | 11:15–12:15 | **DONE (Local; Live Gemini unverified)** | `backend/app/security/redaction.py`, `store.py`, `extract.py`, `ai/{gemini_client,fallback}.py`, `test_extraction.py` (**16 passed**) |
| **Phase 4** | 12:15–13:00 | **DONE (Local)** | `POST /api/sample`, `POST /api/cases/{id}/analyze`, `UploadStep`, `ReadingStep`, `FindingsStep` |
| **Phase 5** | 13:00–14:15 | **DONE (Local)** | `backend/app/rules.py` (R1–R7), `ai/function_calling.py`, `EvidenceDrawer`, "Show the maths" |
| **Phase 6** | 14:15–15:15 | **DONE (Local)** | `security/approval_gate.py` (5-condition HTTP `403`), `draft.py`, `documents/{pdf,docx}_export.py`, `DraftStep` |
| **Phase 7** | 15:15–16:00 | **DONE (Local)** | Demo fallback badge, loading/error states, responsive UI, `AuditDrawer` (SHA-256 hash chain) |
| **Phase 8** | 16:00–16:50 | **DONE (Local; Cloud adapter unverified)** | R6–R7, RBI `17.07%` nominal / `18.47%` effective tests, `eligibility.py` (16 RB-IOS 2026 rules), `PATCH /extraction`, `FirestoreGcsCaseStore` adapter |
| **Phase 9** | 16:50–17:30 | **IN PROGRESS (External Gates)** | `README.md` & local audits done (`CONDITIONAL GO`). **Pending:** Docker build test, `GEMINI_API_KEY` live check, Cloud Run deploy + smoke test. |

---

## Phase 1 (09:15–10:15): Walking Skeleton, Schemas & Cloud Run Infra
**Goal:** Deployable FastAPI + React/Vite/Tailwind skeleton with live `/api/health` and validated Pydantic v2 schemas.
- **Repo hygiene:** `.gitignore` active; tracked `data/synthetic/_tools/__pycache__/solve_case.cpython-310.pyc` removed.
- **Backend:**
  - `backend/requirements.txt`, `backend/pyproject.toml`, `.env.example`
  - `backend/app/config.py` — frozen `AppConfig` (ADR-009, owned by `backend-api`) loading env vars for Gemini model IDs, storage mode, GCS, Firestore, session TTL, CORS, upload limits, demo fallback.
  - `backend/app/schemas.py` — strict Pydantic v2 models (`SourceRef`, `KFS`, `Statement`, `Screenshot`, `Extraction`, `Finding`, `EligibilityDecision`, `ToolCallTrace`, `Analysis`, `Approval`, `Draft`, `AuditEvent`, `CaseSession`, `ErrorEnvelope`).
  - `backend/app/main.py` — `GET /api/health` + all frozen endpoints + static serving of `frontend/dist` with SPA fallback.
- **Frontend:** `frontend/` — Vite + React + TypeScript (strict) + Tailwind CSS (navy/teal/amber theme, Inter font, `tabular-nums`).
- **Infra:** Multi-stage `Dockerfile` (`node:22-alpine` → `python:3.12-slim`, non-root user, `uvicorn` on `$PORT`) + `.dockerignore`.

---

## Phase 2 (10:15–11:15): Deterministic APR & Date Engine
**Goal:** Pure, authoritative Python math engine reproducing RBI Annex B/C and Hero Case A (`₹26,720` undisclosed).
- **Tests:** `backend/tests/test_apr.py` & `backend/tests/test_cashflows.py` (**40 passed**).
- **Implementation:**
  - `backend/app/engine/apr.py` — pure functions (`calculate_monthly_irr` via bisection + safeguarded Newton-Raphson `tol=1e-10`, `calculate_apr`, `calculate_disclosed_fee_apr`). Primary output is **effective APR** `((1 + r_m)^12 - 1) * 100`; secondary output is **nominal APR** `12 * r_m * 100` (labelled `"nominal"`).
  - `backend/app/engine/cashflows.py` & `backend/app/engine/dates.py` — cash-flow builder, amortization schedule, reducing-balance EMI, date helpers.
- **Verified values:**
  - RBI Annex B/C exact PMT (`₹969.732961`): `18.47%` effective / `17.07%` nominal.
  - RBI Annex B/C rounded EPI (`₹970`): `18.50%` effective / `17.10%` nominal.
  - Case A disclosed (`+₹4,94,000`, `−₹17,086 × 36`): `15.89%` effective / `14.84%` nominal.
  - Case A actual (`+₹4,67,280`, `−₹17,086 × 36`): `20.53%` effective / `18.82%` nominal (`+4.64 pp` eff / `+3.98 pp` nom).

---

## Phase 3 (11:15–12:15): PII Redaction, Gemini Extraction & Case Store
**Goal:** Redact PII in logs, extract structured JSON + `SourceRef` in parallel, and support visibly badged cached fallback.
- **Implementation:**
  - `backend/app/security/redaction.py` — masks account numbers (preserving last 4), phone numbers, PAN, Aadhaar, emails, bearer tokens, API keys, raw bank statement lines.
  - `backend/app/store.py` — `CaseStore` ABC with `InMemoryCaseStore`, `LocalJsonCaseStore`, and `FirestoreGcsCaseStore` (never silently falls back after a production error).
  - `backend/app/ai/gemini_client.py` + `backend/app/extract.py` — parallel `ThreadPoolExecutor` multimodal extraction using `google-genai` and model IDs from `AppConfig`; prompt-injection framing & `SourceRef` sanitization.
  - `backend/app/ai/fallback.py` — loads `data/synthetic/golden.json` with `mode="demo_fallback"`, `is_live_gemini=False` (never fabricates a live tool trace).
  - **API routes:** `POST /api/cases`, `POST /api/cases/{id}/documents`, `POST /api/cases/{id}/extract`, `GET /api/cases/{id}`, `POST /api/sample`, `POST /api/cases/{id}/auth/revoke`.

---

## Phase 4 (12:15–13:00): Thin Vertical Slice (Upload → Analyze → Findings)
**Goal:** End-to-end working UI wired to the real backend engine.
- **Backend:** `POST /api/cases/{id}/analyze` running the deterministic engine on extracted data.
- **Frontend:** `UploadStep`, `ReadingStep`, `FindingsStep` — zero hardcoded hero numbers, visible demo-fallback badge, `"Gemini reads. Code calculates. You approve."`.

---

## Phase 5 (13:00–14:15): Mismatch Rules (R1–R7), Function-Calling Round-Trip & Findings UI
**Goal:** Deterministic mismatch findings + genuine Gemini `compute_apr` tool-calling round-trip + "Show the maths".
- **Backend:**
  - `backend/app/rules.py` + `backend/tests/test_rules.py` — deterministic R1–R7 with `consent_status` (`CONFIRMED`/`NOT_FOUND`/`DISPUTED`/`UNKNOWN`).
  - `backend/app/ai/function_calling.py` — `compute_apr` `FunctionDeclaration` + 2-turn round-trip; ignores model-supplied financial overrides; Python engine remains authoritative; records `ToolCallTrace`.
- **Frontend:** Finding cards, `EvidenceDrawer`, Tool-Call chip, "Show the maths" cash-flow table & IRR equation.

---

## Phase 6 (14:15–15:15): Approval Gate (UI + 403) & Letter Drafting
**Goal:** Enforce borrower approval both in UI and via backend 5-condition HTTP `403` gate.
- **Backend:**
  - `backend/app/security/approval_gate.py` — rejects zero approved, cross-case finding IDs, rejected/`SUPERSEDED` findings, older `analysis_version`, and unapproved findings (`403 APPROVAL_REQUIRED`).
  - `backend/app/draft.py` + `backend/app/documents/{pdf,docx}_export.py` — approved-findings-only bank grievance & RBI drafts with post-generation traceability validator, mandatory disclaimer, and PDF/DOCX downloads.
- **Frontend:** `DraftStep` — approve/reject controls, disabled Draft button when 0 approved, honest 403 surfacing, Bank & RBI tabs, copy + PDF/DOCX download.

---

## Phase 7 (15:15–16:00): Polish, Fallback Badge, Audit Drawer & P0 Lock
**Goal:** Demo-ready P0 product locked and verified.
- **Implementation:** `AuditDrawer` displaying SHA-256 hash-chained `AuditEvent` timeline, `demo_fallback` & storage mode badges, loading/error states, responsive layout.

---

## Phase 8 (16:00–16:50): High-Impact P1 Upgrades
- Rules **R6** (cooling-off / pre-disbursal charge) & **R7** (missing GRO) — **done**.
- **RBI Annex B/C reproduction tests** (`18.47%` eff / `17.07%` nom unrounded; `18.50%` eff / `17.10%` nom rounded) — **done**.
- **RB-IOS 2026 Eligibility Engine** (`backend/app/eligibility.py`, 16 rules, `test_eligibility.py` **16 passed**) — **done**.
- **`PATCH /api/cases/{id}/extraction`** inline editing + version increment + stale invalidation — **done**.
- **Firestore + GCS adapter** in `store.py` — implemented, **live cloud unverified**.

---

## Phase 9 (16:50–17:30): Final Release Gates
Remaining external steps to upgrade **`CONDITIONAL GO` → `GO`**:
1. **Live Gemini Check:** Set `GEMINI_API_KEY` in `.env` (never commit) and verify live multimodal extraction + live `compute_apr` round-trip.
2. **Gate 2 — Container Verification:** Start Docker Desktop, run `docker build -t true-to-cost .`, and verify container `/api/health` + SPA serving.
3. **Gate 3 — Live Cloud Run Verification:** Install & authenticate `gcloud`, set GCP Project ID & region, provision Secret Manager / Firestore / private GCS, run `gcloud run deploy`, and smoke-test live URL.
