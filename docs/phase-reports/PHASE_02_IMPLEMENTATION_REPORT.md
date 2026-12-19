# Phase 2 Implementation Report — Deterministic APR, Cash-Flow & Date Engine

> **Branch:** `verify/phase-02-financial-engine`  
> **Date:** 2026-12-19  
> **Scope:** Minimal Stage 2 hardening edits across `backend/app/engine/{apr,cashflows,dates}.py`.  
> **Contract Preservation:** Public API signatures and **ADR-004** (`apr_effective_pct = ((1 + r_m)^12 - 1) * 100` primary, `apr_nominal_pct = 12 * r_m * 100` secondary explicitly labelled `"nominal"`, tolerance `1e-10`, no XIRR toggle) remain **unchanged**. Zero hardcoded benchmark constants.

---

## 1. Diff Summary (`git diff --stat backend/app/engine/`)

| File | Insertions | Deletions | Owner |
|---|---:|---:|---|
| `backend/app/engine/apr.py` | +57 | −9 | AGENT-01 (`p2-apr`) |
| `backend/app/engine/cashflows.py` | +15 | −3 | `p2-cashflows` |
| `backend/app/engine/dates.py` | +7 | −2 | `p2-dates` |
| **Total** | **+79** | **−14** | |

---

## 2. Edits by Module

### 2.1 `backend/app/engine/apr.py` (+57 / −9)

1. **Strict rate validation in `npv()` and `npv_derivative()`:** Rejects `bool`, non-`(int, float)`, non-finite (`nan`, `inf`, `-inf`), and `<= -1.0` rates with `ValueError`. Previously `npv(nan, [100, -110])` bypassed `rate <= -1.0`, broke out at `t=1`, and silently returned `cf_0`.
2. **Negative-rate underflow & overflow guards in `npv()` and `npv_derivative()`:** When `discount` underflows to `0.0` (e.g. `r = -0.9999` over 100 months), skips `cf == 0.0` and returns `math.copysign(math.inf, cf)` (`-cf` in `npv_derivative`) instead of raising `ZeroDivisionError`. Also returns early if running `total` becomes non-finite.
3. **Solver parameter validation in `calculate_monthly_irr()`:** Added `not math.isfinite(tolerance)` to the `ValueError` guard alongside existing `bool`, non-`(int, float)`, and `<= 0.0` checks. `bool`, non-`int`, and `< 1` checks on `max_iterations` were already enforced and remain intact.
4. **Bracket symmetry in `_find_sign_bracket()`:** Added `if f_hi == 0.0: return hi, hi, 0.0, 0.0` in the upward fallback scan to match the primary upward scan.
5. **Overflow guard on effective APR in `calculate_apr()`:** Wrapped `((1.0 + monthly_irr) ** 12 - 1.0) * 100.0` in `try ... except OverflowError` and checked `not math.isfinite(apr_effective_pct)`, raising `ValueError`.
6. **Multiple-sign-change ambiguity detection in `calculate_monthly_irr()`:** Counts non-zero sign transitions in the validated cash-flow vector. If `sign_changes > 1`, raises `ValueError("Ambiguous cash-flow series with multiple sign changes may have multiple IRR roots; provide a standard single-sign-change loan cash-flow vector.")`. Standard borrower loans (`[+N_net, -E_1, ..., -E_n]`) have exactly 1 sign change and remain unaffected.
7. **Strict monthly IRR domain invariant:** Before returning (both early exact-zero return and main solver return), verifies `math.isfinite(r) and r > -1.0`, raising `ValueError` otherwise.

### 2.2 `backend/app/engine/cashflows.py` (+15 / −3)

1. **EMI overflow fallback in `calculate_reducing_balance_emi()`:** Catches `OverflowError` on `(1 + monthly_rate) ** tenure_months` and falls back to the algebraically equivalent `principal * monthly_rate / (1 - (1 + monthly_rate) ** -tenure_months)`; raises `ValueError` if the result is non-finite. Exact output on normal inputs is unchanged.
2. **Type guard in `build_cash_flows()`:** Validates `isinstance(extra_period_charges, Mapping)` before calling `.items()`, raising `ValueError` instead of `AttributeError` for non-mappings (e.g. lists).
3. **Signed-zero normalization in `build_cash_flows()`:** Appends `0.0 if outflow == 0.0 else -outflow` so zero-payment periods emit `+0.0` instead of `-0.0`.

### 2.3 `backend/app/engine/dates.py` (+7 / −2)

1. **Strict `datetime` rejection in `parse_iso_date()`:** Explicitly rejects `datetime` (naive and timezone-aware) with `ValueError` before checking `isinstance(value, date)` (since `datetime` is a subclass of `date`).
2. **Strict `YYYY-MM-DD` regex validation:** Replaced `len(text) != 10` with `_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")` before calling `date.fromisoformat(text)`, rejecting Python 3.11+ ISO week dates such as `"2026-W01-1"`.
3. **Frozen month-end clamping policy (unchanged, verified):** `add_months()` clamps overflow days to the target month's last calendar day (e.g. `2024-01-31 + 1m -> 2024-02-29`, `2026-01-31 + 1m -> 2026-02-28`, `2100-01-31 + 1m -> 2100-02-28`, `2000-01-31 + 1m -> 2000-02-29`). `build_monthly_due_dates()` anchors every offset to the original start date (`2026-01-31` → `Jan 31, Feb 28, Mar 31, Apr 30`), eliminating cumulative month-end drift.

---

## 3. Inline Verification Summary

| Module | Checks Executed | Result |
|---|---|---|
| `apr.py` | Bad rates (`nan`, `inf`, `-inf`, `bool`, `str`, `<= -1.0`), negative-rate underflow (`-0.9999`, 100m), bad `tolerance`/`max_iterations`, mocked `OverflowError`, multi-sign-change vectors (`[100, -230, 132]`, `[1000, -3000, 2200]`, with interior zeros), single-sign-change with zeros, RBI Annex B/C & Case A golden parity | PASS (`ValueError` on invalid/ambiguous inputs; golden values exact) |
| `cashflows.py` | Extreme EMI `(10000, 10000, 1200)` finite limit & `(1e308, 1e10, 1200)` `ValueError`, non-`Mapping` `extra_period_charges` `ValueError`, positive `0.0` normalization, `test_cashflows.py` | PASS (`30 passed` pre-new-tests) |
| `dates.py` | Naive & tz-aware `datetime`, `"2026-W01-1"`, invalid lengths/calendar dates, month-end/century-leap clamping, `build_monthly_due_dates` drift-free monotonicity, `test_cashflows.py` + `test_eligibility.py` | PASS (`46 passed` pre-new-tests) |

---

## 4. Non-Blocking Observations Noted for Future Hardening

- `cashflows.py:216` clamps `abs(closing) < 1e-9` in `build_amortization_schedule()`. On very large long-tenure loans (e.g. ₹50,00,000 @ 9.5% over 240m/360m), floating-point drift leaves `-1.65e-7` / `-1.48e-7` (~`3e-14` relative). Using `max(1e-9, 1e-12 * principal)` is a clean optional follow-up.
- RB-IOS 2026 deadline constants (`DEFAULT_WAIT_DAYS=30`, `FILING_WINDOW_DAYS=90`) and date-delta calculations intentionally remain in `backend/app/eligibility.py` (which reuses `parse_iso_date`).

---

*See `PHASE_02_REFERENCE_RECONCILIATION.md` for standalone 50-digit `Decimal` verification and `PHASE_02_VERIFICATION_REPORT.md` for full pytest regression results.*
