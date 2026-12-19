# Phase 9 Backend Regression & API Integrity Report

- **Agent:** `p9-backend` (AGENT-01, Backend Regression & API Integrity)
- **Branch:** `verify/phase-09-release-readiness` (HEAD `a3e302b`, synced with `origin/main` incl. Phase 6A.1 `9465a6a`)
- **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`
- **Date (UTC):** 2026-12-19
- **Release Gate Scope:** **Local Verification** only (Container Verification and Live Cloud Verification are separate release gates per ADR-011)
- **Overall Result:** **PASS** — zero failures, zero regressions, zero blockers identified

---

## 1. Summary Table

| # | Check | Command | Exit Code | Result / Counts | Duration |
|---|---|---|---|---|---|
| 1 | Bytecode compile | `python -m compileall -q backend/app` | `0` | Clean (no syntax errors) | `552 ms` |
| 2 | Full pytest suite | `$env:PYTHONPATH="backend"; python -m pytest backend/tests -v --tb=short` | `0` | **307 passed, 2 skipped, 1 warning** (309 collected) | `10.65 s` pytest (`14.403 s` wall) |
| 3a | Frontend typecheck | `Set-Location frontend; npx tsc --noEmit` | `0` | Clean (0 TS errors) | `6.024 s` |
| 3b | Frontend build | `Set-Location frontend; npm run build` | `0` | Built `dist/` (3.50 s Vite) | `7.649 s` |
| 4 | Diff whitespace | `git diff --check` | `0` | Clean | < 1 s |
| 5 | Inline `TestClient` smoke | `app.main:app` (health, sample Case A, 403 gate, 405, revoke→401) | `0` | All assertions passed | < 2 s |
| 6 | `9465a6a` compatibility | `git diff 9465a6a^..9465a6a -- backend/app/draft.py` + cross-check `case_service.py` / `main.py` | `0` | Compatible; no regression | — |

---

## 2. Backend Compile & Diff Checks

- `git status --short` showed only untracked `?? docs/phase-reports/PHASE_09_INITIAL_AUDIT.md` prior to creating this report.
- `git branch --show-current`: `verify/phase-09-release-readiness`
- `git log -n 5 --oneline`:
  - `a3e302b Merge branch 'main' of https://github.com/yashlund05/true-to-cost`
  - `9465a6a fix(phase6a1): clean charge labels, add post-guard borrower substitution, reason codes, fixture parity and live smoke test`
  - `d09ffe5 test(analysis): align cached extraction R1 debit count with Meridian FinServe (5)`
  - `29e6177 feat(phase6a): add approval gate with hash-chained audit, LetterFacts, guarded Gemini/template drafter, and draft router`
  - `eacd2de test(phase-2): verify deterministic APR and date engine`
- `git diff --check`: exit code `0`.
- `python -m compileall -q backend/app`: exit code `0` (`552 ms`).

---

## 3. Backend Pytest Suite (309 Collected)

- **Environment:** Python `3.14.6`, `pytest-9.1.1`, Windows (`win32`)
- **Command:** `$env:PYTHONPATH="backend"; python -m pytest backend/tests -v --tb=short`
- **Exit Code:** `0`
- **Totals:** `307 passed, 2 skipped, 1 warning in 10.65s` (wall time `14,403 ms`)

### Breakdown by Area / File

| Area / Phase | Test File | Passed | Skipped | Failed |
|---|---|---:|---:|---:|
| Phase 2 — Financial Engine | `backend/tests/test_apr.py` | 38 | 0 | 0 |
| Phase 2 — Financial Engine | `backend/tests/test_cashflows.py` | 37 | 0 | 0 |
| Phase 2 — Financial Engine | `backend/tests/test_dates.py` | 33 | 0 | 0 |
| Phase 3 — Extraction & Redaction | `backend/tests/test_extract.py` | 3 | 0 | 0 |
| Phase 3 — Extraction & Redaction | `backend/tests/test_extraction.py` | 16 | 0 | 0 |
| Phase 3 — Extraction & Redaction | `backend/tests/test_extract_golden.py` | 0 | 1 | 0 |
| Phase 3 — Extraction & Redaction | `backend/tests/test_mask.py` | 34 | 0 | 0 |
| Phase 5 — Rules, Analysis, Eligibility & Explain | `backend/tests/test_rules.py` | 13 | 0 | 0 |
| Phase 5 — Rules, Analysis, Eligibility & Explain | `backend/tests/test_analysis.py` | 5 | 0 | 0 |
| Phase 5 — Rules, Analysis, Eligibility & Explain | `backend/tests/test_eligibility.py` | 16 | 0 | 0 |
| Phase 5 — Rules, Analysis, Eligibility & Explain | `backend/tests/test_explain.py` | 9 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_approval_gate.py` | 16 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_approvals.py` | 5 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_draft.py` | 9 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_draft_gate.py` | 7 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_drafting.py` | 5 | 0 | 0 |
| Phase 6A — Approvals, Drafting, Gate & Live | `backend/tests/test_draft_live.py` | 0 | 1 | 0 |
| Security & Isolation | `backend/tests/test_document_security.py` | 40 | 0 | 0 |
| Security & Isolation | `backend/tests/test_case_isolation.py` | 5 | 0 | 0 |
| Schemas, Store & API Integration | `backend/tests/test_schemas.py` | 5 | 0 | 0 |
| Schemas, Store & API Integration | `backend/tests/test_store.py` | 3 | 0 | 0 |
| Schemas, Store & API Integration | `backend/tests/test_routes_cases.py` | 3 | 0 | 0 |
| Schemas, Store & API Integration | `backend/tests/test_api_integration.py` | 5 | 0 | 0 |
| **Total** | **23 files** | **307** | **2** | **0** |

### Skipped Tests & Warnings

- **Skipped (2):**
  - `backend/tests/test_draft_live.py` (1) — live Gemini smoke test skipped without live API key / opt-in env.
  - `backend/tests/test_extract_golden.py` (1) — golden live extraction test skipped without live API key / opt-in env.
- **Warning (1, third-party):**
  - `google\genai\types.py:42: DeprecationWarning: '_UnionGenericAlias' is deprecated and slated for removal in Python 3.17` (from `google-genai` under Python 3.14.6). Non-blocking.

---

## 4. Frontend Typecheck & Production Build

- `npx tsc --noEmit` (in `frontend/`): exit code `0`, `6,024 ms`.
- `npm run build` (in `frontend/`): exit code `0`, `7,649 ms` total (`vite v6.4.6`, `1590 modules transformed`, built in `3.50s`).
- **Bundle sizes:**
  - `dist/index.html`: `0.86 kB` (`gzip: 0.50 kB`)
  - `dist/assets/index-D8_IGt-T.css`: `22.59 kB` (`gzip: 4.79 kB`)
  - `dist/assets/index-CTH1Bzs8.js`: `247.92 kB` (`gzip: 69.46 kB`)

---

## 5. Ephemeral Inline `TestClient` Smoke Check (`app.main:app`)

1. **`GET /api/health`**
   - Status: **`200`**
   - Body: `{"status":"ok","version":"0.1.0","app_env":"development","storage_mode":"memory","durable":false,"gemini_configured":false,"demo_fallback_enabled":true,"timestamp":"2026-12-19T06:14:12Z"}`
   - Honest fallback badges present (`storage_mode: "memory"`, `durable: false`, `gemini_configured: false`, `demo_fallback_enabled: true`).

2. **`POST /api/sample` → `GET /api/cases/{id}`**
   - `POST /api/sample`: status **`201`**, `mode: "demo_fallback"`, `storage_mode: "memory"`, `synthetic_badge: "SYNTHETIC — FOR DEMO"`, `ttc_session` cookie issued.
   - `GET /api/cases/{id}`: status **`200`**, `10` findings, `approval: null`.
   - **Case A APR & Financial Verification (exact values):**
     - `apr_convention`: `EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10`
     - `disclosed_apr_effective_pct`: **`15.89`**%
     - `disclosed_apr_nominal_pct`: **`14.84`**% (`disclosed_apr_pct: 14.84`)
     - `apr_effective_pct`: **`20.53`**%
     - `apr_nominal_pct`: **`18.82`**%
     - `apr_variance_bps`: **`464`**
     - `monthly_irr`: `0.01568287801410265`
     - `net_disbursed_inr`: `467280.0`
     - `total_undisclosed_charges_inr`: **`26720.0`** (₹26,720)
     - `solver_converged`: **`true`** (`solver_iterations: 4`)
     - `stale`: `false`

3. **`POST /api/cases/{id}/draft` with 0 approvals**
   - Empty `{}` payload: HTTP `422 VALIDATION_ERROR` (schema rejects missing `draft_type`, `finding_ids`).
   - Invalid `draft_type` / extra `borrower_name` field: HTTP `422 VALIDATION_ERROR` (`extra_forbidden`, enum expects `'bank_grievance' | 'rbi_ombudsman'`).
   - Valid body (`{"draft_type": "bank_grievance", "finding_ids": ["fnd_R1_f86d5fe3"]}`): HTTP **`403 APPROVAL_REQUIRED`**
     - `details.reason_codes`: `["NO_APPROVAL", "UNAPPROVED_FINDING"]`
     - `details.violations`: condition `a` (`NO_APPROVAL`) + condition `e` (`UNAPPROVED_FINDING`).

4. **`POST /api/does-not-exist`**
   - Status: **`405`**
   - Body: `{"error":{"code":"HTTP_405","message":"Method Not Allowed","details":{},"request_id":"req_5121d0734d29"}}` (structured `ErrorEnvelope`).

5. **Session revocation (`auth/revoke`)**
   - `GET /api/cases/{id}/auth/revoke`: status **`404 NOT_FOUND`** (`API endpoint not found.`).
   - `POST /api/cases/{id}/auth/revoke`: status **`200`** (`{"status":"revoked","case_id":"..."}`).
   - Subsequent `GET /api/cases/{id}`: status **`401 UNAUTHORIZED`** (`Missing session token. Provide X-Case-Session, Bearer token, or session cookie.`).

---

## 6. Commit `9465a6a` Compatibility Audit

Commit `9465a6a` touched:
- `backend/app/draft.py` (+364 / -102 lines)
- `backend/app/routes/draft.py` (+19 lines / diffs)
- `backend/tests/test_analysis.py`, `test_draft.py`, `test_draft_gate.py`, `test_draft_live.py`

### Findings
- **No incompatibility with `backend/app/services/case_service.py`:** `case_service.py` imports `DraftBlockedError`, `DraftTraceabilityError`, and `generate_draft` from `app.draft`. Diff inspection of `9465a6a^..9465a6a -- backend/app/draft.py` confirms changes are scoped to Phase 6A helpers (`_collect_allowed_values`, `_clean_text_field`, `_validate_iso_date_field`, `validate_borrower_input`, `clean_charge_label`, `_extract_full_description`, `build_letter_facts`, `_validate_phase6_letters`, `_apply_borrower_substitution`, `draft_letters`). No signature or contract change broke `generate_draft`.
- **No incompatibility with tests:** `test_drafting.py` (5/5), `test_draft.py` (9/9), `test_draft_gate.py` (7/7), and `test_api_integration.py` (5/5) all pass.
- **Architectural note (pre-existing, non-blocking for current contract):** `backend/app/routes/draft.py` explicitly states in its module docstring that it is *unmounted* in `backend/app/main.py` to avoid colliding with the frozen inline routes (`POST /api/cases/{case_id}/draft` returning HTTP `201` with `DraftRequest` `extra="forbid"`). Any future decision to wire Phase 6A.1 borrower-detail substitution (`borrower_name`, `borrower_address`, etc.) into the mounted FastAPI route would require a coordinator-approved ADR and `docs/API_SPECIFICATION.md` update — out of scope for Phase 9 verification.

---

## 7. Blockers & Open Items

- **Blockers:** None.
- **Files modified:** Only `docs/phase-reports/PHASE_09_BACKEND_REPORT.md` (no application, engine, test, or frontend files modified).
