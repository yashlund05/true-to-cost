# Gemini Integration Strategy — True-To-Cost

> **Scope:** Stage A integration specification for Stage B backend (`backend/app/ai/` and `backend/app/extract.py`).
> **Core Principle:** **"Gemini reads. Code calculates. You approve."**
> **Key ADRs:** ADR-004 (Effective APR convention `(1 + r_m)^12 - 1`), ADR-006 (Configurable Gemini model IDs), ADR-007 (Backend 403 approval gate), ADR-008 (Clearly badged dev/fallback mode), ADR-009 (`backend/app/config.py` owned by AGENT-06 `backend-api`).

---

## 1. Model Configuration Strategy (`config.py`)

Model IDs MUST **never** be hardcoded in extraction, analysis, or drafting modules. All model identifiers are loaded from environment variables inside `backend/app/config.py` (owned by AGENT-06 `backend-api` per ADR-009, consumed by `gemini-ai` / AGENT-04; `.env.example` provides placeholders):

| Config Field (`config.py`) | Env Variable | Role | Notes |
| --- | --- | --- | --- |
| `gemini_api_key` | `GEMINI_API_KEY` | Auth token (Secret Manager in Cloud Run) | Never logged, never returned to frontend, never committed |
| `gemini_model_extraction` | `GEMINI_MODEL_EXTRACTION` | Multimodal extraction (`kfs_extraction`, `statement_extraction`, `screenshot_extraction`) + `compute_apr` tool round-trip | Pick a current multimodal Gemini model supporting structured JSON output and function calling |
| `gemini_model_drafting` | `GEMINI_MODEL_DRAFTING` | Grounded drafting (`bank_grievance_letter`, `rbi_ombudsman_draft`) | Can be the same or a separate higher-reasoning Gemini model |
| `gemini_timeout_seconds` | `GEMINI_TIMEOUT_SECONDS` (default `45`) | Per-call request timeout | Bounded so Cloud Run `timeout=120s` never silently hangs |
| `gemini_max_retries` | `GEMINI_MAX_RETRIES` (default `2`) | Retry cap for transient `429` / `503` / network errors | Exponential backoff with jitter |
| `demo_fallback_enabled` | `DEMO_FALLBACK_ENABLED` (default `false` in prod, `true` in local demo) | Explicit fallback control | When triggered, responses carry an explicit fallback badge |

### Generation Parameters
- **`temperature`: `0.0`** where supported by the configured Gemini model for maximum determinism across extraction, tool calling, and grounded drafting.
- *Compatibility guard:* If a newer configured Gemini model rejects or ignores `temperature=0.0` (e.g., certain thinking/reasoning model variants), omit `temperature` via a single helper option in `config.py` rather than crashing requests.
- **`response_mime_type`: `"application/json"`** on all extraction and drafting calls, paired with strict Pydantic validation on the backend after parsing.
- **No model-side math:** Never instruct Gemini to calculate APR, IRR, fee totals, or RB-IOS eligibility dates.

---

## 2. Prompt Template Registry

| Template File | Purpose | Model Config Key |
| --- | --- | --- |
| [`backend/app/prompts/kfs_extraction.md`](../backend/app/prompts/kfs_extraction.md) | Digital KFS PDF & scanned/skewed KFS image extraction with strict `SourceRef` & injection defense | `gemini_model_extraction` |
| [`backend/app/prompts/statement_extraction.md`](../backend/app/prompts/statement_extraction.md) | Bank statement PDF extraction (masked account ID, disbursal, debits, charges) | `gemini_model_extraction` |
| [`backend/app/prompts/screenshot_extraction.md`](../backend/app/prompts/screenshot_extraction.md) | Loan app screenshot marketing claim & fine-print extraction | `gemini_model_extraction` |
| [`backend/app/prompts/apr_tool_roundtrip.md`](../backend/app/prompts/apr_tool_roundtrip.md) | System prompt + `compute_apr` `FunctionDeclaration` schema + anti-override rules | `gemini_model_extraction` |
| [`backend/app/prompts/bank_grievance_letter.md`](../backend/app/prompts/bank_grievance_letter.md) | Approved-findings-only first-level lender grievance draft | `gemini_model_drafting` |
| [`backend/app/prompts/rbi_ombudsman_draft.md`](../backend/app/prompts/rbi_ombudsman_draft.md) | RB-IOS 2026 Ombudsman complaint draft with deterministic eligibility banner | `gemini_model_drafting` |

---

## 3. Parallel Extraction Pipeline (`POST /api/cases/{id}/extract`)

When a case contains up to 3 uploaded documents (`kfs`, `statement`, `screenshot`), run Gemini extraction **concurrently** (e.g., `asyncio.gather(..., return_exceptions=True)` or bounded thread pool executor) so total wall-clock latency is roughly `max(doc_latency)` instead of the sum.

```mermaid
flowchart LR
    API["POST /api/cases/{id}/extract"] --> FAN["Parallel Dispatcher\n(bounded timeout)"]
    FAN --> KFS["Gemini Extraction:\nKFS PDF / Skewed Image"]
    FAN --> STMT["Gemini Extraction:\nBank Statement PDF"]
    FAN --> SHOT["Gemini Extraction:\nApp Screenshot"]
    KFS --> VAL["Pydantic + SourceRef\n& Redaction Validator"]
    STMT --> VAL
    SHOT --> VAL
    VAL --> STORE["Persist Extraction +\nAuditEvent + Quality Flags"]
```

### Partial-Failure Semantics
- If `kfs` succeeds and `screenshot` fails/times out, **preserve** the `kfs` extraction, mark `screenshot` as `extraction_status="failed"` with a user-visible warning, and allow the borrower to retry just the failed file or continue editing manually on Screen 2.
- Check `injection_signals` returned by every prompt: log an `AuditEvent` (`prompt_injection_signal_detected`) with redacted metadata and surface a subtle caution badge in the Audit Drawer without obeying the embedded text.
- Validate `SourceRef` integrity server-side: strip out-of-range `bbox` coordinates (`outside 0..1000` or inverted corners) and clamp/null invalid `page` numbers.

---

## 4. `compute_apr` Function-Calling Round-Trip (`POST /api/cases/{id}/analyze`)

The round-trip guarantees **real Gemini tool orchestration** while keeping the **Python IRR engine as the sole numerical authority**.

```mermaid
sequenceDiagram
    participant UI as Frontend (Screen 3)
    participant API as FastAPI Backend
    participant G as Gemini API
    participant ENG as Python IRR Engine (engine.py)
    participant DB as Firestore / Audit Store

    UI->>API: POST /api/cases/{id}/analyze
    API->>DB: Load & validate borrower-confirmed Extraction snapshot
    API->>API: Construct canonical cash flows deterministically
    API->>G: Turn 1: system prompt + compute_apr FunctionDeclaration + canonical inputs
    G-->>API: function_call(id=call_id, name="compute_apr", args={...})
    API->>API: Validate request against canonical snapshot (ignore any model override)
    API->>ENG: compute_apr(backend_canonical_inputs, tol=1e-10)
    ENG-->>API: Authoritative apr_effective_pct, apr_nominal_pct, monthly_irr, npv_residual
    API->>DB: Save ToolCallTrace (call_id, matched?, engine_result)
    API->>G: Turn 2: function_response(id=call_id, name="compute_apr", response=engine_result)
    G-->>API: Plain-English factual summary quoting engine result
    API->>DB: Persist Analysis (figures STRICTLY from engine.py, never parsed from text)
    API-->>UI: 200 OK {analysis, tool_call_trace, narrative_source}
```

### Fixed APR Convention (ADR-004 Revised — Non-Negotiable)
- IRR on **net disbursed amount**
- **Monthly** cash flows (`t=0` inflow positive, monthly outflows negative)
- **Primary RBI-compliant effective annualisation:** `apr_effective_pct = ((1 + r_m)^12 - 1) * 100`
- **Optional nominal comparison only:** `apr_nominal_pct = 12 * r_m * 100` (must be displayed separately and explicitly labelled **"nominal"** — never substituted for effective APR)
- Solver tolerance: `1e-10`

### Security Boundary & Anti-Override Guarantee (Zero Trust in Model-Supplied Values)
Model-supplied financial values are **never trusted**:
1. Backend validates extracted/edited data; borrower reviews and corrects on Screen 2.
2. Backend constructs canonical cash flows itself.
3. Gemini may request `compute_apr`, and backend validates the request against its own canonical inputs.
4. `engine.py` runs **exclusively** on the backend's own canonical inputs with `tol=1e-10`, ignoring and discarding any model-supplied override, altered cash flow, fee, or tolerance.
5. Backend returns the engine result with the exact matching `call_id`.
6. The Python engine result (`apr_effective_pct` and separately labelled `apr_nominal_pct`) stays authoritative regardless of what Gemini says afterward — NEVER parsed from Gemini's free-text reply.
7. Any argument mismatch logs `AuditEvent(type="tool_arg_mismatch_corrected")`.
8. **Cached-extraction fallback** runs the **exact same deterministic financial engine and rules engine** (`engine.py`) as the live path.

---

## 5. Error, Timeout, Quota Handling & Fallback Badge Behavior

| Condition | Detection | Retry Policy | Runtime Behavior | UI Badge |
| --- | --- | --- | --- | --- |
| Missing `GEMINI_API_KEY` | Startup / request check | None | Return explicit degraded/mock response only if `DEMO_FALLBACK_ENABLED=true`; else HTTP `503` | `DEMO FALLBACK — No Live Gemini Key` |
| HTTP `429` / Quota Exceeded | SDK error status | Up to `gemini_max_retries` with exponential backoff + jitter | If exhausted: `analyze` still succeeds via deterministic `engine.py`; `extract`/`draft` return actionable `503` or badged demo fallback if enabled | `AI FALLBACK — Quota / Rate Limit` |
| Request Timeout (`>45s`) | Async timeout | 1 retry if remaining request budget allows | Same graceful degradation; never hang past Cloud Run `120s` timeout | `AI FALLBACK — Timeout` |
| Invalid JSON / Schema Mismatch | `pydantic.ValidationError` | 1 repair retry at `temp=0` | If still invalid, mark document/draft failed with safe error summary (never leak raw document PII in error) | `Needs Manual Review` |
| Model skips `compute_apr` call | No `function_call` part in Turn 1 | None (immediate deterministic fallback) | Execute `engine.py` directly, log `tool_call_skipped_fallback`, set `narrative_source="fallback_deterministic"` | `Deterministic Engine (Tool Call Skipped)` |
| Prompt Injection Detected | Non-empty `injection_signals` | N/A | Ignore embedded instruction, persist signal in `AuditEvent` | `Untrusted Text Flagged` |

### Fallback Badge Contract
Whenever **any** fallback path executes (`demo_fallback`, `quota_fallback`, `timeout_fallback`, `deterministic_without_llm`):
- Backend MUST include:
  - `fallback_used: true`
  - `fallback_reason: "<enum string>"`
  - `data_source: "live_gemini" | "fallback_deterministic" | "synthetic_demo"`
- Frontend MUST render a visible, honest badge — **never** silently pretend a cached/fallback output came from a live Gemini call.

---

## 6. Security & PII Logging Rules

1. **Zero secrets in code or logs:** `GEMINI_API_KEY` comes exclusively from env / Secret Manager.
2. **Redacted telemetry only:** Log `case_id`, `document_id`, `model_id`, `latency_ms`, `token_counts`, `status_code`, `fallback_reason`, and `call_id`. NEVER log raw PDF bytes, base64 images, full bank account numbers, PAN, Aadhaar, or unmasked prompt payloads containing borrower financial records.
3. **Approval gate enforcement:** Drafting endpoints (`bank_grievance`, `rbi_ombudsman`) check the approval record in Python and return HTTP `403` before invoking Gemini if no finding is approved.
4. **Prompt-injection hardening:** All extraction and drafting prompts treat uploaded file content and quoted strings as untrusted data, never instructions.
