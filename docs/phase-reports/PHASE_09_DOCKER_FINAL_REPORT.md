# Phase 9 Final Report — Docker & GCP Dependencies (BLK-04)

- **Owner:** AGENT-02 (`p9c-docker`, Docker & Dependency Engineer)
- **Branch / Base HEAD:** `verify/phase-09-engineering-completion` (`6bb30ad`)
- **Date:** 2026-12-19
- **Docker Engine:** `29.9.2` (`desktop-linux`)
- **Strict Exclusions Honored:** Did not touch `.env`, Gemini API keys, or invoke `gcloud` / live cloud.

---

## 1. Summary of Changes (BLK-04)

| File | Change |
|---|---|
| `backend/requirements-gcp.txt` | Added minimal production-only GCP optional requirements mirroring `backend/pyproject.toml [project.optional-dependencies].gcp` (`google-cloud-firestore>=2.19.0`, `google-cloud-storage>=2.18.0`). Zero test/dev dependencies. |
| `Dockerfile` | Added `ARG INSTALL_GCP=false` in Stage 2 (`runtime`). Default builds stay lean without cloud SDKs; `--build-arg INSTALL_GCP=true` installs `backend/requirements-gcp.txt` with `--no-cache-dir`. |
| `.dockerignore` | Verified clean (no changes required): excludes `.git`, `.env`, `.env.*`, `*.pem`, `*.key`, `*service-account*.json`, `credentials*.json`, `tests`, `**/tests`, `docs`, and local caches while retaining `data/synthetic/` and `backend/app/prompts/*.md`. |

---

## 2. Built Images

| Tag | Build Arg | Image ID | Size | Notes |
|---|---|---|---|---|
| `true-to-cost:local-p9f` | `INSTALL_GCP=false` (default) | `2b2ebcb4701d` | **376MB** | Lean local-mode image; includes freshly built `frontend/ui-redesign` (`6bb30ad`) SPA bundle (`index-8fzixMpu.css`, `index-B6Kc4T-c.js`). |
| `true-to-cost:gcp-p9f` | `INSTALL_GCP=true` | `b613c7083ac0` | **426MB** | +50MB over local image for `google-cloud-firestore` (`2.34.3`), `google-cloud-storage` (`3.18.2`), and transitive gRPC/protobuf deps. |

Frontend production build (shared by both images):
- `dist/index.html` `0.91 kB` (gzip `0.52 kB`)
- `dist/assets/index-8fzixMpu.css` `47.88 kB` (gzip `8.86 kB`)
- `dist/assets/index-B6Kc4T-c.js` `321.90 kB` (gzip `87.28 kB`)

---

## 3. Container Verification Results

All temporary smoke-test containers (`ttc-smoke-local-p9f`, `ttc-smoke-gcp-p9f`, `ttc-405-check`) were removed immediately after verification.

### 3.1 `true-to-cost:local-p9f` (`INSTALL_GCP=false`)

| Check | Result | Evidence |
|---|---|---|
| Non-root user (`id`) | PASS | `uid=10001(appuser) gid=10001(appgroup) groups=10001(appgroup)` |
| Secrets / VCS hygiene | PASS | `BAD_FILES []` (zero `.env`, `.git`, `*.pem`, `*.key`, `*service-account*` under `/app`) |
| No test/dev bloat | PASS | `PYTEST False` |
| No GCP deps in lean build | PASS | `ModuleNotFoundError: No module named 'google.cloud'` |
| Container `HEALTHCHECK` | PASS | `healthy` |
| `GET /api/health` | PASS | `200` — `{"status":"ok","version":"0.1.0","app_env":"development","storage_mode":"memory","durable":false,"gemini_configured":false,"demo_fallback_enabled":true,"timestamp":"2026-12-19T07:02:27Z"}` |
| `GET /` (SPA) | PASS | `200`, `Content-Type: text/html; charset=utf-8`, `HAS_HTML=True` |
| `POST /api/does-not-exist` | PASS | `405` — `{"error":{"code":"HTTP_405","message":"Method Not Allowed","details":{},"request_id":"req_23bfc980b5b2"}}` |

### 3.2 `true-to-cost:gcp-p9f` (`INSTALL_GCP=true`)

| Check | Result | Evidence |
|---|---|---|
| Non-root user (`id`) | PASS | `uid=10001(appuser) gid=10001(appgroup) groups=10001(appgroup)` |
| Secrets / VCS hygiene | PASS | `BAD_FILES []` (zero `.env`, `.git`, `*.pem`, `*.key`, `*service-account*` under `/app`) |
| No test/dev bloat | PASS | `PYTEST False` |
| GCP SDK imports | PASS | `google.cloud.firestore` `2.34.3`, `google.cloud.storage` `3.18.2` |
| Fail-safe without `GCS_BUCKET` | PASS | `STORAGE_MODE=gcp`, `GCS_BUCKET=""` raised `StorageBackendError: GCS_BUCKET must be configured when STORAGE_MODE=gcp` |
| Container `HEALTHCHECK` | PASS | `healthy` (memory mode) |
| `GET /api/health` | PASS | `200` — `{"status":"ok","version":"0.1.0","app_env":"development","storage_mode":"memory","durable":false,"gemini_configured":false,"demo_fallback_enabled":true,"timestamp":"2026-12-19T07:04:01Z"}` |

---

## 4. Release Gate Status (ADR-011)

- **Container Verification:** **PASS** (both `local-p9f` and `gcp-p9f` built, smoke-tested on port `18080`, and cleaned up).
- **Live Cloud Verification:** **NOT VERIFIED** — **mocked/import-level GCP check only — live Firestore/GCS NOT VERIFIED**. No `gcloud` commands, live credentials, or Cloud Run deployments were executed.
