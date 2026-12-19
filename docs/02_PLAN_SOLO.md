# Plan B: Solo builder (schedule only)

> Facts, design and contracts: **`00_MASTER_PLAN.md`**. This file covers only the order of work.

**Strategy:** build a thin working version end to end first, then add to it. Antigravity types; you steer, review, test and deploy. Each block ends working and committed.
**Solo trims:** in-memory store until the evening; Tailwind only; no Firebase Auth unless Sunday allows.

## Tonight (Fri; no app code)
Verify §0 facts · synthetic docs + `golden.json` + `cached_extraction.json` + `rbi_example.json` · `apr_derivation.md` hand-checked · extraction + drafting prompts tuned in AI Studio (`docs/prompts/`) · `GEMINI.md` + Antigravity prompt pack · throwaway hello-world Cloud Run deploy · sleep.

## Saturday 19 Dec
| Time | Antigravity prompt / task | Done when |
|---|---|---|
| 9:00–10:00 | env, repo, key test; open folder in Antigravity | hello-world runs |
| 10:00–11:00 | keynote; adjust scope for any twist | plan updated |
| 11:00–11:45 | **P1** schemas + FastAPI skeleton + `/api/health` + minimal React + Dockerfile → deploy | **health live, fetched by React** |
| 11:45–12:30 | **P2** `engine/apr.py` + golden tests | 14.84 / 18.82 / 26,720 green |
| 12:30–13:00 | **P3** `mask.py` + `extract.py` with tuned prompts | sample docs → golden-matching JSON |
| 13:00–14:00 | lunch + mentor questions | |
| 14:00–14:30 | **P4** `/analyze` (engine) + Findings screen basic → deploy | **slice live** |
| 14:30–15:30 | **P5** `rules.py` R1–R5 + `explain.py` function-calling round-trip + chip + Show the maths | findings + chip correct |
| 15:30–16:30 | **P6** approvals + 403 gate + `draft.py` + Approve & Draft screen | drafts only after approval |
| 16:30–17:15 | cached fallback + badge; deploy; live test | **full flow live** |
| 17:15–17:30 | backup screen recording | safety net |
| Evening | **P7** Firestore/GCS + audit drawer · **P8** R6/R7 + timeline (30→90) + edit→recompute · RBI 17.07% test | P1 deployed |

## Sunday 20 Dec
| Time | Do |
|---|---|
| 10:00–13:00 | self-check on drafts, bbox crops, leftovers |
| 14:00–17:00 | Hindi toggle, case B, polish |
| 17:00–20:00 | README + diagram + integrity statement, video, slides |
| 20:00 | **code freeze** → deploy + smoke test |
| by 22:30 | **submit**; min-instances=1 if live judging |

## If behind (cut order)
P2 → bbox crops (keep quote text) → Firestore (keep in-memory + JSON audit) → separate RBI letter (merge into one draft with an escalation section) → explainer text (keep the tool-call chip).
**Never cut:** live extraction, engine, approval gate (UI + 403), deployment.
