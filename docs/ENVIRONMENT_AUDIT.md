# Environment Audit — True-To-Cost

**Audit Date:** 2026-12-18 (~23:45 IST)  
**Auditor:** AGENT-00 (`docs-governance`)  
**Phase:** Stage A — Pre-Build Preparation (Build Window opens 2026-12-19 09:00 IST)

## 1. Host & Workspace

| Item | Verified Status | Notes |
| --- | --- | --- |
| Operating System | Windows | PowerShell 5.1 shell environment |
| Active Workspace | `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan` | Initially empty prior to Stage A prep |
| Expected Path (`D:\true-to-cost`) | **Does not exist** | Documented fallback recorded in ADR-001 |

## 2. Missing Source / Reference Documents

The following referenced planning and governance documents were **not found** in the active workspace at audit time:

- `01_PLAN_TEAM3.md`
- `02_PLAN_SOLO.md`
- `MASTER_PLAN.md`
- `apr_derivation.md` (to be newly derived in `docs/apr_derivation.md` by AGENT-03)
- `GEMINI.md` (created in Stage A by AGENT-00)
- `AGENTS.md` (created in Stage A by AGENT-00)

Governance impact and authority fallback are recorded in ADR-002.

## 3. Toolchain Verification

| Tool | Version / Status | Readiness |
| --- | --- | --- |
| `git` | `2.53.0` | Ready |
| `python` | `3.14.6` | Ready |
| `pip` | `26.1.2` | Ready |
| `node` | `v26.4.0` | Ready |
| `npm` | `11.17.0` | Ready |
| `gh` CLI | Installed | Ready (verify auth before remote ops) |
| `docker` | `29.9.2` CLI installed | **Daemon stopped** — start Docker Desktop before local container builds |
| `gcloud` CLI | **NOT installed** | Required before Cloud Run / Secret Manager / IAM deployment |

## 4. Environment Variables & Secrets

| Variable Category | Status at Audit | Action Required |
| --- | --- | --- |
| `GEMINI_API_KEY` | **Not set** | Set locally in `.env` (gitignored) or Secret Manager before live extraction tests |
| GCP Project / Region / Credentials (`GOOGLE_CLOUD_PROJECT`, `GOOGLE_APPLICATION_CREDENTIALS`, etc.) | **Not set** | Configure before Firestore / GCS / Cloud Run deployment |

> [!WARNING]
> Do not commit API keys, service account JSON files, or `.env` files to version control. Use `.env.example` for placeholder documentation only.

## 5. Build-Window Gate

- **Current Local Time:** 2026-12-18 (~23:45 IST)
- **Build Window Opens:** 2026-12-19 09:00 IST
- **Permitted Now (Stage A):** Documentation, regulatory research, architecture/API specs, mathematical derivations, prompt templates, synthetic fixtures, and deployment scaffolding only.
- **Blocked Until Build Window (Stage B):** Application logic code (`backend/app/*.py`, `frontend/src/*`, tests against production code, live deployments).

## 6. Remediation Checklist Before Stage B / Cloud Deploy

1. Start Docker Desktop daemon to enable local multi-stage container build verification.
2. Install Google Cloud SDK (`gcloud`) and authenticate for Cloud Run, Secret Manager, Firestore, and private GCS setup.
3. Provision `GEMINI_API_KEY` in local `.env` and Secret Manager (production).
4. Confirm whether any original planning docs (`01_PLAN_TEAM3.md`, `02_PLAN_SOLO.md`, `MASTER_PLAN.md`) will be provided or whether Stage A docs serve as the sole authoritative baseline.
