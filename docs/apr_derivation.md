# True-To-Cost — APR Derivation (Hero Case A)

> **SYNTHETIC – FOR DEMO.** All loan figures below are synthetic test data defined in `data/synthetic/case_a_params.json` and verified by `data/synthetic/_tools/solve_case.py`.

## 1. Fixed APR Convention

Per `docs/00_MASTER_PLAN.md` §4.4 and `GEMINI.md` Hard Rule 2:
- **Cash flows:** $t = 0$ is the net disbursed inflow $+\text{NetDisbursed}$ (sanctioned principal minus upfront deductions); $t = 1 \dots N$ are monthly EMI outflows $-\text{EMI}$ on a reducing-balance schedule.
- **Monthly IRR ($r$):** Solve $\sum_{t=1}^{N} \frac{\text{EMI}}{(1 + r)^t} = \text{NetDisbursed}$ via bisection on $[0, 1]$ with tolerance $10^{-12}$.
- **Annualisation:** $\text{APR} = r \times 12$. No alternative conventions or toggles.

---

## 2. Hero Case A — Loan Inputs

| Parameter | Value | Notes |
|---|---|---|
| Case ID | `CASE-A-HERO` | Synthetic personal loan |
| Lender | Kuber QuickFin NBFC Pvt Ltd (Fictional) | Synthetic |
| Sanctioned Principal ($P$) | ₹5,00,000 | — |
| Tenure ($N$) | 36 months | Monthly reducing balance |
| Nominal Interest Rate ($i$) | 14.00% p.a. | Monthly nominal rate $i_m = 0.14 / 12 = 0.0116666667$ |
| Exact Formula EMI | ₹17,088.82 | $P \cdot \frac{i_m (1 + i_m)^{36}}{(1 + i_m)^{36} - 1}$ |
| **Rounded Monthly EMI** | **₹17,089** | Rounded to nearest whole rupee |
| Total Scheduled Repayments | ₹6,15,204 | $36 \times ₹17,089$ |
| Disbursal Date ($t = 0$) | `2026-09-05` | — |
| First EMI Date ($t = 1$) | `2026-10-05` | — |
| Last EMI Date ($t = 36$) | `2029-09-05` | — |

---

## 3. Upfront Deductions & Net Disbursed Computation

### 3.1 Fee Line Items

| ID | Fee Description | Disclosed in KFS? | Base (₹) | GST Rate | GST (₹) | Total Deducted (₹) |
|---|---|---|---:|---:|---:|---:|
| `FEE-01` | Processing Fee (1.0%) | **Yes** | 5,000 | 18% | 900 | **5,900** |
| `FEE-02` | Credit Shield Insurance Premium | **No** | 15,000 | 18% | 2,700 | **17,700** |
| `FEE-03` | Convenience / Platform Fee | **No** | 4,000 | 18% | 720 | **4,720** |
| `FEE-04` | Documentation Fee (flat, incl. 18% GST) | **No** | 3,390 | 18% | 610 | **4,000** |
| `FEE-05` | Stamp Duty & Franking Excess (statutory exempt) | **No** | 300 | 0% | 0 | **300** |
| | **Disclosed Fees Subtotal (KFS)** | | **5,000** | | **900** | **5,900** |
| | **Undisclosed Fees Subtotal (Hidden)** | | **22,690** | | **4,030** | **26,720** |
| | **Total Upfront Deductions (Bank Statement)** | | **27,690** | | **4,930** | **32,620** |

### 3.2 Net Disbursed Amounts

| Basis | Computation | Net Disbursed (₹) |
|---|---|---:|
| **Disclosed (KFS-listed fees only)** | $₹5,00,000 - ₹5,900$ | **₹4,94,100** |
| **True (Actual bank statement credit)** | $₹5,00,000 - ₹32,620 = ₹4,94,100 - ₹26,720$ | **₹4,67,380** |
| **Undisclosed Deductions Total** | $₹17,700 + ₹4,720 + ₹4,000 + ₹300$ | **₹26,720** |

---

## 4. IRR Equations & APR Solutions

### 4.1 Disclosed APR (KFS-Listed Fees Only)

Solve for monthly IRR $r_{\text{disclosed}}$ such that:

$$\sum_{t=1}^{36} \frac{17{,}089}{(1 + r_{\text{disclosed}})^t} = 494{,}100$$

- **Solved monthly IRR:** $r_{\text{disclosed}} = 0.012365114465$ ($1.236511\%$ per month)
- **Annualisation ($\times 12$):**
  $$\text{APR}_{\text{disclosed}} = 0.012365114465 \times 12 = 0.1483813736 = 14.838137\% \approx \mathbf{14.84\%}$$

### 4.2 True APR (All Actual Upfront Deductions)

Solve for monthly IRR $r_{\text{true}}$ such that:

$$\sum_{t=1}^{36} \frac{17{,}089}{(1 + r_{\text{true}})^t} = 467{,}380$$

- **Solved monthly IRR:** $r_{\text{true}} = 0.015680559648$ ($1.568056\%$ per month)
- **Annualisation ($\times 12$):**
  $$\text{APR}_{\text{true}} = 0.015680559648 \times 12 = 0.1881667158 = 18.816672\% \approx \mathbf{18.82\%}$$

### 4.3 Headline Summary

| Metric | Exact | Reported |
|---|---:|---:|
| Disclosed APR (KFS) | 14.838137% | **14.84%** |
| True APR (Statement) | 18.816672% | **18.82%** |
| APR Gap | +3.978535 pp | **+3.98 pp** |
| Undisclosed Deductions Total | ₹26,720 | **₹26,720** |

---

## 5. Full Monthly Cash-Flow & Present-Value Verification Table

At $t = 0$, the borrower receives $+₹4,94,100$ (Disclosed basis) or $+₹4,67,380$ (True basis). From $t = 1$ to $t = 36$, the borrower pays $-₹17,089$ each month. Discounting each EMI at the solved monthly IRR ties back to the exact Net Disbursed amount.

| $t$ | Date | Cash Flow (₹) | PV at $r_{\text{disclosed}} = 1.236511\%$ (₹) | PV at $r_{\text{true}} = 1.568056\%$ (₹) |
|---:|---|---:|---:|---:|
| 0 | `2026-09-05` | $+494,100$ / $+467,380$ | $+494,100.00$ | $+467,380.00$ |
| 1 | `2026-10-05` | -17,089 | 16,880.27 | 16,825.17 |
| 2 | `2026-11-05` | -17,089 | 16,674.10 | 16,565.42 |
| 3 | `2026-12-05` | -17,089 | 16,470.44 | 16,309.67 |
| 4 | `2027-01-05` | -17,089 | 16,269.27 | 16,057.88 |
| 5 | `2027-02-05` | -17,089 | 16,070.55 | 15,809.97 |
| 6 | `2027-03-05` | -17,089 | 15,874.26 | 15,565.88 |
| 7 | `2027-04-05` | -17,089 | 15,680.38 | 15,325.57 |
| 8 | `2027-05-05` | -17,089 | 15,488.85 | 15,088.97 |
| 9 | `2027-06-05` | -17,089 | 15,299.67 | 14,856.02 |
| 10 | `2027-07-05` | -17,089 | 15,112.80 | 14,626.66 |
| 11 | `2027-08-05` | -17,089 | 14,928.21 | 14,400.85 |
| 12 | `2027-09-05` | -17,089 | 14,745.88 | 14,178.52 |
| 13 | `2027-10-05` | -17,089 | 14,565.77 | 13,959.63 |
| 14 | `2027-11-05` | -17,089 | 14,387.86 | 13,744.11 |
| 15 | `2027-12-05` | -17,089 | 14,212.13 | 13,531.92 |
| 16 | `2028-01-05` | -17,089 | 14,038.54 | 13,323.01 |
| 17 | `2028-02-05` | -17,089 | 13,867.07 | 13,117.32 |
| 18 | `2028-03-05` | -17,089 | 13,697.70 | 12,914.81 |
| 19 | `2028-04-05` | -17,089 | 13,530.39 | 12,715.43 |
| 20 | `2028-05-05` | -17,089 | 13,365.13 | 12,519.12 |
| 21 | `2028-06-05` | -17,089 | 13,201.89 | 12,325.85 |
| 22 | `2028-07-05` | -17,089 | 13,040.64 | 12,135.55 |
| 23 | `2028-08-05` | -17,089 | 12,881.36 | 11,948.20 |
| 24 | `2028-09-05` | -17,089 | 12,724.03 | 11,763.74 |
| 25 | `2028-10-05` | -17,089 | 12,568.61 | 11,582.12 |
| 26 | `2028-11-05` | -17,089 | 12,415.10 | 11,403.31 |
| 27 | `2028-12-05` | -17,089 | 12,263.46 | 11,227.26 |
| 28 | `2029-01-05` | -17,089 | 12,113.67 | 11,053.93 |
| 29 | `2029-02-05` | -17,089 | 11,965.72 | 10,883.27 |
| 30 | `2029-03-05` | -17,089 | 11,819.57 | 10,715.25 |
| 31 | `2029-04-05` | -17,089 | 11,675.20 | 10,549.83 |
| 32 | `2029-05-05` | -17,089 | 11,532.60 | 10,386.95 |
| 33 | `2029-06-05` | -17,089 | 11,391.74 | 10,226.59 |
| 34 | `2029-07-05` | -17,089 | 11,252.60 | 10,068.71 |
| 35 | `2029-08-05` | -17,089 | 11,115.16 | 9,913.27 |
| 36 | `2029-09-05` | -17,089 | 10,979.40 | 9,760.22 |
| **Sum ($t=1\dots 36$)** | | **-615,204** | **494,100.00** | **467,380.00** |
| **NPV ($t=0\dots 36$)** | | | **0.00** | **0.00** |

---

## 6. RBI KFS Annex B Illustrative Example Cross-Check (`17.07%`)

Captured in `data/synthetic/rbi_example.json` from RBI Circular `RBI/2024-25/18` (April 15, 2024), Annex B & Annex C:
- **Inputs:** Sanctioned principal ₹20,000, tenure 24 months, nominal rate 15.00% p.a. (fixed, reducing balance), upfront fees ₹400 (₹240 processing fee to RE + ₹160 third-party insurance routed through RE), net disbursed ₹19,600.
- **Exact PMT (`₹969.732961`):** Monthly IRR = `0.0142254612` → $\text{APR} = r \times 12 = \mathbf{17.070553\% \approx 17.07\%}$ (exact match to RBI Annex B).
- **Rounding note:** Annex B displays rounded EMI ₹970 and total repaid ₹23,274 (implying final instalment ₹964). Level rounded ₹970 × 24 gives `17.10%` (`17.0989%`), and `23 × 970 + 964` gives `17.08%` (`17.0764%`). The engine test in P1 should verify `17.07%` using the unrounded PMT and document this rounding difference.
