# Phase 9 — Release Blockers & Open Items

## Active Blockers for Gate C (Production / Live Cloud Run)
| ID | Severity | Component | Description | Required Action |
|---|---|---|---|---|
| `BLK-01` | **HIGH (Gate C)** | Environment | `gcloud` CLI not installed; no GCP project, billing, or Secret Manager configured | Install `gcloud`, authenticate, provision project/billing/secrets (see `docs/DEPLOYMENT.md`) |
| `BLK-02` | **HIGH (Gate C)** | Live Gemini | `GEMINI_API_KEY` not set; live multimodal extraction & live `compute_apr` round-trip not executed (`test_extract_golden.py`, `test_draft_live.py` skipped) | Set `GEMINI_API_KEY` in `.env` (local) / Secret Manager (prod) and re-run live tests |
| `BLK-03` | **HIGH (Gate C)** | `backend/app/store.py` | `FirestoreGcsCaseStore.find_session_by_token_hash` reads `sessions_index`, which `create_case`/`save_case`/`delete_case` never write or delete (would return `401` on authenticated Firestore requests) | Persist & clean up `sessions_index` documents atomically in `FirestoreGcsCaseStore` before enabling `STORAGE_MODE=gcp` |
| `BLK-04` | **HIGH (Gate C)** | `backend/requirements.txt` | `google-cloud-firestore` and `google-cloud-storage` are only in `backend/pyproject.toml [gcp]`, not `backend/requirements.txt` | Install `[gcp]` extra in `Dockerfile` (or add prod requirements file) before deploying with `STORAGE_MODE=gcp` |
| `BLK-05` | **MEDIUM (Gate C)** | `backend/app/store.py` | Latent `NotImplementedError("Phase 8")` in async `store.get_store()` when `STORE=firestore` | Complete async Firestore store adapter or standardize on one store interface |

## Non-Blocking Security / Quality Items (Track for Hardening)
| ID | Severity | Component | Description |
|---|---|---|---|
| `SEC-01` | **HIGH (latent, unmounted)** | `backend/app/routes/{cases,draft}.py` | Intentionally unmounted in `main.py`; lack `authenticate_case_owner`, `enforce_rate_limit`, and full `document_security.validate_upload` checks. **Do not mount** without adding auth/rate-limit/validation first. |
| `SEC-02` | **MEDIUM** | `backend/app/store.py:297,305` | Uses `str.startswith(...)` instead of `Path.is_relative_to(...)` for local storage path containment. |
| `INF-01` | **LOW** | `backend/app/security/rate_limit.py` | In-process rate limiter does not share state across multiple Cloud Run instances; add `--max-instances` cap or Redis/Cloud Armor in prod. |
| `INF-02` | **LOW** | Upstream `google-genai` | `DeprecationWarning: '_UnionGenericAlias'` under Python 3.14 (`google/genai/types.py:42`). |
| `INF-03` | **LOW** | Dependency scanning | `pip-audit`, `safety`, and `semgrep` are not installed locally. |
