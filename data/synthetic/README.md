# Synthetic Test Data — True-To-Cost (Hero Case A)

> [!IMPORTANT]
> **Baseline Alignment Note (`main`, 2026-12-19):** The **active tested fixtures** on `main` (`golden.json`, `kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`) use the **Meridian FinServe Ltd. / Aarav Mehta** Case A baseline (`₹5,00,000`, `36m`, `13.99%`, EMI `₹17,086`, disclosed fee `₹6,000`, `₹26,720` undisclosed debits) and **ADR-004 effective annualisation** (`15.89% → 20.53%` effective primary; `14.84% → 18.82%` nominal comparison).
> The `Kuber QuickFin NBFC Pvt Ltd` helper files (`case_a_params.json`, `cached_extraction.json`, `rbi_example.json`, `_previews/`, `_tools/`) merged from commit `fb7320c` are retained for historical reference only — do **not** run `make_docs.py` without team alignment or it will overwrite the active `main` fixtures verified by `pytest`.

> **SYNTHETIC – FOR DEMO.** All entities, account numbers, and loan documents in this directory are 100% synthetic test fixtures.

## Files

| File | Description |
|---|---|
| `case_a_params.json` | Canonical numerical parameters for Hero Case A (₹5,00,000, 36m, 14.00% p.a., EMI ₹17,089, Disclosed APR **14.84%**, True APR **18.82%**, Undisclosed total **₹26,720**). |
| `rbi_example.json` | Reconstructed RBI KFS Annex B/C illustrative example (`RBI/2024-25/18`, Apr 15, 2024; 17.07% APR). |
| `kfs.pdf` | 2-page synthetic RBI-style Key Facts Statement (Part 1 terms & disclosed processing fee only; Part 2 GRO/Nodal Officer + Annex C illustrative schedule). |
| `statement.pdf` | 2-page synthetic Sahyadri Co-operative Bank statement showing disbursal credit (₹4,94,100), 4 separate same-day undisclosed fee debits totalling ₹26,720, first 3 EMIs, and unrelated noise transactions. |
| `app_screenshot.png` | 1080×2340 synthetic KuberQuick mobile checkout screen with `"Zero hidden charges ✓"`, `"Processing fee: as applicable"`, and pre-ticked `"I agree to T&C"` checkbox. |
| `kfs_scanned_skewed.jpg` | Page 1 of `kfs.pdf` rasterised at 150 dpi, rotated 3.5°, slightly blurred, with paper-grey background and JPEG noise. |
| `golden.json` | Ground-truth expected extraction (KFS, Statement, Screenshot with `SourceRef`) and expected `Analysis` (APRs, 36-month cash flows, rules R1–R7 findings, and expected `compute_apr` tool call). |
| `cached_extraction.json` | Extraction-only subset of `golden.json` used when `USE_CACHED_EXTRACTION=true` (demo fallback). |
| `_previews/` | 150-dpi PNG previews of each PDF page (`kfs_page1.png`, `kfs_page2.png`, `statement_page1.png`, `statement_page2.png`). |
| `_tools/solve_case.py` | Throwaway solver & verifier for `case_a_params.json`. |
| `_tools/make_docs.py` | Data generator for `kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`, and `_previews/`. |

## How to Regenerate & Verify

```powershell
# 1. Install data-tool dependencies (once)
python -m pip install -r data/synthetic/_tools/requirements.txt

# 2. Verify Case A numbers (14.84% / 18.82% / INR 26,720)
python data/synthetic/_tools/solve_case.py --verify data/synthetic/case_a_params.json

# 3. Regenerate PDFs, screenshot, skewed scan, and PNG previews
python data/synthetic/_tools/make_docs.py
```
