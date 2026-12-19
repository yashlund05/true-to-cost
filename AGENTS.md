# True-To-Cost — Agent Rules

> **Gemini reads. Code calculates. You approve.**
> Full context: `GEMINI.md` · Source of truth: `docs/00_MASTER_PLAN.md`

## Product
Borrowers upload a KFS, bank statement, and loan-app screenshot. Gemini extracts structured JSON with source refs (after PII masking); deterministic Python computes true APR, undisclosed fees, and 30/90-day escalation windows; rules flag mismatches; borrowers approve findings before Gemini drafts a bank grievance letter and RB-IOS 2026 CMS complaint draft.

## Hard Rules
1. **No LLM arithmetic:** All money/APR/date maths lives in `backend/app/engine/` as pure, deterministic, unit-tested Python. Engine values are authoritative; Gemini function-call results are recorded and cross-checked, never trusted.
2. **Fixed APR convention:** Monthly IRR on net disbursed cash flows (reducing balance), `APR = monthly IRR × 12`. No alternative conventions.
3. **Approval gate:** Drafting requires ≥1 approved finding — UI disables Draft AND API returns HTTP `403`.
4. **Approved-only drafting:** Send only approved findings to the drafting model.
5. **PII masking:** Mask account numbers/PII before any Gemini call.
6. **Source grounding:** Every extracted value carries `SourceRef {doc_kind, page, bbox?, quote}`.
7. **Frozen facts only:** Use only `docs/00_MASTER_PLAN.md` §0; never invent regulatory claims, statistics, or legal citations.
8. **Synthetic data & disclaimer:** All data is synthetic; include `"Not legal advice. No refund is promised."` in the footer of all letters.
9. **Integrity:** No application code before 09:00 Sat 19 Dec 2026; before then only docs, synthetic data, golden values, prompt text, and setup.

## Stack & Layout
- Python 3.11, FastAPI, Pydantic v2, `google-genai` SDK; React, Vite, TypeScript, Tailwind; single Cloud Run container; Firestore; Cloud Storage; Secret Manager.
- Layout (§4.1): `docs/`, `data/synthetic/`, `backend/app/{main,schemas,extract,mask,explain,rules,draft,store}.py` + `engine/apr.py`, `backend/tests/`, `frontend/`, `Dockerfile` (created on build day).
- API (§4.2): `GET /api/health`, `POST /api/cases`, `POST /api/cases/{id}/documents`, `POST /api/cases/{id}/extract`, `PATCH /api/cases/{id}/extraction`, `POST /api/cases/{id}/analyze`, `POST /api/cases/{id}/approvals`, `POST /api/cases/{id}/draft` (403 if 0 approved), `GET /api/cases/{id}`, `POST /api/sample`.

## Conventions & Workflow
- Type hints everywhere; small pure functions; `pytest`; `ruff`-clean; no secrets in code (read from env); all model IDs in one config constant.
- One module per task; write/adjust tests first for `engine/` and `rules.py`; run tests before declaring done.
- Never modify `docs/00_MASTER_PLAN.md` §0 without being told; when unsure, stop and ask.
