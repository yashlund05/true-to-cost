# Complaint Eligibility & Maintainability Specification (`RB-IOS, 2026`)

> **Version:** 1.1 (Updated per ADR-010 / conditional-approval review)  
> **Date:** 2026-12-18  
> **Regulatory Basis:** Reserve Bank – Integrated Ombudsman Scheme, 2026 (`RB-IOS, 2026`, issued Jan 16, 2026, effective **July 1, 2026**, replacing `RB-IOS, 2021` for new complaints) — see `docs/REGULATORY_REFERENCE.md`.

> [!IMPORTANT]
> **Deterministic Authority Rule:** Eligibility and maintainability are evaluated **exclusively by deterministic Python code**. **Gemini NEVER decides eligibility**, never overrides a status, and never alters a filing deadline.

> [!IMPORTANT]
> **Mandatory Legal Disclaimer**  
> "This application provides financial information and complaint-drafting assistance. It does not provide legal advice or guarantee a complaint's acceptance or outcome."

---

## 1. Structured Output Contract

Every evaluation returns a structured deterministic result matching `docs/DATA_MODEL.md` and `docs/API_SPECIFICATION.md`:

```json
{
  "eligibility_status": "ELIGIBLE | NOT_YET_ELIGIBLE | INELIGIBLE | NEEDS_MORE_INFORMATION",
  "draft_mode": "READY_TO_FILE | PRELIMINARY_DRAFT",
  "reason": "Clear plain-language explanation of the decision.",
  "supporting_evidence": [
    "List of verified case inputs / facts relied upon (never invented)."
  ],
  "relevant_dates": {
    "evaluation_date": "YYYY-MM-DD",
    "initial_grievance_date": "YYYY-MM-DD | null",
    "applicable_wait_days": 30,
    "wait_expiry_date": "YYYY-MM-DD | null",
    "re_last_communication_date": "YYYY-MM-DD | null",
    "anchor_date_90d": "YYYY-MM-DD | null",
    "filing_deadline_date": "YYYY-MM-DD | null",
    "days_until_wait_expiry": 0,
    "days_until_filing_deadline": 0
  },
  "rule_applied": "RULE_ID (e.g., RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY)"
}
```

### Canonical Status Definitions

| `eligibility_status` | Meaning | Permitted `draft_mode` (after borrower approval) |
|---|---|---|
| `ELIGIBLE` | Meets provided RB-IOS, 2026 maintainability criteria and is within the 90-day filing window (subject to final CRPC/Ombudsman screening). | `READY_TO_FILE` |
| `NOT_YET_ELIGIBLE` | Prerequisite step not yet complete (e.g., borrower has not approached RE first, or waiting period has not elapsed with no reply yet). | `PRELIMINARY_DRAFT` |
| `INELIGIBLE` | Appears barred by an exclusion, limitation rule, or elapsed 90-day window (or already marked resolved/satisfied). | `PRELIMINARY_DRAFT` |
| `NEEDS_MORE_INFORMATION` | Required input date/status/exclusion flag is missing or contradictory; cannot determine eligibility deterministically. | `PRELIMINARY_DRAFT` |

---

## 2. Input Fields (Borrower Grievance Metadata)

| Field | Type | Required | Description |
|---|---|---|---|
| `approached_re_first` | `boolean \| null` | Yes | Has the borrower lodged a formal written complaint directly with the Regulated Entity (RE)? |
| `initial_grievance_date` | `date \| null` | If `approached_re_first = true` | Date the RE received the borrower's initial written complaint. |
| `applicable_timeline_source` | `"DEFAULT_30D" \| "RBI_GUIDELINE" \| "NPCI_GUIDELINE" \| "CARD_NETWORK" \| "UNKNOWN"` | No | Source of waiting period. Default `30` days unless a longer RBI/NPCI/card-network guideline applies. |
| `applicable_wait_days` | `integer \| null` | No (default `30`) | **NOT a fixed 30-day timer:** `max(30, guideline_days)` when a longer RBI, NPCI, or card-network timeline applies. |
| `re_response_status` | `"NONE" \| "INTERIM" \| "REPLY_RECEIVED" \| null` | If `approached_re_first = true` | Whether RE has given no reply, only an interim acknowledgement, or a substantive/final reply. |
| `re_last_communication_date` | `date \| null` | If `re_response_status != "NONE"` | Date of the **most recent** written communication/reply received from the RE. |
| `borrower_satisfied` | `boolean \| null` | If `re_response_status == "REPLY_RECEIVED"` | Whether the borrower is satisfied with the RE's reply. |
| `evaluation_date` | `date` | Yes | Reference calendar date used for deterministic day-count math. |
| `within_limitation_act` | `boolean \| null` | No | Whether the initial RE complaint was filed within the Limitation Act, 1963 period (`null` → `NEEDS_MORE_INFORMATION` if date-sensitive). |
| `pending_or_decided_elsewhere` | `boolean \| null` | No | Same grievance pending before or already decided by Ombudsman, court, tribunal, or arbitrator? |
| `filed_by_advocate` | `boolean \| null` | No | Submitted through an advocate who is **not** personally the aggrieved party? |
| `subject_exclusion_flagged` | `boolean \| null` | No | Commercial judgment, vendor/outsourcing contract, employee dispute, internal policy, or outside RBI purview? |
| `addressed_directly_to_ombudsman` | `boolean \| null` | No | Addressed directly to RBI Ombudsman (not merely marked in CC/endorsement)? |
| `has_mandatory_details` | `boolean \| null` | No | Complaint includes complainant identity, RE name, loan ref, facts, and relief sought? |
| `pre_july_2026_legacy_filing` | `boolean` | No (default `false`) | `true` only if the Ombudsman complaint was **already received prior to July 1, 2026** (governed by `RB-IOS, 2021`). |

---

## 3. Deterministic Date Arithmetic (`RB-IOS, 2026`)

Given `approached_re_first = true` and `initial_grievance_date`:

1. **`effective_wait_days`** `= max(30, applicable_wait_days or 30)`  
   *(Never hardcode a flat 30 days if a longer RBI, NPCI, or card-network timeline applies.)*
2. **`wait_expiry_date`** `= initial_grievance_date + timedelta(days=effective_wait_days)`
3. **`anchor_date_90d`** *(per official RBI FAQ — the **later** relevant date)*:
   - If `re_last_communication_date` is provided:  
     `anchor_date_90d = max(wait_expiry_date, re_last_communication_date)`
   - Else (`NONE`):  
     `anchor_date_90d = wait_expiry_date`
4. **`filing_deadline_date`** `= anchor_date_90d + timedelta(days=90)`
5. **Derived flags:**
   - `wait_period_elapsed = (evaluation_date > wait_expiry_date)`
   - `within_90_day_window = (evaluation_date <= filing_deadline_date)`
   - `days_until_wait_expiry = max(0, (wait_expiry_date - evaluation_date).days)`
   - `days_until_filing_deadline = max(0, (filing_deadline_date - evaluation_date).days)`

### Worked Edge Case — Dissatisfied Reply Before 30 Days Expire
- Borrower complains to RE on `2026-12-01` (`wait_expiry_date = 2026-12-31`).
- RE sends a final rejection reply on `2026-12-10` (`re_response_status = "REPLY_RECEIVED"`, `borrower_satisfied = false`, `re_last_communication_date = 2026-12-10`).
- On `evaluation_date = 2026-12-18`:
  - The borrower **DOES NOT need to wait** until `2026-12-31`! Because a reply was received and the borrower is dissatisfied, status is **`ELIGIBLE`** immediately.
  - Per the Scheme's **"later relevant date"** rule, `anchor_date_90d = max(2026-12-31, 2026-12-10) = 2026-12-31`, so `filing_deadline_date = 2027-03-31` (90 days from `2026-12-31`).

---

## 4. Deterministic Maintainability Decision Table

Evaluate **top to bottom**; the **first matching rule** determines `eligibility_status`, `draft_mode`, `rule_applied`, and `reason`.

| # | `rule_applied` | Condition | `eligibility_status` | `draft_mode` | `reason` Summary |
|---|---|---|---|---|---|
| 1 | `RBIOS_LEGACY_2021_TRANSITION` | `pre_july_2026_legacy_filing == true` | `NEEDS_MORE_INFORMATION` | `PRELIMINARY_DRAFT` | Complaints received before **July 1, 2026** remain governed by `RB-IOS, 2021` (repealed for new filings). Verify legacy timeline separately. |
| 2 | `RBIOS_2026_R01_EXCLUDED_FORUM` | `pending_or_decided_elsewhere == true` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Same grievance is pending before or already dealt with by Ombudsman, court, tribunal, or arbitrator. |
| 3 | `RBIOS_2026_R02_EXCLUDED_SUBJECT` | `subject_exclusion_flagged == true` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Subject matter falls under excluded categories (commercial judgment, vendor/outsourcing, employee dispute, or outside RBI purview). |
| 4 | `RBIOS_2026_R03_EXCLUDED_ADVOCATE` | `filed_by_advocate == true` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Filed through an advocate who is not personally the aggrieved party (non-maintainable under RB-IOS, 2026). |
| 5 | `RBIOS_2026_R04_NOT_DIRECT` | `addressed_directly_to_ombudsman == false` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Complaint is not addressed directly to the RBI Ombudsman (e.g., RBI merely copied/endorsed). |
| 6 | `RBIOS_2026_R05_MISSING_DETAILS` | `has_mandatory_details == false` | `NEEDS_MORE_INFORMATION` | `PRELIMINARY_DRAFT` | Mandatory complaint details (identity, RE, loan reference, facts, or relief sought) are incomplete. |
| 7 | `RBIOS_2026_R06_APPROACH_RE_FIRST` | `approached_re_first == false` | `NOT_YET_ELIGIBLE` | `PRELIMINARY_DRAFT` | Must first lodge a written complaint directly with the Regulated Entity. Send the **Bank Grievance Letter** first. |
| 8 | `RBIOS_2026_R07_MISSING_CORE_INFO` | `approached_re_first is null` OR (`approached_re_first == true` AND (`initial_grievance_date is null` OR `re_response_status is null`)) | `NEEDS_MORE_INFORMATION` | `PRELIMINARY_DRAFT` | Required complaint date or RE response status is missing; cannot compute deterministic maintainability. |
| 9 | `RBIOS_2026_R08_LIMITATION_ACT` | `within_limitation_act == false` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Initial complaint to RE appears outside the Limitation Act, 1963 period. |
| 10 | `RBIOS_2026_R09_RESOLVED` | `re_response_status == "REPLY_RECEIVED"` AND `borrower_satisfied == true` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Borrower marked the RE's reply as satisfactory; no unresolved escalation indicated. |
| 11 | `RBIOS_2026_R10_MISSING_REPLY_INFO` | `re_response_status == "REPLY_RECEIVED"` AND (`borrower_satisfied is null` OR `re_last_communication_date is null`) | `NEEDS_MORE_INFORMATION` | `PRELIMINARY_DRAFT` | Missing satisfaction status or date of last RE communication needed to apply the 90-day later-date rule. |
| 12 | `RBIOS_2026_R11_ELIGIBLE_DISSATISFIED_REPLY` | `re_response_status == "REPLY_RECEIVED"` AND `borrower_satisfied == false` AND `within_90_day_window == true` | **`ELIGIBLE`** | **`READY_TO_FILE`** | Dissatisfied with RE reply: borrower **need not wait** for remaining waiting period to expire. Appears eligible to file at `https://cms.rbi.org.in` by `{filing_deadline_date}`. |
| 13 | `RBIOS_2026_R12_TIME_BARRED_REPLY` | `re_response_status == "REPLY_RECEIVED"` AND `borrower_satisfied == false` AND `within_90_day_window == false` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Appears past the 90-day filing deadline (`{filing_deadline_date}`, anchored to later date `{anchor_date_90d}`). |
| 14 | `RBIOS_2026_R13_WAIT_PERIOD_ACTIVE` | `re_response_status in ("NONE", "INTERIM")` AND `wait_period_elapsed == false` | `NOT_YET_ELIGIBLE` | `PRELIMINARY_DRAFT` | Applicable waiting period ({effective_wait_days} days; `{days_until_wait_expiry}` days remaining until `{wait_expiry_date}`) has not elapsed and no final reply received. |
| 15 | `RBIOS_2026_R14_ELIGIBLE_NO_REPLY` | `re_response_status in ("NONE", "INTERIM")` AND `wait_period_elapsed == true` AND `within_90_day_window == true` | **`ELIGIBLE`** | **`READY_TO_FILE`** | Waiting period ({effective_wait_days} days) elapsed without final resolution. Appears eligible to file at `https://cms.rbi.org.in` by `{filing_deadline_date}`. |
| 16 | `RBIOS_2026_R15_TIME_BARRED_NO_REPLY` | `re_response_status in ("NONE", "INTERIM")` AND `wait_period_elapsed == true` AND `within_90_day_window == false` | `INELIGIBLE` | `PRELIMINARY_DRAFT` | Appears past the 90-day filing deadline (`{filing_deadline_date}`, anchored to `{anchor_date_90d}`). |

---

## 5. Preliminary Draft vs. Ready-to-File Draft Rules

- **`PRELIMINARY_DRAFT`:** Returned for `NOT_YET_ELIGIBLE`, `INELIGIBLE`, or `NEEDS_MORE_INFORMATION`. Carries a prominent header watermark (`PRELIMINARY DRAFT — DO NOT FILE YET`) and lists the exact `reason`, `relevant_dates`, and missing/blocking items. Still requires explicit borrower approval (`POST /api/cases/{id}/approvals`, HTTP `403` otherwise).
- **`READY_TO_FILE`:** Returned only for `ELIGIBLE`. Carries a header banner referencing `https://cms.rbi.org.in`, `filing_deadline_date`, and required enclosures (KFS, bank statement, initial RE complaint, RE reply if any). Still requires explicit borrower approval (`403` otherwise).

---

## 6. Wording Guardrails (No Legal Conclusions Stated as Fact)

| Prohibited Wording (Do NOT Use) | Approved Wording (Use Instead) |
|---|---|
| *"The bank illegally stole / defrauded you of ₹26,720."* | *"The bank statement reflects ₹26,720 in debits not located in the uploaded Key Facts Statement (KFS)."* |
| *"This is a confirmed violation of RBI law."* | *"Under RBI's KFS circular (`RBI/2024-25/18`), fees not mentioned in the KFS require explicit borrower consent. Please provide documentary proof of consent or review these charges."* |
| *"The lender is guilty of deceptive advertising."* | *"The uploaded app screenshot states 'Zero hidden charges', which appears inconsistent with the debits observed in the bank statement."* |
| *"The RBI Ombudsman will definitely rule in your favour."* | *"Based on the inputs provided, this complaint appears eligible for review under RB-IOS, 2026. Final maintainability and outcome are determined solely by the RBI Ombudsman."* |
| *"Your consent was never obtained."* *(when `NOT_FOUND` / `UNKNOWN`)* | *"No record of explicit consent for this charge was found in the uploaded documents (`NOT_FOUND` / `UNKNOWN`). Please clarify whether separate consent was captured."* |
| *"Guaranteed acceptance under Clause 10(2)(a)."* | *"Meets the preliminary checklist inputs provided; subject to Clause 10 maintainability screening by CRPC / RBI Ombudsman."* |

---

## 7. Consent Status Definitions (Aligned with `docs/DATA_MODEL.md`)

- `CONFIRMED`: Explicit borrower consent evidence for the specific charge is present in uploaded documents.
- `NOT_FOUND`: Charge appears in the bank statement with no matching disclosure or consent record in uploaded documents.
- `DISPUTED`: Borrower explicitly marks the charge as disputed/unauthorized.
- `UNKNOWN`: Uploaded documents are insufficient, illegible, or ambiguous to determine whether consent was disclosed.
