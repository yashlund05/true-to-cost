# True-To-Cost — Independent QA & Spec Audit (`Stage A`)

> **Auditor:** `AGENT-12` (`qa-spec-reviewer`, strictly read-only on all other agents' files per ADR-010)  
> **Audit Date:** `2026-12-18` (pre-Stage B build window)  
> **Workspace:** `C:\Users\ARYAN - AYUSH\OneDrive\Desktop\loan`  
> **Verdict:** **`APPROVED FOR CONTRACT FREEZE`** *(Re-verified post-fix; **0 open**: 0 `BLOCKER` · 0 `HIGH` · 0 `MEDIUM` · 0 `LOW` — all 10 prior findings `QA-001`..`QA-010` resolved)*

---

## 1. Executive Summary

All Stage A deliverables across governance, regulatory research, architecture, security, Gemini prompt templates, financial derivation, synthetic fixtures, and deployment scaffolding were audited independently.

**What passed cleanly:**
- **Stage A build-window compliance:** Zero application code (`backend/app/*.py`, `frontend/src/*`, or any `.py`/`.ts`/`.tsx`/`.js`/`.jsx` files) exists anywhere in the workspace.
- **Mathematical precision:** Independent inline Python bisection IRR verification reproduces **all** figures in `docs/apr_derivation.md` and `data/synthetic/golden.json` exactly (to 11+ decimal places on `r_m`).
- **Core governance & security controls:**
  - `ADR-009` assigns `backend/app/config.py` (`AppConfig`) to `AGENT-06` (`backend-api`).
  - `ADR-010` enforces Contract-Freeze Checkpoint, coordinator integration-only authority, and read-only QA.
  - `ADR-011` separates **Local**, **Container**, and **Live Cloud** release gates.
  - `API_SPECIFICATION.md`, `DATA_MODEL.md`, and `SECURITY.md` specify all 10 frozen endpoints, CSPRNG SHA-256-hashed session auth (explicitly rejecting unguessable `case_id` as auth), monotonic `extraction_version` / `analysis_version` with `SUPERSEDED` / `stale: true` invalidation, the 5-condition HTTP `403 APPROVAL_REQUIRED` draft gate, `Draft.approved_finding_ids` + `evidence_refs`, and append-only SHA-256 hash-chained `AuditEvent` with fail-closed `500` behavior.
  - `GEMINI_INTEGRATION.md` and `apr_tool_roundtrip.md` enforce zero trust in model-supplied financial values for `compute_apr`.
- **Prompt safety & injection defense:** All 6 templates under `backend/app/prompts/` enforce untrusted-data framing, strict `SourceRef` provenance rules (never inventing pages/bboxes), zero fabricated citations/numbers, and verbatim mandatory legal disclaimers.
- **Synthetic fixture integrity:** `data/synthetic/golden.json` parses cleanly and all 4 visual fixtures exist with non-empty sizes.

**Why `CONDITIONAL — FIXES REQUIRED` (before Contract-Freeze Checkpoint):**  
Two `HIGH` stale/incorrect APR defects remain (`API_SPECIFICATION.md` example response puts nominal `18.82` into `apr_effective_pct` with a fabricated `17.39` nominal; `README.md` Known Limitations still claims nominal `monthly_irr * 12` is fixed by design), plus four `MEDIUM` contract/terminology mismatches (most importantly schema drift between `COMPLAINT_ELIGIBILITY_SPEC.md` and `DATA_MODEL.md`'s `GrievanceContext` / `EligibilityDecision`, and `rbi_ombudsman_draft.md` conflating `draft_mode` with `eligibility_status`).

---

## 2. Findings Table

| ID | Severity | Owner Agent | File & Line(s) | Defect | Required Fix |
|---|---|---|---|---|---|
| **`QA-001`** | **HIGH** | `architect` (`AGENT-02`) | `docs/API_SPECIFICATION.md:225-226` | Frozen example response for `POST /api/cases/{id}/analyze` sets `"apr_effective_pct": 18.82` and `"apr_nominal_pct": 17.39`. For Case A actual cash flows (`[+467280, -17086 × 36]`), `18.82%` is the **nominal** APR (`12 * r_m * 100`), NOT effective APR, and `17.39%` does not match any verified calculation. | Update example JSON to **`"apr_effective_pct": 20.53`** and **`"apr_nominal_pct": 18.82`** (matching `docs/apr_derivation.md` and `data/synthetic/golden.json`). |
| **`QA-002`** | **HIGH** | `deploy-scaffold` (`AGENT-11`) | `README.md:229` | Known Limitations still states: *"APR convention scope: Nominal annualisation (`monthly_irr * 12`) is fixed by design; irregular cash-flow XIRR is intentionally excluded."* Directly contradicts revised `ADR-004` and `README.md:151-152`. | Update line 229 to specify **effective annualisation `((1 + r_m)^12 - 1) * 100`** as primary (with nominal `12 * r_m * 100` optional/display-only and explicitly labelled `"nominal"`). |
| **`QA-003`** | **MEDIUM** | `architect` (`AGENT-02`) + `product-reg` (`AGENT-01`) | `docs/COMPLAINT_ELIGIBILITY_SPEC.md:22-23,56-72` vs. `docs/DATA_MODEL.md:116-125,160-170` & `docs/API_SPECIFICATION.md:227-237` | **Contract schema drift:** `COMPLAINT_ELIGIBILITY_SPEC.md` outputs `"eligibility_status"` + `"draft_mode"` and defines 15 grievance inputs (incl. `applicable_wait_days`, `pending_or_decided_elsewhere`, `filed_by_advocate`, `subject_exclusion_flagged`, `addressed_directly_to_ombudsman`, `has_mandatory_details`, `within_limitation_act`, `pre_july_2026_legacy_filing`), while `DATA_MODEL.md` uses `"outcome"`, omits `"draft_mode"`, and defines only 5 differently named `GrievanceContext` fields (`first_approached_re`, `bank_response_status`, `bank_response_date`, `satisfied_with_response`, etc.). | Align exact field names and required/optional flags across `GrievanceContext`, `EligibilityDecision`, `API_SPECIFICATION.md`, and `COMPLAINT_ELIGIBILITY_SPEC.md` prior to Stage B Contract Freeze. |
| **`QA-004`** | **MEDIUM** | `prompts-ai` (`AGENT-04`) | `backend/app/prompts/rbi_ombudsman_draft.md:15,19-24,57,60,87` | Conflates `draft_mode` (`PRELIMINARY_DRAFT` \| `READY_TO_FILE`) with `eligibility_status`, omitting the 4 canonical outcomes (`ELIGIBLE` \| `NOT_YET_ELIGIBLE` \| `INELIGIBLE` \| `NEEDS_MORE_INFORMATION`). Also uses `days_remaining_in_30d_wait` and `"30-day response period"` without mentioning variable waiting periods (`max(30, guideline_days)`). | Split `eligibility_outcome` (4 canonical values) from `draft_mode` (`PRELIMINARY_DRAFT` \| `READY_TO_FILE`), rename `days_remaining_in_30d_wait` to `days_until_wait_expiry` (using `applicable_wait_days`), and note variable RBI/NPCI/card-network timelines. |
| **`QA-005`** | **MEDIUM** | `architect` (`AGENT-02`) | `docs/SECURITY.md:107`, `docs/ARCHITECTURE.md:227`, `docs/API_SPECIFICATION.md:98` | Secondary auth text contradicts primary `CaseSession` spec (`secrets.token_urlsafe(32)` stored as `SHA-256` `token_hash`): `SECURITY.md:107` says `HMAC-SHA256 verification`, `ARCHITECTURE.md:227` says `session state is signed (HMAC-SHA256 via SESSION_SECRET)`, and `API_SPECIFICATION.md:98` says `<opaque-signed-token-if-header-mode>`. | Standardize all three references to describe opaque CSPRNG session token (`secrets.token_urlsafe(32)`) verified against server-side `SHA-256` `token_hash` via constant-time `hmac.compare_digest`. |
| **`QA-006`** | **MEDIUM** | `product-reg` (`AGENT-01`) | `docs/REGULATORY_REFERENCE.md:41-43` | Correctly links to `docs/apr_derivation.md` without falsely claiming 17.07% is effective, **but** omits stating inline that RBI's published **17.07%** matches **nominal `12 * r_m * 100`** (`17.070553%` unrounded), whereas effective `((1 + r_m)^12 - 1) * 100` yields **`18.47%`** unrounded / **`18.50%`** rounded EPI (`₹970`). | Add one explicit sentence in Section 2.1(5) noting the nominal-vs-effective match so readers do not conflate published `17.07%` with effective annualisation. |
| **`QA-007`** | **LOW** | `architect` (`AGENT-02`) | `docs/API_SPECIFICATION.md:52`, `docs/DATA_MODEL.md:272`, `docs/ARCHITECTURE.md:36,140,145` | Uses legacy term `"revision"` (`stale extraction revision`, `extractions/{revision}`, `rev 1`, `rev N+1`) instead of canonical `extraction_version`. | Rename to `extraction_version` for consistency across specs. |
| **`QA-008`** | **LOW** | `product-reg` (`AGENT-01`) | `docs/PRODUCT_REQUIREMENTS.md:126` | Contains inline placeholder `"(see synthetic-fin update)"` instead of finalized Case A APR figures. | Insert verified Case A figures: Disclosed **`15.89%`** effective (`14.84%` nominal) vs. Calculated **`20.53%`** effective (`18.82%` nominal); gap **`+4.64 pp`** effective (`+3.98 pp` nominal). |
| **`QA-009`** | **LOW** | `product-reg` (`AGENT-01`) | `docs/PRODUCT_REQUIREMENTS.md:77` | Audit Drawer description lists `ToolCallTrace[]` fields as `"monthly IRR, nominal APR"` and omits primary **effective APR**. | Update to `"monthly IRR, effective APR (primary), nominal APR (labelled comparison)"`. |
| **`QA-010`** | **LOW** | `prompts-ai` (`AGENT-04`) | `backend/app/prompts/apr_tool_roundtrip.md:65` | Parameter description gives `(e.g., 14.84 for 14.84% p.a.)` without noting that Case A's `kfs.pdf` prints `14.84%` as nominal `monthly × 12` (effective equivalent `15.89%`). | Add a brief parenthetical clarifying nominal label on the KFS example to prevent confusion during Stage B testing. |

---

## 3. Independent Python IRR Verification Output

Executed read-only via inline `python -c` (no files written; pure bisection on monthly cash flows `[+net_disbursed, -emi, ...]`, `tol=1e-12`, 40 iterations):

```text
RBI exact PMT = 969.732961
RBI exact PMT        | r_m=0.014225461205 | nominal=17.070553% | effective=18.471560% | npv=-8.84e-08 | iters=40
RBI rounded 970      | r_m=0.014249079114 | nominal=17.098895% | effective=18.504670% | npv=7.64e-08  | iters=40
Case A disclosed     | r_m=0.012366696351 | nominal=14.840036% | effective=15.892197% | npv=3.09e-06  | iters=40
Case A actual        | r_m=0.015682878014 | nominal=18.819454% | effective=20.530672% | npv=1.18e-08  | iters=40
Case A Gap           | dr_m=0.003316181663 | nom_gap=3.979418 pp | eff_gap=4.638474 pp
```

**Cross-check against `docs/apr_derivation.md` & `data/synthetic/golden.json`:** **EXACT MATCH** across all 4 scenarios (`0 bps` drift).

---

## 4. Audit Checklist Results

### 4.1 RB-IOS 2026 & Legal Accuracy (`REGULATORY_REFERENCE.md`, `COMPLAINT_ELIGIBILITY_SPEC.md`)
- [x] Effective date confirmed as **July 1, 2026** (PR Jan 16, 2026; replacing `RB-IOS, 2021` for new filings; legacy transition rule documented).
- [x] Variable waiting period: `max(30, guideline_days)` (NOT a fixed 30-day timer).
- [x] Dissatisfied-reply early escalation exception explicitly handled (with worked edge case).
- [x] 90-day filing window anchored to the **later** of `wait_expiry_date` or `re_last_communication_date`.
- [x] Non-date Clause 10 exclusions covered (forum, subject matter, advocate, not direct, Limitation Act, missing details).
- [x] 4 deterministic outcomes (`ELIGIBLE`, `NOT_YET_ELIGIBLE`, `INELIGIBLE`, `NEEDS_MORE_INFORMATION`) + `reason`, `supporting_evidence`, `relevant_dates`, `rule_applied`; Gemini explicitly prohibited from deciding eligibility.
- [x] Verbatim mandatory legal disclaimer present; zero fabricated sub-clause letters or FAQ Q#s (unverified items honestly marked `[PARTIAL]` / `[UNVERIFIED]`).

### 4.2 Contract Freeze Completeness (`API_SPECIFICATION.md`, `DATA_MODEL.md`, `ARCHITECTURE.md`, `SECURITY.md`, `IMPLEMENTATION_PLAN.md`)
- [x] All 10 frozen endpoints present and consistent.
- [x] Auth design complete (CSPRNG `secrets.token_urlsafe(32)`, 24h expiry, SHA-256 `token_hash` storage, `revoked_at`, case ownership — NOT unguessable `case_id`). *(See `QA-005` for secondary text cleanup.)*
- [x] Monotonic `extraction_version` & `analysis_version` + `SUPERSEDED` / `stale: true` invalidation. *(See `QA-007` for minor `"revision"` wording cleanup.)*
- [x] 5-condition HTTP `403 APPROVAL_REQUIRED` draft gate + `Draft` records exact `approved_finding_ids` & `evidence_refs`.
- [x] Append-only SHA-256 hash-chained `AuditEvent` (`sequence_no`, `actor_id`, `actor_type`, `prev_hash`, `event_hash`) + fail-closed `500` rule.
- [x] `compute_apr` security boundary (zero trust in model-supplied inputs; Python engine authoritative).
- [x] `backend/app/config.py` assigned to `AGENT-06` (`backend-api`).
- [x] Three separate release gates documented (Local, Container, Live Cloud).
- [x] Example JSON numbers & eligibility schema alignment fixed (`QA-001`, `QA-003`).

---

## 6. Post-Fix Re-Verification (`2026-12-18`)

All 10 findings from the initial pass (`QA-001`..`QA-010`) were independently re-verified directly against workspace files (strictly read-only on other agents' files). Stale-term regex scans across `README.md`, `GEMINI.md`, `AGENTS.md`, `docs/*.md`, and `backend/app/prompts/*.md` returned **zero** remaining defects (excluding historical context in `DECISION_LOG.md:33`).

| ID | Original Severity | Re-Verification Status | Evidence Verified |
|---|---|---|---|
| `QA-001` | HIGH | **RESOLVED** | `docs/API_SPECIFICATION.md:225-228` now shows `disclosed_apr_effective_pct: 15.89`, `disclosed_apr_nominal_pct: 14.84`, `apr_effective_pct: 20.53`, `apr_nominal_pct: 18.82`. |
| `QA-002` | HIGH | **RESOLVED** | `README.md:229` Known Limitations updated to primary effective annualisation `((1 + r_m)^12 - 1) * 100` (`tol=1e-10`), nominal labelled separately only. |
| `QA-003` | MEDIUM | **RESOLVED** | `docs/DATA_MODEL.md` (`GrievanceContext` 15 fields, `EligibilityDecision`, `Draft`) and `docs/API_SPECIFICATION.md` aligned with `docs/COMPLAINT_ELIGIBILITY_SPEC.md` (`eligibility_status`, `draft_mode`, 9-key `relevant_dates`). |
| `QA-004` | MEDIUM | **RESOLVED** | `backend/app/prompts/rbi_ombudsman_draft.md` separates `eligibility_status` (4 canonical values) from `draft_mode` (`PRELIMINARY_DRAFT` \| `READY_TO_FILE`) and uses `applicable_wait_days (max(30, guideline_days))` + `days_until_wait_expiry`. |
| `QA-005` | MEDIUM | **RESOLVED** | `docs/SECURITY.md:107`, `docs/ARCHITECTURE.md:227`, and `docs/API_SPECIFICATION.md:98` aligned to opaque CSPRNG token (`secrets.token_urlsafe(32)`) verified via constant-time `hmac.compare_digest` against `SHA-256` `token_hash` in `CaseSession`. |
| `QA-006` | MEDIUM | **RESOLVED** | `docs/REGULATORY_REFERENCE.md:43` explicitly notes RBI's published `17.07%` matches nominal `12 * r_m * 100` (`17.070553%` unrounded) vs. `18.47%` effective (unrounded) / `18.50%` (rounded EPI `₹970`). |
| `QA-007` | LOW | **RESOLVED** | Zero remaining `stale extraction revision`, `extractions/{revision}`, `(rev 1)`, or `rev N+1` strings. |
| `QA-008` | LOW | **RESOLVED** | `docs/PRODUCT_REQUIREMENTS.md:126` populated with verified Case A figures (`15.89%` / `14.84%` vs `20.53%` / `18.82%`, gap `+4.64 pp` / `+464 bps` effective). |
| `QA-009` | LOW | **RESOLVED** | `docs/PRODUCT_REQUIREMENTS.md:77` now includes `effective APR (primary)` alongside `monthly IRR` and `nominal APR (labelled comparison)`. |
| `QA-010` | LOW | **RESOLVED** | `backend/app/prompts/apr_tool_roundtrip.md:65` clarifies Case A `kfs.pdf` prints `14.84%` explicitly labelled nominal `monthly × 12` (effective equivalent `15.89%`). |

**Final Verdict:** **`APPROVED FOR CONTRACT FREEZE`** — **0 open findings** (`0 BLOCKER`, `0 HIGH`, `0 MEDIUM`, `0 LOW`). Stage B remains gated on the 2026-12-19 09:00 IST build window and owner confirmation (`ADR-003`).

### 4.3 Synthetic Fixture Integrity (`data/synthetic/`)
- [x] `golden.json` parses cleanly (`14,581` bytes; keys: `fixture_id`, `synthetic_notice`, `apr_convention`, `rbi_reference_benchmark`, `documents`, `extracted`, `apr_computation`, `expected_findings` [`R1`–`R7`], `expected_approval_gate`).
- [x] `kfs.pdf`: `exists=True`, `size=45,871` bytes.
- [x] `statement.pdf`: `exists=True`, `size=45,154` bytes.
- [x] `app_screenshot.png`: `exists=True`, `size=81,630` bytes.
- [x] `kfs_scanned_skewed.jpg`: `exists=True`, `size=244,487` bytes.

---

## 5. Stage A Build-Window Compliance Check

A recursive workspace scan excluding docs, JSON, PDF/images, YAML/TOML, Docker, and dot-config files returned **zero files**:
- `backend/app/*.py`: **0 files**
- `frontend/src/*`: **0 files**
- Premature application logic code: **NONE (PASS)**
