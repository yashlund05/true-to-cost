# True-To-Cost: Master Plan (single source of truth)

> **Gemini reads. Code calculates. You approve.**
> Gemini 4 Sprints, Pune · Finance track · Build day: Sat 19 Dec 2026 (9:00–17:30 on-site, then hybrid) · Submission deadline: **Sun 20 Dec 2026, 23:59 IST**

Facts, design and contracts live **here only**. `01_PLAN_TEAM3.md` and `02_PLAN_SOLO.md` are schedules that point back to this file.
Status: **PLANNING**. All application code is written on build day (from 9:00 Sat).

---

## 0. Facts to verify and freeze (before 11:15 Sat)

The engine, rules, UI, README and slides use only these values. ⚠️ = re-check against the primary source tonight.

| Fact | Value | Source | Status |
|---|---|---|---|
| RBI Ombudsman complaints FY 2025-26 | **3,67,855**, up **24.14%** (from 2,96,321) | RBI Annual Report, Integrated Ombudsman Scheme 2025-26 | ✅ |
| Loans & advances share | **32.09%**; credit cards **17.95%** → together **≈50%** (the deck's "50%" line is correct) | same | ✅ |
| Non-maintainable figure | Deck says **"89% of complaints closed *at the processing centre* (CRPC)"**. The 37% figure (FY25) is a different measure: share of *all* complaints. **Read the exact table.** If 89% is CRPC-only, keep it with a precise label; if not, replace it. | same | ⚠️ |
| "Non-maintainable" meaning | Fails the Scheme's maintainability conditions. Skipping or not documenting the bank-grievance step is the **leading cause**, not the definition. | same | ⚠️ wording |
| Bank reply window before RBI | **30 days** | RB-IOS 2026 | ✅ |
| RBI filing window | **90 days** from expiry of the 30 days **or** the bank's last reply, **whichever is later** | RB-IOS 2026 FAQ Q17 | ✅ |
| KFS fee rule | A fee not in the KFS **cannot be charged without the borrower's explicit consent** | RBI KFS circular, para 8 | ✅ |
| APR convention | **IRR on net disbursed amount, reducing balance, annualised ×12**; RBI illustrative example = **17.07%** | RBI KFS illustrative annex | ✅ (inputs to be reconstructed tonight) |
| RBI CMS complaint fields | List the exact fields on cms.rbi.org.in | RBI CMS portal | ⚠️ tonight |

---

## 1. What we are building

A borrower uploads a **KFS**, a **bank statement** and a **loan-app screenshot**. **Gemini** (multimodal, structured JSON output) extracts terms, fees, dates and claims, and tags every value with its source. Account numbers are **masked before any Gemini call**. A **deterministic Python engine** computes the true APR (IRR on net disbursed cash flows, ×12) and checks the 30-day and 90-day windows. A **rules engine** finds mismatches. The borrower reviews each finding next to its source and approves it. The UI disables Draft until at least one finding is approved, and **the API returns 403** if drafting is attempted with none. Only approved findings go to Gemini, which drafts **(1) a bank grievance letter designed for maintainability** and **(2) an RB-IOS 2026 complaint draft** that follows the CMS fields. Every step is audit-logged.

## 2. Judging lens

| What judges look for | How we show it |
|---|---|
| Live, not a mockup | Public Cloud Run URL; React fetches a live `/api/health` from 12:00 |
| Real Gemini use | Multimodal extraction (PDF + PNG + skewed scan) · JSON-schema output · **function-calling round-trip, shown in the UI** · drafting |
| Google Cloud | Cloud Run · Firestore · Cloud Storage · Secret Manager · Cloud Logging |
| Trust & safety | **Engine is the authority on numbers**; the 403 approval gate demonstrated live; audit trail; PII masking; "not legal advice" |
| Impact | 3,67,855 complaints (+24.14%), ~50% loans + cards; the bank letter is built so a later RBI complaint is maintainable |
| Wow | **14.84% → 18.82%** count-up, ₹26,720 as clickable evidence chips, "Show the maths" table + IRR equation |

## 3. Scope ladder (cut from the bottom)

| Tier | Feature | Must by (Sat) |
|---|---|---|
| **P0** | Skeleton on Cloud Run + live `/api/health` | 12:00 |
| **P0** | Gemini extraction → typed JSON + SourceRefs (+ PII masking) | 13:00 |
| **P0** | APR engine + tests reproducing the hero numbers (golden.json) | 13:00 |
| **P0** | Thin vertical slice live on Cloud Run | 14:30 |
| **P0** | Rules R1–R5 + Findings screen with sources + "Show the maths" | 15:30 |
| **P0** | Function-calling explainer with `tool_calls` trace + engine cross-check | 15:30 |
| **P0** | Approval gate (UI-disabled + 403) + bank letter + RBI draft | 16:30 |
| P1 | RBI 17.07% reproduction test (inputs prepared tonight) | evening |
| P1 | R6, R7 · Firestore + GCS (signed URLs) + audit drawer | evening |
| P1 | Edit extracted fields → recompute · escalation timeline (30 → 90) | evening |
| P1 | bbox source crops · draft self-check (every number traceable) | evening/Sun |
| P2 | Hindi/Marathi letters · Cases B/C · Firebase Auth | Sun |
| P3 | ADK multi-step agent · Document AI comparison | only if everything else is done |

**Demo safety net:** a "Load sample case" button, plus `USE_CACHED_EXTRACTION=true`, which loads the cached extraction JSON and shows a **"demo fallback active" badge**. The real engine and rules still run on it.

## 4. Architecture

```mermaid
flowchart LR
  U["Browser: React + Vite"] --> API["FastAPI on Cloud Run (serves API + built React)"]
  API --> GCS[("Cloud Storage: raw docs")]
  API --> MASK["PII masker"] --> GEM["Gemini API (AI Studio key)"]
  API --> ENG["APR + Date Engine (pure Python) - AUTHORITY"]
  GEM -->|"FunctionCall compute_apr"| ENG
  ENG -->|"FunctionResponse (same id)"| GEM
  API --> RULES["Mismatch Rules"]
  API --> FS[("Firestore: cases, findings, approvals, audit")]
  API --> SM["Secret Manager"]
  API --> LOG["Cloud Logging"]
```

One container, one URL, no CORS. The engine and rules are pure functions, so they're unit-tested in seconds.

### 4.1 Repo layout (created on build day)
```
D:\true-to-cost
├─ docs/  (plans, apr_derivation.md, regulatory_facts.md, prompts/)
├─ GEMINI.md / AGENTS.md
├─ data/synthetic/  (docs + golden.json + cached_extraction.json + rbi_example.json)
├─ backend/app/{main,schemas,extract,mask,explain,rules,draft,store}.py + engine/apr.py
├─ backend/tests/
├─ frontend/  (React + Vite + Tailwind)
└─ Dockerfile (written on build day)
```

### 4.2 API contract (frozen 11:15 Sat)

| Method | Path | Does |
|---|---|---|
| GET | `/api/health` | liveness + model IDs + fallback flag |
| POST | `/api/cases` | create case |
| POST | `/api/cases/{id}/documents` | upload (kind = kfs / statement / screenshot) |
| POST | `/api/cases/{id}/extract` | mask → Gemini → `Extraction` |
| PATCH | `/api/cases/{id}/extraction` | borrower edits a field |
| POST | `/api/cases/{id}/analyze` | **engine + rules (authoritative)** → then Gemini explainer → `Analysis` incl. `tool_calls` |
| POST | `/api/cases/{id}/approvals` | `{finding_id, decision, note}` → audit |
| POST | `/api/cases/{id}/draft` | **403 unless ≥1 approved** → letters |
| GET | `/api/cases/{id}` | full case + audit |
| POST | `/api/sample` | load the bundled hero case |

### 4.3 Data model
- `SourceRef {doc_kind, page, bbox?, quote}`: on every extracted value
- `KFS {lender, principal, tenure_months, rate_pa, disclosed_apr, emi, first_emi_date, fees[], cooling_off_days, grievance_officer{name,email,phone}?, nodal_officer?}`
- `Statement {account_masked, disbursal{date,amount,source}, debits[{date,amount,narration,source}]}`
- `Screenshot {claims[{text, normalized, source}], consent_ui?}`
- `Finding {id, rule_id, severity, title, amount?, evidence[], consent_evidence?, status}`
- `ToolCall {id, name, args, result, engine_value, match: bool}`
- `Analysis {disclosed_apr, true_apr, kfs_recomputed_apr, apr_gap_pp, undisclosed_total, cashflows[], findings[], tool_calls[]}`
- `AuditEvent {ts, actor, action, payload_hash}`

### 4.4 Engine (deterministic and authoritative)
- **Cash flows:** t0 = +(principal − all upfront deductions actually debited), then −EMI each month (+ any recurring hidden debits).
- **IRR:** bisection + Newton polish, tol 1e-10 → **APR = monthly IRR × 12**. One convention only; no toggle. Stated on screen and in the README.
- **Also computes:** the APR from KFS-listed fees only (catches a KFS that is internally wrong), undisclosed total, gap in percentage points.
- **Dates:** cooling-off vs first charge; bank 30-day expiry; RBI 90-day deadline = max(bank reply date, filing date + 30) + 90.
- **Tests:** hero case against `golden.json` (P0); RBI 17.07% example against `rbi_example.json` (P1). If it doesn't reproduce exactly, record the difference in `docs/apr_derivation.md`.

### 4.5 Mismatch rules
| ID | Rule | Sev |
|---|---|---|
| R1 | Statement debit not in KFS fees **and no explicit consent evidenced**. Wording: "Fee not disclosed in the KFS; no explicit consent evidenced." | High |
| R2 | Debited fee > KFS amount | High |
| R3 | Screenshot claim contradicted (e.g. "Zero hidden charges" vs any R1 debit) | High |
| R4 | True APR − disclosed APR > 0.5 pp | High |
| R5 | Disbursed ≠ principal − disclosed fees | Med |
| R6 | Charge inside the cooling-off period / before disbursal | Med |
| R7 | Grievance officer details missing from KFS (blocks the mandatory first step) | Med |

Hero-case `consent_evidence`: "No separate consent recorded; checkout shows only a generic T&C checkbox."

### 4.6 Gemini usage
| Call | Model | Technique |
|---|---|---|
| Extract ×3 (parallel) | Flash-class | `response_schema` = Pydantic, temp 0, masked input |
| Explain findings | Flash-class | **Function calling**: declare `compute_apr`; model returns a FunctionCall; we run the engine; we send the FunctionResponse back with the same `id`; model writes the plain-language explanation. Each call is stored in `tool_calls` with `match = (result == engine authoritative value)`. If they don't match → the UI shows the engine value + "model args differed" |
| Draft letters | Pro-class | input = **approved findings only**; output `{subject, body_md, annexures[]}` |
| Self-check (P1) | Flash-class | every ₹/%/date in the draft must exist in the findings JSON, otherwise block |

The headline numbers never depend on the model. Model IDs are confirmed in AI Studio on Sat morning and stored in one config constant.

### 4.7 Letters
- **Bank grievance letter (built for maintainability):** addressed to the grievance officer named in the KFS; lists approved findings with amounts and evidence; cites KFS para 8; asks for a refund or explanation **and a written acknowledgement with a complaint reference number**; states the 30-day expectation; date + "retain proof of sending".
- **RB-IOS 2026 draft:** follows the CMS fields (from §0); includes the bank complaint reference/date; "file only after 30 days with no reply or an unsatisfactory reply; deadline = <computed>".
- Footer on both: "Prepared with True-To-Cost. Not legal advice. No refund is promised."

### 4.8 UI (4 screens + drawer)
1. **Upload:** 3 drop zones · "Load sample case" · strip reading "Gemini reads · Code calculates · You approve" · synthetic-data banner
2. **Reading:** per-document extraction cards, editable fields
3. **Findings:** APR count-up · ₹ breakdown bar · finding cards → source quote/crop · **function-call chip** ("Gemini called compute_apr → 18.82% ✓ matches engine") · **Show the maths**
4. **Approve & Draft:** checkboxes · Draft disabled until one is ticked · letter tabs · escalation timeline (30 → 90 with dates) · PDF/DOCX/copy
- **Audit drawer.** Design: navy + teal + amber, Inter, Tailwind (+ shadcn optional)

## 5. Synthetic data (prepared tonight; it's test data, not app code)
- **Hero case A:** retuned under **IRR ×12 on net disbursed** to give exactly **14.84% / 18.82% / ₹26,720**, including the ₹4,000 "documentation fee" vs "Zero hidden charges".
- Files: `kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`, `golden.json`, `cached_extraction.json`, `rbi_example.json`.
- `docs/apr_derivation.md`: a hand-checkable monthly cash-flow table, the IRR equation, and the ×12 step.
- Cases B/C (P2): bundled insurance without consent; processing fee above the disclosed amount.
- Everything watermarked "SYNTHETIC – FOR DEMO", with fictional lenders.

## 6. Tools
| Tool | Use |
|---|---|
| Antigravity | Builds one module per prompt from `GEMINI.md` + this doc; runs tests |
| Google AI Studio | Key; **extraction + drafting prompts tuned tonight** on the synthetic docs; "Get code" |
| gcloud | `gcloud run deploy --source . --cpu=2 --memory=1Gi --timeout=120` · set `--min-instances=1` **just before judging** (and back to 0 after) |
| GitHub | small PRs, merged hourly |

## 7. Risks
| Risk | Mitigation |
|---|---|
| Wi-Fi / quota | Cached extraction flag + badge; hotspot |
| Cold start in demo | min-instances=1 before judging; warm up by hitting `/api/health` |
| Model passes wrong args to the tool | Engine is authoritative; mismatch shown, not hidden |
| Deploy pain | Skeleton 12:00, slice 14:30 |
| Extraction error | Editable fields + recompute; golden diff harness |
| APR questioned | Fixed convention + `apr_derivation.md` + RBI example test |
| Bad stat on slide | §0 verification tonight |
| PII | Mask before Gemini; synthetic only; GCS lifecycle delete |
| Twist at 10:00 | 10–11 slot to adapt; scope ladder |
| Integrity | Pre-sprint = docs, synthetic data, golden values, prompt text, account setup + a **throwaway** hello-world deploy only. Real Dockerfile and all app code written from 9:00 Sat |

## 8. Submission checklist
Live URL · repo + README (diagram, principle, IRR ×12, 30/90 windows, limitations, synthetic note, integrity statement) · `apr_derivation.md` · 2–3 min video · slides with verified §0 numbers · disclaimer.

## 9. Demo script (90 s)
1. 0–10s: stats (verified §0) → upload screen
2. 10–25s: upload 3 docs → live extraction cards
3. 25–35s: function-call chip: "Gemini asked; our code computed; values match"
4. 35–50s: **14.84% → 18.82%**, ₹26,720 chips → click → source; Show the maths
5. 50–65s: Draft with zero approvals → disabled/403 → tick one → drafted
6. 65–80s: timeline: bank 30 days → RBI 90-day deadline (dates computed)
7. 80–90s: download PDF · "Gemini reads. Code calculates. You approve."

## 10. Integrity statement (README)
> All application code was written on or after 9:00 AM on Saturday 19 December 2026. Pre-sprint work was limited to planning documents, synthetic documents, golden expected values, prompt text, and cloud account setup verified with a throwaway hello-world deployment.
