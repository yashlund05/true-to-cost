# True-To-Cost — Stage B Implementation Plan

> **Document Status:** Stage A Prep Complete — Stage B Gated on Build Window (2026-12-19 09:00 IST)  
> **Owner:** AGENT-02 (System Architecture)  
> **Precondition:** No application code (`backend/app/*.py`, `frontend/src/*`) is written before the Stage B build window opens and owner confirms go-ahead.

---

## 1. Stage B Phase Breakdown (Phases 2–10)

| Phase | Name | Primary Owner(s) | Key Deliverables | Verification Gate |
|---|---|---|---|---|
| **Phase 2** | Backend Skeleton & Frozen Config | **AGENT-06 (`backend-api`)** | `backend/app/config.py` (frozen `AppConfig` interface, ADR-009), `models.py`, `security.py` (CSPRNG hashed tokens), `storage/local_memory.py`, `main.py` | **Gate 1 (Local):** `GET /api/health` returns `200`; unit tests for session hash/expiry/revocation & IDOR 401/403 |
| **Phase 3** | Upload Validation & Storage | Backend + Security | `validation.py` (size 413, MIME/magic 415, SHA-256), `storage/firestore_gcs.py` | Valid PDF/PNG/JPG pass; renamed `.exe`/oversized rejected with 415/413 |
| **Phase 4** | Deterministic Financial Engine | Financial Lead | `finance/apr.py` (primary **effective APR** `((1+r_m)^12 - 1)*100`, `tol=1e-10`; nominal `12*r_m*100` labelled separately), `finance/rules.py` (R1–R7), `finance/eligibility.py` (RB-IOS 2026) | Matches `docs/apr_derivation.md` RBI Annex B/C & Case A exactly (0 bps drift) |
| **Phase 5** | Gemini Extraction & Tool Round-Trip | AI Lead | `ai/client.py`, `ai/extract.py` (parallel KFS/Statement/Screenshot using `prompts/*.md`), `ai/apr_tool.py` (`compute_apr` round-trip) | Live extraction or badged demo fallback; `ToolCallTrace` records real call ID + Python result |
| **Phase 6** | Approval Gate & Grounded Drafting | Backend + AI | `POST /api/cases/{id}/approvals`, `POST /api/cases/{id}/draft` (403 gate), bank grievance & RB-IOS prompts | Calling `/draft` before approval returns **403 `APPROVAL_REQUIRED`**; post-approval succeeds |
| **Phase 7** | Frontend Design System & App Shell | Frontend Lead | React/Vite/Tailwind/shadcn/ui shell, API client matching frozen `API_SPECIFICATION.md`, fallback mode badge | TypeScript strict compile clean; zero console errors; responsive layout |
| **Phase 8** | 4-Screen Borrower Journey + Audit Drawer | Frontend Lead | Screen 1 Upload, Screen 2 Reading & Verify, Screen 3 Findings & APR delta, Screen 4 Approve & Draft, Audit Drawer | Full Case A click-through (0–90s demo flow) works end-to-end |
| **Phase 9** | Security Hardening & E2E QA | Security + QA | Rate limiting, log redaction verification, prompt-injection tests, 10 adversarial checks from `SECURITY.md` | All pytest + frontend build + E2E smoke tests green |
| **Phase 10** | Cloud Run Packaging & Demo Rehearsal | Deploy Lead | Multi-stage `Dockerfile` build check, `gcloud run deploy` (once gcloud/Docker available), final dry-run | Container serves SPA + API on `:8080`, healthcheck green, 90s demo timed |

---

## 2. Build-Day Schedule (2026-12-19, 09:00–17:30 IST)

| Time (IST) | Block | Focus | Exit Milestone |
|---|---|---|---|
| **09:00 – 09:30** | Kickoff & Env Check | Verify `GEMINI_API_KEY`, Python/Node venvs, review frozen Stage A specs | `.env` ready; no contract disputes |
| **09:30 – 10:45** | Phase 2 + Phase 3 | FastAPI skeleton, Pydantic models, session auth, upload validator, storage adapter | `/api/health`, `/api/cases`, `/api/documents`, `/api/sample` green |
| **10:45 – 12:00** | Phase 4 | Pure-Python IRR solver, R1–R7 rules, RB-IOS eligibility tests against `golden.json` | Financial test suite 100% passing |
| **12:00 – 13:00** | Phase 5 (Part 1) | Parallel Gemini multimodal extraction + `PATCH /extraction` | Real extraction on `data/synthetic/*` + badged fallback |
| **13:00 – 13:30** | Lunch / Sync | Quick integration checkpoint on `API_SPECIFICATION.md` | Zero drift between backend & frontend types |
| **13:30 – 14:45** | Phase 5 (Part 2) + Phase 6 | Genuine `compute_apr` function-calling round-trip, approval gate (403), drafting | All 10 frozen endpoints live & tested |
| **14:45 – 16:00** | Phase 7 + Phase 8 | 4-screen UI, source highlights, APR comparison visual, Audit Drawer | Full end-to-end Case A journey works in browser |
| **16:00 – 16:45** | Phase 9 | Security checklist, adversarial tests (IDOR, 403 bypass, 413/415, injection) | QA sign-off in `INTEGRATION_LOG.md` |
| **16:45 – 17:30** | Phase 10 | Docker/Cloud Run build (or local production run), 90s demo rehearsal | Freeze for presentation |

---

## 3. Module Ownership Matrix (Stage B)

| Path | Owner Role | Notes |
|---|---|---|
| `backend/app/config.py` | **AGENT-06 (`backend-api`, ADR-009)** | Frozen `AppConfig` interface consumed by all agents (governs storage, auth, security, model IDs, deployment) |
| `backend/app/main.py`, `security.py`, `validation.py`, `audit.py` | Backend / Security | Single owner per file during build window; fail-closed hash-chained audit trail |
| `backend/app/storage/*` | Backend Lead | Abstract interface; prod Firestore/GCS vs dev local |
| `backend/app/finance/*` | Financial Lead | Zero LLM imports allowed; effective APR `((1+r_m)^12 - 1)*100` |
| `backend/app/ai/*`, `backend/app/prompts/*` | AI Lead | Strict prompt-injection framing & schema validation; consumes `config.py` |
| `frontend/src/api/*`, `frontend/src/types/*` | Frontend Lead | Strictly mirrors `docs/API_SPECIFICATION.md` |
| `frontend/src/pages/*`, `frontend/src/components/*` | Frontend Lead | Clean, restrained UI; no legal-advice wording |
| `backend/tests/*` | QA / Financial / Security | Independent QA verification (read-only on audited code, ADR-010) |
| `Dockerfile`, `docs/DEPLOYMENT.md` | Deploy Lead | Multi-stage build, non-root runtime |

---

## 4. Contract-Freeze Checkpoint & Three Separate Release Gates (ADR-010, ADR-011)

### 4.1 Pre-Stage B Contract-Freeze Checkpoint
Before any Stage B application code is merged across agents:
- Confirm `docs/API_SPECIFICATION.md`, `docs/DATA_MODEL.md`, `docs/apr_derivation.md`, `docs/COMPLAINT_ELIGIBILITY_SPEC.md`, and `AppConfig` (`backend/app/config.py`) are frozen.
- Coordinator exercises integration authority only (no silently rewriting another agent's owned module).

### 4.2 Three Separate Release Gates (Reported Independently)
| Gate | Scope | Exit Criteria |
|---|---|---|
| **Gate 1: Local Verification** | Host Python + Node runtime | `pytest` 100% green, `npm run build` / typecheck clean, all 5 negative security checks pass (`401`, `403 IDOR`, `413`, `415`, `403 APPROVAL_REQUIRED` for all 5 conditions), zero secrets tracked, Audit Drawer hash-chain valid |
| **Gate 2: Container Verification** | Local Docker multi-stage build | `docker build` succeeds cleanly, runs as non-root `appuser` (UID 10001) on `:8080`, `GET /api/health` green, SPA + `/api/sample` + `/api/draft` 403 gate verified inside container |
| **Gate 3: Live Cloud Verification** | Google Cloud Run + Firestore + private GCS + Secret Manager | Deployed revision healthy, Secret Manager wired, private bucket rejects unauthenticated GET (`403`), live Gemini extraction + `compute_apr` round-trip verified end-to-end |
