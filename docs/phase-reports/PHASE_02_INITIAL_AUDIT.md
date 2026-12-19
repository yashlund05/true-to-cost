# Phase 2 — Initial Audit Report (Stage 1)

- **Branch:** `verify/phase-02-financial-engine` (from `main` @ `1aba226`, which contains `97c6072`, `a3962da`, `7fca9a0`)
- **Audit date:** `2026-12-19` (IST)
- **Mode:** Strictly read-only parallel audit across `AGENT-01`..`AGENT-05`
- **Frozen ADR-004:** Intact (`apr_effective_pct = ((1 + r_m)^12 - 1) * 100` primary; `apr_nominal_pct = 12 * r_m * 100` secondary labelled `"nominal"`)

> [!IMPORTANT]
> **Prompt Section 3 Typo Flagged:** The prompt listed RBI Annex B/C as `+₹1,00,000` over `240` months. The actual official benchmark in `docs/apr_derivation.md` and `data/synthetic/golden.json` is **`+₹19,600` net disbursed** (`₹20,000` principal − `₹400` upfront fees) over **`24` months**, matching `r_m = 0.014225461206` (`18.471560%` eff / `17.070553%` nom) for exact PMT `₹969.732961` and `r_m = 0.014249079113` (`18.504670%` eff / `17.098895%` nom) for rounded EPI `₹970`.

---

## Requirement Audit Matrix

| Requirement | Agent | Initial Status | Key Evidence / Defect |
|---|---|---|---|
| Monthly IRR solver (`npv`, Newton + bisection, `tol=1e-10`) | `p2-apr` | PASS | Converges in 4 iterations on RBI & Case A; analytic derivative; zero hardcoded constants |
| Effective & Nominal APR (ADR-004) | `p2-apr` | PASS | `apr_effective_pct` primary, `apr_nominal_pct` labelled `"nominal"`, no XIRR toggle |
| `npv` / `npv_derivative` `NaN`/`Inf` rate & negative-rate underflow | `p2-apr` | **FAIL** | `npv(nan, [100, -110])` silently returns `100.0`; `tolerance=nan/inf` bypass `<= 0.0`; `discount == 0.0` raises `ZeroDivisionError` |
| `calculate_net_disbursed_amount()` & disclosed/actual isolation | `p2-cashflows` | PASS | Exact Case A `494000.0` / `467280.0`; pure functions |
| `calculate_reducing_balance_emi()` & `build_cash_flows()` | `p2-cashflows` | **PARTIAL** | Extreme `(rate, tenure)` raises `OverflowError` instead of `ValueError`; non-`Mapping` `extra_period_charges` raises `AttributeError`; `-0.0` cosmetic output |
| `add_months()`, `days_between()`, `build_monthly_due_dates()` | `p2-dates` | PASS | Proper clamping (`2024`, `2026`, `2100`, `2000`), zero month-end drift, year crossings |
| `parse_iso_date()` `datetime` & ISO week rejection | `p2-dates` | **FAIL** | `isinstance(value, date)` accepts `datetime` (subclass of `date`), causing `TypeError` in `days_between`; `len == 10` accepts `"2026-W01-1"` returning `2025-12-29` |
| Existing `test_apr.py` & `test_cashflows.py` (40 passed in `0.20s`) | `p2-tests` | **PARTIAL** | Missing negative-IRR, ultra-low/high rate, 240m/360m tenure, multiple sign changes, `-inf`, numeric-string, `bool` `tolerance`/`max_iterations`, determinism tests |
| `backend/tests/test_dates.py` | `p2-integration-tests` | **FAIL** (missing) | File does not exist yet (only basic assertions in `test_cashflows.py`) |
| Integration (`case_service.py`, `function_calling.py`, `rules.py`) | `p2-integration-tests` | PASS | Python authoritative everywhere; `compute_apr` rejects model overrides; effective APR primary everywhere |

*(Non-blocking integration notes logged without touching outside Phase 2 ownership: `case_service.py` does not pass `recurring_fees_per_period`; `rules.py` omits `nominal_note` when `disclosed_apr_effective_pct` is pre-passed; `eligibility.py` reuses `parse_iso_date` properly.)*

---

## Approved Surgical Fixes (Stage 2)

1. **`backend/app/engine/apr.py` (`p2-apr`):** Reject non-finite `rate` in `npv`/`npv_derivative`; reject non-finite/bool `tolerance` & bool `max_iterations` in `calculate_monthly_irr`; guard `discount == 0.0` underflow in `npv`/`npv_derivative`; add `f_hi == 0.0` fallback symmetry; guard `OverflowError` on `apr_effective_pct`.
2. **`backend/app/engine/cashflows.py` (`p2-cashflows`):** Avoid `OverflowError` in `calculate_reducing_balance_emi` (raise `ValueError`); require `isinstance(extra_period_charges, Mapping)`; normalize `-0.0` to `0.0`.
3. **`backend/app/engine/dates.py` (`p2-dates`):** Reject `datetime` instances explicitly in `parse_iso_date`; validate strict `^\d{4}-\d{2}-\d{2}$` regex before `date.fromisoformat`.
4. **`backend/tests/test_apr.py` & `backend/tests/test_cashflows.py` (`p2-tests`):** Add missing edge-case tests (negative IRR, ultra-low/high rate, 240m/360m tenure, multiple sign changes, `-math.inf`, numeric strings, `bool` `tolerance`/`max_iterations`, `tolerance=nan/inf`, `npv(nan)`, `OverflowError`→`ValueError`, determinism).
5. **`backend/tests/test_dates.py` (`p2-integration-tests`):** Create standalone test suite covering `parse_iso_date` (`datetime`, `"2026-W01-1"`, whitespace, invalid calendar), `add_months` (leap/century/year-crossings), `days_between`, `build_monthly_due_dates` (no drift), and R6 cross-module date check.
