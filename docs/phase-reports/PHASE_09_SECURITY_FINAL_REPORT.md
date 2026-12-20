# Phase 9 Security & Privacy Final Audit Report

**Agent:** AGENT-04 (`p9c-security`, Security & Privacy Auditor)  
**Branch:** `verify/phase-09-engineering-completion`  
**Audited HEAD:** `6bb30ad` (`Merge branch 'frontend/ui-redesign'`)  
**Scope:** Read-only security & privacy audit across codebase (no `.env` access, no API keys inspected/printed, no `gcloud`/live cloud commands invoked).

## Executive Verdict

**PASS (with 1 minor informational copy note, 0 Critical/High/Medium defects)**

All credential-independent security tests passed (**66 passed / 0 failed**). No secrets, API keys, PII, dangerous DOM sinks, or unsafe external links were found in tracked files (including the newly merged `frontend/src/*` and `frontend/public/images/*` from `6bb30ad`). The active `backend/app/main.py` enforces authentication, session revocation, case-ownership IDOR `403`, the 5-condition ADR-007 HTTP `403` approval gate, fail-closed SHA-256 hash-chained audit events, upload validation, PII redaction, and CORS wildcard stripping. Unmounted legacy routers remain unmounted.

> [!NOTE]
> `bandit` is not installed in the local Python environment (`BANDIT_NOT_INSTALLED`). Manual static inspection and `git grep` secret/sink scans were performed instead.

---

## 1. Test Execution Results (Credential-Independent)

Command:
```powershell
$env:PYTHONPATH="backend"; python -m pytest backend/tests/test_approval_gate.py backend/tests/test_case_isolation.py backend/tests/test_document_security.py backend/tests/test_approvals.py -v
```

| Test Module | Result | Count |
| --- | --- | --- |
| `backend/tests/test_approval_gate.py` | PASS | 16 |
| `backend/tests/test_case_isolation.py` | PASS | 5 |
| `backend/tests/test_document_security.py` | PASS | 40 |
| `backend/tests/test_approvals.py` | PASS | 5 |
| **Total** | **PASS** | **66 passed (34.25s)** |

- **Bandit SAST:** Not installed locally (`BANDIT_NOT_INSTALLED`); no counts available.

---

## 2. Secret, PII, & Frontend Redesign Audit (`6bb30ad`)

1. **Tracked sensitive filenames:** `git ls-files` (excluding `.env`) returned **0** sensitive filenames (`.env`, `.pem`, `.pfx`, `.p12`, secret/credential files).
2. **Secret & dangerous DOM sink scan (`git grep`, excluding `.env*` and `*.md`):** **0 matches** for:
   - Google (`AIza...`), OpenAI (`sk-...`), GitHub (`ghp_...`), AWS (`AKIA...`), and private key headers (`-----BEGIN ... KEY-----`).
   - `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `document.write`, `eval(`, `new Function`, `javascript:`, and `target="_blank"`.
3. **Frontend URLs, storage, and sinks (`frontend/src/`):**
   - No hardcoded `http://`, `https://`, `mailto:`, `tel:`, `window.open`, `localStorage`, or `document.cookie` usage.
   - `window.sessionStorage` is used solely for `SESSION_TOKEN_KEY` and `ACTIVE_CASE_ID_KEY` in `frontend/src/services/api.ts`.
   - `fetch(path, ...)` is centralized in `frontend/src/services/api.ts`.
4. **Fake hero stats, legal claims, & PII scan (`frontend/src/`):**
   - **0** PII matches (`@gmail.com`, `@yahoo.com`, `@outlook.com`, `+91...`, PAN pattern).
   - **0** fake hero numbers in `DashboardView.tsx` (displays `0` active cases, `—` APR, `—` undisclosed charges, and live runtime mode from `/api/health`).
   - Mandatory legal disclaimer is preserved verbatim in `frontend/src/types/api.ts:42`.
   - Untrusted-upload warning is displayed in `frontend/src/components/UploadStep.tsx:514`.
5. **New image assets (`frontend/public/images/*`):** All 3 assets are valid JPEG files (`FF D8 FF E0` magic bytes) with reasonable sizes:
   - `hero-banner.jpg` — 589,050 bytes
   - `journey-mountain.jpg` — 578,496 bytes
   - `vault-promo.jpg` — 429,566 bytes

---

## 3. Active `backend/app/main.py` Security Controls

| Control | Location | Verification |
| --- | --- | --- |
| **Auth & Session Lifecycle** | `backend/app/security/auth.py`, `backend/app/dependencies.py` | 256-bit CSPRNG token (`secrets.token_urlsafe(32)`), SHA-256 hash stored only, constant-time `hmac.compare_digest` verification, TTL expiry enforcement, `HttpOnly`, `SameSite=Lax`, `Secure` (in production) session cookie. |
| **Session Revocation** | `backend/app/main.py:519-539` | `POST /api/cases/{case_id}/auth/revoke` marks session revoked, writes `SESSION_REVOKED` audit event, deletes cookie; revoked tokens fail with HTTP `401` (`SESSION_REVOKED`). |
| **IDOR Protection (`403`)** | `backend/app/dependencies.py:172-180` | Explicit `session.case_id != case_id` binding returns HTTP `403` (`FORBIDDEN`) on `/api/cases/{case_id}*` routes. Verified by `test_case_isolation.py`. |
| **5-Condition Approval Gate (`403`)** | `backend/app/security/approval_gate.py`, `backend/app/services/case_service.py:724-747` | Rejects `POST /api/cases/{case_id}/draft` with HTTP `403` (`APPROVAL_REQUIRED`) for missing/zero/unconfirmed approval, cross-case finding IDs, rejected/superseded findings, stale `analysis_version`, and unapproved/pending/unknown IDs; logs `DRAFT_BLOCKED_403` audit event. Verified by `test_approval_gate.py`. |
| **Fail-Closed Hash-Chained Audit** | `backend/app/audit.py`, `backend/app/main.py:196-203` | Strictly monotonic `sequence_no`, genesis `"0"*64`, SHA-256 over canonical JSON + `prev_hash`. `AuditWriteError` aborts operations with HTTP `500` (`AUDIT_PERSISTENCE_FAILED`). `case_service.py` calls `self._audit.log_event(...)` across 12 lifecycle transitions. |
| **Upload Validation** | `backend/app/main.py:354`, `backend/app/services/case_service.py:249-308` | Reads bounded by `max_upload_bytes + 1`; validates size, extension, MIME, magic bytes, and path hygiene. Verified by 40 tests in `test_document_security.py`. |
| **PII & Secret Redaction** | `backend/app/security/redaction.py`, `backend/app/audit.py:58-73` | Redacts sensitive headers, keys, API keys (`AIza...`, `sk-...`), bearer tokens, `ttc_session`, emails, PAN, Aadhaar, Indian phone numbers, bank account numbers (last 4 digits kept), and raw statement lines before audit persistence. |
| **CORS `*` Stripping** | `backend/app/config.py:107-110`, `backend/app/main.py:162-168` | `cors_origin_list` strips wildcard `"*"` because `allow_credentials=True` is enabled. |
| **Security Headers** | `backend/app/main.py:133-143` | Sets `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`. |
| **Error Hygiene** | `backend/app/main.py:174-221` | Standardized `ErrorEnvelope`; unhandled exceptions return generic `INTERNAL_ERROR` with no stack traces leaked. |

---

## 4. Unmounted Legacy Routers Check

`git grep -n -E "include_router|routes\.cases|routes\.draft|from app\.routes" backend/app/` confirmed:
- `backend/app/routes/cases.py` and `backend/app/routes/draft.py` are **not** mounted or imported by `backend/app/main.py` (only referenced in `backend/app/routes/__init__.py`).

---

## 5. Findings Summary

| Severity | Count | Details |
| --- | --- | --- |
| Critical | 0 | — |
| High | 0 | — |
| Medium | 0 | — |
| Low | 0 | — |
| Informational | 1 | `frontend/src/components/DashboardView.tsx:257` uses the label `"Security Guarantee"` to introduce the Hard 403 Approval Gate card. Not a legal outcome guarantee, but consider softer wording (e.g., `"Approval Control"` or `"Security Gate"`) in a future polish pass. |

*(Release Gate Note per ADR-011: This report covers **Local Verification** static & credential-independent security checks only. Container Verification and Live Cloud Verification are separate gates.)*
