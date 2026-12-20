# Environment Variables — True-To-Cost

Canonical reference for every environment variable read by the True-To-Cost backend (`backend/app/config.py`, `backend/app/extract.py`, `backend/app/store.py`, and consumed by `backend/app/draft.py`, `backend/app/explain.py`, `backend/app/ai/gemini_client.py`, and `backend/app/main.py`).

> **Security Rule:** Never commit `.env` files, API keys, or real secrets to git. Use placeholders locally (see [`.env.example`](../.env.example)) and **Google Cloud Secret Manager** in Cloud Run.

---

## 1. Runtime & Server (`backend/app/config.py`)

| Variable | Type / Values | Default / Placeholder | Required | Notes |
| --- | --- | --- | --- | --- |
| `APP_ENV` | `development` \| `staging` \| `production` | `development` | Optional | Controls cookie `Secure` flag (`is_production`) and environment metadata on `GET /api/health`. |
| `APP_VERSION` | string | `0.1.0` | Optional | Reported by `GET /api/health`. |
| `PORT` | integer (`1–65535`) | `8080` | Optional | Cloud Run injects `PORT` automatically. |
| `CORS_ORIGINS` | comma-separated URLs | `http://localhost:5173,http://127.0.0.1:5173` | Optional | Wildcard `*` entries are stripped because `allow_credentials=True` is always enabled. |
| `STATIC_DIR` | path | `<repo>/frontend/dist` | Optional | Dockerfile sets `/app/frontend/dist`. |
| `SYNTHETIC_DATA_DIR` | path | `<repo>/data/synthetic` | Optional | Dockerfile sets `/app/data/synthetic` for `POST /api/sample`. |

## 2. Security, Sessions & Uploads (`backend/app/config.py`)

| Variable | Type / Values | Default / Placeholder | Required | Secret Handling |
| --- | --- | --- | --- | --- |
| `SESSION_SECRET` | string (`>= 32` random bytes) | `replace-with-cryptographically-random-secret` | Required in prod | **Secret.** Store in Secret Manager (`session-secret`). Generate locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `SESSION_COOKIE_NAME` | string | `ttc_session` | Optional | Cookie name checked by session auth dependency. |
| `SESSION_TTL_HOURS` | integer (`1–168`) | `24` | Optional | Expiry window for opaque session tokens. |
| `MAX_UPLOAD_MB` | integer (`1–50`) | `10` | Optional | Max single uploaded file size (`413` if exceeded). |
| `MAX_FILES_PER_REQUEST` | integer (`1–20`) | `5` | Optional | Max files accepted per upload request. |
| `CASE_RETENTION_DAYS` | integer (`1–365`) | `30` | Optional | Retention TTL applied to regular borrower cases. |
| `SAMPLE_RETENTION_HOURS` | integer (`1–168`) | `24` | Optional | Retention TTL applied to `/api/sample` demo cases. |

## 3. Gemini API Configuration (`config.py`, `gemini_client.py`, `extract.py`, `draft.py`, `explain.py`)

Model IDs are **never hardcoded** in business logic. All three Gemini callers (`extract.py`, `draft.py`, `explain.py`) read model IDs and API keys exclusively via `AppConfig` (`get_config()`).

| Variable | Type / Values | Default / Placeholder | Required | Secret Handling |
| --- | --- | --- | --- | --- |
| `GEMINI_API_KEY` | string | `your-gemini-api-key-here` | Required for live Gemini | **Secret.** Store in Secret Manager (`gemini-api-key`). Placeholder/empty values set `gemini_configured=false` and route to visibly badged `demo_fallback` when enabled. |
| `GEMINI_MODEL_EXTRACTION` | string (model ID) | `""` (example: `gemini-3.5-flash-lite`) | Required for live extraction | Configurable model ID for multimodal KFS / statement / screenshot extraction (`extract.py`). |
| `GEMINI_MODEL_DRAFTING` | string (model ID) | `""` (example: `gemini-3.5-flash-lite`) | Required for live drafting | Configurable model ID for complaint drafting (`draft.py`) and plain-language explanations (`explain.py`). |
| `GEMINI_TIMEOUT_SECONDS` | integer (`5–120`) | `45` | Optional | Request timeout passed to the `google-genai` SDK client (converted to milliseconds). |

## 4. Storage, Persistence & Fallback (`config.py`, `extract.py`, `store.py`)

| Variable | Type / Values | Default / Placeholder | Required | Notes |
| --- | --- | --- | --- | --- |
| `STORAGE_MODE` | `memory` \| `local` \| `gcp` \| `firestore_gcs` | `memory` | Optional | `memory` is in-process (non-persistent). `local` stores JSON under `LOCAL_STORAGE_DIR`. `gcp` / `firestore_gcs` normalize to `firestore_gcs` and require the `[gcp]` extra in `backend/pyproject.toml` (not installed in base `backend/requirements.txt`). |
| `LOCAL_STORAGE_DIR` | path | `<repo>/backend/.local_storage` | Optional | Used only when `STORAGE_MODE=local`. Excluded from git/Docker. |
| `GCS_BUCKET` | string | `your-private-true-to-cost-bucket` | Required when `STORAGE_MODE=gcp` | Private GCS bucket for uploaded documents. |
| `FIRESTORE_DATABASE` | string | `(default)` | Optional | Firestore database ID when `STORAGE_MODE=gcp`. |
| `DEMO_FALLBACK_ENABLED` | boolean | `true` | Optional | Allows `POST /api/sample` and visibly badged `demo_fallback` extraction/drafting when live Gemini is unavailable. |
| `USE_CACHED_EXTRACTION` | `1` \| `true` \| `yes` (or unset) | `""` (disabled) | Optional | Direct `os.getenv` in `backend/app/extract.py`. Forces cached extraction from `data/synthetic/cached_extraction.json`. |
| `STORE` | `memory` \| `local` \| `firestore` \| `gcp` \| `firestore_gcs` | `""` (falls back to `STORAGE_MODE`) | Optional | Direct `os.getenv` override in `backend/app/store.py` (`get_store()`). Firestore/GCS modes construct the durable adapter and fail closed with `StorageBackendError` if required configuration or dependencies are missing. |
| `RUN_LIVE_GEMINI_TESTS` | `1` \| `true` \| `yes` (or unset) | `""` (disabled) | Test-only | Explicitly enables live Gemini tests. Local test runs skip external-network tests unless this is set. |

---

## Quick Verification Notes

- **Placeholder keys** treated as unconfigured by `AppConfig.gemini_configured`: `""`, `"your-gemini-api-key-here"`, `"replace-with-cryptographically-random-secret"`.
- **Container defaults** set in [`Dockerfile`](../Dockerfile): `PORT=8080`, `APP_ENV=production`, `STATIC_DIR=/app/frontend/dist`, `SYNTHETIC_DATA_DIR=/app/data/synthetic`.
- **Live Cloud / Live Gemini:** Not yet verified in this workspace (no `gcloud`, no GCP project, no `GEMINI_API_KEY`). See [DEPLOYMENT.md](DEPLOYMENT.md).
