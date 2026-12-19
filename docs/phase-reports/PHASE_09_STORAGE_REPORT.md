# Phase 9 Storage Engineering Report (`p9c-storage` / AGENT-01)

- **Branch:** `verify/phase-09-engineering-completion` (base HEAD `6bb30ad`)
- **Scope (exclusively owned files):**
  - `backend/app/store.py`
  - `backend/tests/test_store.py`
  - `backend/tests/test_store_gcp.py` (new, **mocked — not live cloud**)
  - `docs/phase-reports/PHASE_09_STORAGE_REPORT.md`
- **Exclusions honored:** No `.env` changes, no Gemini API keys touched, no `gcloud` or live cloud invocations.

## Summary of Fixes

### 1. BLK-03 — `FirestoreGcsCaseStore` `sessions_index` Atomic Consistency
- Added optional keyword-only `firestore_client` and `storage_client` injection parameters to `FirestoreGcsCaseStore.__init__` so mocked tests can inject fake clients cleanly without altering production fail-closed behavior (`GCS_BUCKET` validation and `google-cloud-firestore` / `google-cloud-storage` import guards remain enforced).
- Added `_session_index_ref`, `_session_index_payload`, and `_extract_session_hashes` helpers mapping `sessions_index/{token_hash}` to `{token_hash, case_id, session_id, expires_at, revoked_at}`.
- **`create_case`:** Atomically commits `cases/{case_id}` and all `sessions_index/{token_hash}` entries via `self._db.batch()`. Handles duplicate `case_id` deterministically by deleting stale `sessions_index` entries removed from the replacement record.
- **`save_case`:** Raises `StorageBackendError` if the target case does not exist (matching `InMemoryCaseStore` and `LocalJsonCaseStore`), then atomically writes `cases/{case_id}`, upserts current `sessions_index` entries (including `revoked_at` / `expires_at` updates), and deletes stale `sessions_index` entries removed from the case.
- **`delete_case`:** Deletes GCS document blobs, then atomically deletes `cases/{case_id}` and all associated `sessions_index/{token_hash}` entries via `self._db.batch()`.
- **`find_session_by_token_hash`:** Returns `None` cleanly for empty/missing hashes and orphaned index entries whose `case_id` no longer exists.
- **`revoke_session`:** Delegates persistence to `save_case`, ensuring `revoked_at` is updated atomically in both `cases/{case_id}` and `sessions_index/{token_hash}`.
- **Error propagation:** Re-raises `StorageBackendError` without double-wrapping; batch commit failures propagate cleanly without partial writes.

### 2. BLK-05 — Async `store.get_store()` Mode Selection & Fail-Closed Behavior
- Removed `NotImplementedError("Phase 8")` from `get_store()`.
- Implemented mode-tracked singleton caching (`_ASYNC_STORE_SINGLETON` + `_ASYNC_STORE_MODE`, both cleared by `reset_async_store()`).
- Canonicalizes `firestore`, `gcp`, and `firestore_gcs` to `firestore_gcs`, constructs `FirestoreGcsCaseStore`, and fails closed with `StorageBackendError` when `GCS_BUCKET` or GCP dependencies are missing — never silently falling back to memory or returning a stale cached `MemoryStore`.
- Supports `local` (`LocalJsonCaseStore`) and `memory` (cached `MemoryStore` over sync `get_store(cfg)`).
- Raises `ValueError` for unsupported storage modes.

### 3. SEC-02 — `LocalJsonCaseStore` Path Containment
- Replaced naive `str(full).startswith(str(self._base_dir.resolve()))` in both `get_document_bytes` and `delete_document_bytes` with `full.is_relative_to(base)` to block sibling-prefix traversal (e.g., `../store_evil/secret.txt`) as well as parent directory traversal.

## Verification Results (Local Verification Gate)

Command:
```powershell
$env:PYTHONPATH="backend"; python -m pytest backend/tests/test_store.py backend/tests/test_store_gcp.py backend/tests/test_api_integration.py -v
```

| Test File | Tests | Result | Notes |
| --- | ---: | --- | --- |
| `backend/tests/test_store.py` | 3 | PASS | Updated `test_get_store_singleton_and_firestore_fails_closed` to assert `StorageBackendError` instead of `NotImplementedError("Phase 8")`. |
| `backend/tests/test_store_gcp.py` | 19 | PASS | **Mocked — not live cloud.** Covers 10 BLK-03 scenarios + missing-case save, 7 BLK-05 selection/fail-closed/singleton tests, and SEC-02 sibling-prefix & parent traversal tests. |
| `backend/tests/test_api_integration.py` | 5 | PASS | Existing API integration suite remains green. |
| **Total** | **27** | **27 passed in 3.11s** | Exit code 0. |

## Release Gate Status (ADR-011)

- **Local Verification:** PASS (27/27 passed; GCP adapter tests are **mocked — not live cloud**).
- **Container Verification:** Not executed in this slice.
- **Live Cloud Verification:** Not executed (strictly excluded; no `gcloud` or live Firestore/GCS calls made).
