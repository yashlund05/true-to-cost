# Phase 9 — Final Blockers & External Prerequisites

## Resolved Engineering Blockers (This Execution)
| ID | Former Issue | Status |
|---|---|---|
| `BLK-03` | `FirestoreGcsCaseStore` `sessions_index` read-without-write | **RESOLVED** (`backend/app/store.py`, 19 mocked tests) |
| `BLK-04` | Missing `[gcp]` deps in container build | **RESOLVED** (`backend/requirements-gcp.txt` + `ARG INSTALL_GCP=false|true`, both images verified) |
| `BLK-05` | Latent `NotImplementedError("Phase 8")` in async `store.get_store()` | **RESOLVED** (fail-closed async singleton selection) |
| `SEC-02` | `LocalJsonCaseStore` `str.startswith` path check | **RESOLVED** (`Path.is_relative_to`) |

## External Prerequisites (Out of Scope for This Execution)
| ID | Status | Description |
|---|---|---|
| `EXT-01` | **NOT VERIFIED — OUT OF SCOPE** | Live Google Cloud Run deployment (`gcloud` / authorized billing-enabled GCP project / Secret Manager / IAM) |
| `EXT-02` | **NOT VERIFIED — OUT OF SCOPE** | Live Firestore & GCS integration against real cloud resources (only mocked/import-level tests executed in this run) |
| `EXT-03` | **NOT VERIFIED — OUT OF SCOPE** | Re-running live Gemini credential tests (previously verified historical PASS on `gemini-3.5-flash-lite`; excluded here) |

## Non-Blocking Notes
- `backend/app/routes/{cases,draft}.py`: Intentionally unmounted in `main.py` (must add auth, rate-limit, and full upload validation before ever mounting).
- `frontend/package.json`: No automated frontend unit-test script configured yet (`tsc` + `vite build` pass).
- `DashboardView.tsx:257`: Informational label note (`"Security Guarantee"` on the 403 gate card).
- `bandit` / `pip-audit` / `safety` not installed locally in this environment.
