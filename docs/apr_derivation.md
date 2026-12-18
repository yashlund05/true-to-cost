# APR Mathematical Derivation & Verification

> **Status:** Revised per **ADR-004 (effective annualisation)** and verified via independent Python bisection + Newton-Raphson solvers to `1e-10` tolerance (2026-12-18).  
> **Scope:** Financial computation specification for **True-To-Cost** (`Gemini reads. Code calculates. You approve.`).

---

## 1. Fixed APR Convention (ADR-004 — Revised)

True-To-Cost uses **effective annualisation** as its **primary** RBI-compliant APR convention:

- **Basis:** Internal Rate of Return (IRR) on **net disbursed amount** ($t = 0$ inflow received by the borrower).
- **Periodicity:** Equal monthly periods $t = 0, 1, 2, \dots, n$.
- **Cash-flow vector:**
  $$\text{CF} = \left[ +N_{\text{net}},\ -E_1,\ -E_2,\ \dots,\ -E_n \right]$$
  where $N_{\text{net}} = P - F_{\text{upfront}}$ (sanctioned principal minus upfront/near-disbursal fees deducted from or immediately debited against the borrower's proceeds).
- **Equation solved:**
  $$\text{NPV}(r_m) = \sum_{t=0}^{n} \frac{\text{CF}_t}{(1 + r_m)^t} = 0$$
- **Primary APR (Effective Annualisation — MANDATORY):**
  $$\text{APR}_{\text{effective}} = \left((1 + r_m)^{12} - 1\right) \times 100\%$$
- **Secondary Comparison (Nominal — DISPLAY ONLY, explicitly labelled `"nominal"`):**
  $$\text{APR}_{\text{nominal}} = \left(12 \times r_m\right) \times 100\%$$
  *Nominal APR is **never** substituted for effective APR. It is shown separately and explicitly labelled `"nominal"` solely for reconciliation against legacy Excel `RATE() × 12` illustrations.*
- **Solver & Tolerance:** Bracketed bisection + Newton-Raphson refinement in Python to tolerance $\le 10^{-10}$ on monthly rate $r_m$.
- **Rounding:** Compute in full IEEE-754 double precision; round only at display time to **2 decimal places** (`0.01%`).

---

## 2. Independent Reconstruction: RBI KFS Annex B/C Illustrative Example

### 2.1 Inputs (Published Example)

| Parameter | Value |
|---|---|
| Loan Type | Personal Loan (Fixed Rate) |
| Sanctioned Principal ($P$) | ₹20,000 |
| Stated Nominal Interest Rate | 15.00% p.a. (monthly rate `0.0125`) |
| Tenure ($n$) | 24 months |
| Upfront Fees (Lender) | ₹240 |
| Upfront Fees (Third-Party) | ₹160 |
| Total Upfront Fees ($F$) | ₹400 |
| Net Disbursed Amount ($N_{\text{net}}$) | ₹19,600 |
| Exact Unrounded PMT | `₹969.732961` |
| Published Rounded EPI | `₹970` / month |
| Published RBI Example Figure | **17.07%** |

### 2.2 Exact Side-by-Side Reconciliation (Zero Hardcoding)

| Schedule | $r_m$ (Monthly IRR) | **Primary: `apr_effective_pct`** `((1+r_m)^12 - 1)×100` | Secondary: `apr_nominal_pct` `12×r_m×100` *(nominal)* | Newton NPV Residual |
|---|---|---|---|---|
| **Exact unrounded PMT (`₹969.732961`)** | `0.014225461206` | **`18.471560%`** → **`18.47%`** | `17.070553%` → `17.07%` | `-8.41e-12` |
| **Rounded EPI (`₹970.000000`)** | `0.014249079113` | **`18.504670%`** → **`18.50%`** | `17.098895%` → `17.10%` | `1.52e-11` |

### 2.3 Honest Explanation of Discrepancies

1. **Nominal vs. Effective Annualisation (+140.10 bps / +140.58 bps):**
   - RBI's published **17.07%** matches `apr_nominal_pct` (`12 × r_m`) on the **unrounded** instalment (`17.070553%`).
   - Under True-To-Cost's **primary effective annualisation** (`(1 + r_m)^12 − 1`), the exact same cash flows compound to **`18.47%`** (unrounded) / **`18.50%`** (rounded EPI).
2. **Unrounded PMT vs. Rounded EPI (+2.83 bps nominal / +3.31 bps effective):**
   - Rounding the monthly instalment up from `₹969.732961` to `₹970` adds `₹0.267039/month` (`₹6.41` over 24 months), raising `apr_nominal_pct` from `17.070553%` to `17.098895%` (`+2.83 bps`) and `apr_effective_pct` from `18.471560%` to `18.504670%` (`+3.31 bps`).
3. **Zero hardcoding:** Both effective and nominal figures emerge strictly from solving $\text{NPV}(r_m) = 0$.

---

## 3. Case A Synthetic Demo Derivation

**Fictional Borrower:** Aarav Mehta (Account `XXXX-XXXX-4821`)  
**Fictional Lender:** Meridian FinServe Ltd. *(SYNTHETIC — FOR DEMO)*  
**Marketing Claim (`app_screenshot.png`):** `"Zero hidden charges"`

### 3.1 Loan Terms & Disclosed Cash Flows (`kfs.pdf`)

| Parameter | Value | Source |
|---|---|---|
| Sanctioned Principal ($P$) | ₹5,00,000 | `kfs.pdf` p. 1 |
| Tenure ($n$) | 36 months | `kfs.pdf` p. 1 |
| Nominal Interest Rate (Fixed) | 13.99% p.a. (`0.011658333...`/mo) | `kfs.pdf` p. 1 |
| Exact Unrounded PMT | ₹17,086.39 | Computed |
| Disclosed Monthly EPI / EMI | **₹17,086** | `kfs.pdf` p. 1 |
| Disclosed Upfront Processing Fee (incl. GST) | **₹6,000** | `kfs.pdf` p. 1 |
| Disclosed Documentation Fee | **₹0 (Not disclosed in KFS)** | `kfs.pdf` p. 1 |
| Net Disbursed Amount (per KFS) | **₹4,94,000** | `kfs.pdf` p. 1 |
| Total Repayments ($36 \times ₹17,086$) | ₹6,15,096 | Derived |
| Total Interest ($₹6,15,096 - ₹5,00,000$) | ₹1,15,096 | Derived |
| Disclosed Total Cost of Credit | ₹1,21,096 | Derived |

### 3.2 Undisclosed Charges Observed in Bank Statement (`statement.pdf`)

| # | Description | Amount (₹) | KFS Status | Consent Status | Statement Ref |
|---|---|---|---|---|---|
| 1 | **Documentation & File Fee** *(highlighted example)* | **4,000** | `UNDISCLOSED` | `NOT_FOUND` | `statement.pdf` p. 1 |
| 2 | Bundled Credit Shield Insurance | 11,800 | `UNDISCLOSED` | `NOT_FOUND` | `statement.pdf` p. 1 |
| 3 | Platform / Tech Facilitation Fee | 6,420 | `UNDISCLOSED` | `NOT_FOUND` | `statement.pdf` p. 1 |
| 4 | Third-Party Verification & Legal Charge | 2,500 | `UNDISCLOSED` | `UNKNOWN` | `statement.pdf` p. 1 |
| 5 | Administrative & Mandate Setup Fee | 2,000 | `UNDISCLOSED` | `DISPUTED` | `statement.pdf` p. 1 |
| | **Total Identified Undisclosed Charges** | **₹26,720** | | | |

- **Effective Net Disbursed Proceeds:** `₹4,94,000 − ₹26,720` = **₹4,67,280**
- **Actual Total Cost of Credit:** `₹1,15,096 (interest) + ₹6,000 (disclosed) + ₹26,720 (undisclosed)` = **₹1,47,816**

### 3.3 Exact Verified Effective & Nominal APR Side-by-Side Table

| Metric | Cash-Flow Vector | $r_m$ (Monthly IRR) | **Primary: `apr_effective_pct`** `((1+r_m)^12 - 1)×100` | Secondary: `apr_nominal_pct` `12×r_m×100` *(nominal)* |
|---|---|---|---|---|
| **Disclosed basis (KFS net)** | `[+494000, -17086 × 36]` | `0.012366696351` | **`15.892197%`** → **`15.89%`** | `14.840036%` → `14.84%` *(nominal)* |
| **Actual basis (post-debits)** | `[+467280, -17086 × 36]` | `0.015682878014` | **`20.530672%`** → **`20.53%`** | `18.819454%` → `18.82%` *(nominal)* |
| **Difference (Gap)** | `−₹26,720` net proceeds | `+0.003316181663` | **`+4.638474 pp`** → **`+4.64%` (`+464 bps`)** | `+3.979418 pp` → `+3.98%` (`+398 bps`, *nominal*) |

### 3.4 Document Consistency & Label Note

- The existing synthetic PDF/image fixtures (`kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`) remain **100% consistent** in principal (`₹5,00,000`), tenure (`36m`), nominal rate (`13.99%`), EMI (`₹17,086`), disclosed processing fee (`₹6,000`), KFS net disbursal (`₹4,94,000`), undisclosed debits (`₹26,720`, incl. `₹4,000` documentation fee), and effective net proceeds (`₹4,67,280`).
- **Important label transparency:** The lender's `kfs.pdf` prints **`14.84% p.a. (IRR on net disbursed, monthly × 12)`** — explicitly stating the **nominal** formula. Under True-To-Cost's primary **effective annualisation** (ADR-004), the exact KFS-basis effective APR is **`15.89%`** and the actual post-debit effective APR is **`20.53%`** (gap **`+4.64 pp`**). Under nominal comparison (`12 × r_m`), those same cash flows are **`14.84%`** vs. **`18.82%`** (gap **`+3.98 pp`**).

---

## 4. Solver Verification Output (Tolerance `1e-10`)

```text
Exact RBI PMT: 969.732961
RBI Annex B/C (exact unrounded PMT):
  r_m=0.014225461206 | apr_effective_pct=18.471560% | apr_nominal_pct=17.070553% | bis_iter=35 npv=-1.01e-06 | newt_iter=2 npv=-8.41e-12
RBI Annex B/C (rounded EPI = Rs 970):
  r_m=0.014249079113 | apr_effective_pct=18.504670% | apr_nominal_pct=17.098895% | bis_iter=35 npv=4.77e-06 | newt_iter=2 npv=1.52e-11
Case A Disclosed (net 494,000, EMI 17,086, 36m):
  r_m=0.012366696351 | apr_effective_pct=15.892197% | apr_nominal_pct=14.840036% | bis_iter=35 npv=-1.53e-05 | newt_iter=2 npv=-7.64e-11
Case A Actual (net 467,280, EMI 17,086, 36m):
  r_m=0.015682878014 | apr_effective_pct=20.530672% | apr_nominal_pct=18.819454% | bis_iter=35 npv=-8.74e-05 | newt_iter=2 npv=-2.49e-10
Case A Effective Gap: 4.638474 pp (463.85 bps)
Case A Nominal Gap:   3.979418 pp (397.94 bps)
```

---

*Disclaimer: Financial calculations above illustrate deterministic APR computation using fictional Case A data and the published RBI KFS illustrative structure. This document does not constitute legal or financial advice.*
