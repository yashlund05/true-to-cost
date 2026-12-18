# QA Report — True-To-Cost Stage B (AGENT-07)

- **Audit Role:** Independent QA & Adversarial Release Auditor (AGENT-07, strictly read-only on `backend/*` and `frontend/*`)
- **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`
- **Baseline Commit:** `98f10c9` (Stage A frozen)
- **Audited Commit:** `a4e44fd` (Stage B full-stack implementation, 69 files changed, +19,184 insertions)
- **Environment:** Windows (win32), Python `3.14.6`, Node `v26.4.0`, pytest `9.1.1`
- **Gate 1 Verdict:** **PASS** (148/148 backend tests, clean frontend build, all independent adversarial checks passed)

---

## 1. Automated Test Suite Results

Command: `$env:PYTHONPATH="backend"; python -m pytest backend/tests/ -v`

| Test Module | Count | Status |
|---|---:|---|
| `test_api_integration.py` | 5 | PASS |
| `test_approval_gate.py` | 16 | PASS |
| `test_apr.py` | 10 | PASS |
| `test_case_isolation.py` | 5 | PASS |
| `test_cashflows.py` | 30 | PASS |
| `test_document_security.py` | 40 | PASS |
| `test_drafting.py` | 5 | PASS |
| `test_eligibility.py` | 16 | PASS |
| `test_extraction.py` | 16 | PASS |
| `test_rules.py` | 5 | PASS |
| **Total** | **148** | **148 passed, 0 failed, 1 warning (6.01s)** |

Warning observed (non-blocking upstream dependency warning):
- `google/genai/types.py:42: DeprecationWarning: '_UnionGenericAlias' is deprecated and slated for removal in Python 3.17`

---

## 2. Frontend Typecheck & Production Build

Command: `Set-Location frontend; npm run build` (`tsc --noEmit && vite build`)

- **Exit Code:** `0`
- **Build Time:** `5.35s` (1,590 modules transformed)
- **Bundle Output:**
  - `dist/index.html` — `0.86 kB` (`gzip: 0.50 kB`)
  - `dist/assets/index-D8_IGt-T.css` — `22.59 kB` (`gzip: 4.79 kB`)
  - `dist/assets/index-CqDmDvdX.js` — `247.09 kB` (`gzip: 69.13 kB`)

---

## 3. Independent Ephemeral `TestClient` Verification

Executed directly against `app.main:app` with zero file modifications:

| Check | Endpoint / Method | Expected | Actual | Result |
|---|---|---|---|---|
| Health check | `GET /api/health` | HTTP `200`, honest runtime flags | `200`, `storage_mode="memory"`, `durable=false`, `gemini_configured=false`, `demo_fallback_enabled=true` | PASS |
| Sample case & APR engine | `POST /api/sample` -> `GET /api/cases/{id}` | Disclosed eff `15.89%` (`14.84%` nom), actual eff `20.53%` (`18.82%` nom), undisclosed `₹26,720`, `demo_fallback` | `201` -> `disclosed_apr_effective_pct=15.89`, `disclosed_apr_nominal_pct=14.84`, `apr_effective_pct=20.53`, `apr_nominal_pct=18.82`, `apr_variance_bps=464`, `total_undisclosed_charges_inr=26720.0`, `net_disbursed_inr=467280.0`, `solver_converged=True`, `mode="demo_fallback"`, `storage_mode="memory"`, `synthetic_badge="SYNTHETIC — FOR DEMO"`, `findings=10` | PASS |
| Approval gate (0 approvals) | `POST /api/cases/{id}/draft` | HTTP `403 APPROVAL_REQUIRED` | `403`, code `APPROVAL_REQUIRED`, reasons `['NO_APPROVAL', 'UNAPPROVED_FINDING']` | PASS |
| Cross-case isolation | `GET /api/cases/{cid2}` with `cid1` token | HTTP `403 FORBIDDEN` | `403`, code `FORBIDDEN` | PASS |
| Cross-case finding ID | `POST /api/cases/{id}/draft` with foreign finding ID (before & after approval) | HTTP `403` | `403`, code `APPROVAL_REQUIRED`, reason `UNKNOWN_OR_UNAPPROVED_FINDING` | PASS |
| Approve + draft + exports | `POST /approvals` -> `POST /draft` -> `GET /drafts/{did}/download?format=pdf\|docx` | Valid draft + disclaimer + valid `%PDF-` / `PK` bytes | Draft `201` (disclaimer verified: `"legal advice"` present); PDF `200` magic `b'%PDF-'` (`6,441` bytes, `application/pdf`); DOCX `200` magic `b'PK'` (`37,490` bytes, `application/vnd.openxmlformats-officedocument.wordprocessingml.document`) | PASS |
| Audit chain integrity | `verify_audit_chain(events)` | Valid chain passes; mutated event fails | Valid: `(True, None)` over 3 events; Tampered `summary`: `(False, 'Digest mismatch at sequence_no=1')` | PASS |
| Optimistic lock conflict | `PATCH /api/cases/{id}/extraction` with stale `expected_extraction_version` | HTTP `409 STALE_EXTRACTION_VERSION` | `409`, `STALE_EXTRACTION_VERSION` | PASS |
| Extraction edit invalidation | `PATCH /api/cases/{id}/extraction` (current version) | Increments `extraction_version`, invalidates analysis & approvals, blocks draft | `200`, `extraction_version`: `1 -> 2`, `status="EXTRACTION_VERIFIED"`, `analysis.stale=True`, `approval.stale=True`, subsequent draft `403 APPROVAL_REQUIRED` (`['STALE_APPROVAL_VERSION', 'SUPERSEDED_FINDING']`) | PASS |
| Token revocation | `POST /api/cases/{id}/auth/revoke` -> `GET /api/cases/{id}` | Subsequent GET returns HTTP `401` | Revoke `200`, subsequent GET `401 SESSION_REVOKED` | PASS |

---

## 4. Anti-Hardcoding Scan (`frontend/src`)

- Searched `frontend/src/components/*` for `20.53`, `18.82`, `26,720`, `26720`, `15.89`, `14.84`: **0 matches**.
- Searched `frontend/src` recursively for `gemini-`, `AIza`, `sk-`, `console.log`, `dangerouslySetInnerHTML`: **0 matches**.

---

## 5. Open Defects & Informational Notes

- **Critical / High / Medium Defects (P0–P2):** **0**
- **Informational Observations (P3 / Backlog):**
  - `INF-01`: Upstream `google.genai.types` emits one Python 3.14 `DeprecationWarning` (`_UnionGenericAlias`).
  - `INF-02`: Top-level `GET /api/cases/{id}` uses `mode: "demo_fallback"` and `storage_mode: "memory"` (plus `/api/health` `gemini_configured: false`) to signal non-live fallback rather than a top-level `is_live_gemini` boolean field. Consumers can determine live status unambiguously via `mode` and `/api/health`; adding an explicit `is_live_gemini` field can be tracked as a future ADR if desired.
