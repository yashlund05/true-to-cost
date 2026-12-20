# Deployment Runbook — True-To-Cost (Google Cloud Run)

This runbook covers deploying True-To-Cost as a single containerised FastAPI + React SPA service on **Google Cloud Run** with **Secret Manager**, **Cloud Firestore**, and a **private Google Cloud Storage (GCS)** bucket.

> **Legal Disclaimer:** This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.

---

## 1. Current Environment Status & GCP Dependency Note

As verified during Phase 9 on branch `verify/phase-09-release-readiness` (HEAD `a3e302b`):

- **Docker daemon IS running (`29.9.2`)** — local container builds and smoke verification (Gate B) are supported on this host.
- **`gcloud` CLI is NOT installed** on the local Windows host.
- **No `GEMINI_API_KEY` or GCP project/billing environment variables are configured.**

> **GCP Dependencies Note:** `google-cloud-firestore` and `google-cloud-storage` are declared in [`backend/pyproject.toml`](../backend/pyproject.toml) under `[project.optional-dependencies] gcp` and in [`backend/requirements-gcp.txt`](../backend/requirements-gcp.txt). The Firestore/GCS adapter wiring in `backend/app/store.py` is implemented and mock-tested; install the GCP requirements before a live Cloud Run deployment. Live cloud behavior remains unverified on this host.

Because `gcloud`, a GCP project, and `GEMINI_API_KEY` are absent, **Gate C (Live Cloud & Live Gemini)** cannot be executed from this host until:
1. The Google Cloud SDK (`gcloud`) is installed and authenticated (`gcloud auth login`), or deployment is triggered from CI/CD (e.g., Cloud Build / GitHub Actions),
2. A GCP project with billing, Secret Manager, Firestore, and private GCS is provisioned, and
3. A valid `GEMINI_API_KEY` is added to Secret Manager.

See [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md) for the complete environment-variable reference.

---

## 2. Target Cloud Run Configuration

| Parameter | Value | Rationale |
| --- | --- | --- |
| **Service name** | `true-to-cost` | Single deployable (FastAPI + `frontend/dist`) |
| **Container port** | `8080` (`$PORT`) | Standard Cloud Run port |
| **Min instances** | `1` | Eliminates cold-start latency during demos & extraction |
| **Max instances (memory mode)** | `1` | Required because memory-backed case/session state is process-local |
| **CPU** | `2` | Fast startup, concurrent upload parsing, and static serving |
| **Memory** | `1Gi` | Headroom for PDF/image processing and FastAPI workers |
| **Timeout** | `120s` | Accommodates multimodal Gemini extraction & drafting |
| **Execution user** | `appuser` (UID `10001`) | Non-root user defined in [`Dockerfile`](../Dockerfile) |
| **Healthcheck** | `GET /api/health` | Frozen health endpoint |
| **Demo fixtures** | `data/synthetic/` | Retained in image for `POST /api/sample` |

---

## 3. One-Time GCP Project Setup

Replace placeholder values before running.

```bash
export PROJECT_ID="your-gcp-project-id"
export REGION="asia-south1"
export SERVICE_NAME="true-to-cost"
export AR_REPO="true-to-cost-repo"
export BUCKET_NAME="${PROJECT_ID}-true-to-cost-uploads"
export FIRESTORE_DB="(default)"
export RUNTIME_SA="true-to-cost-run@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "${PROJECT_ID}"

# Enable required APIs
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com \
  firestore.googleapis.com \
  storage.googleapis.com \
  logging.googleapis.com
```

### 3.1 Artifact Registry Repository

```bash
gcloud artifacts repositories create "${AR_REPO}" \
  --repository-format=docker \
  --location="${REGION}" \
  --description="True-To-Cost container images"
```

### 3.2 Private GCS Bucket (Uploaded Borrower Documents)

Enforce uniform bucket-level access, block public access, and configure automatic object deletion for privacy hygiene.

```bash
# Create private bucket in regional location
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention=enforced

# Apply lifecycle policy (example: auto-delete uploaded docs after 7 days)
cat << 'EOF' > /tmp/gcs-lifecycle.json
{
  "rule": [
    {
      "action": { "type": "Delete" },
      "condition": { "age": 7 }
    }
  ]
}
EOF
gcloud storage buckets update "gs://${BUCKET_NAME}" --lifecycle-file=/tmp/gcs-lifecycle.json
rm -f /tmp/gcs-lifecycle.json
```

### 3.3 Cloud Firestore Database

```bash
# Create Native-mode Firestore database (one-time per project/region)
gcloud firestore databases create \
  --database="${FIRESTORE_DB}" \
  --location="${REGION}" \
  --type=firestore-native
```

### 3.4 Secret Manager Wiring

Never pass `GEMINI_API_KEY` or `SESSION_SECRET` as plain environment variables or bake them into Docker layers.

```bash
# Create secrets
gcloud secrets create gemini-api-key --replication-policy="automatic"
gcloud secrets create session-secret --replication-policy="automatic"

# Add secret versions (stdin avoids shell history leakage)
read -rs -p "Enter GEMINI_API_KEY: " GEMINI_KEY && printf "%s" "${GEMINI_KEY}" | gcloud secrets versions add gemini-api-key --data-file=- && unset GEMINI_KEY && echo
python3 -c "import secrets; print(secrets.token_urlsafe(48), end='')" | gcloud secrets versions add session-secret --data-file=-
```

---

## 4. IAM Least-Privilege Checklist

Create a dedicated runtime service account instead of using the default Compute Engine service account:

```bash
gcloud iam service-accounts create "true-to-cost-run" \
  --display-name="True-To-Cost Cloud Run Runtime"
```

Grant only the minimum required roles:

| Role | Scope | Purpose |
| --- | --- | --- |
| `roles/secretmanager.secretAccessor` | Individual secrets `gemini-api-key`, `session-secret` | Read API key and session signing secret at runtime |
| `roles/datastore.user` | Project / Firestore database | Read/write case documents and audit trails |
| `roles/storage.objectUser` | Bucket `gs://${BUCKET_NAME}` only | Upload/read/delete borrower documents in private bucket |
| `roles/logging.logWriter` | Project | Emit structured, PII-redacted application logs |
| `roles/iam.serviceAccountTokenCreator` | Self (`${RUNTIME_SA}`) *if signing GCS URLs via IAM* | Generate short-lived V4 signed URLs without static JSON keys |

Commands:

```bash
# Secrets (per-secret binding, NOT project-wide)
for SECRET in gemini-api-key session-secret; do
  gcloud secrets add-iam-policy-binding "${SECRET}" \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="roles/secretmanager.secretAccessor"
done

# Firestore
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUNTIME_SA}" \
  --role="roles/datastore.user"

# Private GCS bucket (bucket-level binding, NOT project-wide)
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${RUNTIME_SA}" \
  --role="roles/storage.objectUser"

# Cloud Logging
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUNTIME_SA}" \
  --role="roles/logging.logWriter"
```

**Verify you did NOT grant:** `roles/owner`, `roles/editor`, `roles/storage.admin`, or project-wide `roles/secretmanager.secretAccessor`.

---

## 5. Build & Deploy

### 5.1 Cloud Run demo profile — `STORAGE_MODE=memory`

Use this profile only for an ephemeral demo or development deployment when
Firestore/GCS is not available. In-memory state is local to one container
process: it is lost when the instance is restarted and is not shared between
instances. Therefore `--max-instances=1` is mandatory for this profile so a
case and its session do not move between containers with different state.

This single-instance limit is a demo/development constraint, not a substitute
for durable shared storage and not an appropriate production multi-instance
configuration. Do not use this profile for real borrower documents or for
traffic that requires persistence across revisions/restarts.

```bash
export IMAGE_TAG="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/${SERVICE_NAME}:memory-$(git rev-parse --short HEAD)"

# The default image build omits optional GCP SDKs; that is sufficient for memory mode.
gcloud builds submit \
  --tag "${IMAGE_TAG}" \
  .

gcloud run deploy "${SERVICE_NAME}" \
  --image="${IMAGE_TAG}" \
  --region="${REGION}" \
  --service-account="${RUNTIME_SA}" \
  --min-instances=1 \
  --max-instances=1 \
  --cpu=2 \
  --memory=1Gi \
  --timeout=120s \
  --port=8080 \
  --concurrency=40 \
  --set-env-vars="APP_ENV=production,STORAGE_MODE=memory,GEMINI_MODEL_EXTRACTION=gemini-3.5-flash-lite,GEMINI_MODEL_DRAFTING=gemini-3.5-flash-lite,MAX_UPLOAD_MB=10,DEMO_FALLBACK_ENABLED=true,CORS_ORIGINS=https://REPLACE_AFTER_FIRST_DEPLOY" \
  --set-secrets="GEMINI_API_KEY=gemini-api-key:latest,SESSION_SECRET=session-secret:latest" \
  --allow-unauthenticated
```

The memory-mode health response must visibly report `storage_mode: "memory"`
and `durable: false`. Treat that response and any demo/synthetic badge as part
of deployment verification; neither indicates persistent storage.

### Option A: Cloud Build (No local Docker required)

```bash
export IMAGE_TAG="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/${SERVICE_NAME}:$(git rev-parse --short HEAD)"

gcloud builds submit \
  --tag "${IMAGE_TAG}" \
  .
```

### Option B: Local Docker Build & Push

```bash
gcloud auth configure-docker "${REGION}-docker.pkg.dev"
docker build -t "${IMAGE_TAG}" .
docker push "${IMAGE_TAG}"
```

### Deploy to Cloud Run

```bash
gcloud run deploy "${SERVICE_NAME}" \
  --image="${IMAGE_TAG}" \
  --region="${REGION}" \
  --service-account="${RUNTIME_SA}" \
  --min-instances=1 \
  --cpu=2 \
  --memory=1Gi \
  --timeout=120s \
  --port=8080 \
  --concurrency=40 \
  --set-env-vars="APP_ENV=production,STORAGE_MODE=gcp,GCS_BUCKET=${BUCKET_NAME},FIRESTORE_DATABASE=${FIRESTORE_DB},GEMINI_MODEL_EXTRACTION=gemini-3.5-flash-lite,GEMINI_MODEL_DRAFTING=gemini-3.5-flash-lite,MAX_UPLOAD_MB=10,DEMO_FALLBACK_ENABLED=true,CORS_ORIGINS=https://REPLACE_AFTER_FIRST_DEPLOY" \
  --set-secrets="GEMINI_API_KEY=gemini-api-key:latest,SESSION_SECRET=session-secret:latest" \
  --allow-unauthenticated
```

> **Security Note:** For private internal pilots, omit `--allow-unauthenticated` and front the service with IAM / Identity-Aware Proxy. After the first deploy, update `CORS_ORIGINS` to match the exact assigned `https://*.run.app` (or custom domain) URL.

---

## 6. Three Separate Release Gates & Post-Deploy Smoke Verification

Per ADR-011, release readiness is tracked as three **separate, independent gates** — passing one never implies passing the others:

| Gate | Pass Criteria | Current Status |
| --- | --- | --- |
| **Gate A — Local Verification** | Unit/integration tests (`$env:PYTHONPATH="backend"; python -m pytest backend/tests -q`), effective APR (`((1 + r_m)^12 - 1) * 100` at `tol=1e-10`), `R1–R7` rules, 5-condition HTTP `403` approval gate, frozen API contract tests, and frontend build pass. | **Verified** |
| **Gate B — Container Verification** | `docker build -t true-to-cost:phase9 .` succeeds cleanly, container runs as non-root `appuser` (UID `10001`), `GET /api/health` passes, `POST /api/sample` reads bundled `data/synthetic/`, and SPA serves from `frontend/dist` on `$PORT`. | **Verified via Docker `29.9.2`** |
| **Gate C — Live Cloud & Live Gemini Verification** | Cloud Run revision is live with Secret Manager, Firestore, and private GCS wired (`[gcp]` extra installed); smoke checks below pass; live Gemini extraction/drafting works with `GEMINI_API_KEY`; Cloud Logging contains zero raw secrets/PII. | **NOT VERIFIED** (requires `gcloud` CLI, GCP project, and `GEMINI_API_KEY`) |

### Live Cloud Smoke Checks (Gate 3)

```bash
SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" --format='value(status.url)')"

# 1. Healthcheck
curl -sf "${SERVICE_URL}/api/health" | python3 -m json.tool

# 2. Verify synthetic sample fallback works (Case A)
curl -sf -X POST "${SERVICE_URL}/api/sample" | head -c 400 && echo

# 3. Verify frontend SPA loads
curl -sI "${SERVICE_URL}/" | head -n 5
```

Also verify manually:
- Unapproved `POST /api/cases/{id}/draft` returns `403 Forbidden`.
- Oversized uploads (> `MAX_UPLOAD_MB`) return `413 Payload Too Large`.
- Unsupported MIME types / spoofed magic bytes return `415 Unsupported Media Type`.
- Cloud Logging entries contain no raw PAN/account numbers, API keys, or session secrets.

---

## 7. Rollback & Operations

- **Instant revision rollback:**
  ```bash
  gcloud run revisions list --service="${SERVICE_NAME}" --region="${REGION}"
  gcloud run services update-traffic "${SERVICE_NAME}" \
    --region="${REGION}" \
    --to-revisions="PREVIOUS_REVISION_NAME=100"
  ```
- **Model rotation without code changes:** Update `GEMINI_MODEL_EXTRACTION` or `GEMINI_MODEL_DRAFTING` via `gcloud run services update --update-env-vars=...`.
- **Log inspection:**
  ```bash
  gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=${SERVICE_NAME}" \
    --limit=50 --format="table(timestamp,severity,textPayload)"
  ```
