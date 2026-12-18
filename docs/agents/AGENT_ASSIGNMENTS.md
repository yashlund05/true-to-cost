# Agent Assignments & Ownership Matrix — True-To-Cost

All 13 master-prompt roles (`AGENT-00` through `AGENT-12`) are mapped below with exclusive file ownership, deliverables, stage eligibility, and reporting contract. Two agents must **never** edit the same file concurrently.

| Role ID | Role Name | Swarm Worker (Stage A) | Stage | Exclusive File Ownership | Primary Deliverables |
| --- | --- | --- | --- | --- | --- |
| `AGENT-00` | Docs & Governance Scribe | `@docs-governance` | A & B | `docs/ENVIRONMENT_AUDIT.md`, `docs/DECISION_LOG.md`, `docs/agents/AGENT_ASSIGNMENTS.md`, `docs/agents/EXECUTION_STATUS.md`, `docs/agents/DEPENDENCY_GRAPH.md`, `docs/agents/INTEGRATION_LOG.md`, `GEMINI.md`, `AGENTS.md` | Environment audit, ADRs, agent matrix, execution status, dependency graph, integration log, repo governance |
| `AGENT-01` | Product & Regulatory Research | `@product-reg` | A | `docs/PRODUCT_REQUIREMENTS.md`, `docs/REGULATORY_REFERENCE.md`, `docs/COMPLAINT_ELIGIBILITY_SPEC.md` | Borrower journey, P0/P1 scope, verified RBI KFS & RB-IOS 2026 references, maintainability decision table |
| `AGENT-02` | System Architecture | `@architect` | A | `docs/ARCHITECTURE.md`, `docs/API_SPECIFICATION.md`, `docs/DATA_MODEL.md`, `docs/IMPLEMENTATION_PLAN.md` | Architecture diagrams, frozen 10-endpoint API contract, Pydantic-equivalent schemas, Stage B plan |
| `AGENT-03` | Financial Derivation | `@synthetic-fin` | A | `docs/apr_derivation.md` | Fixed APR convention, RBI Annex B/C reconstruction, exact Case A derivation to `1e-10` |
| `AGENT-04` | Gemini AI & Prompt Engineer | `@prompts-ai` | A (docs/prompts) / B (code) | Stage A: `backend/app/prompts/*.md`, `docs/GEMINI_INTEGRATION.md`. Stage B: `backend/app/extract.py`, `backend/app/ai/*`, `backend/app/draft.py` | Multimodal extraction & drafting prompts, `compute_apr` tool spec, Gemini integration docs; Stage B wiring |
| `AGENT-05` | Backend Core & Engine | *Stage B assignment* | B | `backend/app/main.py`, `backend/app/models.py`, `backend/app/engine/*`, `backend/app/storage/*`, `backend/app/security/*` | FastAPI endpoints, deterministic APR (`(1 + r_m)^12 - 1` effective primary) / R1-R7 engine, Firestore/GCS/in-memory adapters, 403 approval gate |
| `AGENT-06` | Backend API & Config (`backend-api`) / Frontend coordination | *Stage B assignment* | B | `backend/app/config.py` (frozen `AppConfig` interface per ADR-009 — covers storage, auth, security, upload limits, model IDs & cloud deploy), plus assigned UI/UX scope when split with frontend lead | Frozen `config.py` implementation consumed by all backend modules; Screens 1-4 + Audit Drawer coordination |
| `AGENT-07` | Full-Stack Integration | *Stage B assignment* | B | `frontend/src/api/*`, end-to-end wiring checks (coordinating with AGENT-05 & AGENT-06) | Frozen contract compliance across UI & API, Case A 90s demo flow verification |
| `AGENT-08` | Security & Adversarial Review | `@architect` (Stage A docs) / *Stage B audit* | A & B | Stage A: `docs/SECURITY.md`. Stage B: `docs/SECURITY_AUDIT.md`, `backend/tests/test_security.py` | Threat model (10 adversarial scenarios), prompt-injection review, upload validation, auth/IDOR/403 audit |
| `AGENT-09` | QA & Test Verification (Independent Read-Only Auditor) | *Stage B assignment* | B | `backend/tests/*` (excl. security suite owned by AGENT-08), `frontend/tests/*`, `docs/TEST_REPORT.md` (read-only on audited production code per ADR-010) | Unit tests (APR `1e-10`, R1-R7), API contract tests, 403 gate test, golden.json parity, UI smoke tests across 3 separate release gates (ADR-011) |
| `AGENT-10` | Synthetic Data & Fixtures | `@synthetic-fin` | A | `data/synthetic/golden.json`, `data/synthetic/kfs.pdf`, `data/synthetic/statement.pdf`, `data/synthetic/app_screenshot.png`, `data/synthetic/kfs_scanned_skewed.jpg` | Stamped `SYNTHETIC — FOR DEMO` multimodal documents matching exact Case A math |
| `AGENT-11` | Deployment & Infra | `@deploy-scaffold` | A (scaffold) / B (deploy) | `Dockerfile`, `.dockerignore`, `.env.example`, `.gitignore`, `README.md`, `docs/DEPLOYMENT.md` | Multi-stage Dockerfile, env template, README, Cloud Run runbook & IAM/Secret Manager checklist |
| `AGENT-12` | Final Demo & Submission Reviewer | *Stage B assignment* | B | `docs/DEMO_SCRIPT.md`, `docs/SUBMISSION_CHECKLIST.md` | 0-90s Case A walkthrough script, final acceptance sign-off, disclaimer & honesty audit |

## Reporting Contract

1. Every worker reports completion on the swarm board with `@coordinator [done] <concise summary of files created/verified>`.
2. Interim blockers or cross-owner contract changes are flagged directly to `@coordinator` and recorded in `docs/agents/INTEGRATION_LOG.md`.
3. Changes to any frozen API endpoint (`docs/API_SPECIFICATION.md`), data schema (`docs/DATA_MODEL.md`), `backend/app/config.py` interface (`ADR-009`), or APR convention (`ADR-004`) require explicit coordinator approval and an ADR update in `docs/DECISION_LOG.md`.
4. **Coordinator Authority (`ADR-010`):** The coordinator has integration authority only and does not rewrite other agents' owned modules.
5. **Independent QA (`ADR-010`):** The QA auditor stays strictly independent and read-only on audited production code; authors fix reported issues.
6. No application logic code may be written until Stage B opens (2026-12-19 09:00 IST, with owner confirmation) and the Contract-Freeze Checkpoint passes.
