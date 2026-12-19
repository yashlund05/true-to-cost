# Phase 9 — Security, Privacy & Release Safety Report

- **Agent:** AGENT-04 (`p9-security`)
- **Branch / HEAD:** `verify/phase-09-release-readiness` @ `a3e302b`
- **Audit Mode:** Read-only code & config audit + static analysis (`bandit 1.9.4`) + tracked-file secret scan
- **Date:** 2026-12-19

## Security Verdict

**PASS WITH CONDITIONS (No Critical or High findings in the active `app.main:app` surface; 1 High latent gap in unmounted routers if wired in without auth/rate-limiting).**

| Severity | Count | Summary |
| :--- | :---: | :--- |
| **Critical** | 0 | No leaked secrets, no auth bypass in active `main.py`, no 403 approval-gate bypass. |
| **High** | 1 | Unmounted routers (`backend/app/routes/cases.py` & `backend/app/routes/draft.py`) lack `authenticate_case_owner` and `enforce_rate_limit` — safe today only because neither is mounted in `main.py`. |
| **Medium** | 1 | `LocalFileCaseStore` / local path check (`backend/app/store.py:297, 305`) uses `str.startswith(...)` instead of `Path.is_relative_to(...)` (low exploitability given `build_storage_key` regex validation, but worth hardening). |
| **Low** | 6 | Bandit `1.9.4` findings (all Low/High-confidence, non-exploitable / false-positive or defensive cleanup: `B311`, `B406`, `B101` ×3, `B112`). |
| **Info** | 2 | `pip-audit`, `safety`, `semgrep` not installed in host Python environment (no auto-install performed); `CORS` wildcard stripping verified. |

---

## 1. Tracked-File Secret & Env Hygiene Scan

Scanned all files returned by `git ls-files` (excluding binary media `.png`, `.jpg`, `.jpeg`, `.pdf`, `.ico`, `.woff`, `.woff2`) against regexes for:
- Google API keys (`AIza...`)
- GitHub tokens (`ghp_...`, `gho_...`, `ghu_...`, `ghs_...`, `ghr_...`)
- OpenAI/generic keys (`sk-...`, `sk-proj-...`)
- AWS access keys (`AKIA...`)
- Private key headers (`-----BEGIN ... PRIVATE KEY-----`)
- Slack tokens (`xox[baprs]-...`)
- JWTs (`eyJ...eyJ...eyJ...`)

**Result:**
- Tracked env/key files: **`['.env.example']` only** (placeholders only — no `.env`, `.pem`, `.key`, `.p12`, `.pfx`).
- Secret pattern hits: **`0`**.

---

## 2. `.gitignore` & `.dockerignore` Audit

| Path / Pattern | `.gitignore` | `.dockerignore` | Status |
| :--- | :---: | :---: | :--- |
| `.env` & `.env.*` | Lines 8–13 | Lines 17–18 | Excluded |
| `!.env.example` | Line 14 | Line 19 | Preserved |
| `*.pem`, `*.key`, `*service-account*.json`, `credentials*.json` | Lines 15–21 | Lines 20–23 | Excluded |
| `backend/.local_storage/` & `.local_storage/` | Lines 81–82 | Lines 67–68 | Excluded |
| `node_modules/` & `frontend/dist/` | Lines 52–53 | Lines 26–27 | Excluded |
| Python caches (`.venv/`, `__pycache__/`, `.pytest_cache/`, etc.) | Lines 26–47 | Lines 36–47 | Excluded |
| `data/synthetic/` | Tracked (demo fixtures) | Intentionally included | Verified |

---

## 3. Authentication, Token Handling & IDOR Protection

Verified in `backend/app/security/auth.py` and `backend/app/dependencies.py`:
- **Entropy:** `secrets.token_urlsafe(32)` (`TOKEN_BYTES = 32`, 256-bit CSPRNG entropy) — `auth.py:20, 86–88`.
- **Storage:** Only lowercase SHA-256 hex digest (`token_hash`) is persisted server-side — `auth.py:91–95`.
- **Comparison:** Constant-time `hmac.compare_digest` for both token hash (`auth.py:98–105`) and case ownership (`auth.py:146–152`).
- **TTL & Expiry:** Default 24h (`DEFAULT_SESSION_TTL_HOURS = 24`), missing/invalid/expired timestamps fail closed (`auth.py:19, 115–138`).
- **Revocation:** Checked before access (`auth.py:141–143, 189–195`; `dependencies.py:152–160`). Endpoint `POST /api/cases/{case_id}/auth/revoke` revokes session, appends audit event, and clears cookie (`main.py:519–539`).
- **Ownership / IDOR:** `authenticate_case_owner` (`dependencies.py:122–193`) validates token, revocation, expiry, and `session.case_id != case_id` → HTTP `403`.
- **Cookies:** `httponly=True`, `samesite="lax"`, `secure=config.is_production`, `max_age=session_ttl_hours * 3600` (`main.py:101–109`).
- **Security Headers:** `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` (`main.py:133–142`).

---

## 4. Inline `main.py` Routes vs. Unmounted Routers (`routes/cases.py` & `routes/draft.py`)

Verified via `git grep -n -E "routes\.cases|routes\.draft|include_router" backend/app/`:
- Only `backend/app/routes/__init__.py` imports `app.routes.cases`.
- **`backend/app/main.py` does NOT mount `routes/cases.py` or `routes/draft.py`**, and does not call `include_router(...)`.

### Security Gap (HIGH — Latent if Mounted)
If a future commit wires either unmounted router into `main.py` as-is:
- **`backend/app/routes/cases.py`:**
  - `POST /api/cases/{case_id}/documents`, `POST /api/cases/{case_id}/extract`, `GET /api/cases/{case_id}`, `POST /api/cases`, `POST /api/sample` all lack `authenticate_case_owner` (IDOR / unauthenticated case access) and `enforce_rate_limit`.
  - Uses inline magic-byte check rather than `app.document_security.validate_upload` (missing PDF active-token checks `/JavaScript`, `/JS`, `/Launch` and forbidden header checks).
- **`backend/app/routes/draft.py`:**
  - `POST /api/cases/{case_id}/approvals`, `POST /api/cases/{case_id}/draft`, `GET /api/cases/{case_id}/audit` all lack `authenticate_case_owner` and `enforce_rate_limit`.

**Active `main.py` inline routes:** All `/api/cases/{case_id}*` endpoints enforce `Depends(authenticate_case_owner)`, and `POST /api/cases`, `/api/sample`, `/documents`, `/extract`, `/analyze`, `/draft` all call `enforce_rate_limit(...)`.

---

## 5. Upload Validation, PII Redaction, Approval Gate, Audit, CORS & RB-IOS 2026

| Control | File(s) | Verification |
| :--- | :--- | :--- |
| **Upload Validation** | `backend/app/document_security.py` | Size limit (`MAX_UPLOAD_MB`, default 10 MB, max 5 files/request → `413`), allowlist (`.pdf`, `.png`, `.jpg`, `.jpeg` + MIME match → `415`), magic bytes (`%PDF-`, PNG, JPEG), PDF header & `%%EOF` check, rejects `/JavaScript`, `/JS`, `/Launch`, rejects `MZ`/`ELF`/`PK\x03\x04`/`#!`/HTML/SVG/XML/PHP, path-traversal filename sanitization, SHA-256 digest. |
| **PII Redaction & Masking** | `backend/app/security/redaction.py`, `backend/app/mask.py` | Redacts sensitive headers (`Authorization`, `Cookie`, `Set-Cookie`, `X-Case-Session`, `X-API-Key`), `AIza...`/`sk-...` keys, Bearer tokens, `ttc_session`, PAN, Aadhaar, Indian mobile numbers, emails, bank/loan account numbers (keeping last 4), and raw statement lines. `mask_text` is pure and idempotent. |
| **5-Condition HTTP 403 Approval Gate** | `backend/app/security/approval_gate.py`, `backend/app/approvals.py` | `validate_approval_gate` / `enforce_approval_gate` enforce all 5 ADR-007 conditions (`(a)` zero approved / unconfirmed accuracy, `(b)` cross-case finding IDs, `(c)` rejected / `SUPERSEDED` / stale findings, `(d)` stale `analysis_version`, `(e)` unapproved / unknown findings) and raise `ApprovalGateError` (HTTP `403`, `APPROVAL_REQUIRED`). `approvals.py` provides hash-chained single-path `get_approved_findings(case)` with per-case `RLock` and `ANALYSIS_CHANGED` (`409`) check. |
| **Fail-Closed Hash-Chained Audit** | `backend/app/audit.py` | Strictly monotonic `sequence_no`, `prev_hash` link (`GENESIS_PREV_HASH`), SHA-256 over canonical JSON + `prev_hash`, PII redaction before persistence, fail-closed `AuditWriteError` → HTTP `500 AUDIT_PERSISTENCE_FAILED` (`main.py:196–203`), and `verify_audit_chain`. |
| **CORS Wildcard Stripping** | `backend/app/config.py:107–110`, `main.py:162–168` | `cors_origin_list` strips any `"*"` entry because `allow_credentials=True` is enabled. |
| **RB-IOS 2026 Separation** | `backend/app/eligibility.py`, `backend/app/draft.py`, `backend/app/documents/{pdf,docx}_export.py` | `eligibility_status` (`ELIGIBLE` / `NOT_YET_ELIGIBLE` / `INELIGIBLE` / `NEEDS_MORE_INFORMATION`) is kept strictly separate from `draft_mode` (`PRELIMINARY_DRAFT` / `READY_TO_FILE`) in deterministic Python. Prompts and exporters enforce `PRELIMINARY DRAFT — DO NOT FILE YET` banners when not ready to file. |

---

## 6. Local Storage Path-Prefix Finding (Medium)

In `backend/app/store.py` (lines `297` and `305`), `get_document_bytes` and `delete_document_bytes` check:
```python
if not str(full).startswith(str(self._base_dir.resolve())):
```
Recommend hardening to `full.is_relative_to(self._base_dir.resolve())` (matching `main.py:559`) to prevent sibling-directory prefix collisions (e.g., `.local_storage_other`). Current exploitability is low because `build_storage_key` validates IDs and filenames with strict regexes.

---

## 7. Static Analysis & Installed Scanners

- **Installed security tools (`python -m pip list`):** `bandit 1.9.4` (no `pip-audit`, `safety`, or `semgrep` installed; none were installed per audit rules).
- **Command:** `python -m bandit -r backend/app -q -f txt` (exit `1` due to Low findings only)
- **Metrics:** `10,742` LOC scanned, `0` skipped, **High: 0 | Medium: 0 | Low: 6**

| Rule | Severity | Location | Assessment |
| :--- | :---: | :--- | :--- |
| `B311` | Low | `backend/app/ai/gemini_client.py:333` | `random.uniform(0.0, 0.25)` used for exponential-backoff retry jitter (non-cryptographic). Safe. |
| `B406` | Low | `backend/app/documents/pdf_export.py:7` | `xml.sax.saxutils.escape` used to escape text for ReportLab `<Paragraph>` markup, not XML parsing. Safe. |
| `B101` | Low | `backend/app/draft.py:583` | Type-narrowing `assert approval is not None`. Replace with explicit check if running with `python -O`. |
| `B101` | Low | `backend/app/security/approval_gate.py:341` | Type-narrowing `assert result.error_detail is not None`. Same recommendation. |
| `B101` | Low | `backend/app/services/case_service.py:749` | Type-narrowing `assert analysis is not None ...`. Same recommendation. |
| `B112` | Low | `backend/app/store.py:316` | `try/except Exception: continue` while scanning local JSON case files for `token_hash`. Consider logging redacted warning on corrupt JSON. |

---

## 8. Recommendations Before Live Cloud Release

1. **Before mounting `routes/cases.py` or `routes/draft.py`:** Add `Depends(authenticate_case_owner)` and `enforce_rate_limit(...)` to every case-scoped route, and switch `routes/cases.py` to `app.document_security.validate_upload`. Or delete/archive the unmounted routers once Person 2 changes are integrated into `main.py`.
2. **Harden `store.py:297,305`:** Switch `str(full).startswith(...)` to `full.is_relative_to(self._base_dir.resolve())`.
3. **Run dependency audit in CI:** Add `pip-audit` (and `npm audit --omit=dev` for `frontend/`) in CI / release gate pipeline.
4. **Replace type-narrowing `assert`s** in `draft.py`, `approval_gate.py`, and `case_service.py` with explicit runtime checks so `-O` mode cannot strip them.
