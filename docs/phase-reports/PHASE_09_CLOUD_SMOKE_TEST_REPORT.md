# Phase 9 — Cloud Smoke Test Report (Gate C)

- **Live Cloud Run Deployment:** **NOT EXECUTED** (billing disabled on all projects under `officialayush7777@gmail.com`)
- **Live Cloud Smoke Tests:** **NOT VERIFIED** — no live Cloud Run URL exists yet.
- **Verified Proxies (do NOT substitute for Gate C):**
  - **Gate A — Local:** **PASS** (`309 passed, 0 skipped, 0 failed` with live `.env` Gemini `gemini-3.5-flash-lite` before `c1cf1ec` merge; `tsc` & `vite build` PASS).
  - **Gate B — Local Container (`true-to-cost:phase9`):** **PASS** (`HEALTHCHECK=healthy`, `/api/health` 200, `/` SPA 200, `405 ErrorEnvelope`, `/api/sample` → real `20.53%` eff / `18.82%` nom / `₹26,720`).
  - **Live Gemini API (`gemini-3.5-flash-lite`):** **PASS** (`test_extract_golden.py` & `test_draft_live.py` live).
