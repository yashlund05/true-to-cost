# Phase 9 — Container Verification Report (Gate B)

- **Role:** AGENT-02 (`p9-docker`, Docker & Container Verification)
- **Branch / Commit:** `verify/phase-09-release-readiness` @ `a3e302b`
- **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`
- **Docker Engine:** `29.9.2` (desktop-linux)
- **Timestamp (UTC):** `2026-12-19T06:14Z`
- **Image:** `true-to-cost:phase9`
- **Release Gate Verdict (per ADR-011):** **Gate B — PASS**

> **Gate Scope:** This report covers **Gate B (Container Verification)** only. Local Verification (Gate A) and Live Cloud Verification (Gate C) are tracked separately per `ADR-011`.

---

## 1. Static Audit: `Dockerfile`, `.dockerignore`, and `backend/requirements.txt`

| Check | Status | Notes |
|---|---|---|
| Multi-stage build | PASS | `node:22-alpine` (`frontend-builder`) -> `python:3.12-slim` (`runtime`). |
| Reproducible frontend install | PASS | Uses `npm ci` when `package-lock.json` is present. |
| Non-root runtime user | PASS | Dedicated system user `appuser:appgroup` (`uid=10001`, `gid=10001`, `--no-create-home`, `/usr/sbin/nologin`). |
| Port & Cloud Run contract | PASS | `ENV PORT=8080`, `EXPOSE 8080`, uvicorn binds `0.0.0.0:${PORT:-8080}` with `--workers 1 --proxy-headers --forwarded-allow-ips='*'`. |
| Built-in healthcheck | PASS | `HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3` hitting `http://127.0.0.1:${PORT}/api/health` via stdlib `urllib`. |
| `.dockerignore` hygiene | PASS | Excludes `.git*`, `.env*` (except `.env.example`), `*.pem`, `*.key`, `*service-account*.json`, `credentials*.json`, `node_modules`, `tests`, `docs`, caches, and local runtime uploads. Preserves `data/synthetic/` and `backend/app/prompts/*.md`. |
| Dev/test dependencies | PASS | `backend/requirements.txt` contains runtime packages only; `pytest` is absent. |
| Minor hardening observation (non-blocking) | NOTE | `backend/requirements.txt` uses `>=` lower bounds rather than pinned exact versions. `data/synthetic/_previews/`, `data/synthetic/_tools/`, and `data/synthetic/README.md` are copied into the runtime image; harmless, though excluding them in `.dockerignore` would trim context slightly. |

---

## 2. Image Build

Command:
```powershell
docker build -t true-to-cost:phase9 .
```

Result: **Exit code 0**
- Base images resolved:
  - `docker.io/library/node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400`
  - `docker.io/library/python:3.12-slim@sha256:a0f57064cbdcd6285fa45f51237ab0b35ea8ebaed06a1f5973e89e19dfb86704`
- Build context transferred: `184.08kB`
- Fresh layers copied: `backend/`, `data/synthetic/`, `frontend/dist/` (dependency layers cached cleanly)
- Output image digests:
  - **Manifest List / Image ID:** `sha256:2fbccb374a04988afcde2f653f27897fbbd54305af2349ac51f747e8a67f3fec`
  - **Manifest:** `sha256:79609c3f0fe95876565b3b85526f77ba8ba912672f64dfb830100aa7c04aa5ac`
  - **Config:** `sha256:d627144905bb8abb684cfbbf07a6e0f7b030cba904fae00e4e8deed1f072f630`

---

## 3. Image Metadata & In-Container Hygiene Inspection

### Metadata
Command:
```powershell
docker image inspect true-to-cost:phase9 --format "ID={{.Id}} Size={{.Size}} User={{.Config.User}} ExposedPorts={{.Config.ExposedPorts}} Env={{json .Config.Env}} Healthcheck={{json .Config.Healthcheck}}"
docker image ls true-to-cost:phase9
```

Key values:
- **Disk Usage:** `373MB` (`373,157,887` bytes uncompressed)
- **Content Size:** `88.1MB`
- **User:** `appuser:appgroup`
- **ExposedPorts:** `8080/tcp`
- **Env defaults:**
  - `PORT=8080`
  - `APP_ENV=production`
  - `STATIC_DIR=/app/frontend/dist`
  - `SYNTHETIC_DATA_DIR=/app/data/synthetic`
  - `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, `PIP_NO_CACHE_DIR=1`, `PIP_DISABLE_PIP_VERSION_CHECK=1`
- **Healthcheck:** `Interval=30s`, `Timeout=5s`, `StartPeriod=15s`, `Retries=3`

### Filesystem & Security Hygiene Checks
Commands:
```powershell
docker run --rm true-to-cost:phase9 sh -c 'id && ls -la /app && ls -la /app/data/synthetic && ls -la /app/frontend/dist && ls -la /app/backend && ls -la /app/backend/app/prompts'
docker run --rm true-to-cost:phase9 sh -c 'find /app -maxdepth 5 -name .env\* -o -name .git\* -o -name \*.pem -o -name \*.key -o -name \*credentials\* -o -name \*service-account\* ; echo CHECK_DONE'
docker run --rm true-to-cost:phase9 python -c "import importlib.util; print('pytest_installed=' + str(importlib.util.find_spec('pytest') is not None))"
```

Observed results:
- **UID/GID:** `uid=10001(appuser) gid=10001(appgroup) groups=10001(appgroup)`
- **`/app`:** `backend/`, `data/`, `frontend/` only
- **`/app/data/synthetic`:** `app_screenshot.png`, `cached_extraction.json`, `case_a_params.json`, `golden.json`, `kfs.pdf`, `kfs_scanned_skewed.jpg`, `rbi_example.json`, `statement.pdf` (plus `README.md`, `_previews/`, `_tools/`)
- **`/app/frontend/dist`:** `index.html` (`862` bytes), `assets/`
- **`/app/backend/app/prompts`:** all 6 prompt templates present (`apr_tool_roundtrip.md`, `bank_grievance_letter.md`, `kfs_extraction.md`, `rbi_ombudsman_draft.md`, `screenshot_extraction.md`, `statement_extraction.md`)
- **Secrets / Git artifacts under `/app`:** None found (`CHECK_DONE` with zero matches)
- **`pytest_installed`:** `False`

---

## 4. Live Container Runtime Verification

Container launched on `127.0.0.1:18080`:
```powershell
docker rm -f ttc-p9-smoke 2>$null
docker run -d --name ttc-p9-smoke -p 127.0.0.1:18080:8080 `
  -e APP_ENV=development -e STORAGE_MODE=memory -e DEMO_FALLBACK_ENABLED=true `
  true-to-cost:phase9
```
Container ID: `f76813c5a43a2c80b4d4acfb5a6cd8f44efa483385614e6f155d67cc3fe9bc55`

### Endpoint Matrix

| Endpoint | Expected | Actual | Result |
|---|---|---|---|
| `GET /api/health` | `200` JSON | `200 OK` — `{"status":"ok","version":"0.1.0","app_env":"development","storage_mode":"memory","durable":false,"gemini_configured":false,"demo_fallback_enabled":true,"timestamp":"2026-12-19T06:14:32Z"}` | PASS |
| `GET /` | `200` HTML SPA | `200 OK`, `text/html; charset=utf-8`, `860` bytes (`<title>True-To-Cost — Loan Transparency & Grievance Drafting</title>`) | PASS |
| `POST /api/does-not-exist` | `405` `ErrorEnvelope` | `405 Method Not Allowed` with `x-request-id: req_d5f0215ef582`, security headers (`nosniff`, `DENY`, `strict-origin-when-cross-origin`), JSON body `{"error":{"code":"HTTP_405","message":"Method Not Allowed","details":{},"request_id":"req_d5f0215ef582"}}` | PASS |
| `POST /api/sample` | `201` Created | `201 Created` — `case_id=case_sample_e1350ec5e794`, `status=ANALYZED`, `mode=demo_fallback`, `storage_mode=memory`, `synthetic_badge="SYNTHETIC — FOR DEMO"`, `session_token` issued | PASS |
| `GET /api/cases/{id}` (Bearer token) | `200` JSON w/ real Python APR | `200 OK` — `apr_effective_pct=20.53`, `apr_nominal_pct=18.82`, `disclosed_apr_pct=14.84`, `disclosed_apr_effective_pct=15.89`, `apr_variance_bps=464`, `net_disbursed_inr=467280.0`, `total_undisclosed_charges_inr=26720.0`, `monthly_irr=0.01568287801410265`, `solver_converged=true`, `solver_iterations=4`, `findings_count=10` | PASS |
| Docker Healthcheck | `healthy` | `healthy (FailingStreak=0)` | PASS |

### Key `curl.exe` Verification Snippet (405 ErrorEnvelope)
```http
HTTP/1.1 405 Method Not Allowed
allow: GET
content-type: application/json
x-request-id: req_d5f0215ef582
x-content-type-options: nosniff
x-frame-options: DENY
referrer-policy: strict-origin-when-cross-origin

{"error":{"code":"HTTP_405","message":"Method Not Allowed","details":{},"request_id":"req_d5f0215ef582"}}
```

### Container Logs (Tail)
```text
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
INFO:     127.0.0.1:56892 - "GET /api/health HTTP/1.1" 200 OK
INFO:     172.17.0.1:50144 - "GET /api/health HTTP/1.1" 200 OK
INFO:     172.17.0.1:50144 - "GET / HTTP/1.1" 200 OK
INFO:     172.17.0.1:50144 - "POST /api/does-not-exist HTTP/1.1" 405 Method Not Allowed
INFO:     172.17.0.1:50144 - "POST /api/sample HTTP/1.1" 201 Created
```

---

## 5. Cleanup

```powershell
docker rm -f ttc-p9-smoke
docker ps -a --filter "name=ttc-p9-smoke"   # empty
docker image ls true-to-cost:phase9         # retained (2fbccb374a04, 373MB disk / 88.1MB content)
```

- Container `ttc-p9-smoke` removed.
- Image `true-to-cost:phase9` retained locally.
- Zero application source files modified.

---

## 6. Gate B Verdict

**Gate B (Container Verification): PASS**

All build, security hygiene, non-root runtime, healthcheck, SPA serving, error envelope, and deterministic Python APR engine checks passed inside the live Docker container.
