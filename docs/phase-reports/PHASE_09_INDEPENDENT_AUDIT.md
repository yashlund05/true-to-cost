# Phase 9 — Independent Adversarial Release Audit

- **Auditor:** `AGENT-06` (`p9-qa`, Independent Adversarial Release Auditor)
- **Branch / HEAD:** `verify/phase-09-release-readiness` @ `a3e302b41bd1a7042e9dd72b6d6a5170cdb3899f`
- **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`
- **Date (UTC):** `2026-12-19`
- **Mode:** Strictly read-only on all code, docs, tests, and peer reports. Exclusively authored this file.

---

## Executive Verdict

**Independent Release Verdict: `CONDITIONAL PASS`**

| Release Gate (per ADR-011) | Independent Status | Summary |
| --- | --- | --- |
| **Gate A — Local Verification** | **`PASS`** | `307 passed, 2 skipped, 1 warning` (309 collected). Both skips are live Gemini tests gated strictly on `GEMINI_API_KEY`. Exact Case A (`golden.json`) and RBI Annex B/C APR math verified independently. |
| **Gate B — Container Verification** | **`PASS`** | `true-to-cost:phase9` (`2fbccb374a04`, `373MB`) verified present locally; `PHASE_09_CONTAINER_REPORT.md` evidence cross-checked cleanly (non-root `appuser`, healthcheck, `/api/sample`, 405 `ErrorEnvelope`, SPA serving). |
| **Gate C — Live Cloud & Live Gemini** | **`NOT VERIFIED`** | Blocked by missing `gcloud` CLI, no GCP project/billing/Secret Manager, missing `GEMINI_API_KEY`, and two `STORAGE_MODE=gcp` blockers (`QA-01`, `QA-02`). |

> **Finding Summary:** **0 Critical | 3 High | 1 Medium | 2 Low | 1 Info**

---

## 1. Repository & Governance Checks

| Check | Command / Evidence | Result |
| --- | --- | --- |
| `HEAD` commit | `git rev-parse HEAD` -> `a3e302b41bd1a7042e9dd72b6d6a5170cdb3899f` | **PASS** |
| Branch | `git branch --show-current` -> `verify/phase-09-release-readiness` | **PASS** |
| `eacd2de` ancestor check | `git merge-base --is-ancestor eacd2de HEAD` -> exit `0` | **PASS** |
| `ADR-004` integrity | `git diff docs/DECISION_LOG.md` empty; `ADR-004` present at line `30` | **PASS** |
| Whitespace / diff check | `git diff --check` -> exit `0` (LF/CRLF warnings only on modified docs) | **PASS** |
| Working tree | `M README.md`, `M docs/DEPLOYMENT.md`, untracked `docs/ENVIRONMENT_VARIABLES.md` and `docs/phase-reports/PHASE_09_*.md` | **PASS** (no unintended app-code edits) |

---

## 2. Independent Test Suite & Skip Verification

Command executed:
```powershell
$env:PYTHONPATH="backend"; python -m pytest backend/tests -q --tb=short -rs
```

- **Exit Code:** `0`
- **Counts (verified directly from run log):** **309 collected — `307 passed`, `2 skipped`, `0 failed`, `1 warning`**
- **Skipped tests inspected (no hidden weakening):**
  1. `backend/tests/test_draft_live.py:15` — `@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY not set")`
  2. `backend/tests/test_extract_golden.py:17` — `@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY not set; skipping live golden extraction test")`
- **Warning (1, third-party):** `google\genai\types.py:42: DeprecationWarning: '_UnionGenericAlias' is deprecated and slated for removal in Python 3.17`.

---

## 3. Independent APR & RBI Annex B/C Verification

Executed inline against `app.engine.apr.calculate_apr` (default `tolerance=1e-10`, Newton-Raphson convergence in `4` iterations):

| Benchmark | Inputs | Effective APR (`(1+r_m)^12-1`) | Nominal APR (`12*r_m`) | Monthly IRR (`r_m`) | Result |
| --- | --- | ---: | ---: | ---: | --- |
| **Case A Disclosed (`golden.json`)** | `494000`, `-17086 x 36` | `15.892197%` | `14.840036%` | `0.012366696351` | **EXACT MATCH** |
| **Case A Actual (`golden.json`)** | `467280`, `-17086 x 36` | `20.530672%` | `18.819454%` | `0.015682878014` | **EXACT MATCH** |
| **RBI Annex B/C (exact PMT)** | `19600`, `-969.732961 x 24` | `18.471560%` | `17.070553%` | `0.014225461206` | **MATCH** (published `17.07%` nominal) |
| **RBI Annex B/C (rounded EPI)** | `19600`, `-970 x 24` | `18.504670%` | `17.098895%` | — | **MATCH** |
| **RBI Annex B/C (last EMI adjusted)** | `19600`, `-970 x 23, -964` | `18.478447%` | `17.076449%` | — | **MATCH** |

*Note:* `data/synthetic/case_a_params.json` (`494100`/`467380`, `emi=17089`) yields slightly different numbers (`15.890024%` / `20.527370%` eff) — logged below as `QA-05` (Low).

---

## 4. Docker Image & Peer Report Spot-Checks

1. **Docker Image (`true-to-cost:phase9`):** Confirmed present via `docker images true-to-cost:phase9`:
   - `ID: 2fbccb374a04`, `Created: 2026-12-19 11:43:53 +0530 IST`, `Size: 373MB`.
   - Matches `docs/phase-reports/PHASE_09_CONTAINER_REPORT.md` metadata and endpoint matrix (`GET /api/health` 200, `GET /` 200, `POST /api/does-not-exist` 405 `ErrorEnvelope`, `POST /api/sample` 201, `GET /api/cases/{id}` 200 with `apr_effective_pct=20.53`, `disclosed_apr_effective_pct=15.89`, `net_disbursed_inr=467280.0`).
2. **`PHASE_09_CLOUD_REPORT.md` spot-check:** Independently confirmed via `git grep`:
   - `google-cloud-firestore` / `google-cloud-storage` appear only in `backend/pyproject.toml:26-27`, absent from `backend/requirements.txt`.
   - `sessions_index` appears only once in `backend/app/store.py` (line `452`, read path in `find_session_by_token_hash`), never written or deleted.
3. **`PHASE_09_SECURITY_REPORT.md` spot-check:** Independently confirmed via `git grep`:
   - `routes.cases` / `routes.draft` / `include_router` are not mounted in `backend/app/main.py` (only `backend/app/routes/__init__.py` imports `app.routes.cases`).
   - `backend/app/store.py:297, 305` uses `str(full).startswith(str(self._base_dir.resolve()))`.
4. **`README.md` spot-check:**
   - Zero fake live-Gemini or live Cloud Run claims.
   - Honest Release Gate table (Gate A `Verified`, Gate B `Verified via Docker 29.9.2`, Gate C `NOT VERIFIED`).
   - Mandatory legal disclaimer present verbatim at line `7`.

---

## 5. Structured Findings

### `QA-01` — Missing GCP SDK Dependencies in Runtime Image
- **Severity:** **High** (Blocker for `STORAGE_MODE=gcp` / Gate C)
- **File / Component:** `backend/requirements.txt`, `backend/pyproject.toml:26-27`, `Dockerfile`
- **Evidence:** `git grep -n -E "google-cloud-(firestore|storage)" backend/requirements.txt backend/pyproject.toml` returns matches only in `backend/pyproject.toml:26-27`. `Dockerfile` installs `backend/requirements.txt`.
- **Impact:** Starting the current container image with `STORAGE_MODE=gcp` crashes on startup when `FirestoreGcsCaseStore.__init__` attempts to import `google-cloud-firestore` and `google-cloud-storage`.
- **Required Remediation:** Add `google-cloud-firestore>=2.19.0` and `google-cloud-storage>=2.18.0` to `backend/requirements.txt` (or install `.[gcp]` in `Dockerfile`).
- **Verification Required:** Rebuild image, verify `import google.cloud.firestore, google.cloud.storage` succeeds inside container, and run Gate C smoke test with `STORAGE_MODE=gcp`.

### `QA-02` — `sessions_index` Read-Without-Write in `FirestoreGcsCaseStore`
- **Severity:** **High** (Blocker for `STORAGE_MODE=gcp` / Gate C)
- **File / Component:** `backend/app/store.py:452` (`FirestoreGcsCaseStore`)
- **Evidence:** `git grep -n "sessions_index" backend/app/store.py` returns only line `452` (`self._db.collection("sessions_index").document(token_hash).get()`). No write/delete calls exist in `create_case`, `save_case`, or `delete_case`.
- **Impact:** In live Firestore+GCS mode, `find_session_by_token_hash` always returns `None`, causing authenticated case requests to fail with HTTP `401`.
- **Required Remediation:** Persist `sessions_index/{token_hash}` documents in `create_case` and `save_case`, and remove them in `delete_case`.
- **Verification Required:** Add unit test with mocked Firestore client verifying create -> lookup -> revoke/delete lifecycle; confirm authenticated flow on Gate C Cloud Run.

### `QA-03` — Unmounted Routers Lack Auth & Rate-Limiting (Latent)
- **Severity:** **High** (Latent — active `app.main:app` surface is unaffected today)
- **File / Component:** `backend/app/routes/cases.py`, `backend/app/routes/draft.py`
- **Evidence:** Confirmed unmounted via `git grep -n -E "routes\.cases|routes\.draft|include_router" backend/app/` (only `backend/app/routes/__init__.py` imports `cases.py`). Per `PHASE_09_SECURITY_REPORT.md`, both routers omit `authenticate_case_owner` and `enforce_rate_limit`, and `routes/cases.py` lacks full `app.document_security.validate_upload` checks.
- **Impact:** If a future change mounts either router into `main.py` as-is, it introduces unauthenticated case access (IDOR), missing rate limiting, and weaker upload validation.
- **Required Remediation:** Either archive/remove the unused routers or add `Depends(authenticate_case_owner)`, `enforce_rate_limit(...)`, and `validate_upload` before mounting.
- **Verification Required:** Route-audit test asserting every `/api/cases/{case_id}*` route enforces `authenticate_case_owner`.

### `QA-04` — Local Storage Path Check Uses `str.startswith`
- **Severity:** **Medium**
- **File / Component:** `backend/app/store.py:297, 305`
- **Evidence:** `if not str(full).startswith(str(self._base_dir.resolve())):` and matching check at line `305`.
- **Impact:** Theoretical sibling-directory prefix collision (e.g., `.local_storage_other`). Current exploitability is low because `build_storage_key` validates IDs/filenames with strict regexes.
- **Required Remediation:** Replace both checks with `full.is_relative_to(self._base_dir.resolve())`.
- **Verification Required:** Unit test verifying a sibling-prefix path is rejected by `get_document_bytes` and `delete_document_bytes`.

### `QA-05` — Minor Fixture Divergence Between `case_a_params.json` and `golden.json`
- **Severity:** **Low**
- **File / Component:** `data/synthetic/case_a_params.json` vs. `data/synthetic/golden.json`
- **Evidence:** `case_a_params.json` uses `emi=17089`, `net_disbursed_disclosed=494100`, `net_disbursed_true=467380` (`15.890024%` / `20.527370%` eff), whereas canonical `golden.json` (used by `/api/sample` and tests) uses `emi=17086`, `494000`, `467280` (`15.892197%` / `20.530672%` eff).
- **Impact:** Potential reader confusion when cross-checking raw synthetic parameter files against `golden.json` and API output.
- **Required Remediation:** Reconcile `case_a_params.json` with `golden.json` or explicitly mark it as a legacy pre-canonical parameter draft.
- **Verification Required:** Spot-check JSON values match canonical `golden.json` APR expectations.

### `QA-06` — Minor Dependency, Warning & Hygiene Notes
- **Severity:** **Low**
- **File / Component:** `backend/requirements.txt`, host Python `3.14.6`, `google-genai`
- **Evidence:** `google/genai/types.py:42` emits `DeprecationWarning` (`_UnionGenericAlias`); `backend/requirements.txt` uses `>=` lower bounds instead of pinned versions; `PHASE_09_SECURITY_REPORT.md` reports 6 non-exploitable Bandit Low findings and notes `pip-audit`/`safety`/`semgrep` are not installed locally.
- **Impact:** Non-blocking for local/container verification; minor reproducibility and future Python 3.17 compatibility consideration.
- **Required Remediation:** Pin runtime dependencies before production release, add `pip-audit` + `npm audit --omit=dev` in CI, and replace type-narrowing `assert`s flagged by Bandit `B101`.
- **Verification Required:** Clean CI dependency scan and pinned rebuild.

### `QA-07` — Gate C & Live Gemini Remain Unverified
- **Severity:** **Info** (Release Gate Tracking per ADR-011)
- **File / Component:** Live GCP environment, `backend/tests/test_draft_live.py`, `backend/tests/test_extract_golden.py`
- **Evidence:** `gcloud` CLI is missing, no GCP project/billing/Secret Manager is provisioned, and `GEMINI_API_KEY` is unset. Both live pytest checks skip cleanly for that exact reason.
- **Impact:** Release cannot be promoted to `PASS` for Gate C until live Cloud Run and live Gemini verification are executed.
- **Required Remediation:** Complete `QA-01` and `QA-02`, provision GCP resources per `docs/DEPLOYMENT.md`, set `GEMINI_API_KEY` in Secret Manager, and run live smoke + golden tests.
- **Verification Required:** Recorded Gate C Cloud Run output and passing `test_draft_live.py` / `test_extract_golden.py` runs.

---

## 6. Legal Disclaimer

> This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome.
