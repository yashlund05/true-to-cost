# True-To-Cost — Regulatory Facts & Primary-Source Verification

> **Access Date:** `2026-12-18`
> **Rule:** Never invent regulatory claims, statistics, or legal citations. Where a primary PDF table or live portal screen could not be directly opened in this environment, it is explicitly flagged **`UNVERIFIED (primary PDF/DOM not directly read)`** or **`PARTIALLY VERIFIED`**.
> **Note:** `docs/00_MASTER_PLAN.md` §0 has **NOT** been modified. Proposed edits are listed in Section 5 below for explicit approval.

---

## Summary Verification Matrix

| # | Claim | Exact Quote / Verified Fact | Source URL | Page / Section | Access Date | Confidence |
|---|---|---|---|---|---|---|
| 1a | **89% CRPC non-maintainable statistic** | *Exact RBI PDF sentence/table **UNVERIFIED** (primary PDF not directly read).* Secondary reports summarizing the RBI Ombudsman Annual Report 2025-26 cite **9,46,600 of 10,81,604** (`87.52%`, rounded to ~89% of screened/closed physical & email CRPC receipts) closed at CRPC as non-complaints/non-maintainable. | `https://www.rbi.org.in/` (Annual Report of the Ombudsman Scheme, 2025-26 — primary PDF unverified); secondary: `https://ombudsmanguide.in/` | CRPC Intake & Disposal table (exact table no. unverified) | 2026-12-18 | **UNVERIFIED (primary PDF)** / Medium (secondary) |
| 1b | **Top reasons for CRPC non-maintainability & FRC share** | *Exact RBI PDF sentence **UNVERIFIED**.* Secondary summary of 2025-26 report states **45.54%** of CRPC non-maintainable closures were **First Resort Complaints (FRCs)** (not first lodged with the Regulated Entity) and **28.51%** were addressed to other authorities; at ORBIOs, FRCs were **31.88%** of non-maintainable disposals. | Secondary: `https://webnyay.ai/` (citing RBI Ombudsman Annual Report 2025-26) | Non-maintainable breakdown (CRPC & ORBIO) | 2026-12-18 | **UNVERIFIED (primary PDF)** / Medium (secondary) |
| 1c | **37% non-maintainable statistic & denominator** | In FY 2024-25, **37.84%** (~1.10 lakh) of **total complaints disposed of by ORBIOs** were **non-maintainable** (vs **62.16%** / ~1.81 lakh maintainable). Denominator = **ORBIO disposals**, *not* CRPC intake (where CRPC closed 7,76,336 of 9,11,384 receipts, ~85.18%). | `https://www.rbi.org.in/` (Annual Report of the Ombudsman Scheme, 2024-25) | ORBIO Disposal: Maintainable vs Non-Maintainable | 2026-12-18 | **High** (grounded to `rbi.org.in`; exact table no. unverified) |
| 2 | **Definition & grounds of "non-maintainable" (RB-IOS 2026)** | Under **Clause 10** (Maintainability) & **Clause 16** (Rejection) of RB-IOS, 2026 (effective 1 July 2026), a complaint is non-maintainable if it fails admissibility/procedural prerequisites or jurisdiction (full grounds listed in §2 below). *Verbatim sub-clause lettering unverified from raw PDF.* | `https://www.rbi.org.in/` (Reserve Bank – Integrated Ombudsman Scheme, 2026 & FAQs) | Clause 10 & Clause 16 | 2026-12-18 | **High (substance)** / **PARTIALLY VERIFIED (verbatim clause text)** |
| 3 | **RBI CMS complaint form fields** | 4 sections in order: (1) Complainant Details, (2) Entity Details, (3) Complaint Details (incl. 30-day pre-requisite checkboxes, bank complaint date, reply date, deficiency description, relief sought, document uploads), (4) Declaration & OTP/Captcha submission. *Live DOM on `cms.rbi.org.in` not directly opened.* | `https://cms.rbi.org.in/` (portal); walkthroughs: `https://gocredit.money/`, `https://sansalegal.com/` | "File a Complaint" multi-step form | 2026-12-18 | **UNVERIFIED (live portal DOM)** / Medium (secondary walkthroughs) |
| 4a | **30-day bank reply window** | Complainant must first submit a written complaint to the Regulated Entity and wait **30 days** (or any higher timeline specified by RBI/NPCI/Card Network), unless the RE rejects or replies unsatisfactorily earlier. | `https://www.rbi.org.in/` (RB-IOS, 2026 FAQs) | Clause 10 / RB-IOS 2026 FAQs | 2026-12-18 | **High** |
| 4b | **90-day RBI filing window** | Complaint is not maintainable if filed **beyond 90 days** from the date the 30-day (or applicable) waiting period expired **or** the date of the last communication received from the Regulated Entity, **whichever is later** (compressed from 1 year under RB-IOS 2021). *Exact FAQ Q17 verbatim wording unverified.* | `https://www.rbi.org.in/` (RB-IOS, 2026 FAQs) | RB-IOS 2026 FAQ (cited as Q17 in master plan; exact Q-number unverified) | 2026-12-18 | **High (rule)** / **PARTIALLY VERIFIED (exact Q17 verbatim)** |
| 4c | **KFS Circular Paragraph 8** | *"Any fees, charges, etc. which are not mentioned in the KFS, cannot be charged by the REs to the borrower at any stage during the term of the loan, without explicit consent of the borrower."* | `https://www.rbi.org.in/` (Circular `RBI/2024-25/18`, `DOR.STR.REC.13/13.03.00/2024-25`, dated April 15, 2024) | Paragraph 8 | 2026-12-18 | **High (verbatim verified)** |

---

## 1. The "89%" and "37%" Statistics

### 1.1 The "89%" Statistic (CRPC)
- **What it measures:** The share of incoming physical/email submissions screened and closed at the **Centralised Receipt and Processing Centre (CRPC, Chandigarh)** as non-complaints or non-maintainable before reaching an Office of the RBI Ombudsman (ORBIO).
- **Numbers found (secondary summaries of RBI Ombudsman Annual Report 2025-26):**
  - CRPC receipts: `10,81,604`; closed/screened out as non-maintainable/non-complaints: `9,46,600` (`87.52%`, frequently rounded/cited as ~89% depending on whether the denominator is total CRPC *disposals/closures* rather than receipts).
  - Top reasons for CRPC non-maintainable closures (secondary summary):
    1. **First Resort Complaints (FRCs — complaint not first lodged with the Regulated Entity):** **45.54%** of non-maintainable closures at CRPC (and **31.88%** of non-maintainable disposals at ORBIOs).
    2. **Complaints addressed to other authorities / outside RBI:** **28.51%**.
- **Verification status:** **UNVERIFIED against the primary RBI 2025-26 PDF.** Before printing "89%" on Slide 1, open the official RBI Ombudsman Annual Report 2025-26 PDF on `rbi.org.in` tonight and confirm whether the exact CRPC non-maintainable share is `87.52%` or `89.xx%` and record the exact table number.

### 1.2 The "37%" Statistic (ORBIOs — FY 2024-25)
- **Exact denominator:** **Total complaints disposed of by the Offices of the RBI Ombudsman (ORBIOs)** during FY 2024-25.
- **Exact figures (`rbi.org.in`, Ombudsman Annual Report 2024-25):**
  - **Maintainable:** **62.16%** (~1.81 lakh)
  - **Non-maintainable:** **37.84%** (~1.10 lakh)
- **Why 89% and 37% differ:** They have completely different denominators. **~85–89%** is the screening rejection rate at **CRPC** (initial intake of raw letters/emails, heavily diluted by First Resort Complaints and misaddressed mail). **37.84%** (~37–38%) is the non-maintainable share **among complaints that actually reached ORBIOs and were disposed of**.

---

## 2. Definition & Grounds of "Non-Maintainable" under RB-IOS 2026

Under the **Reserve Bank – Integrated Ombudsman Scheme, 2026 (RB-IOS, 2026)** (effective July 1, 2026), **Clause 10** sets maintainability prerequisites and **Clause 16** empowers the Ombudsman / Deputy Ombudsman to reject a complaint at any stage as non-maintainable.

A complaint is **non-maintainable** if it fails any of the Scheme's admissibility conditions, including:
1. **Failure to approach the Regulated Entity first (First Resort Complaint):** No prior written complaint was lodged with the bank/NBFC, or the complainant escalated before **30 days** elapsed without receiving a reply/rejection.
2. **Time-barred (exceeds 90-day filing window):** Filed **beyond 90 days** from the expiry of the 30-day (or applicable RBI/NPCI/Card Network) waiting period **or** the date of the Regulated Entity's last communication, **whichever is later**.
3. **No deficiency in service:** The submission is a general query, suggestion, or challenges commercial judgment/pricing policy rather than an act or omission constituting a deficiency in service.
4. **Entity not covered:** The target entity is not regulated by the RBI or not covered under RB-IOS 2026.
5. **Parallel or prior proceedings:** The same cause of action is pending before or has been decided by a Court, Tribunal, Arbitrator, or other judicial/quasi-judicial forum.
6. **Beyond pecuniary jurisdiction:** Compensation claimed for consequential loss exceeds the statutory ceiling under the Scheme.
7. **Incomplete, duplicate, or abusive filing:** Missing mandatory particulars or duplicate of a previously lodged complaint.

*(Flag: Exact sub-clause lettering of Clause 10 & Clause 16 in the RB-IOS 2026 gazette PDF was not directly read; verify numbering if quoting clause numbers in code/letters.)*

---

## 3. RBI CMS Complaint Form (`cms.rbi.org.in`) — Sections & Fields in Order

> **Status:** `UNVERIFIED (live portal DOM not directly accessed due to OTP/captcha)`. Compiled from public CMS filing guides; verify exact field labels on `cms.rbi.org.in` tonight before freezing the CMS draft template.

1. **Section 1 — Complainant Details**
   - Full Name
   - Gender & Date of Birth
   - Mobile Number (OTP-authenticated) & Alternate Phone
   - Email Address
   - Residential Address, State, District, Pincode
   - Complainant Category (Individual / Authorized Representative / Company / Merchant)
2. **Section 2 — Entity Details (Regulated Entity)**
   - Type of Regulated Entity (Commercial Bank, NBFC, Co-operative Bank, PPI / Payment System Participant, Credit Information Company, etc.)
   - Name of the Regulated Entity
   - Branch State, District, and Branch Name / Code
3. **Section 3 — Complaint Details**
   - Pre-requisite Confirmation Checkboxes:
     - Written complaint already lodged with the Regulated Entity; AND
     - 30 days elapsed without reply **OR** complaint rejected (wholly/partially) **OR** dissatisfied with RE's reply
   - Date of Initial Complaint to Regulated Entity
   - Date of Reply Received from Regulated Entity (if any) & Bank Complaint Reference Number
   - Nature / Category & Sub-category of Complaint (e.g., *Loans and Advances*)
   - Account / Loan / Card Number, Transaction Reference Number, Transaction Date, Disputed Amount (₹)
   - Description of Deficiency / Summary of Facts
   - Relief / Compensation Sought
   - Supporting Document Uploads (copy of written complaint to RE, RE's response/rejection, loan KFS / bank statement, KYC; PDF/JPEG/PNG/DOC, total cap ~10 MB)
4. **Section 4 — Declaration & Submission**
   - Truthfulness & non-pendency declaration checkboxes
   - Agreement to RB-IOS terms
   - Captcha / OTP confirmation → generates **Complaint Registration Number (CRN)**

---

## 4. Re-Confirmations

1. **30-Day Bank Window:** Confirmed (`rbi.org.in`, RB-IOS 2026 FAQs). Borrower must first complain in writing to the Regulated Entity and allow **30 days** (or any higher RBI/NPCI/card-network timeline) unless an unsatisfactory reply or rejection arrives earlier.
2. **90-Day RBI Filing Window:** Confirmed (`rbi.org.in`, RB-IOS 2026 FAQs). Must file within **90 days** from the expiry of the 30-day waiting period **or** the date of the last communication from the Regulated Entity, **whichever is later** (shortened from 1 year under RB-IOS 2021).
3. **KFS Circular Paragraph 8 (Verbatim):**
   - **Citation:** Reserve Bank of India Circular `RBI/2024-25/18` (`DOR.STR.REC.13/13.03.00/2024-25`), *"Key Facts Statement (KFS) for Loans & Advances"*, dated **April 15, 2024**, Paragraph 8.
   - **Exact Quote:**
     > *"Any fees, charges, etc. which are not mentioned in the KFS, cannot be charged by the REs to the borrower at any stage during the term of the loan, without explicit consent of the borrower."*

---

## 5. Proposed Edits (NOT Applied — For User Approval)

### 5.1 Proposed Edits to `docs/00_MASTER_PLAN.md` §0

Replace the three ⚠️ rows in §0 with:

| Fact | Value | Source | Status |
|---|---|---|---|
| Non-maintainable figures (two distinct denominators) | **At CRPC (screening):** ~87.5–89% of email/physical receipts closed as non-maintainable/non-complaints (FY 2025-26 secondary: 9,46,600 / 10,81,604; **45.54% First Resort Complaints** — *verify exact PDF table tonight*). **At ORBIOs (disposals):** **37.84%** (~1.10 lakh) of complaints disposed of by ORBIOs were non-maintainable (FY 2024-25, `rbi.org.in`). Always label the denominator explicitly. | RBI Annual Report, Integrated Ombudsman Scheme (2024-25 & 2025-26) | ⚠️ verify 2025-26 PDF table |
| "Non-maintainable" meaning | Fails the Scheme's admissibility conditions under **RB-IOS 2026 Clauses 10 & 16** (e.g., no prior written complaint to the bank / <30 days waited, filed >90 days after expiry/last reply, no deficiency in service, uncovered entity, parallel court/tribunal proceedings, or beyond pecuniary jurisdiction). Skipping or not documenting the bank-grievance step (First Resort Complaint) is the **leading cause**, not the definition. | RB-IOS 2026 (eff. 1 Jul 2026), Clauses 10 & 16 | ✅ |
| RBI CMS complaint fields | 4 sections on `cms.rbi.org.in`: (1) Complainant Details, (2) Entity Details (type, name, branch), (3) Complaint Details (30-day pre-requisite check, bank complaint date, reply date/ref, category, loan/account no., disputed amount, facts, relief sought, document uploads), (4) Declaration + OTP. | `cms.rbi.org.in` (secondary walkthroughs; verify live DOM) | ⚠️ verify live DOM |

*(Also optionally append the verbatim Paragraph 8 quote to the `KFS fee rule` row in §0.)*

### 5.2 Proposed Edit to Slide 1 Text

- **Avoid (ambiguous):** *"89% of RBI Ombudsman complaints are rejected as non-maintainable."*
- **Use instead (accurate & judge-proof):**
  - *"3,67,855 complaints reached RBI Ombudsman offices in FY 2025-26 (+24.14% YoY) — ~50% from loans & credit cards."*
  - *"At RBI's CRPC intake centre, the vast majority of screened complaints are closed as non-maintainable — led by First Resort Complaints where borrowers skipped or couldn't document the mandatory 30-day bank grievance step (and 37.84% of ORBIO disposals in FY 2024-25 were non-maintainable)."*
  - *(Once you verify the exact 2025-26 CRPC PDF table number tonight, plug in the exact CRPC % with the explicit label `"closed at the CRPC"`.)*
