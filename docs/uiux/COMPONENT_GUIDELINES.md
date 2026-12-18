# True-To-Cost — Component Guidelines

---

## 1. Core Component Inventory (`frontend/src/components/`)

| Component | Responsibility |
|---|---|
| `AppHeader.tsx` | Brand identity, mantra, live `mode`/`storage_mode` badge, active case pill, Audit Drawer toggle, New Case reset. |
| `StepperNav.tsx` | 4-step workflow bar reflecting `CaseStatus`, clickable completed steps, amber dot for stale analysis. |
| `Footer.tsx` | Persistent verbatim mandatory legal disclaimer and honest privacy note. |
| `Badge.tsx` | Crisp hairline pill component supporting semantic variants (`teal`, `emerald`, `amber`, `rose`, `sky`, `slate`, `dashed`). |
| `UploadStep.tsx` | Case creation, 3 drag-and-drop upload zones (`kfs`, `statement`, `screenshot`) with MIME/size validation, replace/remove, upload state, "Load Sample Case A" CTA. |
| `ReadingStep.tsx` | Extraction trigger, tool-call chip, per-document extracted field cards, editable inputs for KFS/Statement/Screenshot fields, `extraction_version` tracking, stale-analysis banner, `PATCH /extraction` save, and "Run Analysis" CTA. |
| `FindingsStep.tsx` | Effective APR headline comparison, separately labelled nominal APR card, undisclosed charge breakdown, R1–R7 finding cards with consent badges & `SourceRef` triggers, monthly cash-flow table, IRR equation block. |
| `DraftStep.tsx` | Per-finding Approve/Reject list with borrower note, explicit confirmation checkbox, `POST /approvals` submit, HTTP 403 gate UI, Bank Grievance Letter preview + copy + `.md`/`.txt`/print-PDF export, 15-field RB-IOS 2026 `GrievanceContext` form, deterministic eligibility card, RBI Ombudsman draft panel. |
| `EvidenceDrawer.tsx` | Slide-over displaying `SourceRef` provenance: doc type, document ID, page, verbatim quote, normalized `[ymin, xmin, ymax, xmax]` bbox metadata, confidence bar. |
| `AuditDrawer.tsx` | Slide-over displaying append-only `AuditEvent` hash chain (`sequence_no`, actor, action, hash prefix, chain integrity check) and `ToolCallTrace` `compute_apr` logs. |

---

## 2. Engineering & Accessibility Guardrails

1. **Zero Dead Buttons:** Every button triggers a real backend API call, opens a functional drawer, copies/downloads real content, or is explicitly `disabled` with an inline reason.
2. **Real Error Surfacing:** Surface API error envelopes (`error.code`, `error.message`, HTTP status) directly to the user in dismissible banners. Never silently swallow `401`, `403`, `409`, `413`, `415`, or `500` errors.
3. **Tabular Numerals:** Apply `tabular-nums` to all rupee amounts, percentages, bps, dates, page numbers, and hash sequences.
4. **Strict Keyboard & Focus:** Use native `<button>`, `<label htmlFor>`, `<input>`, `<select>`, and `Escape`-closable drawers with accessible `aria-label` attributes.
5. **No Legal Overclaiming:** Every heading, summary, and banner avoids asserting legal guilt or guaranteed Ombudsman outcomes.
6. **Honest Storage & Fallback Visibility:** Always read `mode` from case responses and `storage_mode` from `/api/health`. Never hardcode Case A financial figures in frontend code.
