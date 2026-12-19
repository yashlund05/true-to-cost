# Phase 9 — Cost & Infrastructure Report (Gate C)

- **Resources created / charges incurred:** **None ($0.00)** — zero paid resources created, billing not modified.
- **Recommended minimal Cloud Run deployment footprint** *(once billing is enabled on an authorized project)*:
  - Region: `asia-south1`
  - Service: `true-to-cost`
  - Scaling: `--min-instances=0` (scale-to-zero) / `--max-instances=2`
  - Compute: `--cpu=1 --memory=1Gi --timeout=120s --concurrency=40`
  - Artifact Registry: `asia-south1-docker.pkg.dev/<PROJECT_ID>/true-to-cost/app:<TAG>`
  - Secrets (Secret Manager): `GEMINI_API_KEY`, `SESSION_SECRET`
  - Env vars: `APP_ENV=production`, `STORAGE_MODE=memory` (or `gcp` after resolving `BLK-03`/`BLK-04`), `GEMINI_MODEL_EXTRACTION=gemini-3.5-flash-lite`, `GEMINI_MODEL_DRAFTING=gemini-3.5-flash-lite`, `DEMO_FALLBACK_ENABLED=true`
- **Free-tier expectation:** Low demo traffic stays within Google Cloud Run free tier under `min-instances=0` scale-to-zero.
