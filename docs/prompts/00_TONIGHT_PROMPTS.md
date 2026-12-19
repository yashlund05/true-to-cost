# Prompt Pack: TONIGHT (Fri 18 Dec): prep only, no app code

How to use: open `D:\true-to-cost` in Antigravity, run the prompts **in order**, and paste each one as-is. Review the output before running the next prompt. Each prompt ends with acceptance checks; don't move on until they pass.

---

## T0: Context bootstrap (run first)

```
You are joining project True-To-Cost in this workspace. Read docs/00_MASTER_PLAN.md, docs/01_PLAN_TEAM3.md and docs/02_PLAN_SOLO.md fully before doing anything.

Create two files at the repo root:

1. GEMINI.md: permanent context for every future session. Include:
   - One-paragraph product summary and the principle "Gemini reads. Code calculates. You approve."
   - Hard rules (numbered, imperative):
     a. The LLM never performs arithmetic. All money/APR/date maths lives in backend/app/engine/ as pure, deterministic, unit-tested Python. The engine value is authoritative; Gemini function-call results are recorded and cross-checked, never trusted.
     b. APR convention is fixed: monthly IRR on net disbursed cash flows, reducing balance, APR = monthly IRR × 12. No alternative conventions.
     c. Drafting requires ≥1 approved finding: UI disables the button AND API returns 403.
     d. Only approved findings are sent to the drafting model.
     e. Mask account numbers/PII before any Gemini call.
     f. Every extracted value carries a SourceRef {doc_kind, page, bbox?, quote}.
     g. Use only the frozen facts in docs/00_MASTER_PLAN.md §0; never invent regulatory claims, statistics or legal citations.
     h. Data is synthetic; footer "Not legal advice. No refund is promised." on all letters.
     i. Integrity: no application code exists before 9:00 Sat 19 Dec 2026. Before then, only docs, synthetic data, golden values, prompt text and setup are allowed.
   - Stack: Python 3.11 FastAPI + Pydantic v2 + google-genai SDK; React + Vite + TypeScript + Tailwind; single Cloud Run container; Firestore; Cloud Storage; Secret Manager.
   - Repo layout and API contract copied from master plan §4.1–4.2.
   - Coding conventions: type hints everywhere, small pure functions, pytest, no secrets in code (read from env), model IDs in one config constant, ruff-clean.
   - Workflow rules for the agent: one module per task; write/adjust tests first for engine and rules; run tests before declaring done; never modify docs/00_MASTER_PLAN.md §0 without being told; when unsure, stop and ask.

2. AGENTS.md: identical rules, condensed to ≤60 lines (for tools that read AGENTS.md).

Do NOT create any backend/ or frontend/ code. Do not create a Dockerfile.

Acceptance: both files exist; GEMINI.md contains all 9 hard rules verbatim in meaning; no code directories created. Print a 5-line summary of what you understood.
```

---

## T1: Synthetic hero case: numbers first (math only, no documents yet)

```
Read GEMINI.md and docs/00_MASTER_PLAN.md §4.4 and §5.

Goal: design synthetic hero loan "Case A" whose numbers, under OUR fixed convention (monthly IRR on net disbursed amount, reducing balance, APR = IRR×12), give:
- Disclosed APR (computed from KFS-listed fees only) = 14.84%
- True APR (computed from all upfront deductions actually debited on the statement) = 18.82%
- Undisclosed deductions total = ₹26,720, which must include a ₹4,000 "Documentation Fee"
All three must match when rounded to 2 decimals / exact rupees.

Method:
- Write a throwaway solver script at data/synthetic/_tools/solve_case.py (this is a data-generation tool, not application code). Use standard EMI formula with rounding of EMI to whole rupees, and a robust IRR (bisection on [0, 1] monthly, tolerance 1e-12).
- Search over realistic Indian personal-loan parameters: principal ₹3–8 lakh (round thousands), tenure 24–60 months, nominal rate 11–16% p.a. (step 0.01%), disclosed fees (e.g. processing fee 1–2.5% + GST 18%), and undisclosed items summing to ₹26,720 (e.g. Documentation Fee ₹4,000; Credit Shield Insurance; Convenience/Platform Fee; Stamp duty excess; each with GST where realistic).
- Prefer round, believable numbers. If the exact triple is unattainable, report the closest solution and the residual; do NOT fake numbers.

Also prepare data/synthetic/rbi_example.json: reconstruct the RBI KFS illustrative example (APR 17.07%) inputs as best you can from public sources you can cite; include "source" and "confidence" fields; if inputs are ambiguous, say so.

Output:
1. data/synthetic/case_a_params.json: every parameter, EMI, disbursal date (use 2026-09-05), first EMI date (2026-10-05), monthly schedule dates, fee line items with disclosed:true/false and GST.
2. docs/apr_derivation.md: hand-checkable: inputs table, net disbursed computation, full monthly cash-flow table, the IRR equation  Σ EMI/(1+r)^t = NetDisbursed, the solved r, ×12 step, for BOTH disclosed and true APR; plus the undisclosed total breakdown.
3. Print the three resulting numbers.

Acceptance: re-running solve_case.py reproduces 14.84 / 18.82 / 26720 exactly from case_a_params.json; derivation table sums tie out.
```

---

## T2: Synthetic documents + golden files

```
Read GEMINI.md, docs/apr_derivation.md, data/synthetic/case_a_params.json.

Create a generator at data/synthetic/_tools/make_docs.py (data tool, uses reportlab + Pillow + numpy; add data/synthetic/_tools/requirements.txt). Run it. It must produce, all watermarked diagonally "SYNTHETIC – FOR DEMO" and using fictional lender "Kuber QuickFin NBFC Pvt Ltd" and borrower "Ananya R. Deshpande":

1. kfs.pdf: 2 pages, realistic RBI-style Key Fact Statement: Part 1 (loan amount, tenure, rate, EMI, number of instalments, fees table listing ONLY disclosed fees with GST, Annual Percentage Rate 14.84%, cooling-off/look-up period 3 days, recovery agents clause), Part 2 (grievance redressal: Grievance Officer name, email, phone; nodal officer). Include an illustrative repayment schedule table (first 6 rows + last row).
2. statement.pdf: 2-page bank statement (fictional "Sahyadri Co-operative Bank"), account number shown as full 12-digit fake number (the app will mask it), opening balance, disbursal credit of the NET amount actually received on 2026-09-05, separate debit lines for each undisclosed deduction with realistic narrations (e.g. "KQF DOC FEE INCL GST", "KQF CREDIT SHIELD PREM"), first 3 EMI debits (Oct, Nov, Dec 2026), plus 10–15 unrelated noise transactions (UPI groceries, salary credit, electricity).
   Note: decide whether undisclosed deductions appear as separate debits after a gross credit or are netted from disbursal; use separate debit lines (more visible evidence) and keep the cash-flow maths identical.
3. app_screenshot.png: 1080×2340 phone-style checkout screen of the "KuberQuick" app: loan amount, EMI, a bold green badge "Zero hidden charges ✓", "Processing fee: as applicable", a small pre-ticked "I agree to T&C" checkbox, "Get Money Now" button.
4. kfs_scanned_skewed.jpg: page 1 of kfs.pdf rasterised at 150 dpi, rotated ~3.5°, slight blur, paper-grey background, JPEG noise (simulates phone scan).

Then write:
5. golden.json: the exact expected extraction for all three docs following the data model in master plan §4.3 (KFS, Statement, Screenshot with SourceRef page+quote for every value) AND the expected Analysis (disclosed_apr 14.84, true_apr 18.82, kfs_recomputed_apr, apr_gap_pp, undisclosed_total 26720, cashflows, findings for rules R1–R7 with ids, severities, wording from §4.5, consent_evidence for R1).
6. cached_extraction.json: the extraction part of golden.json only (demo fallback).
7. data/synthetic/README.md: what each file is, how to regenerate.

Acceptance: open each output and visually verify; quotes in golden.json appear verbatim in the documents; numbers in documents == case_a_params.json; render a PNG preview of each PDF page into data/synthetic/_previews/ and show me them.
```

---

## T3: Facts verification (§0 ⚠️ items)

```
Read docs/00_MASTER_PLAN.md §0. For each row marked ⚠️, research primary sources (rbi.org.in, cms.rbi.org.in, RBI Ombudsman annual report 2025-26, RB-IOS 2026 text and FAQ):

1. The "89%" statistic: find the exact table/sentence. Is it "% of complaints closed at the CRPC that were non-maintainable"? Which FY? What are the top reasons for non-maintainability and the share for "complaint not first lodged with the regulated entity"? Also locate the "37%" figure and state its exact denominator.
2. Precise definition of "non-maintainable" under RB-IOS 2026 (list the grounds).
3. RBI CMS complaint form: list every field/section a complainant fills, in order.
4. Re-confirm: 30-day bank window, 90-day filing window wording, KFS circular para 8 wording (quote it).

Write docs/regulatory_facts.md with: claim → exact quote → URL → page/section → access date → confidence. Then propose (do not apply) the exact edits to §0 and to slide 1 text. If a source cannot be accessed, say so explicitly; never guess.

Acceptance: every ⚠️ item has a quote + URL or an explicit "unverified" flag.
```

---

## T4: AI Studio prompt text (extraction + explainer + drafting)

```
Read GEMINI.md, master plan §4.3, §4.6, §4.7, data/synthetic/golden.json.

Write prompt TEXT files (not code) in docs/prompts/:

1. extract_kfs.md, extract_statement.md, extract_screenshot.md. Each contains:
   - System instruction: role, "extract only what is visibly present; never compute or infer numbers; copy amounts exactly; return null when absent; every value must include source {doc_kind, page, quote} where quote is the verbatim text"
   - The JSON schema (matching golden.json shapes) as a code block, ready for response_schema
   - Edge-case rules (Indian number formats ₹1,23,456.00 → 123456.00; dates DD-MM-YYYY → ISO; GST shown separately vs inclusive; narrations abbreviations; skewed/scanned input)
   - Expected output = the corresponding part of golden.json

2. explain_findings.md: system instruction + FunctionDeclaration JSON for compute_apr(principal, upfront_deductions[{name,amount}], emi, tenure_months, first_emi_date, disbursal_date) → {apr_pct, monthly_irr, net_disbursed}. Instruct the model: must call compute_apr for any APR, must not state numbers not returned by tools or present in findings, write ≤120-word plain-English explanation at a Class-8 reading level.

3. draft_bank_letter.md and draft_rbi_complaint.md: system instructions implementing master plan §4.7 exactly (maintainability: addressed to KFS grievance officer, request written acknowledgement + reference number, 30-day expectation, KFS para 8 citation, approved findings only, annexure list mapping to evidence; RBI draft follows CMS fields from docs/regulatory_facts.md and computes NO dates itself: dates are injected as variables). Output schema {subject, body_md, annexures[]}. Include placeholders {{approved_findings_json}}, {{case_facts_json}}, {{deadlines_json}}.

4. self_check.md: prompt that lists every ₹ amount, % and date in a draft and returns {all_traceable: bool, untraceable: []} against the findings JSON.

5. docs/prompts/AI_STUDIO_TEST_LOG.md: a table template: prompt | model | input file | pass/fail vs golden | notes.

Acceptance: each extraction prompt's schema validates golden.json's corresponding section (check with a quick jsonschema run in data/synthetic/_tools/validate_schemas.py).
```

After T4, test each extraction prompt manually in **Google AI Studio**: upload the doc, paste the system instruction, set structured output to the schema, and set temperature to 0. Record the results in the test log and adjust the wording until the output matches golden.

---

## T5: Cloud setup runbook + throwaway hello-world

```
Read GEMINI.md and master plan §6–7.

Write docs/SETUP_RUNBOOK.md for Windows PowerShell: exact copy-paste commands with expected output, for:
1. Install/verify: Python 3.11, Node 20 LTS, Git, gcloud CLI, (Docker optional: we use `gcloud run deploy --source`).
2. gcloud auth login; create project true-to-cost-<suffix>; link billing; set default region asia-south1.
3. Enable APIs: run, cloudbuild, artifactregistry, firestore, storage, secretmanager, logging, generativelanguage.
4. Firestore (Native mode, asia-south1); GCS bucket with uniform access + 7-day lifecycle delete rule (JSON included).
5. Gemini API key from AI Studio → Secret Manager secret GEMINI_API_KEY; grant the Cloud Run default compute service account secretAccessor, datastore.user, storage.objectAdmin.
6. A one-line curl test of the Gemini API with the key (PowerShell syntax) and how to list available model IDs; record the exact Flash-class and Pro-class model IDs to use.
7. Throwaway hello-world: create it in a SEPARATE folder OUTSIDE this repo (e.g. D:\ttc-hello), deploy with `gcloud run deploy ttc-hello --source . --region asia-south1 --allow-unauthenticated`, verify URL, then delete the service. Explain this proves the pipeline without pre-writing app code.
8. Demo-time commands: set/unset --min-instances=1; view logs.
9. Troubleshooting table for the 8 most common errors.

Then walk me through executing it step by step, pausing after each section for me to confirm.

Acceptance: runbook complete; hello-world URL returned 200 and service deleted; model IDs recorded in docs/SETUP_RUNBOOK.md.
```

---

## T6: Final pre-sprint check

```
Audit the repo against GEMINI.md rule (i) integrity and the master plan "Tonight" lists. Report: (1) checklist of every prep deliverable with ✅/❌, (2) any file that looks like application code (flag it; do not delete), (3) open risks for tomorrow, (4) a 10-line "morning card" I can read at 9:00 with first commands to run. Save as docs/PRESPRINT_CHECK.md.
```
