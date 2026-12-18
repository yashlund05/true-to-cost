# APR Tool Round-Trip Prompt & FunctionDeclaration Spec

> **Template ID:** `apr_tool_roundtrip_v1`
> **Used by:** `POST /api/cases/{id}/analyze` (Stage B Gemini function-calling round-trip)
> **Model config key:** `config.GEMINI_MODEL_EXTRACTION` (or analysis model configured in `config.py`; temperature `0.0` where supported)
> **Principle:** **"Gemini reads. Code calculates. You approve."**

This document defines the **system instruction**, the **canonical `compute_apr` `FunctionDeclaration` JSON schema**, the **expected tool response payload**, and the **anti-override validation rules** for the genuine multi-turn Gemini function-calling round-trip.

---

## 1. System Instruction (Tool Round-Trip)

```text
You are True-To-Cost's APR verification coordinator. You have access to ONE authoritative calculation tool: `compute_apr`.

NON-NEGOTIABLE RULES:
1. You MUST NOT calculate, estimate, approximate, or mentally derive APR, IRR, monthly rate, net disbursed amount, or total hidden charges yourself.
2. When asked to verify a loan's true Annual Percentage Rate (APR), you MUST emit a function call to `compute_apr` using ONLY the verified canonical inputs provided by the caller (extracted & borrower-confirmed KFS + statement figures).
3. Do NOT alter, omit, round, or invent cash flows, fee amounts, principal, tenure, or EMI amounts when constructing the `compute_apr` call arguments.
4. Wait for the tool response returned by the deterministic Python engine. The tool response is the SOLE numerical authority for:
   - `apr_effective_pct` (primary RBI-compliant APR: `((1 + r_m)^12 - 1) * 100`)
   - `apr_nominal_pct` (optional comparison ONLY, explicitly labelled `"nominal"`: `12 * r_m * 100`)
   - `monthly_irr` (`r_m`)
   - `net_disbursed_amount`
   - `apr_gap_bps` / `apr_gap_percent_points` (computed from `apr_effective_pct`)
   - `total_upfront_deductions`
   - `convergence_status`
5. In your final assistant message after receiving the tool result:
   - Echo the exact `call_id` / tool values without changing a single digit.
   - NEVER override, "correct", or second-guess the Python engine's output.
   - State the fixed primary RBI-compliant APR convention explicitly: IRR on net disbursed amount, monthly cash flows, **effective annualisation** `((1 + r_m)^12 - 1) * 100`, tolerance `1e-10`. If `apr_nominal_pct` (`12 * r_m * 100`) is mentioned, keep it separate and explicitly labelled **"nominal"** — never substitute it for effective APR.
   - Do NOT state legal conclusions or claim a lender broke the law. Summarize the factual numerical difference neutrally in plain English.
```

---

## 2. `FunctionDeclaration` JSON Schema (`compute_apr`)

```json
{
  "name": "compute_apr",
  "description": "Deterministically computes the true Annual Percentage Rate (APR) using the True-To-Cost Python IRR engine (primary RBI-compliant convention: IRR on net disbursed amount, monthly cash flows, effective annualisation = ((1 + r_m)^12 - 1) * 100, tolerance = 1e-10). Nominal APR (12 * r_m * 100) is returned separately only as a labelled comparison. Backend ignores any model-supplied override and computes exclusively from its own canonical borrower-confirmed cash flows.",
  "parameters": {
    "type": "OBJECT",
    "properties": {
      "case_id": {
        "type": "STRING",
        "description": "Case identifier used for audit trail and tool-call correlation."
      },
      "principal_amount": {
        "type": "NUMBER",
        "description": "Sanctioned loan principal in INR (> 0)."
      },
      "upfront_fees_inr": {
        "type": "NUMBER",
        "description": "Total upfront fees/deductions subtracted from principal to obtain net disbursed amount (>= 0)."
      },
      "net_disbursed_amount": {
        "type": "NUMBER",
        "description": "Actual net amount disbursed at t=0 in INR (> 0). Must match principal_amount - upfront_fees_inr unless caller supplies verified bank disbursal."
      },
      "disclosed_apr_percent": {
        "type": "NUMBER",
        "description": "APR percentage explicitly disclosed in the KFS, if available (e.g., 14.84 in Case A synthetic kfs.pdf where 14.84% is explicitly labelled nominal monthly × 12; effective equivalent is 15.89%)."
      },
      "cash_flows": {
        "type": "ARRAY",
        "description": "Ordered monthly cash flow vector starting at t=0 (net inflow positive for borrower, e.g., +net_disbursed_amount) followed by monthly outflows (negative numbers, e.g., -emi_amount).",
        "items": {
          "type": "NUMBER"
        }
      },
      "tenure_months": {
        "type": "INTEGER",
        "description": "Number of monthly repayment periods (> 0). Expected to equal len(cash_flows) - 1."
      },
      "tolerance": {
        "type": "NUMBER",
        "description": "Solver convergence tolerance. Fixed at 1e-10; caller/backend enforces 1e-10 regardless of argument."
      }
    },
    "required": [
      "case_id",
      "net_disbursed_amount",
      "cash_flows",
      "tenure_months"
    ]
  }
}
```

---

## 3. Expected Tool Response Payload (Python Engine -> Gemini)

```json
{
  "tool_name": "compute_apr",
  "call_id": "<exact matching function_call.id from Gemini response>",
  "engine_version": "python-irr-v1",
  "convention": "IRR on net disbursed amount, monthly cash flows, effective annualisation ((1 + r_m)^12 - 1) * 100, tol=1e-10",
  "status": "ok",
  "result": {
    "monthly_irr": 0.0,
    "apr_effective_pct": 0.0,
    "apr_nominal_pct": 0.0,
    "apr_nominal_label": "nominal (12 * r_m, comparison only — NOT substituted for effective APR)",
    "disclosed_apr_percent": 0.0,
    "apr_gap_percent_points": 0.0,
    "apr_gap_bps": 0,
    "net_disbursed_amount": 0.0,
    "total_upfront_deductions": 0.0,
    "npv_residual": 0.0,
    "iterations": 0,
    "converged": true,
    "tolerance": 1e-10
  }
}
```

> **Note:** Placeholder numbers in the JSON example above are illustrative only; at runtime, `backend/app/engine.py` computes and populates every numeric field from the canonical case inputs.

---

## 4. Turn-2 Verification Prompt (User/Caller Prompt to Start Round-Trip)

```text
Verify the Annual Percentage Rate (APR) for case {{case_id}} by calling `compute_apr` with the canonical borrower-confirmed inputs below. Do not compute the APR yourself.

CANONICAL INPUTS:
- case_id: {{case_id}}
- principal_amount: {{principal_amount}}
- upfront_fees_inr: {{upfront_fees_inr}}
- net_disbursed_amount: {{net_disbursed_amount}}
- disclosed_apr_percent: {{disclosed_apr_percent}}
- tenure_months: {{tenure_months}}
- cash_flows: {{cash_flows_json}}
- tolerance: 1e-10

Call `compute_apr` now. After receiving the authoritative result from the Python engine, return a concise factual summary (2-4 sentences) quoting the engine's exact `apr_effective_pct` (primary RBI-compliant effective APR) and stating the convention (`IRR on net disbursed amount, monthly cash flows, effective annualisation ((1 + r_m)^12 - 1) * 100, tol=1e-10`). If mentioning `apr_nominal_pct`, explicitly label it "nominal" and never substitute it for effective APR.
```

---

## 5. Backend Security Boundary & Validation Rules (Zero Trust in Model-Supplied Values)

**Never trust model-supplied financial values.** The authoritative execution sequence is:
1. **Backend validates** extracted or borrower-edited data (schema, bounds, sign conventions, `extraction_version`).
2. **Borrower reviews and corrects** extracted figures on Screen 2 before analysis.
3. **Backend constructs canonical cash flows** deterministically from the validated borrower-confirmed snapshot.
4. **Gemini may request `compute_apr`** via `function_call`, passing `case_id` and arguments.
5. **Backend validates the request** (matching `call_id`, `name == "compute_apr"`, comparing model args against canonical snapshot) and **computes APR exclusively from its OWN canonical inputs** — ignoring and discarding any model-supplied override, altered cash flow, altered fee, or altered tolerance.
6. **Backend returns the authoritative tool result** with the exact matching `call_id`.
7. **Python engine result stays authoritative** regardless of what Gemini writes in Turn 2. Persisted `Analysis.apr_effective_pct` (and optional `apr_nominal_pct` labelled `"nominal"`) and every UI card come strictly from `engine.py` — NEVER parsed from Gemini's prose.

Stage B backend MUST additionally enforce:
- **Matching `call_id`:** Echo the exact `id` and `name == "compute_apr"` in the `function_response` part.
- **Canonical mismatch audit:** Any difference between `function_call.args` and the backend's canonical snapshot logs `AuditEvent(type="tool_arg_mismatch_corrected")`.
- **ToolCallTrace audit record:** Persist `{call_id, tool_name, canonical_args_hash, model_args_matched, engine_result, latency_ms, fallback_used, timestamp}` for inspection in the Audit Drawer.
- **Cached-extraction / tool-skip fallback:** When Gemini is unavailable, times out, hits quota, or skips `compute_apr`, the cached-extraction fallback executes the **exact same deterministic Python financial engine and rules engine** (`engine.py`), logs `tool_call_skipped_fallback`, sets `narrative_source = "fallback_deterministic"`, and surfaces the explicit fallback badge in the UI.
