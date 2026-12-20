"""Genuine Gemini `compute_apr` function-calling round-trip orchestrator.

Security Boundary & Anti-Override Guarantee (Zero Trust in Model-Supplied Values):
1. Turn 1: sends verified canonical context + `compute_apr` `FunctionDeclaration` tool.
2. Receives actual `FunctionCall` part from Gemini response.
3. Validates tool name (`compute_apr`), compares args against backend canonical snapshot,
   and captures exact `call_id`.
4. IGNORES any model-supplied financial overrides (altered cash flows, fees, principal,
   net disbursal, or tolerance). Executes `backend.app.engine.apr.calculate_apr()`
   exclusively on backend canonical cash flows with `tolerance=1e-10`.
5. Turn 2: builds `FunctionResponse` with exact matching `call_id` and sends it back
   to Gemini.
6. Records complete `ToolCallTrace`. Python engine result stays SOLELY authoritative
   regardless of Gemini's Turn 2 prose.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from ..config import AppConfig, get_config
from ..engine.apr import (
    APR_CONVENTION,
    DEFAULT_TOLERANCE,
    APRResult,
    calculate_apr,
)
from ..engine.cashflows import validate_cash_flows
from ..schemas import ExecutionMode, ToolCallStatus, ToolCallTrace, utc_now_iso
from .gemini_client import (
    GeminiClient,
    GeminiClientError,
    load_prompt_template,
)

TOOL_NAME = "compute_apr"
ENGINE_VERSION = "python-irr-v1"
_NUMERIC_CMP_TOL = 1e-6


@dataclass(frozen=True)
class APRRoundTripResult:
    """Authoritative result of the `compute_apr` function-calling round-trip."""

    apr_result: APRResult
    tool_call_trace: ToolCallTrace
    ai_summary: str | None
    narrative_source: str  # "gemini_tool_roundtrip" | "fallback_deterministic"
    model_args_matched: bool
    mismatched_fields: list[str] = field(default_factory=list)
    audit_event_types: list[str] = field(default_factory=list)
    fallback_used: bool = False
    fallback_reason: str | None = None
    is_live_gemini: bool = False
    mode: ExecutionMode = ExecutionMode.live


def build_compute_apr_declaration() -> Any:
    """Build the genuine `google.genai.types.FunctionDeclaration` for `compute_apr`."""
    from google.genai import types

    return types.FunctionDeclaration(
        name=TOOL_NAME,
        description=(
            "Deterministically computes the true Annual Percentage Rate (APR) using the "
            "True-To-Cost Python IRR engine (primary RBI-compliant convention: IRR on net "
            "disbursed amount, monthly cash flows, effective annualisation = "
            "((1 + r_m)^12 - 1) * 100, tolerance = 1e-10). Nominal APR (12 * r_m * 100) "
            "is returned separately only as a labelled comparison. Backend ignores any "
            "model-supplied override and computes exclusively from its own canonical "
            "borrower-confirmed cash flows."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "case_id": types.Schema(
                    type=types.Type.STRING,
                    description="Case identifier used for audit trail and tool-call correlation.",
                ),
                "principal_amount": types.Schema(
                    type=types.Type.NUMBER,
                    description="Sanctioned loan principal in INR (> 0).",
                ),
                "upfront_fees_inr": types.Schema(
                    type=types.Type.NUMBER,
                    description="Total upfront fees/deductions subtracted from principal (>= 0).",
                ),
                "net_disbursed_amount": types.Schema(
                    type=types.Type.NUMBER,
                    description="Actual net amount disbursed at t=0 in INR (> 0).",
                ),
                "disclosed_apr_percent": types.Schema(
                    type=types.Type.NUMBER,
                    description="APR percentage explicitly disclosed in the KFS, if available.",
                ),
                "cash_flows": types.Schema(
                    type=types.Type.ARRAY,
                    description="Ordered monthly cash flow vector starting at t=0 (+net inflow, -EMI outflows).",
                    items=types.Schema(type=types.Type.NUMBER),
                ),
                "tenure_months": types.Schema(
                    type=types.Type.INTEGER,
                    description="Number of monthly repayment periods (> 0).",
                ),
                "tolerance": types.Schema(
                    type=types.Type.NUMBER,
                    description="Solver convergence tolerance. Backend enforces 1e-10 regardless of argument.",
                ),
            },
            required=["case_id", "net_disbursed_amount", "cash_flows", "tenure_months"],
        ),
    )


def _canonical_args_snapshot(
    *,
    case_id: str,
    principal_amount: float | None,
    upfront_fees_inr: float,
    net_disbursed_amount: float,
    disclosed_apr_pct: float | None,
    cash_flows: list[float],
    tenure_months: int,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "principal_amount": float(principal_amount)
        if principal_amount is not None
        else None,
        "upfront_fees_inr": float(upfront_fees_inr),
        "net_disbursed_amount": float(net_disbursed_amount),
        "disclosed_apr_percent": float(disclosed_apr_pct)
        if disclosed_apr_pct is not None
        else None,
        "cash_flows": list(cash_flows),
        "tenure_months": int(tenure_months),
        "tolerance": DEFAULT_TOLERANCE,
    }


def _numbers_close(a: Any, b: Any, tol: float = _NUMERIC_CMP_TOL) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return False
    return math.isfinite(fa) and math.isfinite(fb) and abs(fa - fb) <= tol


def _compare_model_args(
    model_args: dict[str, Any], canonical: dict[str, Any]
) -> list[str]:
    """Compare model-supplied tool args against canonical backend inputs."""
    mismatches: list[str] = []

    if "case_id" in model_args and str(model_args["case_id"]) != str(
        canonical["case_id"]
    ):
        mismatches.append("case_id")

    for numeric_key in (
        "principal_amount",
        "upfront_fees_inr",
        "net_disbursed_amount",
        "disclosed_apr_percent",
    ):
        if numeric_key in model_args and model_args[numeric_key] is not None:
            expected = canonical.get(numeric_key)
            if expected is None or not _numbers_close(
                model_args[numeric_key], expected
            ):
                mismatches.append(numeric_key)

    if (
        "tenure_months" in model_args
        and model_args["tenure_months"] is not None
        and (
            isinstance(model_args["tenure_months"], bool)
            or int(model_args["tenure_months"]) != int(canonical["tenure_months"])
        )
    ):
        mismatches.append("tenure_months")

    if (
        "tolerance" in model_args
        and model_args["tolerance"] is not None
        and not _numbers_close(model_args["tolerance"], DEFAULT_TOLERANCE, tol=1e-12)
    ):
        mismatches.append("tolerance")

    if "cash_flows" in model_args and model_args["cash_flows"] is not None:
        raw_cf = model_args["cash_flows"]
        expected_cf = canonical["cash_flows"]
        if (
            not isinstance(raw_cf, list)
            or len(raw_cf) != len(expected_cf)
            or any(not _numbers_close(a, b) for a, b in zip(raw_cf, expected_cf))
        ):
            mismatches.append("cash_flows")

    return mismatches


def _extract_first_function_call(response: Any) -> Any | None:
    """Extract the first FunctionCall object from a google-genai GenerateContentResponse."""
    direct_calls = getattr(response, "function_calls", None)
    if direct_calls:
        return direct_calls[0]

    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is not None:
                return fc
    return None


def _extract_model_content(response: Any) -> Any | None:
    candidates = getattr(response, "candidates", None) or []
    if candidates:
        return getattr(candidates[0], "content", None)
    return None


def _build_function_response_part(
    *, call_id: str, name: str, payload: dict[str, Any]
) -> Any:
    """Build a FunctionResponse Part preserving the exact matching `call_id`."""
    from google.genai import types

    try:
        fn_resp = types.FunctionResponse(id=call_id, name=name, response=payload)
        return types.Part(function_response=fn_resp)
    except TypeError:
        return types.Part.from_function_response(name=name, response=payload)


def _format_tool_payload(
    *,
    call_id: str,
    apr_result: APRResult,
    disclosed_apr_pct: float | None,
    net_disbursed_amount: float,
    upfront_fees_inr: float,
) -> dict[str, Any]:
    gap_pp: float | None = None
    gap_bps: int | None = None
    if disclosed_apr_pct is not None:
        gap_pp = apr_result.apr_effective_pct - disclosed_apr_pct
        gap_bps = round(gap_pp * 100)

    return {
        "tool_name": TOOL_NAME,
        "call_id": call_id,
        "engine_version": ENGINE_VERSION,
        "convention": APR_CONVENTION,
        "status": "ok",
        "result": {
            "monthly_irr": apr_result.monthly_irr,
            "apr_effective_pct": apr_result.apr_effective_pct,
            "apr_nominal_pct": apr_result.apr_nominal_pct,
            "apr_nominal_label": "nominal (12 * r_m, comparison only — NOT substituted for effective APR)",
            "disclosed_apr_percent": disclosed_apr_pct,
            "apr_gap_percent_points": gap_pp,
            "apr_gap_bps": gap_bps,
            "net_disbursed_amount": net_disbursed_amount,
            "total_upfront_deductions": upfront_fees_inr,
            "npv_residual": apr_result.residual,
            "iterations": apr_result.iterations,
            "converged": apr_result.converged,
            "tolerance": DEFAULT_TOLERANCE,
        },
    }


def _deterministic_summary(
    apr_result: APRResult, disclosed_apr_pct: float | None
) -> str:
    eff = f"{apr_result.apr_effective_pct:.2f}%"
    nom = f"{apr_result.apr_nominal_pct:.2f}% nominal"
    base = (
        f"Deterministic Python IRR engine calculated an effective APR of {eff} "
        f"(comparison only: {nom}) using IRR on net disbursed amount, monthly cash flows, "
        f"effective annualisation ((1 + r_m)^12 - 1) * 100, tol=1e-10."
    )
    if disclosed_apr_pct is not None:
        gap_pp = apr_result.apr_effective_pct - disclosed_apr_pct
        base += f" Disclosed KFS figure for comparison: {disclosed_apr_pct:.2f}% (gap: {gap_pp:+.2f} pp vs effective APR)."
    return base


def _hash_canonical(canonical: dict[str, Any]) -> str:
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def run_compute_apr_roundtrip(
    *,
    case_id: str,
    net_disbursed_amount: float,
    cash_flows: Sequence[float],
    tenure_months: int,
    principal_amount: float | None = None,
    upfront_fees_inr: float = 0.0,
    disclosed_apr_pct: float | None = None,
    gemini_client: GeminiClient | None = None,
    config: AppConfig | None = None,
) -> APRRoundTripResult:
    """Execute the genuine `compute_apr` function-calling round-trip.

    Always runs `backend.app.engine.apr.calculate_apr` strictly on the backend's
    canonical cash flows with `tolerance=1e-10`, regardless of model args or prose.
    """
    from google.genai import types

    cfg = config or get_config()
    client = gemini_client or GeminiClient(cfg)

    canonical_flows = validate_cash_flows(cash_flows)
    canonical = _canonical_args_snapshot(
        case_id=case_id,
        principal_amount=principal_amount,
        upfront_fees_inr=upfront_fees_inr,
        net_disbursed_amount=net_disbursed_amount,
        disclosed_apr_pct=disclosed_apr_pct,
        cash_flows=canonical_flows,
        tenure_months=tenure_months,
    )
    canonical_hash = _hash_canonical(canonical)

    start = time.monotonic()
    audit_events: list[str] = []

    def _fallback_result(reason: str, model_id_label: str) -> APRRoundTripResult:
        apr_res = calculate_apr(canonical_flows, tolerance=DEFAULT_TOLERANCE)
        duration_ms = int((time.monotonic() - start) * 1000)
        call_id = f"det_{uuid.uuid4().hex[:12]}"
        payload = _format_tool_payload(
            call_id=call_id,
            apr_result=apr_res,
            disclosed_apr_pct=disclosed_apr_pct,
            net_disbursed_amount=net_disbursed_amount,
            upfront_fees_inr=upfront_fees_inr,
        )
        trace = ToolCallTrace(
            trace_id=f"trc_{uuid.uuid4().hex[:12]}",
            call_id=call_id,
            tool_name=TOOL_NAME,
            status=ToolCallStatus.ok,
            model_id=model_id_label,
            args_json={
                "canonical_args_hash": canonical_hash,
                "model_args_matched": True,
                "fallback_used": True,
                "fallback_reason": reason,
            },
            result_json=payload["result"],
            duration_ms=duration_ms,
            timestamp=utc_now_iso(),
        )
        audit_events.append("tool_call_skipped_fallback")
        return APRRoundTripResult(
            apr_result=apr_res,
            tool_call_trace=trace,
            ai_summary=_deterministic_summary(apr_res, disclosed_apr_pct),
            narrative_source="fallback_deterministic",
            model_args_matched=True,
            mismatched_fields=[],
            audit_event_types=audit_events,
            fallback_used=True,
            fallback_reason=reason,
            is_live_gemini=False,
            mode=ExecutionMode.demo_fallback,
        )

    if not client.is_configured:
        return _fallback_result("missing_api_key", "deterministic_fallback")

    try:
        model_id = client.get_model_id("extraction")
    except GeminiClientError as exc:
        return _fallback_result(exc.reason, "deterministic_fallback")

    template = load_prompt_template("apr_tool_roundtrip")
    user_prompt = template.render_user_prompt(
        case_id=case_id,
        principal_amount=principal_amount if principal_amount is not None else "null",
        upfront_fees_inr=upfront_fees_inr,
        net_disbursed_amount=net_disbursed_amount,
        disclosed_apr_percent=disclosed_apr_pct
        if disclosed_apr_pct is not None
        else "null",
        tenure_months=tenure_months,
        cash_flows_json=canonical_flows,
    )
    tool = types.Tool(function_declarations=[build_compute_apr_declaration()])

    # Turn 1: request tool call from Gemini
    try:
        turn1_resp = client.generate_content(
            model_role="extraction",
            contents=user_prompt,
            system_instruction=template.system_instruction,
            tools=[tool],
            case_id=case_id,
        )
    except GeminiClientError as exc:
        return _fallback_result(exc.reason, model_id)

    fc = _extract_first_function_call(turn1_resp)
    if fc is None:
        return _fallback_result("tool_call_skipped", model_id)

    fc_name = getattr(fc, "name", "") or ""
    raw_call_id = getattr(fc, "id", None)
    call_id = str(raw_call_id) if raw_call_id else f"call_{uuid.uuid4().hex[:12]}"
    raw_args = getattr(fc, "args", None)
    model_args = dict(raw_args) if isinstance(raw_args, dict) else {}

    mismatched_fields: list[str] = []
    trace_status = ToolCallStatus.ok

    if fc_name != TOOL_NAME:
        mismatched_fields.append("tool_name")
        trace_status = ToolCallStatus.validation_failed
        audit_events.append("tool_arg_mismatch_corrected")

    arg_mismatches = _compare_model_args(model_args, canonical)
    if arg_mismatches:
        mismatched_fields.extend(arg_mismatches)
        audit_events.append("tool_arg_mismatch_corrected")

    model_args_matched = len(mismatched_fields) == 0

    # AUTHORITATIVE EXECUTION: ALWAYS use backend canonical inputs & tol=1e-10.
    apr_res = calculate_apr(canonical_flows, tolerance=DEFAULT_TOLERANCE)
    payload = _format_tool_payload(
        call_id=call_id,
        apr_result=apr_res,
        disclosed_apr_pct=disclosed_apr_pct,
        net_disbursed_amount=net_disbursed_amount,
        upfront_fees_inr=upfront_fees_inr,
    )

    # Turn 2: send FunctionResponse back with EXACT matching call_id
    fn_resp_part = _build_function_response_part(
        call_id=call_id,
        name=TOOL_NAME,
        payload=payload,
    )
    turn1_model_content = _extract_model_content(turn1_resp)
    turn2_contents: list[Any] = [
        types.Content(role="user", parts=[types.Part(text=user_prompt)]),
    ]
    if turn1_model_content is not None:
        turn2_contents.append(turn1_model_content)
    turn2_contents.append(types.Content(role="tool", parts=[fn_resp_part]))

    ai_summary: str | None = None
    narrative_source = "gemini_tool_roundtrip"
    fallback_used = False
    fallback_reason: str | None = None

    try:
        turn2_resp = client.generate_content(
            model_role="extraction",
            contents=turn2_contents,
            system_instruction=template.system_instruction,
            tools=[tool],
            case_id=case_id,
        )
        turn2_text = getattr(turn2_resp, "text", None)
        if isinstance(turn2_text, str) and turn2_text.strip():
            ai_summary = turn2_text.strip()
        else:
            ai_summary = _deterministic_summary(apr_res, disclosed_apr_pct)
    except GeminiClientError as exc:
        ai_summary = _deterministic_summary(apr_res, disclosed_apr_pct)
        narrative_source = "fallback_deterministic"
        fallback_used = True
        fallback_reason = exc.reason

    duration_ms = int((time.monotonic() - start) * 1000)
    trace = ToolCallTrace(
        trace_id=f"trc_{uuid.uuid4().hex[:12]}",
        call_id=call_id,
        tool_name=TOOL_NAME,
        status=trace_status,
        model_id=model_id,
        args_json={
            "canonical_args_hash": canonical_hash,
            "model_args_matched": model_args_matched,
            "mismatched_fields": mismatched_fields,
            "requested_tool_name": fc_name,
            "fallback_used": fallback_used,
        },
        result_json=payload["result"],
        duration_ms=duration_ms,
        timestamp=utc_now_iso(),
    )

    return APRRoundTripResult(
        apr_result=apr_res,
        tool_call_trace=trace,
        ai_summary=ai_summary,
        narrative_source=narrative_source,
        model_args_matched=model_args_matched,
        mismatched_fields=mismatched_fields,
        audit_event_types=audit_events,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
        is_live_gemini=not fallback_used,
        mode=ExecutionMode.live if not fallback_used else ExecutionMode.demo_fallback,
    )
