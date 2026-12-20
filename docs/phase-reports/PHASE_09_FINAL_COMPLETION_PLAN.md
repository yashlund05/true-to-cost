# Phase 9 — Final Engineering Completion Plan

- **Branch:** `verify/phase-09-engineering-completion`
- **Starting `main`:** `cf9b175` (verified ancestor)
- **Synced `origin/main`:** `6bb30ad` (includes Person 3's `frontend/ui-redesign` merge `5fb639e`)
- **Date:** `2026-12-19` (IST)
- **Docker daemon:** Running (`29.9.2`)

## Strict Exclusions
- **Gemini / Credentials:** Zero inspection, editing, rotation, or live credential tests. Do NOT touch `.env`.
- **Google Cloud Infrastructure:** Zero `gcloud` invocations, billing changes, API enablement, resource provisioning, or Cloud Run deployment.

## Exclusive Ownership Matrix (7 Agents)
| Agent | Name | Scope & Exclusive Ownership |
|---|---|---|
| `AGENT-00` | `coordinator` | `PHASE_09_FINAL_COMPLETION_PLAN.md`, `PHASE_09_FINAL_INTEGRATION_REPORT.md`, `PHASE_09_FINAL_BLOCKERS.md`, `PHASE_09_FINAL_STATUS.md` |
| `AGENT-01` | `p9c-storage` | **BLK-03** (`sessions_index` writes/deletes/transactions), **BLK-05** (async `store.get_store()`), `SEC-02` (`is_relative_to` in `store.py`); owns `backend/app/store.py`, `backend/tests/test_store.py`, `backend/tests/test_store_gcp.py`, `docs/phase-reports/PHASE_09_STORAGE_REPORT.md` |
| `AGENT-02` | `p9c-docker` | **BLK-04** (`[gcp]` deps in GCP-capable image build target); owns `Dockerfile`, `.dockerignore`, `backend/requirements-gcp.txt` (if needed), `docs/phase-reports/PHASE_09_DOCKER_FINAL_REPORT.md` |
| `AGENT-03` | `p9c-backend` | Backend integration, route registration, async/sync boundaries, unmounted routers guard; owns `backend/tests/test_backend_reliability.py`, `docs/phase-reports/PHASE_09_BACKEND_INTEGRATION_REPORT.md` |
| `AGENT-04` | `p9c-security` | Security/privacy regression (auth, approval gate, audit chain, PII, upload, CORS, unmounted routers); owns `docs/phase-reports/PHASE_09_SECURITY_FINAL_REPORT.md` |
| `AGENT-05` | `p9c-qa-e2e` | Credential-independent full regression, newly merged `frontend/ui-redesign` (`6bb30ad`) TypeScript + Vite build, E2E synthetic borrower journey; owns `docs/phase-reports/PHASE_09_E2E_REPORT.md` |
| `AGENT-06` | `p9c-auditor` | Strictly read-only adversarial audit; owns `docs/phase-reports/PHASE_09_FINAL_INDEPENDENT_AUDIT.md` |
