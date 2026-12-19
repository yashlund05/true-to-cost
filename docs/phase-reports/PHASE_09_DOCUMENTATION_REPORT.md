# Phase 9 — Documentation & Developer Experience Report

- **Agent:** `AGENT-05` (`p9-docs`)
- **Branch:** `verify/phase-09-release-readiness`
- **Baseline HEAD:** `a3e302b`
- **Date:** `2026-12-19` (IST)
- **Exclusively Owned Files:**
  - `README.md`
  - `docs/DEPLOYMENT.md`
  - `docs/ENVIRONMENT_VARIABLES.md` *(new)*
  - `docs/phase-reports/PHASE_09_DOCUMENTATION_REPORT.md` *(this report)*

---

## Summary of Changes

### 1. `README.md` (updated)
- **Removed stale Stage A wording:** Replaced the pre-build `Build-Window Note` and `(once Stage B code is implemented)` heading with accurate status reflecting implemented Phases 1–6A.1.
- **Documented implemented features:** FastAPI + React/Vite/Tailwind single deployable, deterministic APR engine (`ADR-004` effective primary `((1 + r_m)^12 - 1) * 100`, nominal `12 * r_m * 100` secondary labelled `"nominal"`, `tol=1e-10`), `R1–R7` rules, Gemini extraction + `compute_apr` tool round-trip + visibly badged `demo_fallback`, 5-condition HTTP `403` approval gate (`ADR-007`), RB-IOS 2026 eligibility kept separate from `draft_mode`, PDF/DOCX export, SHA-256 hash-chained fail-closed audit log, session auth, upload magic-byte checks, and PII redaction.
- **Refreshed exact commands:**
  - Backend: `uvicorn app.main:app --app-dir backend --port 8080`
  - Frontend: `cd frontend && npm ci && npm run dev`
  - Tests: `$env:PYTHONPATH="backend"; python -m pytest backend/tests -q` and `npm run build`
  - Docker: `docker build -t true-to-cost:phase9 .` and `docker run --rm -p 127.0.0.1:18080:8080 ... true-to-cost:phase9`
- **Added canonical links & disclaimer:** Linked to `docs/ENVIRONMENT_VARIABLES.md` and `docs/DEPLOYMENT.md`; aligned disclaimer verbatim to the mandatory legal disclaimer in `AGENTS.md`/`GEMINI.md`.
- **Added GCP extras note:** Noted `google-cloud-firestore` / `google-cloud-storage` live in `backend/pyproject.toml [gcp]`, not base `backend/requirements.txt`.
- **Honest Release Gate table:**
  - **Gate A (Local):** Verified
  - **Gate B (Container):** Verified via Docker `29.9.2`
  - **Gate C (Live Cloud & Live Gemini):** NOT VERIFIED (requires `gcloud`, GCP project, and `GEMINI_API_KEY`)

### 2. `docs/DEPLOYMENT.md` (updated)
- **Updated environment status:** Replaced stale "Docker daemon is stopped" note with verified Docker `29.9.2` status; retained honest note that `gcloud` CLI, GCP project/billing, and `GEMINI_API_KEY` are absent.
- **Added explicit GCP dependency note:** Documented that `google-cloud-firestore` and `google-cloud-storage` are declared under `[project.optional-dependencies] gcp` in `backend/pyproject.toml` (not installed by base `backend/requirements.txt` used in `Dockerfile`), and that `backend/app/store.py` (`get_store()`) currently raises `NotImplementedError("Phase 8")` for `firestore` / `gcp` / `firestore_gcs`.
- **Aligned Gate A / B / C table** clearly separating Local (Verified), Container (Verified via Docker `29.9.2`), and Live Cloud & Live Gemini (NOT VERIFIED).
- **Updated disclaimer** verbatim and linked to `docs/ENVIRONMENT_VARIABLES.md`.

### 3. `docs/ENVIRONMENT_VARIABLES.md` (new)
- Created canonical placeholder-only reference covering every environment variable read by:
  - `backend/app/config.py` (`APP_ENV`, `APP_VERSION`, `PORT`, `CORS_ORIGINS`, `STATIC_DIR`, `SYNTHETIC_DATA_DIR`, `SESSION_SECRET`, `SESSION_COOKIE_NAME`, `SESSION_TTL_HOURS`, `MAX_UPLOAD_MB`, `MAX_FILES_PER_REQUEST`, `CASE_RETENTION_DAYS`, `SAMPLE_RETENTION_HOURS`, `GEMINI_API_KEY`, `GEMINI_MODEL_EXTRACTION`, `GEMINI_MODEL_DRAFTING`, `GEMINI_TIMEOUT_SECONDS`, `STORAGE_MODE`, `LOCAL_STORAGE_DIR`, `GCS_BUCKET`, `FIRESTORE_DATABASE`, `DEMO_FALLBACK_ENABLED`),
  - `backend/app/extract.py` (direct `os.getenv("USE_CACHED_EXTRACTION")`),
  - `backend/app/store.py` (direct `os.getenv("STORE")`),
  - plus confirmation that `draft.py`, `explain.py`, and `ai/gemini_client.py` read Gemini settings exclusively through `AppConfig`.
- **Zero real secrets:** Only placeholder values, defaults, types, required/optional flags, and Secret Manager guidance.

### 4. Verification
- Checked that no files outside `AGENT-05`'s exclusive ownership were modified.
- Verified zero real API keys/secrets appear in any updated or created file.
- Verified zero stale "Stage A" or "app code not written yet" claims remain in `README.md` or `docs/DEPLOYMENT.md`.
- Verified zero fake live-Gemini or live-Cloud-Run verification claims appear.
