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
    U["Borrower Browser\nReact + Vite + Tailwind + shadcn/ui"] -->|HTTPS / REST| API["FastAPI Backend\nCloud Run (port 8080)"]
    API -->|Multimodal Extraction\n& Drafting| G["Gemini API\n(configurable model IDs)"]
    G <-->|compute_apr tool call| ENG["Deterministic Python\nAPR & Rule Engine"]
    API --> ENG
    API -->|Production| FS["Cloud Firestore\n(case state & audit trail)"]
    API -->|Production| GCS["Private GCS Bucket\n(uploaded docs, signed URLs)"]
    API -.->|Dev Fallback\n(explicitly badged)| MEM["In-Memory Store\n+ data/synthetic/"]
    SM["Secret Manager"] --> API
    API --> LOG["Cloud Logging\n(PII-redacted)"]
```

See [ARCHITECTURE.md](docs/ARCHITECTURE.md), [DATA_MODEL.md](docs/DATA_MODEL.md), and [API_SPECIFICATION.md](docs/API_SPECIFICATION.md) for full details.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | React, Vite, TypeScript, Tailwind CSS, shadcn/ui |
| **Backend** | Python 3.12+ (container runtime), FastAPI, Pydantic |
| **AI / Extraction & Drafting** | Google Gemini API (configurable model IDs, function calling) |
| **Financial & Rule Engine** | Deterministic Python (IRR solver, fee reconciliation, RB-IOS checks) |
| **Production Storage** | Google Cloud Firestore + Private Google Cloud Storage (GCS) |
| **Dev / Demo Fallback** | In-memory store + `data/synthetic/` fixtures (explicitly badged) |
| **Deployment & Secrets** | Google Cloud Run, Docker (multi-stage), Secret Manager, Cloud Logging |

---

## Implemented Features (Phases 1–6A.1)

- **FastAPI Backend + React/Vite/Tailwind Frontend:** Single deployable service serving the compiled SPA (`frontend/dist`) and frozen 10-endpoint REST API, plus authenticated audit, session-revocation, and draft-download support endpoints.
- **Deterministic APR Engine (`ADR-004`):** Pure Python IRR solver on net disbursed amount with monthly cash flows (`tol=1e-10`, no XIRR toggle). Effective annualisation `((1 + r_m)^12 - 1) * 100` is primary; nominal `12 * r_m * 100` is displayed separately and explicitly labelled **"nominal"**.
- **Rule Engine (`R1–R7`):** Deterministic discrepancy checks covering APR mismatch, upfront/undisclosed deductions, marketing-claim mismatch, and cooling-off / KFS disclosures.
- **Gemini Extraction & `compute_apr` Tool Round-Trip:** Multimodal extraction (`extract.py`) with strict `SourceRef` provenance, prompt-injection framing, and genuine `compute_apr` function calling (`ai/function_calling.py`). When live Gemini is unavailable or unconfigured, a visibly badged `demo_fallback` mode keeps the workflow testable.
- **5-Condition HTTP `403` Approval Gate (`ADR-007`):** `POST /api/cases/{id}/draft` enforces `403 Forbidden` (`APPROVAL_REQUIRED`) for zero approved findings, cross-case finding IDs, rejected/superseded/stale findings, outdated `analysis_version` approvals, or unapproved/unknown findings.
- **RB-IOS 2026 Eligibility (Separate from `draft_mode`):** Deterministic eligibility evaluation (`eligibility.py`) keeps `eligibility_status` strictly separate from `draft_mode`.
- **Document Exports:** Complaint letters export as **PDF** (`documents/pdf_export.py`, ReportLab) and **DOCX** (`documents/docx_export.py`, `python-docx`).
- **Fail-Closed Hash-Chained Audit Log:** `audit.py` records SHA-256 hash-chained audit events for extraction, analysis, approvals, and drafting.
- **Session Auth & Upload Security:** CSPRNG bearer/cookie session tokens stored as SHA-256 hashes with expiry/revocation (`security/auth.py`), upload size/MIME/magic-byte checks (`document_security.py`), and PII redaction (`security/redaction.py`, `mask.py`).

---

## Local Setup & Development

### Prerequisites

- Python 3.12+ (container runtime uses `python:3.12-slim`)
- Node.js 20+ / 22+ and npm (Docker build stage uses `node:22-alpine`)
- Docker Desktop (verified locally with Docker `29.9.2`)
- Optional: `gcloud` CLI (required only for Gate C Cloud Run deployment; not currently installed on the local audit host)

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
# Backend (from workspace root)
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --port 8080

# Frontend (separate terminal)
cd frontend
npm ci
npm run dev
```

### Running Tests

```powershell
# Backend test suite (PowerShell)
$env:PYTHONPATH="backend"; python -m pytest backend/tests -q

# Frontend typecheck & production build
cd frontend
npm run build
```

### Docker Build & Run (Local Container Verification)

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
| `GEMINI_MODEL_EXTRACTION` | Configurable Gemini model ID for multimodal extraction | `gemini-3.5-flash-lite` |
| `GEMINI_MODEL_DRAFTING` | Configurable Gemini model ID for complaint drafting & explanations | `gemini-3.5-flash-lite` |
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

## Frozen API Contract

The 10 frozen endpoints are listed in [API_SPECIFICATION.md](docs/API_SPECIFICATION.md). The active app also exposes three supporting endpoints: authenticated audit history, session revocation, and approved draft download.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/cases` | Create a new borrower case session |
| `POST` | `/api/cases/{id}/documents` | Upload KFS, bank statement, or screenshot |
| `POST` | `/api/cases/{id}/extract` | Run multimodal Gemini extraction |
| `PATCH` | `/api/cases/{id}/extraction` | Save borrower corrections to extracted fields |
| `POST` | `/api/cases/{id}/analyze` | Run deterministic APR calculation & R1–R7 findings |
| `POST` | `/api/cases/{id}/approvals` | Record explicit borrower approval decisions |
| `POST` | `/api/cases/{id}/draft` | Generate grievance/RB-IOS draft (`403` if unapproved) |
| `GET` | `/api/cases/{id}` | Retrieve full case state, findings, and audit drawer |
| `POST` | `/api/sample` | Load synthetic **Case A** demo fixtures |
| `GET` | `/api/health` | Service liveness & config mode health check |

Active supporting endpoints (13 total routes in the deployed app):

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/cases/{id}/audit` | Authenticated append-only audit history and hash-chain status |
| `POST` | `/api/cases/{id}/auth/revoke` | Revoke the current borrower session |
| `GET` | `/api/cases/{id}/drafts/{draft_id}/download` | Download an approved draft as PDF or DOCX |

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
- **Private storage:** Production documents live in a private GCS bucket accessed via short-lived signed URLs.
- **Redaction:** PII and financial identifiers are redacted from application logs.
- **Prompt-injection defense:** Uploaded files are treated strictly as untrusted data.

See [SECURITY.md](docs/SECURITY.md) for the complete threat model and residual limitations.

---

## Cloud Run Deployment Target

| Setting | Target Value |
| --- | --- |
| **Container** | Multi-stage [`Dockerfile`](Dockerfile) (Node build -> Python slim non-root runtime) |
| **Port** | `$PORT` (default `8080`) |
| **Min instances** | `1` |
| **CPU / Memory** | `2 vCPU` / `1 GiB` |
| **Request timeout** | `120s` |
| **Healthcheck** | `GET /api/health` |

Full `gcloud run deploy` commands, Secret Manager wiring, Firestore/GCS setup, and IAM least-privilege checklists are in [DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Testing & Release Gates

True-To-Cost separates verification into three independent release gates (see ADR-011 in [DECISION_LOG.md](docs/DECISION_LOG.md) and [DEPLOYMENT.md](docs/DEPLOYMENT.md)):

| Gate | Scope | Current Status |
| --- | --- | --- |
| **Gate A — Local Verification** | Unit & integration tests, effective APR solver (`tol=1e-10`), `R1–R7` rules, 5-condition HTTP `403` approval gate, upload magic-byte checks, and frontend build (`npm run build`). | **Verified: 345 backend tests passed, 2 live-Gemini tests skipped without credentials, frontend build passed (1,608 modules)** |
| **Gate B — Container Verification** | Multi-stage Docker build (`true-to-cost:phase9`), non-root `appuser` (UID `10001`), `GET /api/health` healthcheck, `POST /api/sample` with bundled `data/synthetic/`, and static `frontend/dist` served on `$PORT`. | **Verified via Docker `29.9.2`** |
| **Gate C — Live Cloud & Live Gemini Verification** | Deployed Cloud Run revision, Secret Manager wiring, Firestore/GCS private bucket access, and live Gemini API round-trip against `GEMINI_API_KEY`. | **NOT VERIFIED** (requires `gcloud` CLI, GCP project, and `GEMINI_API_KEY`) |

---

## 90-Second Demo Flow (Case A)

1. **0–15s — Screen 1 (Upload):** Launch app, load synthetic **Case A** (or upload `kfs.pdf`, `statement.pdf`, `app_screenshot.png`). Note the `SYNTHETIC — FOR DEMO` stamp.
2. **15–35s — Screen 2 (Reading):** Show multimodal Gemini extraction across PDF, statement, and screenshot with exact `SourceRef` provenance. Optionally note borrower edit capability.
3. **35–60s — Screen 3 (Findings):** Reveal the deterministic engine's discrepancy: **Disclosed APR vs. Calculated APR**, undisclosed charges breakdown, and marketing claim mismatch ("Zero hidden charges"). Open the **Audit Drawer** to inspect the `compute_apr` tool trace.
4. **60–90s — Screen 4 (Approve & Draft):** Demonstrate the backend approval gate (blocked until approved), explicitly approve selected findings, and generate a formal bank grievance letter and RB-IOS eligibility-aware draft.

---

## Known Limitations

- **Live Cloud & Live Gemini not yet verified:** `gcloud` CLI is not installed, no GCP project/billing is configured, and live Gemini DNS/API access is unavailable in this environment (see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md)).
- **GCP persistence extras:** `google-cloud-firestore` and `google-cloud-storage` are declared in `backend/pyproject.toml` under `[gcp]` (not base `backend/requirements.txt`). Firestore/GCS runtime wiring is implemented in `store.py` and covered by mock-backed adapter tests; live cloud verification remains pending.
- **APR convention scope:** Primary RBI-compliant effective annualisation (`((1 + r_m)^12 - 1) * 100`, tol `1e-10`) is fixed by design, with nominal `12 * r_m * 100` displayed separately and explicitly labelled **"nominal"** only; irregular cash-flow XIRR is intentionally excluded.
- **Not a legal filing service:** Generated drafts require borrower review and manual submission through official lender or RBI Ombudsman portals.
- **In-memory fallback:** Dev/demo mode (`STORAGE_MODE=memory`) does not persist across container restarts and is not intended for real borrower documents.
