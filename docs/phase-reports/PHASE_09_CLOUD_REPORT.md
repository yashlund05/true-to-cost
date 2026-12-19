# Phase 9 — Google Cloud Run & Infrastructure Readiness Report

- **Agent:** `AGENT-03` (`p9-cloud`)
- **Branch:** `verify/phase-09-release-readiness` (base HEAD `a3e302b`)
- **Date:** `2026-12-19` (IST)
- **Safety:** Read-only audit. Zero paid resources created, zero billing changes, zero live deploys, zero secrets printed or committed, `.env` untouched.
- **Files Audited:** `Dockerfile`, `.env.example`, `backend/app/config.py`, `backend/app/store.py`, `backend/app/dependencies.py`, `backend/app/main.py`, `backend/requirements.txt`, `backend/pyproject.toml`, `docs/DEPLOYMENT.md`.

---

## Executive Verdict — Separate Release Gates (ADR-011)

| Release Gate | Verdict | Notes |
| --- | --- | --- |
| **Gate A — Local Verification** | `OUT OF SCOPE / DEFERRED` | Owned by `p9-backend`, `p9-security`, and `p9-qa` (see their respective `PHASE_09_*_REPORT.md` files). |
| **Gate B — Container Verification** | `STATIC AUDIT ONLY` (execution owned by `p9-docker`) | `Dockerfile` is Cloud Run–compliant for `STORAGE_MODE=memory`. **Blocked for `STORAGE_MODE=gcp`** because `google-cloud-firestore` and `google-cloud-storage` are missing from `backend/requirements.txt`. |
| **Gate C — Live Cloud Verification** | **`NOT VERIFIED`** | Blocked locally by missing `gcloud` CLI, no GCP project/billing, no Secret Manager/Firestore/GCS provisioning, and two `STORAGE_MODE=gcp` readiness blockers documented below. |

---

## Audit Findings

### 1. `PORT` Binding & Production Startup Command (`Dockerfile`)
- **Status:** **PASS**
- `ENV PORT=8080` (`Dockerfile:40`), `EXPOSE 8080` (`Dockerfile:67`).
- Startup command (`Dockerfile:76`):
  ```dockerfile
  CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
  ```
- Uses `exec` so PID 1 receives `SIGTERM` cleanly during Cloud Run shutdown.
- Binds `0.0.0.0` and honors Cloud Run's injected `$PORT` with fallback `8080`.
- Runs as non-root `appuser` (UID `10001`, GID `10001`, `Dockerfile:48-49, 65`).
- `--workers 1` keeps per-process state deterministic and avoids duplicate startup overhead.

### 2. Statelessness & Persistence (`backend/app/config.py`, `backend/app/store.py`, `backend/requirements.txt`, `backend/pyproject.toml`)
- **Status:** **BLOCKER FOR `STORAGE_MODE=gcp`** (PASS for `memory` demo mode)
- `AppConfig.storage_mode` (`config.py:69-71`) supports `memory | local | gcp | firestore_gcs` (default: `memory`). `effective_storage_mode` normalizes `gcp` and `firestore_gcs` to `firestore_gcs` (`config.py:102-105`).
- `InMemoryCaseStore` (`store.py:107-210`): `durable=False`, non-durable process memory. Appropriate only for local dev / ephemeral demo fallback (must remain badged).
- `LocalJsonCaseStore` (`store.py:212-341`): `durable=True` on local filesystem; **not** suitable for Cloud Run ephemeral containers.
- `FirestoreGcsCaseStore` (`store.py:343-493`): `durable=True`, fails fast (`StorageBackendError`) with zero silent fallback to memory if `GCS_BUCKET` is blank, SDK imports fail, or client init throws.
- **Confirmed Gaps / Blockers:**
  1. **Missing GCP dependencies in Docker image (BLOCKER for `STORAGE_MODE=gcp`):**
     `Dockerfile:52-53` installs `backend/requirements.txt` (11 packages), which **omits** `google-cloud-firestore` and `google-cloud-storage`. They appear only under `[project.optional-dependencies] gcp` in `backend/pyproject.toml:25-28` (`google-cloud-firestore>=2.19.0`, `google-cloud-storage>=2.18.0`). Deploying the current image with `STORAGE_MODE=gcp` (`docs/DEPLOYMENT.md:208`) will crash on startup inside `lifespan()` -> `init_store(config)` -> `FirestoreGcsCaseStore.__init__` (`store.py:361-365`).
  2. **`sessions_index` never written in `FirestoreGcsCaseStore` (BLOCKER for `STORAGE_MODE=gcp`):**
     `FirestoreGcsCaseStore.find_session_by_token_hash` (`store.py:449-466`) reads `self._db.collection("sessions_index").document(token_hash)`, **but** `create_case` (`store.py:378-383`), `save_case` (`store.py:394-401`), and `delete_case` (`store.py:403-413`) never write or remove documents in `sessions_index`. In live Firestore+GCS mode, `authenticate_case_owner` (`dependencies.py:141`) will always receive `None` and reject authenticated requests with `401 UNAUTHORIZED`.
  3. **Latent stub in async `store.get_store()`:**
     `store.py:731-746` raises `NotImplementedError("Phase 8")` when `STORE`/`STORAGE_MODE` is `firestore`, `gcp`, or `firestore_gcs`. Current API routes in `main.py` use `dependencies.get_store` (sync `CaseStore`), so this does not break `main.py` today, but remains a latent risk for future callers.
  4. **In-memory rate limiter:**
     `MultiTierRateLimiter` (`dependencies.py:25,31,58-62`) is process-local. Acceptable for single-instance demos, but becomes per-instance if Cloud Run scales horizontally.

### 3. Secret Manager Strategy (`.env.example`, `backend/app/config.py`, `docs/DEPLOYMENT.md`)
- **Status:** **PASS (design)** / **NOT PROVISIONED (Gate C)**
- `.env.example` contains placeholders only (`your-gemini-api-key-here`, `replace-with-cryptographically-random-secret`).
- `config.py:18-24` rejects empty/placeholder `GEMINI_API_KEY` values in `gemini_configured`.
- `docs/DEPLOYMENT.md:110-122, 148-153, 209` defines per-secret IAM bindings (`roles/secretmanager.secretAccessor`) on dedicated runtime SA `true-to-cost-run@${PROJECT_ID}.iam.gserviceaccount.com` for:
  - `gemini-api-key` -> `GEMINI_API_KEY=gemini-api-key:latest`
  - `session-secret` -> `SESSION_SECRET=session-secret:latest`
- **Note:** Current auth tokens in `dependencies.py` are opaque CSPRNG tokens stored as SHA-256 hashes (not JWTs signed by `SESSION_SECRET`), and `config.py` has no startup check requiring `SESSION_SECRET` in production. Keeping `SESSION_SECRET` wired via Secret Manager is good defense-in-depth.

### 4. CORS Wildcard Stripping & Cookie Security (`backend/app/config.py`, `backend/app/main.py`)
- **Status:** **PASS**
- `AppConfig.cors_origin_list` (`config.py:107-110`) explicitly strips `"*"` because `allow_credentials=True` is enabled in `CORSMiddleware` (`main.py:162-168`).
- `_set_session_cookie` (`main.py:101-109`) enforces `httponly=True`, `samesite="lax"`, and `secure=config.is_production`. Because `Dockerfile:41` sets `APP_ENV=production`, cookies are marked `Secure` in Cloud Run.
- **Note:** `CORS_ORIGINS` is not defaulted in `Dockerfile` `ENV` (falls back to `http://localhost:5173,http://127.0.0.1:5173` in `config.py:45`). Owner must set the actual `https://*.run.app` or custom domain in Cloud Run `--set-env-vars` (replacing placeholder `https://REPLACE_AFTER_FIRST_DEPLOY` in `docs/DEPLOYMENT.md:208`).

### 5. `/api/health` Readiness (`backend/app/main.py`, `Dockerfile`)
- **Status:** **PASS**
- `GET /api/health` (`main.py:227-240`) returns `status`, `version`, `app_env`, `storage_mode`, `durable`, `gemini_configured`, and `demo_fallback_enabled` honestly.
- `Dockerfile:71-72` configures `HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3` using Python stdlib `urllib.request` against `http://127.0.0.1:${PORT}/api/health`.
- **Note:** Endpoint reflects configured/runtime state and does not actively ping Firestore/GCS per request (acceptable for liveness; `lifespan()` already fails fast if GCP init fails).

### 6. Resource & Timeout Settings (`Dockerfile`, `docs/DEPLOYMENT.md`)
- **Status:** **PASS (with 1 recommendation)**
- Target profile matches specification:
  - `min-instances=1` (avoids cold starts; incurs baseline billing when live)
  - `cpu=2`
  - `memory=1Gi`
  - `timeout=120s` (aligns with `gemini_timeout_seconds` upper bound `120` in `config.py:64-66`)
  - `port=8080`
  - `concurrency=40` (`docs/DEPLOYMENT.md:207`)
- **Recommendation:** Add `--max-instances=5` (or `--max-instances=2` for hackathon/demo) to the `gcloud run deploy` command in `docs/DEPLOYMENT.md` to cap unexpected scaling cost.

### 7. Local Host Tooling Check
- `gcloud` CLI: **`MISSING`** (verified via `Get-Command gcloud`).
- `docker` CLI: Present at `C:\Users\ARYAN - AYUSH\.local\bin\docker.exe`. *(Note for `p9-docs`: `docs/DEPLOYMENT.md:14` still contains a stale note stating Docker daemon is stopped; `PHASE_09_INITIAL_AUDIT.md` records Docker daemon running `29.9.2`.)*
- `GEMINI_API_KEY`: Not set.
- GCP Project / Billing / Secret Manager / Firestore / GCS: Not configured.

---

## Pre-Deploy Fixes Required Before Live `STORAGE_MODE=gcp` (Gate C)

1. **Install GCP SDK extras in production image:** Either add `google-cloud-firestore>=2.19.0` and `google-cloud-storage>=2.18.0` to `backend/requirements.txt` or install `.[gcp]` from `backend/pyproject.toml` in `Dockerfile`.
2. **Persist `sessions_index` in `FirestoreGcsCaseStore`:** Write `sessions_index/{token_hash} -> {case_id}` in `create_case` and `save_case` (and clean up in `delete_case`) so authenticated lookups succeed under Firestore.
3. **Update stale Docker daemon note & add `--max-instances` cap** in `docs/DEPLOYMENT.md` (owned by `p9-docs`).

---

## Exact Manual Commands Required for Gate C Deployment

Execute only after the owner provides a GCP project with billing enabled, installs/authenticates `gcloud`, and completes the two `STORAGE_MODE=gcp` fixes above.

```bash
# 1. Authenticate & set target variables
export PROJECT_ID="your-gcp-project-id"
export REGION="asia-south1"
export SERVICE_NAME="true-to-cost"
export AR_REPO="true-to-cost-repo"
export BUCKET_NAME="${PROJECT_ID}-true-to-cost-uploads"
export FIRESTORE_DB="(default)"
export RUNTIME_SA="true-to-cost-run@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud auth login
gcloud config set project "${PROJECT_ID}"

# 2. Enable required GCP APIs
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com \
  firestore.googleapis.com \
  storage.googleapis.com \
  logging.googleapis.com

# 3. Create Artifact Registry repo, private GCS bucket, and Native Firestore DB
gcloud artifacts repositories create "${AR_REPO}" \
  --repository-format=docker --location="${REGION}" \
  --description="True-To-Cost container images"

gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention=enforced

gcloud firestore databases create \
  --database="${FIRESTORE_DB}" \
  --location="${REGION}" \
  --type=firestore-native

# 4. Provision Secret Manager secrets (no secrets in shell history/git)
gcloud secrets create gemini-api-key --replication-policy="automatic"
gcloud secrets create session-secret --replication-policy="automatic"
read -rs -p "Enter GEMINI_API_KEY: " GEMINI_KEY && printf "%s" "${GEMINI_KEY}" | gcloud secrets versions add gemini-api-key --data-file=- && unset GEMINI_KEY && echo
python3 -c "import secrets; print(secrets.token_urlsafe(48), end='')" | gcloud secrets versions add session-secret --data-file=-

# 5. Create dedicated least-privilege runtime service account & bind roles
gcloud iam service-accounts create "true-to-cost-run" \
  --display-name="True-To-Cost Cloud Run Runtime"

for SECRET in gemini-api-key session-secret; do
  gcloud secrets add-iam-policy-binding "${SECRET}" \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="roles/secretmanager.secretAccessor"
done

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUNTIME_SA}" --role="roles/datastore.user"

gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${RUNTIME_SA}" --role="roles/storage.objectUser"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUNTIME_SA}" --role="roles/logging.logWriter"

# 6. Build & push container image via Cloud Build
export IMAGE_TAG="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/${SERVICE_NAME}:$(git rev-parse --short HEAD)"
gcloud builds submit --tag "${IMAGE_TAG}" .

# 7. Deploy Cloud Run service (replace CORS_ORIGINS after first deploy URL is known)
gcloud run deploy "${SERVICE_NAME}" \
  --image="${IMAGE_TAG}" \
  --region="${REGION}" \
  --service-account="${RUNTIME_SA}" \
  --min-instances=1 \
  --max-instances=5 \
  --cpu=2 \
  --memory=1Gi \
  --timeout=120s \
  --port=8080 \
  --concurrency=40 \
  --set-env-vars="APP_ENV=production,STORAGE_MODE=gcp,GCS_BUCKET=${BUCKET_NAME},FIRESTORE_DATABASE=${FIRESTORE_DB},GEMINI_MODEL_EXTRACTION=gemini-2.5-flash,GEMINI_MODEL_DRAFTING=gemini-2.5-flash,MAX_UPLOAD_MB=10,DEMO_FALLBACK_ENABLED=true,CORS_ORIGINS=https://REPLACE_AFTER_FIRST_DEPLOY" \
  --set-secrets="GEMINI_API_KEY=gemini-api-key:latest,SESSION_SECRET=session-secret:latest" \
  --allow-unauthenticated

# 8. Lock CORS_ORIGINS to actual Cloud Run URL and run Gate C smoke checks
SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" --format='value(status.url)')"
gcloud run services update "${SERVICE_NAME}" --region="${REGION}" \
  --update-env-vars="CORS_ORIGINS=${SERVICE_URL}"

curl -sf "${SERVICE_URL}/api/health" | python3 -m json.tool
curl -sf -X POST "${SERVICE_URL}/api/sample" | head -c 400 && echo
curl -sI "${SERVICE_URL}/" | head -n 5
```

---

## Legal Disclaimer

> This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.
