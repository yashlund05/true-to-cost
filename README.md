# True-To-Cost

> **Gemini reads. Code calculates. You approve.**

True-To-Cost is an AI-assisted loan transparency and grievance-preparation web application for Indian borrowers. It compares what a lender disclosed in a Key Fact Statement (KFS) against what was actually deducted in a bank statement and promised in app screenshots, computes the true Annual Percentage Rate (APR) deterministically in Python, and helps borrowers prepare accurate, human-approved complaints.

> **Disclaimer:** True-To-Cost is a financial analysis and complaint-preparation assistance tool. It does not replace professional financial or legal advice.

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

## Local Setup & Development

> **Build-Window Note:** During Stage A (pre-build preparation), only documentation, prompt templates, synthetic fixtures, and deployment scaffolding exist. Application code (`backend/app/*.py`, `frontend/src/*`) is implemented in Stage B.

### Prerequisites

- Python 3.12+ (local audit recorded Python 3.14.6)
- Node.js 20+ / 22+ and npm (local audit recorded Node v26.4.0, npm 11.17.0)
- Optional: Docker Desktop (for local container builds)
- Optional: `gcloud` CLI (for Cloud Run deployment)

### Environment Setup

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Set `GEMINI_API_KEY` and a cryptographically random `SESSION_SECRET` in `.env` (never commit `.env`).
3. Keep `STORAGE_MODE=memory` and `DEMO_FALLBACK_ENABLED=true` for local development without GCP credentials.

### Running Locally (once Stage B code is implemented)

```bash
# Backend (from workspace root)
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8080

# Frontend (separate terminal)
cd frontend
npm ci
npm run dev
```

---

## Environment Configuration

All runtime configuration is driven by environment variables documented in [`.env.example`](.env.example):

| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `GEMINI_API_KEY` | Gemini API credential (Secret Manager in prod) | placeholder |
| `GEMINI_MODEL_EXTRACTION` | Configurable Gemini model ID for multimodal extraction | `gemini-2.5-flash` |
| `GEMINI_MODEL_DRAFTING` | Configurable Gemini model ID for complaint drafting | `gemini-2.5-flash` |
| `STORAGE_MODE` | Persistence backend (`memory` or `gcp`) | `memory` |
| `GCS_BUCKET` | Private GCS bucket for uploaded documents (`gcp` mode) | placeholder |
| `FIRESTORE_DATABASE` | Firestore database ID (`gcp` mode) | `(default)` |
| `APP_ENV` | Runtime mode (`development`, `staging`, `production`) | `development` |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:5173,http://127.0.0.1:5173` |
| `SESSION_SECRET` | Secret for signing case session tokens | random >= 32 bytes |
| `MAX_UPLOAD_MB` | Maximum single uploaded document size | `10` |
| `DEMO_FALLBACK_ENABLED` | Allow `/api/sample` and badged fallback mode | `true` |

---

## Gemini Configuration & Grounding

- **No hardcoded model IDs:** Model selection is read exclusively from `GEMINI_MODEL_EXTRACTION` and `GEMINI_MODEL_DRAFTING`.
- **Deterministic tool round-trip:** During analysis, Gemini invokes the declared `compute_apr` function tool. The Python engine computes the authoritative APR and returns the result with matching call ID; the model cannot override the figure.
- **Extraction hygiene:** Multimodal extraction runs with temperature `0` where supported, enforces `SourceRef` provenance, and frames uploaded document content as untrusted data to resist prompt injection.
- **Transparent fallbacks:** When Gemini is unavailable or `STORAGE_MODE=memory` is active, responses and UI views display an explicit fallback badge.

See [GEMINI_INTEGRATION.md](docs/GEMINI_INTEGRATION.md) and `backend/app/prompts/`.

---

## Frozen API Contract

All 10 endpoints are frozen in [API_SPECIFICATION.md](docs/API_SPECIFICATION.md):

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
| **1. Local Verification** | Unit tests (`pytest` for exact effective APR solver at `1e-10`, fee reconciliation, RB-IOS eligibility rules, `403` approval gate, magic-byte validation), API contract & `golden.json` integration tests, and 4-screen UI E2E checks running locally. | Pending Stage B code |
| **2. Container Verification** | Multi-stage Docker build succeeds, non-root `appuser` (UID `10001`) executes cleanly, `GET /api/health` returns `200`, `POST /api/sample` loads bundled `data/synthetic/` fixtures, and static `frontend/dist` serves on `$PORT`. | Blocked (Docker daemon stopped) |
| **3. Live Cloud Verification** | Deployed Cloud Run revision passes smoke tests (`/api/health`, `/api/sample`, `403` draft gate, `413`/`415` upload rejections), Secret Manager wiring verified, Firestore/GCS private bucket access confirmed, and Cloud Logging shows zero leaked PII/secrets. | Blocked (`gcloud` CLI not installed) |

---

## 90-Second Demo Flow (Case A)

1. **0–15s — Screen 1 (Upload):** Launch app, load synthetic **Case A** (or upload `kfs.pdf`, `statement.pdf`, `app_screenshot.png`). Note the `SYNTHETIC — FOR DEMO` stamp.
2. **15–35s — Screen 2 (Reading):** Show multimodal Gemini extraction across PDF, statement, and screenshot with exact `SourceRef` provenance. Optionally note borrower edit capability.
3. **35–60s — Screen 3 (Findings):** Reveal the deterministic engine's discrepancy: **Disclosed APR vs. Calculated APR**, undisclosed charges breakdown, and marketing claim mismatch ("Zero hidden charges"). Open the **Audit Drawer** to inspect the `compute_apr` tool trace.
4. **60–90s — Screen 4 (Approve & Draft):** Demonstrate the backend approval gate (blocked until approved), explicitly approve selected findings, and generate a formal bank grievance letter and RB-IOS eligibility-aware draft.

---

## Known Limitations

- **Current host environment gap:** `gcloud` CLI is not installed and the Docker daemon is stopped on the local Windows audit machine (see [ENVIRONMENT_AUDIT.md](docs/ENVIRONMENT_AUDIT.md) and [DEPLOYMENT.md](docs/DEPLOYMENT.md)).
- **APR convention scope:** Primary RBI-compliant effective annualisation (`((1 + r_m)^12 - 1) * 100`, tol `1e-10`) is fixed by design, with nominal `12 * r_m * 100` displayed separately and explicitly labelled **"nominal"** only; irregular cash-flow XIRR is intentionally excluded.
- **Not a legal filing service:** Generated drafts require borrower review and manual submission through official lender or RBI Ombudsman portals.
- **In-memory fallback:** Dev/demo mode (`STORAGE_MODE=memory`) does not persist across container restarts and is not intended for real borrower documents.
