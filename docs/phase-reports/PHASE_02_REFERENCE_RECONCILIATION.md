# Phase 2 — Reference Mathematical Reconciliation Report

- **Phase:** Phase 2 — Deterministic APR & Date Engine
- **Branch:** `verify/phase-02-financial-engine`
- **Auditor:** `p2-qa` (`AGENT-06`, Independent Mathematical QA Auditor — read-only on all code, tests, and ADRs)
- **Date:** `2026-12-19` (IST)
- **Independent Reference Solver:** Standalone 50-digit `decimal.Decimal` bisection (`prec = 50`, `200` iterations, stop `|hi - lo| < 1e-45`, **zero imports** from `backend/app/engine/`)
- **Verdict:** **PASS**

> [!IMPORTANT]
> **Prompt Section 3 Typo Noted:** The prompt listed the RBI Annex B/C benchmark as `+₹1,00,000` over `240` months. The actual official benchmark in `docs/apr_derivation.md` and `data/synthetic/golden.json` is **`+₹19,600` net disbursed** (`₹20,000` sanctioned principal − `₹400` upfront fees: `₹240` lender + `₹160` third-party) over **`24` months**. All derivations below use the verified official benchmark.

---

## 1. Independent 50-Digit `Decimal` Derivation

| Scenario | Cash-Flow Vector | Monthly IRR ($r_m$) | **Primary: Effective APR** `((1+r_m)^12 - 1)*100` | Secondary: Nominal APR `12*r_m*100` *(nominal)* | `Decimal` NPV Residual |
|---|---|---|---|---|---|
| **RBI Annex B/C — exact theoretical PMT** (`P=20000`, `i=0.15/12`, `n=24`) | `[+19600, -969.732960939020294444 × 24]` | `0.014225461205501521` | **`18.471559953022%`** (`18.47%`) | `17.070553446602%` (`17.07%`) | `-5.8228E-42` |
| **RBI Annex B/C — rounded literal PMT** (`969.732961`) | `[+19600, -969.732961 × 24]` | `0.014225461210895215` | **`18.471559960582%`** (`18.47%`) | `17.070553453074%` (`17.07%`) | `4.6476E-41` |
| **RBI Annex B/C — published rounded EPI** (`970`) | `[+19600, -970 × 24]` | `0.014249079113262718` | **`18.504669854614%`** (`18.50%`) | `17.098894935915%` (`17.10%`) | `2.2656E-41` |
| **Case A — Disclosed (KFS net)** | `[+494000, -17086 × 36]` | `0.012366696350996086` | **`15.892197470597%`** (`15.89%`) | `14.840035621195%` (`14.84%`) | `-9.0706E-40` |
| **Case A — Actual (post-debit net)** | `[+467280, -17086 × 36]` | `0.015682878014102539` | **`20.530671514523%`** (`20.53%`) | `18.819453616923%` (`18.82%`) | `1.3081E-39` |

### Case A Exact Deltas (Actual − Disclosed)

| Metric | Exact 50-digit `Decimal` Delta | Display Value |
|---|---|---|
| Net disbursal difference (`disclosed - actual`) | `₹26,720` | `₹26,720` |
| Monthly IRR difference ($r_{m,\text{actual}} - r_{m,\text{disclosed}}$) | `+0.003316181663106454` | `+0.003316` |
| **Effective APR difference (pp / bps)** | **`+4.638474043926 pp`** / **`+463.847404 bps`** | **`+4.64 pp`** (`+464 bps`) |
| Nominal APR difference (pp) *(nominal)* | `+3.979417995728 pp` | `+3.98 pp` (`+398 bps`) |

---

## 2. Exact Theoretical PMT vs. Rounded Literal `₹969.732961`

Formula: $\text{PMT} = P \cdot \frac{i(1+i)^n}{(1+i)^n - 1}$ with $P = 20000$, $i = 0.15/12 = 0.0125$, $n = 24$:

| Quantity | Value |
|---|---|
| Exact 50-digit `Decimal` PMT | `969.732960939020294444` |
| Rounded 6-decimal literal PMT (`apr_derivation.md` / `golden.json`) | `969.732961000000000000` |
| Difference (`literal - exact`) | `+6.097971e-8` ₹/mo |
| Resulting $r_m$ difference | `+5.393694e-12` |
| Resulting `apr_effective_pct` difference | `+7.560441e-9 pp` (`~0.00000076 bps`) |
| Resulting `apr_nominal_pct` difference | `+6.472433e-9 pp` (`~0.00000065 bps`) |

**Explanation:** The literal `969.732961` is simply the exact theoretical PMT rounded up by `₹0.000000061/month` to 6 decimal places. That shifts the monthly IRR by `5.39e-12` (well below display rounding and below any financial materiality) and leaves both 2-decimal display outputs (`18.47%` effective / `17.07%` nominal) and 6-decimal reference outputs (`18.471560%` / `17.070553%`) identical.

---

## 3. Engine `backend/app/engine/apr.py` vs. Independent 50-Digit `Decimal`

| Scenario | $r_m$ Abs / Rel Err | Effective APR (pp) Abs / Rel Err | Nominal APR (pp) Abs / Rel Err | Engine Iters | Engine Residual | Converged |
|---|---|---|---|---|---|---|
| `rbi_exact_pmt_formula` | `4.201E-17` / `2.953E-15` | `4.181E-14` / `2.263E-15` | `5.021E-14` / `2.941E-15` | `4` | `-1.819E-12` | `true` |
| `rbi_literal_969_732961` | `7.789E-17` / `5.475E-15` | `4.230E-14` / `2.290E-15` | `9.186E-14` / `5.381E-15` | `4` | `-7.731E-12` | `true` |
| `rbi_rounded_970` | `7.576E-17` / `5.317E-15` | `2.158E-13` / `1.166E-14` | `8.832E-14` / `5.165E-15` | `4` | `-3.854E-11` | `true` |
| `case_a_disclosed` | `4.615E-18` / `3.732E-16` | `2.324E-14` / `1.462E-15` | `6.739E-15` / `4.541E-16` | `4` | `-1.146E-10` | `true` |
| `case_a_actual` | `1.105E-16` / `7.048E-15` | `2.662E-13` / `1.297E-14` | `1.326E-13` / `7.048E-15` | `4` | `1.590E-09` | `true` |

- **Maximum absolute error across all 5 cases:**
  - `monthly_irr`: **`1.105E-16`** (6 orders of magnitude better than `1e-10` tolerance)
  - `apr_effective_pct`: **`2.662E-13 pp`**
  - `apr_nominal_pct`: **`1.326E-13 pp`**
- **Engine PMT vs. exact `Decimal` PMT (`calculate_reducing_balance_emi(20000.0, 15.0, 24)`):**
  - Engine: `969.732960939023`
  - `Decimal`: `969.732960939020294444`
  - Abs diff: **`2.706E-12`** (IEEE-754 double-precision rounding in `(1 + 0.0125)^24`).

---

## 4. Comparison Against `data/synthetic/golden.json` & `docs/apr_derivation.md`

All 12 stored fields in `golden.json` (`rbi_reference_benchmark` and `apr_computation`) match the 50-digit `Decimal` reference to the exact precision to which `golden.json` is rounded:

| `golden.json` Field | 50-digit `Decimal` | `golden.json` | Abs Diff (Rounding Only) |
|---|---|---|---|
| `rbi_unrounded_rm` | `0.014225461206` | `0.014225461206` | `4.985E-13` |
| `rbi_unrounded_eff` | `18.471559953022` | `18.47156` | `4.698E-08` |
| `rbi_unrounded_nom` | `17.070553446602` | `17.070553` | `4.466E-07` |
| `rbi_rounded_rm` | `0.014249079113` | `0.014249079113` | `2.627E-13` |
| `rbi_rounded_eff` | `18.504669854614` | `18.50467` | `1.454E-07` |
| `rbi_rounded_nom` | `17.098894935915` | `17.098895` | `6.408E-08` |
| `case_a_disc_rm` | `0.012366696351` | `0.012366696351` | `3.914E-15` |
| `case_a_disc_eff` | `15.892197470597` | `15.892197` | `4.706E-07` |
| `case_a_disc_nom` | `14.840035621195` | `14.840036` | `3.788E-07` |
| `case_a_act_rm` | `0.015682878014` | `0.015682878014` | `1.025E-13` |
| `case_a_act_eff` | `20.530671514523` | `20.530672` | `4.855E-07` |
| `case_a_act_nom` | `18.819453616923` | `18.819454` | `3.831E-07` |

*(Note: `docs/apr_derivation.md` Section 2.2 matches `rbi_exact_pmt_formula` to 12 dp on $r_m$ and 6 dp on percentages; Section 3.3 matches Case A to 12 dp on $r_m$ and 6 dp on percentages.)*

---

## 5. Governance & Integrity Checks

| Check | Command / Evidence | Result |
|---|---|---|
| ADR-004 unmodified | `git diff docs/DECISION_LOG.md` → empty output | **PASS** |
| Primary formula & label | `apr_effective_pct = ((1 + r_m)^12 - 1) * 100`, `effective_annual_used = True`, `nominal_label = "nominal"`, `convention = "EFFECTIVE_ANNUALIZED_1_PLUS_RM_POW_12_MINUS_1_TOL_1E-10"` | **PASS** |
| Zero hardcoded RBI/Case A constants | `Select-String -Path backend/app/engine/*.py -Pattern "19600\|969\.73\|970\|494000\|467280\|17086\|18\.47\|18\.50\|17\.07\|17\.09\|26720"` → zero matches | **PASS** |
| Read-only audit discipline | Zero edits made to `backend/*`, `frontend/*`, or `docs/DECISION_LOG.md` by `p2-qa` | **PASS** |
| Baseline compile & regression (pre-#101/#102) | `python -m compileall -q backend/app` (`exit 0`); `$env:PYTHONPATH="backend"; python -m pytest backend/tests --tb=short -o addopts=""` → **`264 passed, 1 skipped, 1 warning in 7.26s`** (`DeprecationWarning` in `google/genai/types.py:42`) | **PASS** |

---

## 6. Reconciliation Verdict

**PASS** — All five benchmark schedules reconcile between the standalone 50-digit `Decimal` bisection solver and `backend/app/engine/apr.py` with maximum absolute error **`1.105E-16`** on monthly IRR and **`2.662E-13 pp`** on effective APR (zero hardcoded constants, ADR-004 intact).
