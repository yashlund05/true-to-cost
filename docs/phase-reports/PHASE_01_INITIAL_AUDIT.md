# Phase 1 — Initial Audit Report (Stage 1)

- **Branch:** `verify/phase-01-walking-skeleton`
- **Baseline commit:** `97c6072` (`main`, verified ancestor; clean working tree)
- **Audit date:** `2026-12-19` (IST)
- **Docker daemon:** Running (`29.9.2`)
- **Mode:** Strictly read-only parallel audit across `AGENT-01`..`AGENT-05`

---

## Initial Status Summary

| Area | Agent | Initial Status | Key Findings |
|---|---|---|---|
| FastAPI skeleton & startup | `p1-backend` | PASS | Compiles cleanly, lifespan OK, missing optional env vars don't crash |
| `/api/health` endpoint | `p1-backend` / `p1-api-health` | PASS | HTTP `200`, valid JSON, all 7 documented fields + additive `durable: false` |
| Error handling (`ErrorEnvelope`) | `p1-backend` | **FAIL** | `POST /api/does-not-exist` raises `StarletteHTTPException` (`405 {"detail":"Method Not Allowed"}`), bypassing FastAPI `HTTPException` handler |
| SPA fallback & traversal guard | `p1-backend` / `p1-api-health` | **PARTIAL** | Uses `str.startswith()` instead of `Path.is_relative_to()`; `full_path == "api"` not guarded |
| CORS safety | `p1-api-health` | **PARTIAL** | Wildcard `*` rejected only in production; safe to strip unconditionally when `allow_credentials=True` |
| Pydantic v2 schemas | `p1-schemas` | PASS | Pure v2 (`ConfigDict`, `@field_validator`, zero v1 deprecations); no duplicates |
| `SourceRef.bbox` ordering & `test_schemas.py` | `p1-schemas` | **PARTIAL** | Missing `ymin<=ymax` / `xmin<=xmax` check; `backend/tests/test_schemas.py` absent |
| React + Vite + Tailwind + build | `p1-frontend` | PASS | `tsc --noEmit` exit `0`; `vite build` exit `0` (`247.09 kB` JS, `22.59 kB` CSS) |
| Frontend `/api/health` offline state | `p1-frontend` / `p1-api-health` | **PARTIAL** | `App.tsx` silently swallows fetch errors (`catch {}`); `api.ts` lacks `try/catch` / timeout wrapper |
| `Footer.tsx` micro-polish | `p1-frontend` | **PARTIAL** | Literal backticks around `(1 + r_m)^12 - 1` |
| Git hygiene & secrets | `p1-env-docker` | PASS | No `.env`, keys, `node_modules`, `__pycache__`, `*.pyc`, or `dist` tracked |
| `.gitignore` / `.dockerignore` local storage | `p1-env-docker` | **PARTIAL** | `backend/.local_storage/` not listed |
| `backend/requirements.txt` runtime bloat | `p1-env-docker` | **PARTIAL** | Includes `pytest>=8.0.0` (already isolated in `pyproject.toml` `[dev]`) |
| `Dockerfile` static audit | `p1-env-docker` | PASS | Multi-stage `node:22-alpine` → `python:3.12-slim`, non-root `10001`, `$PORT`, stdlib `HEALTHCHECK`, `data/synthetic/` kept; stale Stage A header comment |
| Docker container build & runtime | `p1-env-docker` | **NOT VERIFIED** | Deferred to Stage 2/3 after minimal fixes |
| Backend test baseline | `p1-api-health` | PASS | `148 passed, 0 failed, 1 warning` (`google-genai` Python 3.14 `DeprecationWarning`) |

---

## Verified Gaps Approved for Stage 2

1. `backend/app/main.py`: register `StarletteHTTPException` handler for uniform `ErrorEnvelope`; guard `full_path == "api" or full_path.startswith("api/")`; use `candidate.is_relative_to(static_dir.resolve())`.
2. `backend/app/config.py`: strip wildcard `"*"` unconditionally from `cors_origin_list` (paired with `allow_credentials=True`).
3. `backend/app/schemas.py` & `backend/tests/test_schemas.py`: enforce `ymin <= ymax` and `xmin <= xmax` on `SourceRef.validate_bbox`; add focused `test_schemas.py`.
4. `frontend/src/services/api.ts`, `App.tsx`, `AppHeader.tsx`, `Footer.tsx`: add network/timeout `ApiError` wrapper; display honest `BACKEND OFFLINE` badge on `/api/health` failure; remove literal backticks in `Footer.tsx`.
5. `backend/requirements.txt`, `.gitignore`, `.dockerignore`, `Dockerfile`: remove `pytest>=8.0.0` from runtime requirements; ignore `backend/.local_storage/` and `.local_storage/`; refresh stale Stage A comment in `Dockerfile`.
6. Execute real `docker build -t true-to-cost:phase1 .` and container `/api/health` smoke test.
