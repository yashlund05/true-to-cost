# Prompt Pack: BUILD DAY (Sat 19 Dec, from 9:00)

Run these in order in Antigravity (solo = all of them; team = the owner shown in brackets). Every prompt assumes GEMINI.md is loaded. Commit after each acceptance check passes:
`git add -A; git commit -m "<P#>: <summary>"`.

---

## P1: Skeleton + health + deploy  [C, with A]
```
Read GEMINI.md, master plan §4.1–4.3, docs/SETUP_RUNBOOK.md (model IDs).
Build the walking skeleton:
- backend/app/config.py (env: GEMINI_API_KEY, FLASH_MODEL, PRO_MODEL, USE_CACHED_EXTRACTION, GCS_BUCKET, STORE=memory|firestore)
- backend/app/schemas.py: ALL Pydantic v2 models from master plan §4.3, exactly matching data/synthetic/golden.json shapes; add a test that parses golden.json into these models.
- backend/app/main.py: FastAPI, GET /api/health → {status, flash_model, pro_model, fallback, version}; serves frontend/dist at / with SPA fallback.
- frontend/: Vite React TS + Tailwind; one page that fetches /api/health and shows it (navy/teal/amber theme, Inter).
- Dockerfile multi-stage (node build → python:3.11-slim, uvicorn on $PORT), .dockerignore, .env.example, backend/requirements.txt.
- Deploy with gcloud run deploy (secret GEMINI_API_KEY from Secret Manager).
Acceptance: pytest green; local run shows health on page; deployed URL shows health fetched over network. Print the URL.
```

## P2: APR engine  [A]
```
Read GEMINI.md rules a–b, docs/apr_derivation.md, data/synthetic/case_a_params.json, golden.json.
Tests first: backend/tests/test_apr.py covering: EMI calc; IRR solver convergence; disclosed APR 14.84; true APR 18.82; undisclosed total 26720; kfs_recomputed_apr; cashflow table equals apr_derivation.md; edge cases (zero fees, irregular extra debit, invalid input raises).
Then implement backend/app/engine/apr.py (pure, no I/O): build_cashflows(), irr_monthly() (bisection + Newton polish, tol 1e-10), apr_from_cashflows() = irr×12, analyze_costs(extraction) → partial Analysis.
Also backend/app/engine/dates.py: cooling-off check, bank_deadline = filed+30, rbi_deadline = max(bank_reply_date, filed+30)+90.
Acceptance: all tests green; print the three hero numbers.
```

## P3: Masking + extraction  [C writes, A integrates]
```
Read GEMINI.md rules e–f, docs/prompts/extract_*.md, golden.json.
Implement backend/app/mask.py (mask account numbers/phones/PAN/Aadhaar patterns, keep last 4) with tests.
Implement backend/app/extract.py using google-genai: one async call per document (PDF/PNG/JPG inline), system instruction + response_schema from the prompt files, temperature 0, FLASH_MODEL; run the 3 calls in parallel; validate into schemas; if USE_CACHED_EXTRACTION=true load data/synthetic/cached_extraction.json and mark fallback=true.
Routes: POST /api/cases, POST /api/cases/{id}/documents, POST /api/cases/{id}/extract, POST /api/sample (loads hero docs). Store = in-memory dict behind a store.py interface.
Add backend/tests/test_extract_golden.py (marked live; skipped without key) that diffs live extraction vs golden and prints field-level mismatches.
Acceptance: live extraction of hero docs AND the skewed scan matches golden on all numeric fields.
```

## P4: Thin slice → deploy  [A + B]
```
Implement POST /api/cases/{id}/analyze calling engine only (no rules/explainer yet) returning Analysis.
Frontend: Upload screen (3 drop zones, "Load sample case", strip "Gemini reads · Code calculates · You approve", synthetic banner) → Findings screen showing disclosed vs true APR with count-up animation and ₹ undisclosed total.
Deploy. Acceptance: on the Cloud Run URL, Load sample case → 14.84% → 18.82% renders.
```

## P5: Rules + function-calling explainer + findings UI  [A backend, B frontend]
```
Read GEMINI.md, master plan §4.5–4.6, docs/prompts/explain_findings.md.
Backend:
- backend/app/rules.py: R1–R5 pure functions (R6–R7 stubbed) producing Findings with exact wording and consent_evidence; tests vs golden findings.
- backend/app/explain.py: full function-calling round-trip with google-genai: declare compute_apr; loop: send → if FunctionCall, execute engine with the model's args, append FunctionResponse with the SAME id → until text. Record each ToolCall {id,name,args,result,engine_value,match}. Engine value stays authoritative.
- /analyze = engine → rules → explainer; explainer failure must not break analyze (return analysis without explanation).
Frontend: finding cards (severity colour, amount, rule), source panel showing quote + doc + page, function-call chip ("Gemini called compute_apr → 18.82% ✓ matches engine" or amber "model args differed – engine value shown"), "Show the maths" drawer with cash-flow table + IRR equation (KaTeX), ₹ breakdown bar.
Acceptance: tests green; UI shows 5 findings for hero case and the chip with match ✓.
```

## P6: Approval gate + drafting  [A backend, B frontend]
```
Read GEMINI.md rules c–d, h; master plan §4.7; docs/prompts/draft_*.md.
Backend: POST /approvals (logs AuditEvent with payload sha256); POST /draft → 403 {"detail":"At least one approved finding is required"} if none; else build approved_findings_json + case_facts_json + deadlines_json (from engine/dates.py) → PRO_MODEL → {bank_letter, rbi_draft}; append footer. Tests: 403 path, only-approved filtering.
Frontend: Approve & Draft screen: checkbox per finding, Draft disabled until ≥1 ticked (tooltip explains why), tabs Bank letter / RBI draft rendered markdown, copy + download (PDF via browser print CSS, DOCX optional).
Acceptance: demo flow: click Draft with none → disabled; force API call → 403; tick one → letters contain only that finding.
```

## P7: Cached fallback, polish, deploy  [all]
```
Add fallback badge in UI when /api/health.fallback true; loading/skeleton states; error toasts; responsive layout; audit drawer listing events. Deploy with --min-instances=0. Run full demo script from master plan §9 on the live URL and list any defects, then fix them.
Acceptance: full demo works live twice in a row.
```

## P8 (evening): P1 features  [split]
```
Implement in order, committing after each: (1) store.py Firestore + GCS upload with signed URLs, switch STORE=firestore; (2) R6, R7 + tests; (3) PATCH /extraction edit → recompute + UI inline edit; (4) escalation timeline component using deadlines_json (bank 30 → RBI 90, real dates); (5) RBI 17.07% test from rbi_example.json (document any difference in apr_derivation.md); (6) self-check on drafts per docs/prompts/self_check.md, blocking untraceable numbers; (7) bbox source crops.
Deploy after each. Acceptance: tests green, live URL updated.
```

## P9 (Sun): stretch + submission
```
(1) Hindi/Marathi toggle for letters; (2) cases B/C synthetic + golden + tests; (3) README with architecture mermaid, principle, IRR×12 convention, 30/90 windows, limitations, synthetic note, integrity statement (master plan §10), run/deploy instructions; (4) final audit: secrets not in repo, tests green, live URL smoke test. Report a submission checklist with ✅/❌.
```
