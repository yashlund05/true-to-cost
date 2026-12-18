# Product Requirements Document (PRD) — True-To-Cost

> **Tagline:** *Gemini reads. Code calculates. You approve.*  
> **Version:** 1.0 (Stage A — Pre-Build Specification)  
> **Date:** 2026-12-18  
> **Status:** Ready for Stage B implementation

> [!IMPORTANT]
> **Mandatory Legal Disclaimer**  
> "This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome."

---

## 1. Product Overview

**True-To-Cost** is a borrower-facing loan transparency and grievance-preparation web application for India. Borrowers upload their **Key Facts Statement (KFS)**, **bank statement** (showing disbursal and debits), and optional **loan-app marketing screenshots**. Gemini performs multimodal structured extraction with source citations, a **deterministic Python financial engine** computes the true Annual Percentage Rate (APR) and detects discrepancies (with a genuine Gemini `compute_apr` function-calling round-trip), and the borrower **explicitly approves** individual findings before the application drafts either a formal **Bank Grievance Letter** or an **RBI Ombudsman (RB-IOS, 2026) complaint draft**.

### 1.1 Core Product Principles

1. **Gemini reads.** Multimodal AI extracts structured fields, quotes, and provenance (`SourceRef`) from PDFs and skewed/scanned images.
2. **Code calculates.** All APR math, fee reconciliations, R1–R7 discrepancy checks, and RB-IOS maintainability evaluations run deterministically in Python—never in LLM prose.
3. **You approve.** No complaint draft is generated without explicit borrower approval of the specific findings (`POST /api/cases/{id}/approvals`; enforced server-side with HTTP `403`).
4. **Honest provenance & guardrails.** Every figure traces to a document page/quote or formula. The app frames findings as observed discrepancies and borrower questions—never as legal conclusions or guaranteed regulatory outcomes.

---

## 2. Target User & Problem Statement

- **Primary User:** Indian retail / MSME borrower who took a personal or term loan and suspects upfront deductions, bundled add-ons, or undisclosed charges made the loan more expensive than the disclosed APR.
- **Problem:** Loan agreements and KFS documents are dense, charges appear across separate bank statement debits, app screenshots promise "Zero hidden charges," and borrowers do not know how to recalculate APR using RBI's IRR method or whether their grievance meets **RB-IOS, 2026** maintainability rules (causing high rejection rates at CRPC/ORBIO).
- **Outcome:** Within 90 seconds, the borrower sees a verified **Disclosed vs. Calculated APR** gap, every undisclosed charge with source evidence, their **RB-IOS eligibility status**, and an approval-gated complaint draft ready to copy, download, or review.

---

## 3. Complete Borrower Journey (4 Screens + Audit Drawer)

### Screen 1 — Upload (`/`)
- **Purpose:** Create a case (`POST /api/cases`) and upload evidence (`POST /api/cases/{id}/documents`), or load the pre-built synthetic **Case A** demo in one click (`POST /api/sample`).
- **Inputs:**
  - **Required:** KFS (`PDF`, `PNG`, or `JPG`/`JPEG`, including skewed/scanned photos)
  - **Required:** Bank Statement (`PDF`, `PNG`, or `JPG`/`JPEG`)
  - **Optional:** Loan-app marketing screenshot(s) (`PNG`/`JPG`/`JPEG`)
- **Controls:** Drag-and-drop upload zones with MIME/size validation feedback (`413`/`415`), **"Load Sample Case (Case A)"** CTA, clear **SYNTHETIC — FOR DEMO** badge when sample data is active, and **"Analyze Documents"** primary CTA.
- **Disclosure:** Visible legal disclaimer footer and privacy notice explaining that uploaded files are processed strictly for analysis and can be redacted (masked account IDs).

### Screen 2 — Reading (`/cases/:id/reading`)
- **Purpose:** Transparently show live progress as the backend runs multimodal extraction (`POST /api/cases/{id}/extract`), deterministic Python analysis + `compute_apr` tool round-trip (`POST /api/cases/{id}/analyze`).
- **States:**
  - Step 1: Validating & storing uploaded documents
  - Step 2: Gemini reading KFS, bank statement, and app screenshots (parallel extraction)
  - Step 3: Reviewing extracted fields (optional inline edit/confirm via `PATCH /api/cases/{id}/extraction` if confidence is low or user corrects a field)
  - Step 4: Running deterministic APR solver (`compute_apr` tool call) and R1–R7 rules
- **Transparency:** Displays exact fallback badge if dev fallback mode is active (never silently pretending live Gemini ran). Transitions smoothly to Screen 3 when analysis completes.

### Screen 3 — Findings (`/cases/:id/findings`)
- **Purpose:** Present the verified financial comparison and itemized findings so the borrower can inspect evidence and select which items to include in a complaint.
- **Key Sections:**
  1. **APR Headline Card:** Side-by-side **Disclosed APR** vs. **Calculated APR** (plus exact gap in percentage points / bps), total undisclosed charges (₹), and net disbursed amount (KFS vs. effective bank proceeds). Primary RBI-compliant APR uses **effective annualisation** `((1 + r_m)^12 - 1) * 100` (tol `1e-10`); nominal `12 * r_m * 100` may only be shown separately and explicitly labelled **"nominal"** (ADR-004 revised).
  2. **Findings List (R1–R7):** Each finding shows rule code, severity, rupee impact, plain-language factual description (no legal conclusions), **consent status badge** (`CONFIRMED`, `NOT_FOUND`, `DISPUTED`, `UNKNOWN`), **source citation link** (`SourceRef`: filename, page, quoted text / bounding box), and an **include/exclude approval checkbox**.
  3. **Discrepancy / Marketing Claim Comparison:** Compares extracted screenshot claims (e.g., `"Zero hidden charges"`) directly against statement debits absent from the KFS.
  4. **RB-IOS Eligibility Banner:** Collects minimal grievance-history inputs (first approached RE?, initial complaint date, applicable RBI/NPCI/card-network waiting period if longer than 30 days, reply status/date, satisfaction status, pending elsewhere / other Clause 10 exclusions) and displays the **deterministic Python** outcome: `ELIGIBLE`, `NOT_YET_ELIGIBLE`, `INELIGIBLE`, or `NEEDS_MORE_INFORMATION` (with `reason`, `supporting_evidence`, `relevant_dates`, and `rule_applied` — see `docs/COMPLAINT_ELIGIBILITY_SPEC.md`). Gemini never decides eligibility.
  5. **Primary CTA:** **"Proceed to Approve & Draft"** (routes to Screen 4).

### Screen 4 — Approve & Draft (`/cases/:id/draft`)
- **Purpose:** Enforce explicit borrower approval before generating a complaint draft, then deliver a reviewable, copy/download-ready letter.
- **Flow:**
  1. **Approval Summary & Gate:** Lists every finding selected for escalation. The borrower must explicitly check the confirmation box and click **"Approve Selected Findings"** (`POST /api/cases/{id}/approvals`). Until approved, draft generation is blocked client-side and returns **HTTP `403`** server-side.
  2. **Draft Type Selector:**
     - **Bank Grievance Letter** (addressed to the Lender's Grievance Redressal Officer / Principal Nodal Officer)
     - **RBI Ombudsman Draft (RB-IOS, 2026)** — prominently badged as either **`Preliminary Draft — Wait / Approach Bank First`** or **`Ready-to-File Draft`** based on `docs/COMPLAINT_ELIGIBILITY_SPEC.md`.
  3. **Draft Output:** Displays generated text (`POST /api/cases/{id}/draft`) using *only* approved findings and verified case figures. Zero invented numbers, dates, or citations. Includes copy-to-clipboard, download `.txt`/`.md`, and mandatory legal disclaimer banner.

### Audit Drawer (Slide-Over, Accessible from Screens 2–4)
- **Purpose:** Full inspectability and judge/auditor confidence.
- **Contents:**
  - **Chronological Audit Log (`AuditEvent[]`):** Case created, docs uploaded, extraction completed, user edits, analysis run, tool call executed, approvals granted (with finding IDs + timestamp), draft generated.
  - **Tool Call Trace (`ToolCallTrace[]`):** Raw Gemini `compute_apr` function-call arguments, call ID, deterministic Python return payload, monthly IRR, effective APR (primary), nominal APR (labelled comparison), NPV residual, solver iterations.
  - **Source Provenance Inspector:** Quick list of all `SourceRef` records tied to extracted fields and findings.
  - **Model & Mode Badge:** Configured model IDs, live vs. dev fallback indicator.

---

## 4. Functional Requirements (FR)

| ID | Requirement | Priority | Acceptance Criteria |
|---|---|---|---|
| FR-01 | Create case & upload KFS, statement, and optional screenshot | P0 | Supports PDF, PNG, JPG/JPEG; validates size (`413`), MIME & magic bytes (`415`); returns case ID |
| FR-02 | One-click synthetic sample case loader (`POST /api/sample`) | P0 | Loads Case A (`kfs.pdf`, `statement.pdf`, `app_screenshot.png`) clearly badged `SYNTHETIC — FOR DEMO` |
| FR-03 | Multimodal extraction via Gemini with `SourceRef` attribution | P0 | Extracts structured KFS/statement/screenshot fields with page/quote provenance; defends against prompt injection |
| FR-04 | User extraction review/correction (`PATCH /api/cases/{id}/extraction`) | P0 | Borrower can confirm or correct extracted numeric/date fields before analysis; records `AuditEvent` |
| FR-05 | Deterministic Python APR solver & `compute_apr` tool round-trip | P0 | IRR on net disbursed amount, **effective annualisation** `((1 + r_m)^12 - 1) * 100` (tol `1e-10`; nominal `12 * r_m` labelled separately only); verified on RBI 17.07% example and Case A |
| FR-06 | Rule engine producing R1–R7 findings with consent status | P0 | Classifies each finding with `CONFIRMED` / `NOT_FOUND` / `DISPUTED` / `UNKNOWN` and rupee impact |
| FR-07 | Deterministic RB-IOS maintainability evaluator | P0 | Returns `ELIGIBLE` / `NOT_YET_ELIGIBLE` / `INELIGIBLE` / `NEEDS_MORE_INFORMATION` with `reason`, `supporting_evidence`, `relevant_dates`, `rule_applied` per `docs/COMPLAINT_ELIGIBILITY_SPEC.md` (Python only, never Gemini) |
| FR-08 | Server-enforced explicit approval gate | P0 | `POST /api/cases/{id}/draft` returns HTTP `403` if no matching borrower approval exists for requested findings |
| FR-09 | Grounded drafting for Bank Grievance Letter & RB-IOS Draft | P0 | Uses *only* approved findings + verified figures; includes eligibility banner & legal disclaimer |
| FR-10 | Audit Drawer (`GET /api/cases/{id}`) | P0 | Displays `AuditEvent[]`, `ToolCallTrace[]`, `SourceRef[]`, and live/fallback mode badge |
| FR-11 | Skewed/scanned image robustness | P0 | Tested against `kfs_scanned_skewed.jpg` |
| FR-12 | Copy / download draft as `.txt` / `.md` | P1 | Clean borrower-ready formatting without internal JSON artifacts |
| FR-13 | Exportable PDF complaint packet with evidence index | P1 | Combines letter + APR summary table + cited evidence list |
| FR-14 | Multi-language draft option (Hindi / regional languages) | P1 | Post-MVP enhancement using verified English structured facts |
| FR-15 | Automated PII masking preview before upload | P1 | Client-side hint/blur tool for sensitive IDs on screenshots/statements |

---

## 5. Non-Functional Requirements (NFR)

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Accuracy | APR solver matches analytical NPV=0 to `1e-10` monthly rate tolerance; zero LLM arithmetic |
| NFR-02 | Security | Case-level access control (`401`/`403`), private GCS signed URLs, magic-byte validation, Secret Manager for API keys, no PII/secrets in logs |
| NFR-03 | Privacy | Uploaded docs treated as untrusted data; account numbers masked in UI/drafts where appropriate |
| NFR-04 | Performance | End-to-end sample flow responds within interactive demo expectations; Cloud Run timeout `120s`, `min-instances=1`, `cpu=2`, `mem=1Gi` |
| NFR-05 | Reliability | Graceful error/timeout/quota handling for Gemini API; dev fallback clearly badged and strictly separated from production |
| NFR-06 | Transparency | Every finding links to `SourceRef`; every calculation logs `ToolCallTrace` |
| NFR-07 | Accessibility & UX | Clean, restrained, human-designed UI (keyboard navigable, readable contrast, clear loading/empty/error states) |
| NFR-08 | Legal Safety | Mandatory disclaimer visible on Upload, Draft, and README; wording guardrails block legal conclusions stated as fact |

---

## 6. Case A End-to-End Demo Flow (0–90 Seconds)

Aligned with verified mathematical derivation in `docs/apr_derivation.md`:

- **Fictional Borrower:** Aarav Mehta (`XXXX-XXXX-4821`)
- **Fictional Lender:** Meridian FinServe Ltd. *(SYNTHETIC — FOR DEMO)*
- **Key Verified Figures:** Principal ₹5,00,000 | Tenure 36 mo | Rate 13.99% p.a. | EMI ₹17,086 | Disclosed Processing Fee ₹6,000 | Disclosed Net Disbursal ₹4,94,000 | Undisclosed Charges **₹26,720** (incl. **₹4,000** Documentation & File Fee) | Effective Net Disbursal ₹4,67,280 | **Disclosed Effective APR: `15.89%`** (`14.84%` nominal) | **Calculated Effective APR: `20.53%`** (`18.82%` nominal) | **Gap: `+4.64 pp` (`+464 bps`) effective** (`+3.98 pp` / `+398 bps` nominal) | Marketing Claim: **`"Zero hidden charges"`** | Full verification in `docs/apr_derivation.md`.

| Time | Screen | Action & Narrative Beat |
|---|---|---|
| `0–15s` | Screen 1 (Upload) | Click **"Load Sample Case (Case A)"**. Show synthetic KFS, bank statement, and loan-app screenshot (`"Zero hidden charges"`), pointing out the `SYNTHETIC — FOR DEMO` badge and legal disclaimer. |
| `15–30s` | Screen 2 (Reading) | Watch live extraction + deterministic Python analysis + `compute_apr` Gemini tool-call round-trip complete. Emphasize: *"Gemini reads. Code calculates."* |
| `30–55s` | Screen 3 (Findings) | Highlight the **Disclosed vs. Calculated Effective APR** gap (with nominal shown separately, labelled "nominal") and **₹26,720** in undisclosed charges—calling out the **₹4,000 Documentation & File Fee** (`NOT_FOUND` consent) against the `"Zero hidden charges"` screenshot claim. Show source references and RB-IOS eligibility status. |
| `55–75s` | Screen 4 (Approve & Draft) | Demonstrate the approval gate: select findings, explicitly approve (`POST /api/cases/{id}/approvals`), and generate the **Bank Grievance Letter** (and toggle **RB-IOS Preliminary/Ready-to-File Draft** badge). |
| `75–90s` | Audit Drawer | Open the Audit Drawer to show the verified `compute_apr` `ToolCallTrace` (`1e-10` residual), immutable `AuditEvent` trail, and `SourceRef` provenance. |

---

## 7. P0 vs. P1 Scope Summary

- **P0 (MVP / Build-Day Target):**
  - All 4 screens + Audit Drawer
  - All 10 frozen API endpoints (`docs/API_SPECIFICATION.md`)
  - Synthetic Case A fixtures (`kfs.pdf`, `statement.pdf`, `app_screenshot.png`, `kfs_scanned_skewed.jpg`)
  - Deterministic Python APR engine (verified against RBI 17.07% & Case A)
  - Genuine Gemini `compute_apr` function-calling round-trip
  - R1–R7 rule engine + consent statuses (`CONFIRMED`, `NOT_FOUND`, `DISPUTED`, `UNKNOWN`)
  - Deterministic RB-IOS 2026 maintainability evaluator
  - Server-enforced HTTP `403` approval gate
  - Grounded Bank Grievance Letter & RB-IOS draft generation with disclaimer
  - Unit & integration tests + single-container Cloud Run deployment config
- **P1 (Post-MVP / Stretch):**
  - PDF complaint packet export with embedded evidence appendix
  - Regional-language draft translation
  - Interactive bounding-box PDF canvas overlay viewer
  - Client-side PII blur/redaction helper
  - Multi-loan portfolio comparison
