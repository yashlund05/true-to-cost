# Phase 9 — Regression, Frontend & E2E QA Report

- **Agent:** `p9c-qa-e2e` (AGENT-05 — Regression, Frontend & E2E QA Engineer)
- **Branch / Base HEAD:** `verify/phase-09-engineering-completion` (`6bb30ad`)
- **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`
- **Release Gate Scope (ADR-011):** **Local Verification ONLY** (no container build, no live cloud/`gcloud`, no `GEMINI_API_KEY` passed or committed)
- **External AI / Cloud Mode:** **demo fallback / mocked external** (`GEMINI_API_KEY=""`, `STORAGE_MODE="memory"`, `DEMO_FALLBACK_ENABLED="true"`)

> This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.

---

## Executive Summary

| Check | Result | Exit Code | Notes |
| --- | --- | --- | --- |
| Frontend TypeScript (`npx tsc --noEmit`) | **PASS** | `0` | Zero errors on merged `frontend/ui-redesign` (`6bb30ad`) |
| Frontend Production Build (`npm run build`) | **PASS** | `0` | `1608` modules transformed; built in `10.24s` |
| Frontend Test Script (`frontend/package.json`) | **NONE** | — | No `test` script configured in `frontend/package.json` |
| Backend Regression (credential-independent, post-`p9c-storage`) | **PASS** | `0` | **340 passed, 0 failed** in `25s` (2 live Gemini tests explicitly ignored) |
| Synthetic E2E Borrower Journey (`TestClient`, demo fallback) | **PASS** | `0` | All 9 steps passed including `403 APPROVAL_REQUIRED`, PDF/DOCX magic bytes, SHA-256 audit chain, and post-revoke `401` |
| Whitespace / Diff Hygiene (`git diff --check`) | **PASS** | `0` | Clean |

---

## 1. Frontend Build & Typecheck (`frontend/ui-redesign`, `6bb30ad`)

**Command:**
```powershell
Set-Location "c:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan\frontend"
npx tsc --noEmit; Write-Output "TSC_EXIT=$LASTEXITCODE"
npm run build; Write-Output "BUILD_EXIT=$LASTEXITCODE"
```

**Result:**
```text
TSC_EXIT=0

> true-to-cost-frontend@0.1.0 build
> tsc --noEmit && vite build

vite v6.4.6 building for production...
transforming...
✓ 1608 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.91 kB │ gzip:  0.52 kB
dist/assets/index-8fzixMpu.css   47.88 kB │ gzip:  8.86 kB
dist/assets/index-B6Kc4T-c.js   321.90 kB │ gzip: 87.28 kB
✓ built in 10.24s
BUILD_EXIT=0
```

**`frontend/package.json` scripts inspected:**
- `"dev": "vite"`
- `"build": "tsc --noEmit && vite build"`
- `"preview": "vite preview"`
- `"typecheck": "tsc --noEmit"`
- **Honest gap:** No automated frontend unit/component/Playwright `test` script exists in `frontend/package.json`.

---

## 2. Backend Credential-Independent Regression (`pytest`)

### 2.1 Post-`p9c-storage` Credential-Independent Run (Authoritative)

After `p9c-storage` completed its storage fixes (board `#124`), the suite was re-run with explicit empty env vars and `--ignore` on the two credential-dependent live Gemini tests so that zero live Gemini calls could execute:

**Command:**
```powershell
$env:GEMINI_API_KEY=""; $env:GEMINI_MODEL_EXTRACTION=""; $env:GEMINI_MODEL_DRAFTING=""; $env:PYTHONPATH="backend"
python -m pytest backend/tests --ignore=backend/tests/test_extract_golden.py --ignore=backend/tests/test_draft_live.py -q --tb=short
Write-Output "PYTEST_CRED_IND_EXIT=$LASTEXITCODE"
```

**Result:**
- **Duration:** `25s`
- **Exit code:** `0`
- **Count:** **340 passed, 0 failed** (4 × 72 + 52 = 340; matches `pytest --collect-only` total of 342 minus 2 ignored live tests).
- **Warnings:** 1 deprecation warning from `google.genai.types` (`_UnionGenericAlias` slated for removal in Python 3.17).

### 2.2 Collection Breakdown (`--collect-only -q`, exit `0`)

Total collected: **342 tests** across 25 test files:
- `test_analysis.py`: 5
- `test_api_integration.py`: 5
- `test_approval_gate.py`: 16
- `test_approvals.py`: 5
- `test_apr.py`: 38
- `test_backend_reliability.py`: 12
- `test_case_isolation.py`: 5
- `test_cashflows.py`: 37
- `test_dates.py`: 33
- `test_document_security.py`: 40
- `test_draft.py`: 11
- `test_draft_gate.py`: 7
- `test_draft_live.py`: 1 *(ignored — credential-dependent live Gemini smoke test)*
- `test_drafting.py`: 5
- `test_eligibility.py`: 16
- `test_explain.py`: 9
- `test_extract.py`: 3
- `test_extract_golden.py`: 1 *(ignored — credential-dependent live Gemini golden diff test)*
- `test_extraction.py`: 16
- `test_mask.py`: 34
- `test_routes_cases.py`: 3
- `test_rules.py`: 13
- `test_schemas.py`: 5
- `test_store.py`: 3
- `test_store_gcp.py`: 19 *(mocked — not live cloud)*

### 2.3 QA Finding on `.env` Loading & Test Isolation

During the initial baseline run (`Remove-Item Env:GEMINI_API_KEY` only, without `--ignore`), `backend/app/config.py:31` still read `.env` via Pydantic `BaseSettings(env_file=...)`. As a result, `tests/test_extract_golden.py::test_live_extract_matches_golden_financial_fields` appeared in the warnings summary rather than skipping. (The baseline run exited `0` in `1m49s` with no secret values logged.)
- **Recommendation (non-blocking):** For CI / offline regression scripts, always set `GEMINI_API_KEY=""` (explicit empty env var overrides `.env`) and pass `--ignore=backend/tests/test_extract_golden.py --ignore=backend/tests/test_draft_live.py` (or gate live tests behind an explicit pytest marker such as `@pytest.mark.live_gemini`).

---

## 3. End-to-End Synthetic Borrower Journey (**demo fallback / mocked external**)

Executed inline via `fastapi.testclient.TestClient` with no file edits and explicit env overrides (`APP_ENV=development`, `STORAGE_MODE=memory`, `DEMO_FALLBACK_ENABLED=true`, `GEMINI_API_KEY=""`, `GEMINI_MODEL_EXTRACTION=""`, `GEMINI_MODEL_DRAFTING=""`).

**Exit code:** `0` (`E2E_SUCCESS=True`, duration `1m47s`)

| Step | Endpoint / Action | HTTP | Key Verified Assertions |
| --- | --- | --- | --- |
| 1 | `GET /api/health` | `200` | `gemini_configured: false`, `storage_mode: "memory"`, `demo_fallback_enabled: true`, `durable: false` |
| 2 | `POST /api/sample` | `201` | `case_id: "case_sample_27ff47518c1e"`, `mode: "demo_fallback"` |
| 3 | `GET /api/cases/{id}` | `200` | `mode: "demo_fallback"`, `synthetic_badge: "SYNTHETIC — FOR DEMO"`, `disclosed_apr_effective_pct: 15.89`, `disclosed_apr_nominal_pct: 14.84`, `apr_effective_pct: 20.53`, `apr_nominal_pct: 18.82`, `apr_variance_bps: 464`, `total_undisclosed_charges_inr: 26720.0`, `findings_count: 10` |
| 4 | `POST /api/cases/{id}/draft` (0 approvals) | `403` | `error.code: "APPROVAL_REQUIRED"` |
| 5 | `POST /api/cases/{id}/approvals` | `200` | Approved `fnd_R1_f86d5fe3`; `status: "APPROVED"` |
| 6 | `POST /api/cases/{id}/draft` (`bank_grievance`) | `201` | `draft_id: "drf_9c34926e0ae1"`, `mode: "demo_fallback"`, `has_disclaimer: true`, `approval_id: "appr_4478606f602249"`, traceability keys `approved_finding_ids` & `evidence_refs` present |
| 7 | `GET /drafts/{draft_id}/download?format=pdf|docx` | `200` | PDF: `6550` bytes, magic `%PDF-`; DOCX: `37539` bytes, magic `PK` |
| 8 | `verify_audit_chain(case.audit_events)` | — | `valid: true`, `error: null`, `event_count: 4` (`SAMPLE_CASE_LOADED`, `DRAFT_BLOCKED_403`, `APPROVAL_RECORDED`, `DRAFT_CREATED`) |
| 9 | `POST /api/cases/{id}/auth/revoke` → `GET /api/cases/{id}` | `200` → `401` | Revoked session immediately rejected with HTTP `401` |

*(Note: During initial probe, sending `draft_type="lender_grievance"` without `finding_ids` returned `422 VALIDATION_ERROR` enforcing the enum `'bank_grievance' | 'rbi_ombudsman'` and required `finding_ids` schema; re-run with exact contract payload passed all 9 steps.)*

---

## 4. Diff & Whitespace Hygiene

**Command:**
```powershell
git diff --check; Write-Output "DIFF_CHECK_EXIT=$LASTEXITCODE"
git rev-parse --short HEAD; git branch --show-current
```

**Output:**
```text
DIFF_CHECK_EXIT=0
6bb30ad
verify/phase-09-engineering-completion
```

---

## 5. Release Gate Status (ADR-011)

- **Local Verification:** **PASS** (frontend tsc/build, 340/340 credential-independent backend pytest, 9/9 synthetic E2E journey in demo fallback mode, `git diff --check`).
- **Container Verification:** Not executed in this slice.
- **Live Cloud Verification:** Not executed in this slice (no `gcloud`, no live Firestore/GCS, no live `GEMINI_API_KEY` tests run in the authoritative verification).
