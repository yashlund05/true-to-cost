# Phase 1 — Implementation Report

- **Branch:** `verify/phase-01-walking-skeleton`
- **Baseline commit:** `97c6072` (`main`)
- **Authoring agents:** `p1-env-docker` (#71, #76), `p1-backend` (#72), `p1-schemas` (#73), `p1-frontend` (#74)
- **Independent QA:** `p1-qa` (`AGENT-06`)
- **Scope:** Minimal walking-skeleton fixes approved in `docs/phase-reports/PHASE_01_INITIAL_AUDIT.md`. Zero unrelated files or Person 2/3 feature code modified.

---

## Diff Summary

`git diff --stat`: **11 tracked files changed, 79 insertions(+), 28 deletions(-)**, plus **1 new test file** (`backend/tests/test_schemas.py`, 286 lines).

| File | Change | Why | Compatibility |
|---|---|---|---|
| `.dockerignore` | `+2` (`backend/.local_storage`, `.local_storage`) | Prevent local runtime storage artifacts from entering Docker build context. | Additive ignore rule; no runtime behavior change. |
| `.gitignore` | `+2` (`backend/.local_storage/`, `.local_storage/`) | Prevent local runtime storage artifacts from being tracked in git. | Additive ignore rule; no runtime behavior change. |
| `Dockerfile` | `+4 / -6` | Replaced stale `NOTE (Stage A Build-Window Prep):` header comment with accurate `Repository layout:` comment. | Comment-only; build stages, non-root `uid=10001`, `$PORT`, and `HEALTHCHECK` unchanged. |
| `backend/requirements.txt` | `-1` (removed `pytest>=8.0.0`) | Keep test dependency out of production container image (`pytest` remains in `backend/pyproject.toml` `[project.optional-dependencies] dev`). | Runtime image unaffected; dev/CI installs via `pyproject.toml`. |
| `backend/app/config.py` | `+2 / -5` | `cors_origin_list` now strips `"*"` unconditionally instead of only in production, because `allow_credentials=True` is always enabled. | Preserves explicit origins; removes invalid wildcard+credentials combination. |
| `backend/app/main.py` | `+6 / -4` | Registered `@app.exception_handler(StarletteHTTPException)` so router-level `404`/`405` errors emit standard `ErrorEnvelope` JSON; in `serve_spa`, guarded `full_path == "api" or full_path.startswith("api/")` and switched traversal check to `candidate.is_relative_to(resolved_static)`. | Aligns router errors with `docs/API_SPECIFICATION.md`; closes `/api` SPA fallthrough and prefix-match edge case. |
| `backend/app/schemas.py` | `+2` | Added `if v[0] > v[2] or v[1] > v[3]: raise ValueError(...)` in `SourceRef.validate_bbox`. | Rejects inverted bounding boxes while allowing valid degenerate boxes (`ymin == ymax` or `xmin == xmax`). |
| `backend/tests/test_schemas.py` | New file (5 tests, 286 lines) | Adds direct unit coverage for contract constants, all 13 enums, `extra="forbid"`, `SourceRef.bbox` ordering/bounds/length, and `model_dump(mode="json")` / `model_validate` roundtrip for core entities. | Test-only addition; no production code impact. |
| `frontend/src/services/api.ts` | `+40 / -8` | Added `REQUEST_TIMEOUT_MS = 15_000`, `AbortController` timeout (forwarding caller `init.signal` and clearing timer in `finally`), and typed `ApiError` mapping for `NETWORK_TIMEOUT` and `NETWORK_ERROR`. | Preserves existing API method signatures and error contract. |
| `frontend/src/App.tsx` | `+13 / -3` | Added `healthError` state; clears on `api.getHealth()` success, sets `health = null` and `healthError` on failure, and passes `healthError` to `AppHeader`. | Non-breaking prop addition; replaces silent `catch {}`. |
| `frontend/src/components/AppHeader.tsx` | `+7` | Added optional `healthError?: string | null` prop and rendered a restrained `rose` `Backend offline` badge (with `healthError` tooltip) when `!health && healthError`. | Optional prop; backwards-compatible. |
| `frontend/src/components/Footer.tsx` | `+1 / -1` | Removed literal markdown backticks around `(1 + r_m)^12 - 1`. | Copy polish only. |

---

## Tests Added

`backend/tests/test_schemas.py` (5 tests):
1. `test_constants_match_contract` — verifies `APR_CONVENTION`, `GENESIS_PREV_HASH`, and `MANDATORY_DISCLAIMER`.
2. `test_enum_parity_with_data_model` — verifies value parity for all 13 enums against `docs/DATA_MODEL.md`.
3. `test_strict_model_forbids_extra_fields` — verifies `extra="forbid"` on `SourceRef` and `CreateCaseRequest`.
4. `test_source_ref_bbox_valid_and_invalid` — verifies valid, degenerate (`ymin == ymax`, `xmin == xmax`), wrong length, out-of-range, and inverted bounding boxes.
5. `test_core_entity_roundtrip` — verifies JSON roundtrip for `Extraction`, `Analysis`, `Finding`, `Approval`, `Draft` (including default disclaimer), `AuditEvent`, and `ToolCallTrace`.

---

## Scope Confirmation

`git diff --name-only` matches exactly the 11 approved files above, and `git status --short` shows only `backend/tests/test_schemas.py` and `docs/phase-reports/` as untracked. No Person 2/3 feature code, frozen endpoint signatures, or APR math logic were touched.
