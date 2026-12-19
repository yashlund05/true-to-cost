# Plan A: Three-member team (schedule only)

> Facts, design and contracts: **`00_MASTER_PLAN.md`**. This file covers only who does what, and when.

## Roles
- **A, Backend/AI (critical path):** `schemas` → `engine/apr` → `rules` → `explain` (function calling) → `draft` + 403 gate
- **B, Frontend:** React screens, APR reveal, Show the maths, source viewer, function-call chip, approval UI, audit drawer
- **C, Data/Cloud/Demo:** owns the **extraction prompts + golden diff harness** (`extract.py` and `mask.py` are thin wrappers C hands to A), Dockerfile, Cloud Run, Secret Manager, Firestore/GCS `store.py`, README, video, slides

## Rules
- Contract (`schemas.py` + API table) frozen at **11:15**; changes are announced in the group.
- B builds on mocks taken from `golden.json` until the endpoints are live.
- Branches `feat/engine`, `feat/ui`, `feat/infra`; 2-minute standup + merge to `main` **every hour on the hour**. `main` always deploys; C deploys.

## Tonight (Fri; no app code)
| Who | Prep |
|---|---|
| All | Read the master plan; accounts working |
| C | Verify §0 (89% label, CMS fields); synthetic docs + `golden.json` + `cached_extraction.json` + `rbi_example.json`; extraction + drafting prompts tuned in AI Studio and saved in `docs/prompts/`; throwaway hello-world Cloud Run deploy |
| A | Hand-check `apr_derivation.md`; write test **cases** (inputs → expected) as data |
| B | Wireframe sketches of the 4 screens + chip/maths/timeline components (on paper / Figma, no code) |

## Saturday 19 Dec
| Time | A | B | C | Checkpoint |
|---|---|---|---|---|
| 9:00–10:00 | Python env, repo | Node env | Wi-Fi/hotspot, GCP login, key test, repo | hello-world everywhere |
| 10:00–11:00 | Keynote | Keynote | Keynote → record any twist in master plan | plan adjusted |
| 11:00–11:15 | **Freeze schemas + API + §0 facts** | ← | ← | contract committed |
| 11:15–12:00 | `engine/apr.py` + golden tests | Vite scaffold, routing, mock layer, Upload screen | Dockerfile, deploy skeleton, Secret Manager | **12:00 `/api/health` live, fetched by React** |
| 12:00–13:00 | integrate C's `extract.py` + `mask.py`; `/extract` | Findings screen + APR reveal + Show the maths (mocks) | hand over prompts/wrappers; golden diff passes; Firestore + GCS created | **13:00 extraction + engine green** |
| 13:00–14:00 | Lunch: mentors on function calling | Lunch | Lunch: mentors on Cloud Run | |
| 14:00–14:30 | `/analyze` minimal (engine on extraction) | wire Upload → Findings to the real API | deploy slice | **14:30 slice live on Cloud Run** |
| 14:30–15:30 | `rules.py` R1–R5 + `explain.py` round-trip + `tool_calls` | finding cards, source viewer, function-call chip | `store.py` (in-memory → Firestore) + audit log | **15:30 upload→findings E2E** |
| 15:30–16:30 | `draft.py` (bank + RBI) + 403 gate | Approve & Draft, disabled button, tabs, download | integrate + deploy | **16:30 full flow on Cloud Run** |
| 16:30–17:30 | bug fixes; cached fallback | loading states, fallback badge, audit drawer | demo run ×2; backup recording | **demo-able** |
| Evening | R6/R7, RBI 17.07% test, edit→recompute, self-check | timeline (30→90), bbox crops | README, diagram, demo script | P1 deployed |

## Sunday 20 Dec
| Time | A | B | C |
|---|---|---|---|
| Morning | Hindi/Marathi drafting, cases B/C robustness | language toggle, (Firebase Auth) | cases B/C data, slides with §0 numbers |
| Afternoon | hardening, logging, errors | polish, accessibility | record 2–3 min video |
| 20:00 | **Code freeze** | ← | ← |
| 20:00–22:30 | final deploy + smoke test | smoke test | **submit by 22:30**; min-instances=1 if live judging |

## Handoffs
- C → A: `docs/prompts/*`, `extract.py`/`mask.py` wrappers, `data/synthetic/*`
- A → B: responses exactly match the `golden.json` shapes
- C → all: `.env.example`, deploy command, live URL
