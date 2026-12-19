# True-To-Cost — Permanent Session Context

> **Gemini reads. Code calculates. You approve.**

## Product Summary

True-To-Cost helps Indian loan borrowers uncover hidden fees and understated APRs by auditing a Key Fact Statement (KFS), a bank statement, and a loan-app screenshot. **Gemini** extracts terms, fees, dates, and marketing claims into structured JSON tagged with source references (after PII is masked); a **deterministic Python engine** computes the true APR, undisclosed fee totals, and RB-IOS 2026 escalation deadlines; a **rules engine** flags mismatches; and the **borrower** reviews each finding next to its source and explicitly approves findings before Gemini drafts a maintainability-ready bank grievance letter and an RB-IOS 2026 CMS complaint draft. Every step is audit-logged. Single source of truth for facts, design, and contracts: `docs/00_MASTER_PLAN.md`.

## Hard Rules

1. **Never let the LLM perform arithmetic.** Put all money, APR, and date maths in `backend/app/engine/` as pure, deterministic, unit-tested Python. Treat the engine value as authoritative; record and cross-check Gemini function-call results, never trust them.
2. **Enforce one fixed APR convention.** Compute monthly IRR on net disbursed cash flows (reducing balance) and annualise as `APR = monthly IRR × 12`. Never add alternative conventions or toggles.
3. **Gate drafting behind ≥1 approved finding.** Disable the Draft button in the UI until at least one finding is approved AND return HTTP `403` from the API if drafting is attempted with zero approved findings.
4. **Send only approved findings to the drafting model.** Never pass unapproved or rejected findings into drafting prompts.
5. **Mask account numbers and PII before any Gemini call.** All raw inputs must pass through the PII masker prior to leaving the backend.
6. **Attach a `SourceRef` to every extracted value.** Every extracted field must carry `SourceRef {doc_kind, page, bbox?, quote}`.
7. **Use only the frozen facts in `docs/00_MASTER_PLAN.md` §0.** Never invent regulatory claims, statistics, or legal citations.
8. **Treat all data as synthetic and include the required disclaimer.** Watermark/label demo data as synthetic and include the footer `"Not legal advice. No refund is promised."` on all generated letters.
9. **Respect build-day integrity.** No application code exists before 09:00 on Saturday 19 Dec 2026. Before then, only docs, synthetic data, golden values, prompt text, and cloud/env setup are allowed.

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Pydantic v2, `google-genai` SDK
- **Frontend:** React, Vite, TypeScript, Tailwind CSS
- **Deployment & Cloud:** Single Google Cloud Run container (FastAPI serves API + built React), Firestore, Cloud Storage, Secret Manager (plus Cloud Logging)

## Repo Layout (Master Plan §4.1)

Created on build day (from 09:00 Sat 19 Dec 2026):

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

## API Contract (Master Plan §4.2, frozen 11:15 Sat)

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

## Coding Conventions

- Use Python type hints and TypeScript strict types everywhere.
- Prefer small, pure functions (especially in `engine/` and `rules.py`).
- Test with `pytest`.
- Never hardcode secrets; read all keys and configuration from environment variables (backed by Secret Manager in Cloud Run).
- Keep all Gemini model IDs in a single config constant.
- Keep all Python code `ruff`-clean.

## Agent Workflow Rules

- Build one module per task.
- Write or adjust unit tests first for `engine/` and `rules.py`.
- Run tests before declaring any task done.
- Never modify `docs/00_MASTER_PLAN.md` §0 without explicit instruction.
- When unsure about requirements, facts, or contracts, stop and ask.
