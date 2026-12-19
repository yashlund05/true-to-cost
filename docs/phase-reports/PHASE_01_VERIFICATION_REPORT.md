# Phase 1 — Independent Verification Report

- **Branch:** `verify/phase-01-walking-skeleton`
- **Baseline commit:** `97c6072`
- **Verifier:** `p1-qa` (`AGENT-06`, Independent QA & Adversarial Verifier)
- **Mode:** Strictly read-only on all implementation & test code (`backend/*`, `frontend/*`, `Dockerfile`, `.gitignore`, `.dockerignore`).

---

## Release Gates (per ADR-011)

| Gate | Status | Notes |
|---|---|---|
| **Gate 1 — Local Verification** | **PASS** | `pytest`: 153 passed, 0 failed, 1 warning; `compileall`: exit 0; `tsc --noEmit`: exit 0; `npm run build`: exit 0. |
| **Gate 2 — Container Verification** | **PASS** | Image `true-to-cost:phase1` present & verified; runtime smoke checks in board #76 all passed (`HEALTHCHECK=healthy`, non-root `uid=10001`). |
| **Gate 3 — Live Cloud Verification** | **NOT RUN (out of Phase 1 scope)** | Cloud Run deployment belongs to a later phase. |

---

## Independent Command Evidence

### 1. Backend Tests & Bytecode Compilation
Command:
```powershell
$env:PYTHONPATH="backend"; python -m pytest backend/tests -q
python -m compileall -q backend/app
```
Result:
- `PYTEST_EXIT=0`
- **153 passed, 0 failed, 1 warning** (baseline 148 + 5 new in `backend/tests/test_schemas.py`; dot output: 72 + 72 + 9 = 153)
- Warning: `tests/test_extraction.py::test_prompt_injection_heuristic_and_model_signals` — `google/genai/types.py:42: DeprecationWarning: '_UnionGenericAlias' is deprecated and slated for removal in Python 3.17` (third-party library on Python 3.14).
- `COMPILEALL_EXIT=0` (clean, no syntax errors).

### 2. Frontend Type-Check & Production Build
Command:
```powershell
Set-Location frontend; npx tsc --noEmit; npm run build
```
Result:
- `TSC_EXIT=0` (zero TypeScript diagnostics)
- `BUILD_EXIT=0` (`vite v6.4.6`, `1590 modules transformed`, built in `4.39s`)
  - `dist/index.html` — `0.86 kB │ gzip: 0.50 kB`
  - `dist/assets/index-D8_IGt-T.css` — `22.59 kB │ gzip: 4.79 kB`
  - `dist/assets/index-CTH1Bzs8.js` — `247.92 kB │ gzip: 69.46 kB`

### 3. Diff Scope & Git Hygiene
Commands:
```powershell
git status --short
git diff --name-only
git diff --stat
```
Result:
- Modified tracked files (11): `.dockerignore`, `.gitignore`, `Dockerfile`, `backend/app/config.py`, `backend/app/main.py`, `backend/app/schemas.py`, `backend/requirements.txt`, `frontend/src/App.tsx`, `frontend/src/components/AppHeader.tsx`, `frontend/src/components/Footer.tsx`, `frontend/src/services/api.ts`.
- Untracked: `backend/tests/test_schemas.py`, `docs/phase-reports/`.
- **Zero secrets, `.env` files, `node_modules`, `__pycache__`, `*.pyc`, or `dist` tracked or staged.**
- Verified `backend/requirements.txt` contains zero references to `pytest`.
- Verified `Dockerfile` creates and switches to non-root `uid=10001` (`USER appuser:appgroup`, lines 48–49 & 65) and defines `HEALTHCHECK` (line 71).

### 4. Container Verification (Image Check + Board #76 Cross-Check)
Independent image check:
```powershell
docker images true-to-cost:phase1
docker inspect true-to-cost:phase1 --format "Id={{.Id}} Size={{.Size}} User={{.Config.User}} Created={{.Created}}"
```
Output:
- `true-to-cost:phase1` exists
- `Id=sha256:133bc02e92a89b4fc01747cc2891f3765be4efae599b5ac5010df4c6658c5fb3`
- `Size=372969305` bytes (`373MB` disk usage / `88MB` content size)
- `User=appuser:appgroup`
- `Created=2026-12-19T05:18:03.114085458Z`

Cross-checked runtime smoke evidence from `p1-env-docker` (board #76):
- Build attempt 1 failed on a transient PyPI wheel hash mismatch during parallel `node:22-alpine` pull; attempt 2 succeeded (`exit 0`) in `43s` (`npm ci`: 135 packages, 0 vulnerabilities; `pytest` excluded).
- `GET /api/health` → `200 application/json` (`status: "ok"`, `storage_mode: "memory"`, `durable: false`, `demo_fallback_enabled: true`).
- `GET /` → `200 text/html; charset=utf-8` (`bytes=860`, serves built `frontend/dist/index.html`).
- `POST /api/does-not-exist` → `405` standard `ErrorEnvelope` (`code: "HTTP_405"`, `message: "Method Not Allowed"`, `request_id` present).
- `POST /api/sample` → `201` (`case_id=case_sample_665b9bc82fe6`, `synthetic_badge="SYNTHETIC — FOR DEMO"`, `storage_mode="memory"`).
- `docker inspect --format "{{.State.Health.Status}}" ttc-phase1-smoke` → `healthy`.
- Cleanup: `ttc-phase1-smoke` removed; image `true-to-cost:phase1` retained.

---

## QA Findings & Limitations

1. **Non-blocking limitation (`POST /api/sample` smoke depth):** Board #76 explicitly notes that `POST /api/sample` returns the case/session envelope without inline `analysis`; verifying `apr_effective_pct` (`20.53%`) requires a follow-up `GET /api/cases/{case_id}` or `POST .../analyze` call. Covered locally by the 153-test pytest suite, not re-fetched inside the container smoke run.
2. **Host port collision during smoke run:** Host `127.0.0.1:8000` was already bound during board #76, so the container was published on `127.0.0.1:18080:8080` while internally listening on `$PORT=8080`.
3. **Line-ending warning (cosmetic):** Git emitted LF→CRLF notices for modified files in the Windows working tree; no functional impact.
4. **Third-party deprecation warning:** `google-genai` emits a `DeprecationWarning` on Python 3.14 (`_UnionGenericAlias`); non-blocking and external to repository code.
5. **No regressions detected:** All `StarletteHTTPException` handling, SPA traversal guard, unconditional CORS wildcard stripping, `SourceRef.bbox` ordering check, and frontend timeout/offline badge changes are minimal and clean.
