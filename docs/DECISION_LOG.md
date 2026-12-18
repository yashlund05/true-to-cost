# Architecture & Governance Decision Log (ADR) — True-To-Cost

All binding architectural, financial, security, and process decisions are recorded below. Changes require an ADR amendment logged in this file and recorded in `docs/agents/INTEGRATION_LOG.md`.

---

### ADR-001: Workspace Path Fallback
- **Date:** 2026-12-18
- **Status:** Confirmed (#conditional-approval review)
- **Context:** Target path `D:\true-to-cost` does not exist on this Windows host.
- **Decision:** Use the active workspace `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan` as the canonical project root for all Stage A and Stage B deliverables. Do **not** create `D:\true-to-cost`.
- **Consequences:** All relative paths, scripts, Docker contexts, and documentation must avoid hardcoding `D:\true-to-cost`.

### ADR-002: Missing Source Documents Governance
- **Date:** 2026-12-18
- **Status:** Confirmed (#conditional-approval review)
- **Context:** Referenced files `01_PLAN_TEAM3.md`, `02_PLAN_SOLO.md`, `MASTER_PLAN.md`, `apr_derivation.md`, `GEMINI.md`, and `AGENTS.md` were absent from the workspace at audit time.
- **Decision:** Authorize the master prompt and Stage A implementation plan/docs as the authoritative project baseline. Recreate governance, product, architecture, regulatory, and derivation artifacts directly under `docs/`, `GEMINI.md`, and `AGENTS.md`. Do not fabricate citations or claim content from unseen missing docs.
- **Consequences:** Stage A outputs (`docs/API_SPECIFICATION.md`, `docs/DATA_MODEL.md`, `docs/apr_derivation.md`, `docs/REGULATORY_REFERENCE.md`, `docs/IMPLEMENTATION_PLAN.md`, `GEMINI.md`, `AGENTS.md`) serve as the single source of truth unless original documents are later supplied and reconciled.

### ADR-003: Build-Window Stage A Prep Enforcement
- **Date:** 2026-12-18
- **Status:** Confirmed (#conditional-approval review)
- **Context:** Local audit timestamp is 2026-12-18 (~23:45 IST), prior to the official 2026-12-19 09:00 IST build window.
- **Decision:** Preserve the strict two-stage gate:
  - **Stage A (pre-2026-12-19 09:00 IST):** Documentation, regulatory research, architecture/API specs, prompt templates, financial derivation, synthetic demo fixtures, and deployment scaffolding only.
  - **Stage B (2026-12-19 09:00 IST onward, with owner confirmation):** Application code (`backend/app/*.py`, `frontend/src/*`), integration, tests, security hardening, and deployment.
- **Consequences:** No agent may write application logic code during Stage A.

### ADR-004: Fixed APR Calculation Convention (Revised)
- **Date:** 2026-12-18 (Revised per #conditional-approval review)
- **Status:** Accepted (Revised)
- **Context:** Initial draft incorrectly specified nominal annualisation (`monthly_irr * 12`) as primary. RBI-compliant APR comparisons require effective annualisation, and rounded vs. unrounded instalment schedules must be reconciled transparently.
- **Decision:** Compute APR exclusively in deterministic Python code using IRR on the net disbursed amount with monthly cash flows and solver tolerance `1e-10`:
  - **Primary (RBI-compliant) APR:** **Effective annualisation** `APR_effective = (1 + r_m)^12 - 1`.
  - **Optional comparison only:** Nominal `APR_nominal = 12 * r_m` may **only** be displayed separately and explicitly labelled **"nominal"** — never substituted for RBI-style effective APR.
  - **No XIRR toggle** is exposed in the UI or API.
  - **Instalment reconciliation:** Document both unrounded and rounded instalment schedules honestly (e.g., RBI Annex B/C `₹969.73` vs. `₹970`) in `docs/apr_derivation.md` without hardcoding benchmark outputs.
- **Consequences:** Gemini invokes `compute_apr` via function calling using backend-owned canonical cash flows and must never override the engine's numeric output. All docs, schemas, fixtures, and Stage B code must align to effective annualisation as primary.

### ADR-005: Single Deployable FastAPI Cloud Run Service
- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** Separate frontend and backend services add CORS, routing, and deployment complexity for a focused hackathon/demo build.
- **Decision:** Package the built React/Vite/Tailwind/shadcn/ui static bundle (`frontend/dist`) inside a single Python FastAPI runtime image deployed to Cloud Run (port `$PORT`, default `8080`, healthcheck `/api/health`).
- **Consequences:** Single Dockerfile (multi-stage build), unified origin in production, simplified IAM and Secret Manager wiring, target Cloud Run sizing `min-instances=1`, `cpu=2`, `mem=1Gi`, `timeout=120s`.

### ADR-006: Configurable Gemini Model IDs
- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** Gemini model IDs evolve frequently and may differ across extraction vs. drafting workloads or environments.
- **Decision:** Never hardcode model IDs in business logic or prompts. Load them via environment-backed configuration (`GEMINI_MODEL_EXTRACTION`, `GEMINI_MODEL_DRAFTING`) centralized in backend `config.py`.
- **Consequences:** Model upgrades and fallback testing require configuration changes only, with no code churn across extraction or drafting modules.

### ADR-007: Backend 403 Approval Gate
- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** Core product principle is **"Gemini reads. Code calculates. You approve."** Client-side UI gating alone cannot prevent unauthorized or accidental complaint drafting.
- **Decision:** Enforce explicit borrower approval on the backend: `POST /api/cases/{id}/draft` must return HTTP `403 Forbidden` if requested findings lack a valid persisted approval record or if case-level access control fails.
- **Consequences:** Both automated tests and live demos can verify the hard approval gate independently of the frontend.

### ADR-008: Development In-Memory Fallback (Clearly Badged)
- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** Local development and demo environments may lack live `GEMINI_API_KEY`, Firestore, or GCS credentials at audit time.
- **Decision:** Support an explicit, config-gated in-memory / synthetic fallback (`STORAGE_MODE`, `DEMO_FALLBACK_ENABLED`) separated cleanly from production Firestore/GCS adapters. Whenever fallback or synthetic data is active, the API response and UI **must** display an unmistakable visible badge (never silently masking failures as live AI/cloud results).
- **Consequences:** Offline development and resilient demos remain possible while preserving strict honesty and auditability in production.

### ADR-009: Frozen `backend/app/config.py` Ownership & Interface
- **Date:** 2026-12-18
- **Status:** Accepted (#conditional-approval review)
- **Context:** Application configuration governs storage adapters, authentication, security policy, upload limits, Gemini model IDs, and Cloud Run deployment behavior — broader than AI extraction alone.
- **Decision:** Freeze the `backend/app/config.py` (`AppConfig`) interface in Stage A specs and assign exclusive implementation ownership to **`backend-api` (AGENT-06)** rather than `gemini-ai` (AGENT-04). All other modules consume the frozen config interface without redefining environment loading.
- **Consequences:** Centralizes secrets, storage, auth, and model-ID config under backend-api with clear separation of concerns.

### ADR-010: Pre-Stage-B Contract-Freeze Checkpoint, Coordinator Boundaries & Independent QA
- **Date:** 2026-12-18
- **Status:** Accepted (#conditional-approval review)
- **Context:** Parallel multi-agent execution requires crisp authority boundaries and verifiable contract alignment before application code begins.
- **Decision:**
  1. **Contract-Freeze Checkpoint:** Require an explicit checkpoint reviewing frozen API, data model, APR convention, `config.py` interface, and RB-IOS 2026 eligibility schema before Stage B opens.
  2. **Coordinator Integration-Only Authority:** The coordinator coordinates handoffs, gates, and integration checks only — it does **not** rewrite other agents' owned modules directly.
  3. **Independent QA Auditor:** The QA/security auditor remains strictly independent and **read-only** with respect to audited production code; authors fix reported findings.
- **Consequences:** Prevents merge drift, preserves clear ownership accountability, and avoids self-certification of code quality or security.

### ADR-011: Three Separate Release Verification Gates
- **Date:** 2026-12-18
- **Status:** Accepted (#conditional-approval review)
- **Context:** A passing unit test suite does not prove container health, nor does a local container build prove live Cloud Run / Secret Manager / IAM readiness.
- **Decision:** Report and track release readiness as **three separate gates**:
  1. **Local Verification** (unit, financial precision `1e-10`, API contract, 403 approval gate, frontend build/smoke tests).
  2. **Container Verification** (multi-stage Docker build, non-root runtime, static serving of `frontend/dist`, `/api/health` check).
  3. **Live Cloud Verification** (Cloud Run deployment, Secret Manager wiring, private GCS, Firestore persistence, IAM least privilege, live smoke tests).
- **Consequences:** Status reports and submission checklists must never conflate one gate passing with another.
