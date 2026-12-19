# True-To-Cost — Sprint Phased Build Plan (Finish by 17:30 IST)

> **Principle:** *Gemini reads. Code calculates. You approve.*
> **Target:** Ship full working app + P1 upgrades + README by **17:30 IST today (Sat 19 Dec 2026)**.
> **Source of Truth:** [00_MASTER_PLAN.md](./00_MASTER_PLAN.md) · [GEMINI.md](../GEMINI.md) · [01_BUILD_DAY_PROMPTS.md](./prompts/01_BUILD_DAY_PROMPTS.md)

Each phase ends with passing tests and a clean checkpoint ready for review and commit.

---

## Phase 1 (09:15–10:15): Walking Skeleton, Schemas & Cloud Run Infra
**Goal:** Deployable FastAPI + React/Vite/Tailwind skeleton with live `/api/health` and validated Pydantic v2 schemas.
- **Repo hygiene:** Add `.gitignore` (Python, Node, `.env`, `__pycache__`), remove tracked `__pycache__/*.pyc`.
- **Backend:**
  - `backend/requirements.txt` & `.env.example`
  - `backend/app/config.py` — env config (`GEMINI_API_KEY`, `FLASH_MODEL`, `PRO_MODEL`, `USE_CACHED_EXTRACTION`, `GCS_BUCKET`, `STORE=memory|firestore`); all model IDs in one config constant.
  - `backend/app/schemas.py` — all Pydantic v2 models from §4.3 (`SourceRef`, `KFS`, `Statement`, `Screenshot`, `Finding`, `ToolCall`, `Analysis`, `AuditEvent`, etc.) matching `data/synthetic/golden.json`.
  - `backend/app/main.py` — `GET /api/health` (`{status, flash_model, pro_model, fallback, version}`) + static serving of `frontend/dist` with SPA fallback.
  - `backend/tests/test_schemas.py` — parses `data/synthetic/golden.json` into the Pydantic models.
- **Frontend:**
  - `frontend/` — Vite + React + TypeScript + Tailwind CSS (navy/teal/amber theme, Inter font).
  - Minimal landing page fetching and displaying `/api/health`.
- **Infra:** Multi-stage `Dockerfile` (Node build → `python:3.11-slim`, `uvicorn` on `$PORT`) + `.dockerignore`.
- **Acceptance:** `pytest` green; local FastAPI serves built React and renders live `/api/health`.

---

## Phase 2 (10:15–11:15): Deterministic APR & Date Engine
**Goal:** Pure, authoritative Python math engine reproducing Hero Case A (`14.84%` / `18.82%` / `₹26,720`).
- **Tests first:**
  - `backend/tests/test_apr.py` — EMI calc, IRR convergence, disclosed APR `14.84%`, true APR `18.82%`, undisclosed total `₹26,720`, `kfs_recomputed_apr`, 36-month cashflow table matching `docs/apr_derivation.md`, edge cases (zero fees, irregular debit, invalid inputs).
  - `backend/tests/test_dates.py` — cooling-off check, `bank_deadline = filed + 30d`, `rbi_deadline = max(bank_reply_date, filed + 30d) + 90d`.
- **Implementation:**
  - `backend/app/engine/apr.py` — pure functions (`build_cashflows`, `irr_monthly` via bisection + Newton polish `tol=1e-10`, `apr_from_cashflows` = `irr × 12`, `analyze_costs`).
  - `backend/app/engine/dates.py` — deterministic RB-IOS 2026 deadline & cooling-off calculators.
- **Acceptance:** All engine unit tests green; hero numbers verified to 2 decimal places.

---

## Phase 3 (11:15–12:15): PII Masking, Gemini Extraction & Case Store
**Goal:** Mask PII before any LLM call, extract structured JSON + `SourceRef` in parallel, and support cached fallback.
- **Implementation:**
  - `backend/app/mask.py` + `backend/tests/test_mask.py` — masks account numbers, phone numbers, PAN, Aadhaar (preserving last 4 digits).
  - `backend/app/store.py` — clean store interface with in-memory implementation (swappable to Firestore/GCS in P8).
  - `backend/app/extract.py` — parallel async `google-genai` calls (`FLASH_MODEL`, `temperature=0`, `response_schema`) for KFS, Statement, and Screenshot; `USE_CACHED_EXTRACTION=true` loads `data/synthetic/cached_extraction.json` and sets `fallback=true`.
  - **API routes:** `POST /api/cases`, `POST /api/cases/{id}/documents`, `POST /api/cases/{id}/extract`, `GET /api/cases/{id}`, `POST /api/sample`.
  - `backend/tests/test_extract_golden.py` — live golden diff test (skipped when `GEMINI_API_KEY` is unset).
- **Acceptance:** Unit tests green; `/api/sample` → `/extract` works cleanly in both live and cached modes.

---

## Phase 4 (12:15–13:00): Thin Vertical Slice (Upload → Analyze → Findings)
**Goal:** End-to-end working UI wired to the real backend engine.
- **Backend:** `POST /api/cases/{id}/analyze` running the deterministic engine on extracted data.
- **Frontend:**
  - **Upload Screen:** 3 drop zones (KFS, Statement, Screenshot), `"Load sample case"` button, `"Gemini reads · Code calculates · You approve"` strip, synthetic-data banner.
  - **Reading Screen:** Per-document extraction cards showing extracted values and source refs.
  - **Findings Screen (basic):** Disclosed vs. True APR count-up (`14.84% → 18.82%`) and `₹26,720` undisclosed total.
- **Acceptance:** Clicking `"Load sample case"` flows end-to-end and renders `14.84% → 18.82%` and `₹26,720`.

---

## Phase 5 (13:00–14:15): Mismatch Rules (R1–R5), Function-Calling Explainer & Findings UI
**Goal:** Deterministic mismatch findings + verifiable Gemini function-calling round-trip + "Show the maths".
- **Backend:**
  - `backend/app/rules.py` + `backend/tests/test_rules.py` — pure functions for R1–R5 (R6–R7 stubbed) with exact wording and `consent_evidence`, tested against `golden.json`.
  - `backend/app/explain.py` — `google-genai` function-calling loop declaring `compute_apr`, executing our Python engine, returning `FunctionResponse` with the same `id`, and recording `ToolCall {id, name, args, result, engine_value, match}`. Engine remains authoritative; explainer failures degrade gracefully.
  - Wire `/analyze` = `engine → rules → explainer`.
- **Frontend:**
  - Finding cards (severity color, amount, rule ID) + source panel (quote, doc kind, page).
  - Function-call verification chip (`"Gemini called compute_apr → 18.82% ✓ matches engine"` or amber mismatch warning).
  - `"Show the maths"` drawer (36-month cash-flow table + IRR equation) and ₹ breakdown bar.
- **Acceptance:** All rule/explainer tests green; UI renders 5 hero findings + verified tool-call chip.

---

## Phase 6 (14:15–15:15): Approval Gate (UI + 403) & Letter Drafting
**Goal:** Enforce borrower approval before drafting both in the UI and via HTTP `403`, then generate maintainability-ready letters.
- **Backend:**
  - `POST /api/cases/{id}/approvals` — records `{finding_id, decision, note}` and appends SHA-256 `AuditEvent`.
  - `backend/app/draft.py` & `POST /api/cases/{id}/draft` — returns **HTTP 403** if 0 findings are approved; sends **only approved findings** + case facts + computed deadlines to `PRO_MODEL`; returns `{bank_letter, rbi_draft}` with mandatory footer `"Prepared with True-To-Cost. Not legal advice. No refund is promised."`.
  - `backend/tests/test_draft_gate.py` — verifies 403 gate and approved-only filtering.
- **Frontend:**
  - **Approve & Draft Screen:** Checkboxes per finding, Draft button disabled until ≥1 approved (with tooltip), Bank Letter / RBI Draft markdown tabs, Copy + Print/PDF download.
- **Acceptance:** 0 approvals → disabled button + 403 API test passes; ≥1 approval → letters include only approved findings.

---

## Phase 7 (15:15–16:00): Polish, Fallback Badge, Audit Drawer & P0 Lock
**Goal:** Demo-ready P0 product locked and verified.
- **Frontend:** `"Demo fallback active"` badge when `/api/health.fallback` is true, loading skeletons, error toasts, responsive layout, and **Audit Drawer** displaying the timestamped `AuditEvent` trail.
- **Verification:** Run full 90s demo script (§9) end-to-end; verify `ruff` & `pytest` clean.

---

## Phase 8 (16:00–16:50): High-Impact P1 Upgrades
**Goal:** Ship the highest-value P1 features within the sprint window (cut from bottom if tight on time):
1. Rules **R6** (cooling-off charge) & **R7** (missing GRO) + unit tests.
2. **RBI 17.07% reproduction test** against `data/synthetic/rbi_example.json`.
3. **Escalation timeline component** (Bank 30-day → RBI 90-day with computed dates).
4. `PATCH /api/cases/{id}/extraction` inline editing + live recompute.
5. Firestore + GCS (signed URLs) in `store.py` (`STORE=firestore`) & draft self-check.

---

## Phase 9 (16:50–17:30): README, Final Audit & Ship
- Root `README.md` (architecture Mermaid diagram, IRR×12 convention, 30/90 windows, limitations, synthetic note, §10 integrity statement, run/deploy instructions).
- Final audit: no secrets in repo, `pytest` + `ruff` green, full demo dry-run, Cloud Run deploy + smoke test.
