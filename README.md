# True-To-Cost

> **Gemini reads. Code calculates. You approve.**

True-To-Cost is an AI-assisted loan transparency and grievance-preparation web application for Indian borrowers. It compares what a lender disclosed in a Key Fact Statement (KFS) against what was actually deducted in a bank statement and promised in app screenshots, computes the true Annual Percentage Rate (APR) deterministically in Python, and helps borrowers prepare accurate, human-approved complaints.

> **Legal Disclaimer:** This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.

---

## Problem & Solution

**The problem:** Borrowers regularly discover after disbursal that upfront deductions, bundled fees, or third-party charges pushed their effective loan cost well above the disclosed APR. Comparing a dense KFS PDF, a scanned or skewed image, a bank statement, and app marketing screenshots by hand is error-prone and intimidating.

**The solution:** True-To-Cost enforces strict separation of responsibilities:

1. **Gemini reads** — Multimodal Gemini extracts structured fields, charges, and marketing claims with page/bounding-box provenance (`SourceRef`). Documents are treated as untrusted data.
2. **Code calculates** — A deterministic Python financial engine computes the exact APR via IRR, checks fee discrepancies, and evaluates Reserve Bank–Integrated Ombudsman Scheme (RB-IOS) maintainability rules. The LLM never overrides math.
3. **You approve** — Every finding requires explicit borrower approval before the backend unlocks complaint drafting (`403 Forbidden` otherwise). Drafts cite only approved findings and verified case facts.

---

## Architecture

A single Cloud Run service hosts the FastAPI backend and serves the built React SPA (`frontend/dist`):

```mermaid
flowchart LR
    U["Borrower Browser\nReact + Vite + Tailwind + shadcn/ui"] -->|HTTPS / REST| API["FastAPI Backend\nCloud Run (port 8080, --max-instances=1)"]
    API -->|Extraction (demo fallback by default;\nlive Gemini unverified)| G["Gemini API\n(configurable model IDs)"]
    G <-->|compute_apr tool call| ENG["Deterministic Python\nAPR & Rule Engine"]
    API --> ENG
    API -->|Default\n(STORAGE_MODE=memory)| MEM["In-Memory Store\n+ data/synthetic/"]
    API -.->|Optional / Unverified\n(QA-01, QA-02)| FS["Cloud Firestore & GCS\n(not tested in this repo)"]
    SM["Secret Manager"] -.-> API
    API --> LOG["App Logging\n(PII-redacted)"]
```

See [ARCHITECTURE.md](docs/ARCHITECTURE.md), [DATA_MODEL.md](docs/DATA_MODEL.md), and [API_SPECIFICATION.md](docs/API_SPECIFICATION.md) for full details.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | React, Vite, TypeScript, Tailwind CSS, shadcn/ui |
| **Backend** | Python 3.12+ (`python:3.12-slim` container; local suite verified on Python 3.11.9), FastAPI, Pydantic |
| **AI / Extraction & Drafting** | Google Gemini API (configurable model IDs; unit-tested with fakes, live calls not verified in this repo). Served drafter (`generate_draft`) is template-based. |
| **Financial & Rule Engine** | Deterministic Python (IRR solver, fee reconciliation, RB-IOS checks) |
| **Storage (default)** | In-memory store (`STORAGE_MODE=memory`, single-instance only) + `data/synthetic/` fixtures (explicitly badged). Firestore/GCS adapter exists in `store.py` but is untested (`QA-01`, `QA-02`). |
| **Dev / Demo Fallback** | Cached synthetic extraction (`demo_fallback`) when Gemini is unconfigured |
| **Deployment & Secrets** | Google Cloud Run (single-container target), Docker (multi-stage), Secret Manager (not verified in this audit) |

---

## Implemented Features

- **FastAPI Backend + React/Vite/Tailwind Frontend:** Single deployable service serving the compiled SPA (`frontend/dist` when built) and a **13-endpoint REST API**.
- **Deterministic APR Engine (`ADR-004`):** Pure Python IRR solver on net disbursed amount with monthly cash flows (`tol=1e-10`, no XIRR toggle). Effective annualisation `((1 + r_m)^12 - 1) * 100` is primary in the engine; nominal `12 * r_m * 100` is displayed separately and explicitly labelled **"nominal"**.
- **Rule Engine (`R1–R7`):** Deterministic discrepancy checks covering APR mismatch, upfront/undisclosed deductions, marketing-claim mismatch, and cooling-off / KFS disclosures.
- **Extraction & `compute_apr` Tool Round-Trip:** Multimodal extraction (`extract.py`) with `SourceRef` provenance, prompt-injection framing, and `compute_apr` function calling (`ai/function_calling.py`). Unit-tested with fakes; live Gemini extraction/drafting is not verified in this repo. When Gemini is unconfigured, a visibly badged `demo_fallback` mode keeps the workflow testable.
- **5-Condition HTTP `403` Approval Gate (`ADR-007`):** `POST /api/cases/{case_id}/draft` enforces `403 Forbidden` (`APPROVAL_REQUIRED`) for zero approved findings, cross-case finding IDs, rejected/superseded/stale findings, outdated `analysis_version` approvals, or unapproved/unknown findings. Served drafting (`CaseService -> generate_draft`) is template-based; the unserved `draft_letters` helper is unit-tested separately.
- **RB-IOS 2026 Eligibility (Separate from `draft_mode`):** Deterministic eligibility evaluation (`eligibility.py`) keeps `eligibility_status` strictly separate from `draft_mode`.
- **Document Exports:** Complaint letters export as **PDF** (`documents/pdf_export.py`, ReportLab — lazy-imported) and **DOCX** (`documents/docx_export.py`, `python-docx`).
- **Fail-Closed Hash-Chained Audit Log & Endpoint:** `audit.py` records SHA-256 hash-chained audit events for extraction, analysis, approvals, and drafting, exposed and verified via `GET /api/cases/{case_id}/audit`.
- **Session Auth & Upload Security:** CSPRNG bearer/cookie session tokens stored as SHA-256 hashes with expiry/revocation (`security/auth.py`), upload size/MIME/magic-byte checks (`document_security.py`), and PII redaction (`security/redaction.py`, `mask.py`).

---

## Local Setup & Development

### Prerequisites

- Python 3.12+ (`backend/pyproject.toml` declares `requires-python = ">=3.12"`, and `Dockerfile` uses `python:3.12-slim`; the local `.venv` in this audit ran `Python 3.11.9`)
- Node.js 20+ / 22+ and npm (Docker build stage uses `node:22-alpine`)
- Docker Desktop (not run in this audit)
- Optional: `gcloud` CLI (required only for Cloud Run deployment; not run in this audit)

### Environment Setup

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Set `SESSION_SECRET` (and `GEMINI_API_KEY` if running live Gemini calls) in `.env`. Never commit `.env`.
3. Keep `STORAGE_MODE=memory` and `DEMO_FALLBACK_ENABLED=true` for local development without GCP credentials.

See [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md) for the complete env-var reference.

### Running Locally

```bash
# Backend (from workspace root — not run in this audit)
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --port 8080

# Frontend (separate terminal — not run in this audit)
cd frontend
npm ci
npm run dev
```

### Running Tests & Lint

```powershell
# Backend test suite (PowerShell, run from backend/ — verified: 337 passed, 2 skipped, 1 xfailed)
cd backend
..\.venv\Scripts\pytest.exe -rs

# Backend lint (PowerShell, run from backend/ — verified: All checks passed!)
cd backend
..\.venv\Scripts\ruff.exe check .
# Note: running `ruff check backend` from the repo root reports 21 false I001 findings
# because `app` is not classified as first-party when ruff runs outside backend/.

# Frontend production build (not run in this audit: frontend/node_modules not installed on this host)
cd frontend
npm run build
```

> Do not pass an extra `-q` to `pytest` — `backend/pyproject.toml` already sets `addopts = "-q"`, and a second `-q` hides the summary line.

### Docker Build & Run (Local Container Verification — not run in this audit)

```bash
# Build image (matches Dockerfile multi-stage build)
docker build -t true-to-cost:phase9 .

# Run locally on port 18080 with in-memory demo fallback
docker run --rm -p 127.0.0.1:18080:8080 \
  -e APP_ENV=development \
  -e STORAGE_MODE=memory \
  -e DEMO_FALLBACK_ENABLED=true \
  true-to-cost:phase9
```

---

## Environment Configuration

All runtime configuration is driven by environment variables documented in [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md) and [`.env.example`](.env.example).

Key variables at a glance:

| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `GEMINI_API_KEY` | Gemini API credential (Secret Manager in prod) | placeholder |
| `GEMINI_MODEL_EXTRACTION` | Configurable Gemini model ID for multimodal extraction | `gemini-2.5-flash` |
| `GEMINI_MODEL_DRAFTING` | Configurable Gemini model ID for complaint drafting & explanations | `gemini-2.5-flash` |
| `STORAGE_MODE` | Persistence backend (`memory`, `local`, `gcp`, `firestore_gcs`) | `memory` |
| `GCS_BUCKET` | Private GCS bucket for uploaded documents (`gcp` mode) | placeholder |
| `FIRESTORE_DATABASE` | Firestore database ID (`gcp` mode) | `(default)` |
| `APP_ENV` | Runtime mode (`development`, `staging`, `production`) | `development` |
| `CORS_ORIGINS` | Allowed frontend origins (wildcards stripped) | `http://localhost:5173,http://127.0.0.1:5173` |
| `SESSION_SECRET` | Secret for signing case session tokens | random >= 32 bytes |
| `MAX_UPLOAD_MB` | Maximum single uploaded document size | `10` |
| `DEMO_FALLBACK_ENABLED` | Allow `/api/sample` and badged fallback mode | `true` |

> **GCP Extras Note:** `google-cloud-firestore` and `google-cloud-storage` are declared in `backend/pyproject.toml` under `[project.optional-dependencies] gcp` and are **not** included in base `backend/requirements.txt`.

---

## Gemini Configuration & Grounding

- **No hardcoded model IDs:** Model selection is read exclusively from `GEMINI_MODEL_EXTRACTION` and `GEMINI_MODEL_DRAFTING`.
- **Deterministic tool round-trip:** During analysis, Gemini invokes the declared `compute_apr` function tool. The Python engine computes the authoritative APR and returns the result with matching call ID; the model cannot override the figure.
- **Extraction hygiene:** Multimodal extraction runs with temperature `0` where supported, enforces `SourceRef` provenance, and frames uploaded document content as untrusted data to resist prompt injection.
- **Transparent fallbacks:** When Gemini is unavailable or `STORAGE_MODE=memory` is active, responses and UI views display an explicit fallback badge.

See [GEMINI_INTEGRATION.md](docs/GEMINI_INTEGRATION.md) and `backend/app/prompts/`.

---

## API Endpoints

`backend/app/main.py` serves **13 `/api/*` endpoints** (the original 10 plus draft download, session revocation, and audit chain verification):

| Method | Endpoint | Purpose | Auth | Rate-Limit Tier |
| --- | --- | --- | --- | --- |
| `GET` | `/api/health` | Service liveness & config mode health check | Public | None |
| `POST` | `/api/cases` | Create a new borrower case session | Issues cookie + `session_token` | `general` |
| `POST` | `/api/sample` | Load synthetic **Case A** demo fixtures | Issues cookie + `session_token` | `sample` |
| `GET` | `/api/cases/{case_id}` | Retrieve full case state, findings, and audit events | Session (`authenticate_case_owner`) | None |
| `POST` | `/api/cases/{case_id}/documents` | Upload KFS, bank statement, or screenshot | Session (`authenticate_case_owner`) | `upload` |
| `POST` | `/api/cases/{case_id}/extract` | Run extraction (Gemini or demo fallback) | Session (`authenticate_case_owner`) | `ai` |
| `PATCH` | `/api/cases/{case_id}/extraction` | Save borrower corrections (invalidates stale analysis/approvals) | Session (`authenticate_case_owner`) | None |
| `POST` | `/api/cases/{case_id}/analyze` | Run deterministic APR calculation & R1–R7 findings | Session (`authenticate_case_owner`) | `ai` |
| `POST` | `/api/cases/{case_id}/approvals` | Record explicit borrower approval decisions | Session (`authenticate_case_owner`) | None |
| `POST` | `/api/cases/{case_id}/draft` | Generate bank grievance or RB-IOS draft (`403` if unapproved) | Session (`authenticate_case_owner`) | `ai` |
| `GET` | `/api/cases/{case_id}/drafts/{draft_id}/download` | Export approved draft as PDF or DOCX | Session (`authenticate_case_owner`) | None |
| `POST` | `/api/cases/{case_id}/auth/revoke` | Revoke current case session token | Session (`authenticate_case_owner`) | None |
| `GET` | `/api/cases/{case_id}/audit` | Retrieve audit events & SHA-256 hash-chain verification | Session (`authenticate_case_owner`) | None |

See [API_SPECIFICATION.md](docs/API_SPECIFICATION.md) for original request/response specs (note: that doc still reflects the earlier 10-endpoint count).

---

## Fixed APR Convention

True-To-Cost uses a single, fixed primary APR methodology (no XIRR toggle):

- **Basis:** Internal Rate of Return (IRR) computed on the **net disbursed amount** (principal minus upfront deductions).
- **Cash flow cadence:** Monthly cash flows (EPIs/EMIs).
- **Primary annualisation (RBI-compliant):** Effective annualisation `apr_effective_pct = ((1 + r_m)^12 - 1) * 100`.
- **Nominal rate (comparison only):** Nominal `apr_nominal_pct = 12 * r_m * 100` may only be displayed separately with an explicit **"nominal"** label and is never substituted for effective APR.
- **Solver tolerance:** `1e-10`.
- **Rounding reconciliation:** Documentation tracks both unrounded and rounded instalment schedules (e.g., RBI Annex B/C ₹969.73 vs ₹970).

See [apr_derivation.md](docs/apr_derivation.md) for the independent verification of the RBI KFS Annex B/C illustrative example and the full **Case A** derivation.

---

## Synthetic Data Notice

All sample artifacts under `data/synthetic/` (`kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`, `golden.json`) use **fictional lenders, fictional borrowers, and masked account identifiers**. Each visual artifact is stamped `SYNTHETIC — FOR DEMO`.

`data/synthetic/` is intentionally included in the Docker image so `POST /api/sample` works reliably in Cloud Run demos.

---

## Regulatory References

Regulatory guidance and maintainability checks are documented in:

- [REGULATORY_REFERENCE.md](docs/REGULATORY_REFERENCE.md) — Official RBI KFS circular references and RB-IOS 2026 maintainability criteria (verified dates and URLs).
- [COMPLAINT_ELIGIBILITY_SPEC.md](docs/COMPLAINT_ELIGIBILITY_SPEC.md) — Deterministic 30-day response rule, 90-day filing window, and preliminary vs. ready-to-file draft guardrails.

---

## Security & Privacy Summary

- **Case-level access control:** Session-scoped tokens prevent cross-case reads/writes (IDOR mitigation).
- **Backend approval gate:** `POST /api/cases/{id}/draft` enforces `403 Forbidden` unless findings are explicitly approved.
- **Upload validation:** File size (`MAX_UPLOAD_MB`), MIME type, and magic-byte verification.
- **Storage:** Active default is `STORAGE_MODE=memory` (per-instance, non-persistent). Private GCS bucket support in `FirestoreGcsCaseStore` is unverified (`QA-01`, `QA-02`).
- **Redaction:** PII and financial identifiers are redacted from application logs.
- **Prompt-injection defense:** Uploaded files are treated strictly as untrusted data.

See [SECURITY.md](docs/SECURITY.md) for the complete threat model and residual limitations.

---

## Cloud Run Deployment Target

| Setting | Target Value |
| --- | --- |
| **Container** | Multi-stage [`Dockerfile`](Dockerfile) (Node build -> Python slim non-root runtime) |
| **Port** | `$PORT` (default `8080`) |
| **Min instances** | `1` (demo) / `0` (idle) |
| **Max instances** | `1` *(required while `STORAGE_MODE=memory`)* |
| **CPU / Memory** | `2 vCPU` / `1 GiB` |
| **Request timeout** | `120s` |
| **Healthcheck** | `GET /api/health` |

> **Scaling warning:** `STORAGE_MODE` defaults to `memory`. Deploying with `--max-instances > 1` while using `memory` causes per-instance session/case loss (`401`/`403`/`404`). Do **not** use `docs/DEPLOYMENT.md`'s `STORAGE_MODE=gcp` + `--max-instances=5` flags until `QA-01` and `QA-02` are resolved.

Full `gcloud run deploy` notes, Secret Manager wiring, and IAM checklists are in [DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Feature & Verification Status

Backend suite run from `backend/` on `Python 3.11.9`: `337 passed, 2 skipped, 1 xfailed`. Lint run from `backend/`: `ruff check .` → `All checks passed!`.

| Feature | Status | Evidence |
| --- | --- | --- |
| APR & 30/90-day date engine | Verified by tests | `test_apr.py`, `test_cashflows.py`, `test_dates.py` |
| Rules `R1–R7` | Verified by tests | `test_rules.py`, `test_analysis.py` |
| Approval gate on served app (`app.main`) | Verified by tests | `test_app_gate_e2e.py`, `test_api_integration.py`, `test_approval_gate.py` |
| Hash-chained audit log & `GET /api/cases/{case_id}/audit` | Verified by tests | `test_app_gate_e2e.py`, `test_approvals.py` |
| PII masking | Verified by tests | `test_mask.py`, `test_draft.py`, `test_explain.py` |
| PDF / DOCX export | Verified by tests | `test_drafting.py`, `test_api_integration.py` |
| Cached / demo fallback (`demo_fallback`) | Verified by tests | `test_api_integration.py`, `test_app_gate_e2e.py`, `test_extraction.py` |
| Live Gemini extraction | Unverified | Live Gemini extraction/drafting: not verified in this repo (`test_extract_golden.py` skipped) |
| Gemini-written letters | Unverified | Live Gemini extraction/drafting: not verified in this repo (`test_draft_live.py` skipped; `draft_letters` is not served by `app.main`) |
| Storage modes | Partial | `memory` verified by tests; `LocalJsonCaseStore` session lookup warning tested (`test_store.py`); `gcp` / `firestore_gcs` unverified (0 tests, open `QA-01`/`QA-02`) |
| Cloud Run deployment | Unverified | Not deployed in this audit |
| Frontend build (`npm run build`) | Unverified | Not run in this audit (`frontend/node_modules` missing on this host) |
| Document AI / ADK / Firebase Auth | Stretch, not built | Zero references in `backend/app/` or `frontend/src/` |

---

## 90-Second Demo Flow (Case A)

1. **0–15s — Screen 1 (Upload):** Launch app, load synthetic **Case A** (or upload `kfs.pdf`, `statement.pdf`, `app_screenshot.png`). Note the `SYNTHETIC — FOR DEMO` stamp.
2. **15–35s — Screen 2 (Reading):** Show multimodal Gemini extraction across PDF, statement, and screenshot with exact `SourceRef` provenance. Optionally note borrower edit capability.
3. **35–60s — Screen 3 (Findings):** Reveal the deterministic engine's discrepancy: **Disclosed APR vs. Calculated APR**, undisclosed charges breakdown, and marketing claim mismatch ("Zero hidden charges"). Open the **Audit Drawer** to inspect the `compute_apr` tool trace.
4. **60–90s — Screen 4 (Approve & Draft):** Demonstrate the backend approval gate (blocked until approved), explicitly approve selected findings, and generate a formal bank grievance letter and RB-IOS eligibility-aware draft.

---

## Known Limitations

- **Served draft is template-based and headlines effective APR:** `app.main` → `CaseService` → `generate_draft` produces template drafts that headline effective APR (`15.89%` → `20.53%`) with nominal `18.82%` shown as comparison only. The product headline is nominal `14.84%` → `18.82%` (tracked by a strict `xfail` test in `backend/tests/test_app_gate_e2e.py`). The Gemini-capable `draft_letters` helper is **not** served by `app.main`.
- **Default `STORAGE_MODE=memory` is single-instance only:** Cases and sessions live in process memory (`app.config` emits a startup warning in production), so Cloud Run must run with `--max-instances=1`. `gcp` / `firestore_gcs` modes are **untested** and have open audit blockers `QA-01` (missing GCP SDK dependencies in the runtime image) and `QA-02` (`sessions_index` read-without-write in `FirestoreGcsCaseStore`) — do not recommend or use them until resolved.
- **Live Gemini extraction/drafting: not verified in this repo.** `GEMINI_API_KEY` and model env vars are unset in this audit, so both live tests skip.
- **No live bank or RBI portal access; synthetic documents only:** Sample artifacts under `data/synthetic/` are fictional and stamped `SYNTHETIC — FOR DEMO`.
- **Not legal advice / no refund promise:** Prepared with True-To-Cost. Not legal advice. No refund is promised. Generated drafts require borrower review and manual submission through official lender or RBI Ombudsman portals.
- **Unchecked regulatory reference wording:** The `"Reference:"` sentence in generated letters has not been checked against RBI's current directions.
- **Untested defensive checks (reported, not fixed):** The upload active-content tuple check in `document_security.py` (HTML/script/SVG/PHP prefixes) has no test that fails when it is disabled (the magic-byte check masks it), and the `tenure_months` mismatch branch in `function_calling.py` is not asserted by a test.
- **Python version mismatch:** Local `.venv` ran `Python 3.11.9` while `backend/pyproject.toml` declares `requires-python = ">=3.12"` and `Dockerfile` uses `python:3.12-slim`.
- **APR convention scope:** Effective annualisation (`((1 + r_m)^12 - 1) * 100`, tol `1e-10`) and nominal `12 * r_m * 100` are computed deterministically; irregular cash-flow XIRR is intentionally excluded.
