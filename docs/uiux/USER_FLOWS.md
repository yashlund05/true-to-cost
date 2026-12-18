# True-To-Cost — User Flows

---

## 1. Flow A — New Borrower Audit (Upload → Analyze → Approve → Draft)

1. Borrower lands on **Step 1 (Upload)**. Health check (`GET /api/health`) populates storage/mode indicator.
2. Borrower clicks **Create New Case** (or uploads directly, which auto-creates a case first via `POST /api/cases`).
3. Borrower attaches up to 3 categories:
   - **KFS** (`kfs` — PDF/PNG/JPG, required for full audit)
   - **Bank Statement** (`statement` — PDF/PNG/JPG, required for full audit)
   - **Loan App Screenshot** (`screenshot` — PNG/JPG, optional)
4. Client validates MIME type and size (`<= 10 MB`) before uploading via `POST /api/cases/{id}/documents` (`multipart/form-data`). Server errors (`413`, `415`, `401`, `403`) display inline without faking success.
5. Borrower clicks **Extract Documents** → `POST /api/cases/{id}/extract` → transitions to **Step 2 (Reading & Review)**.
6. On **Step 2**, borrower inspects extracted fields, warnings, and `SourceRef` links. If a number or date needs correction, borrower edits inline and clicks **Save Corrections** → `PATCH /api/cases/{id}/extraction` with `expected_extraction_version`.
   - If a prior `Analysis` or `Approval` existed, the UI visibly flags **Stale Analysis** (`invalidated_analysis_version`, `invalidated_approvals`) and requires re-analysis before drafting.
7. Borrower clicks **Run Deterministic Analysis** → `POST /api/cases/{id}/analyze` → transitions to **Step 3 (Findings & Maths)**.
8. On **Step 3**, borrower reviews Effective APR vs Disclosed APR, separately labelled nominal APR, R1–R7 findings, consent statuses, and the monthly cash-flow schedule + IRR equation. Clicking any `SourceRef` chip opens the **Evidence Drawer**.
9. Borrower clicks **Proceed to Approve & Draft** → **Step 4**.

---

## 2. Flow B — One-Click Sample Case A Demo

1. From **Step 1**, borrower clicks **Load Sample Case A**.
2. Frontend calls `POST /api/sample` (`{ "case_key": "case_a" }`).
3. Backend returns `case_id`, `mode: "demo_fallback"`, `synthetic_badge`, and binds session token.
4. Frontend hydrates full case via `GET /api/cases/{id}` and surfaces the amber **`SYNTHETIC — FOR DEMO`** / **`DEMO FALLBACK`** badge across the header and workspace.
5. Borrower can immediately inspect extracted fields (Step 2), run/view deterministic analysis (Step 3), approve findings, and generate drafts (Step 4).

---

## 3. Flow C — Approval Gate & HTTP 403 Handling

1. On **Step 4**, each active (non-stale) finding has **Approve** / **Reject** toggles and an optional note input.
2. The **Generate Draft** button is disabled when:
   - Zero findings are approved, OR
   - The borrower has not saved their approval (`POST /api/cases/{id}/approvals`), OR
   - Analysis is marked stale after an extraction edit.
   - A clear inline reason explains *why* drafting is locked.
3. For transparency/verification, a secondary button (**Test Gate**) or attempted request to `POST /api/cases/{id}/draft` without valid approval surfaces the actual backend **HTTP `403`** error (`APPROVAL_REQUIRED`) in a rose alert banner rather than swallowing or mocking it.
4. Once borrower confirms accuracy and submits `POST /api/cases/{id}/approvals`, drafting unlocks for:
   - **Bank Grievance Letter** (`draft_type: "bank_grievance"`)
   - **RBI Ombudsman Draft** (`draft_type: "rbi_ombudsman"`)

---

## 4. Flow D — RB-IOS 2026 Eligibility Evaluation

1. On **Step 4**, borrower completes the structured 15-field `GrievanceContext` form (approached RE first, initial grievance date, timeline source, wait days, RE response status, last communication date, satisfaction, evaluation date, Limitation Act, pending elsewhere, advocate flag, direct addressing, subject exclusion, mandatory details, pre-July 2026 legacy flag).
2. Saving calls `PATCH /api/cases/{id}/extraction` (with updated `grievance_context`) followed by `POST /api/cases/{id}/analyze`.
3. UI displays the deterministic Python result:
   - `eligibility_status`: `ELIGIBLE` | `NOT_YET_ELIGIBLE` | `INELIGIBLE` | `NEEDS_MORE_INFORMATION`
   - `draft_mode` (displayed as a separate badge): `READY_TO_FILE` | `PRELIMINARY_DRAFT`
   - `rule_applied`, plain-English `reason`, `relevant_dates` (`wait_expiry_date`, `anchor_date_90d`, `filing_deadline_date`, countdowns), and `supporting_evidence`.
4. Note clearly in UI that Gemini never decides eligibility; it is computed deterministically in Python.

---

## 5. Flow E — Audit & Provenance Verification

1. Clicking **Audit Trail** in the header opens the right-hand slide-over **Audit Drawer**.
2. Displays:
   - Client-side verification badge for the `AuditEvent` SHA-256 chain (`sequence_no`, `prev_hash` linkage).
   - Chronological list of events with actor type (`borrower` / `system` / `python_engine` / `gemini`), action, timestamp, and truncated hash prefix.
   - `ToolCallTrace` cards showing the genuine `compute_apr` function call arguments, Python result, model ID, status, and duration in ms.
