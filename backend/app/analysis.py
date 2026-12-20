"""Case analysis orchestration (engine -> rules -> explainer) for True-To-Cost.

Principle: Gemini reads. Code calculates. You approve.
- Engine runs first and is the single source of truth for every number.
- Rules read engine and extraction values deterministically.
- Explainer runs last and can never override engine values or fail analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import AppConfig, get_config
from .eligibility import evaluate_eligibility
from .engine.apr import calculate_apr, calculate_disclosed_fee_apr
from .engine.cashflows import build_cash_flows, calculate_net_disbursed_amount
from .explain import explain_findings
from .rules import compute_total_undisclosed_charges, evaluate_rules
from .schemas import (
    APR_CONVENTION,
    Analysis,
    CaseRecord,
    Extraction,
    Finding,
    ToolCallTrace,
)


@dataclass(frozen=True)
class AnalysisOutcome:
    """Full result envelope containing authoritative ``Analysis``, findings, and tool traces."""

    analysis: Analysis
    findings: list[Finding] = field(default_factory=list)
    tool_calls: list[ToolCallTrace] = field(default_factory=list)
    explainer_status: str = "unavailable"
    explainer_flagged: bool = False


def _unpack_case(case: Any) -> tuple[str, Extraction, int]:
    """Extract ``(case_id, extraction, next_analysis_version)`` from supported case types."""
    if isinstance(case, Extraction):
        return "case", case, 1

    case_id = str(getattr(case, "case_id", "case"))
    extraction: Extraction | None = None
    if isinstance(case, CaseRecord):
        extraction = case.latest_extraction
        latest_analysis = case.latest_analysis
        next_version = (latest_analysis.analysis_version + 1) if latest_analysis else 1
    else:
        extraction = getattr(case, "latest_extraction", None) or getattr(
            case, "extraction", None
        )
        next_version = int(getattr(case, "next_analysis_version", 1))

    if extraction is None:
        raise ValueError("Case has no extraction")
    return case_id, extraction, next_version


def run_analysis_full(
    case: Any,
    *,
    config: AppConfig | None = None,
    explainer_client: Any | None = None,
    include_explainer: bool = True,
) -> AnalysisOutcome:
    """Run deterministic engine -> mismatch rules -> Gemini explainer."""
    cfg = config or get_config()
    case_id, extraction, analysis_version = _unpack_case(case)

    kfs = extraction.kfs
    statement = extraction.statement

    principal = float(kfs.principal_amount_inr or 0.0)
    emi = float(kfs.emi_amount_inr or 0.0)
    tenure = int(kfs.tenure_months or 0)
    disclosed_upfront_list = [float(f.amount_inr) for f in kfs.upfront_fees]

    actual_net = (
        float(
            statement.disbursal_amount_inr
            if statement.disbursal_amount_inr is not None
            and statement.disbursal_amount_inr > 0
            else (
                kfs.net_disbursed_amount_inr
                if kfs.net_disbursed_amount_inr is not None
                and kfs.net_disbursed_amount_inr > 0
                else calculate_net_disbursed_amount(principal, disclosed_upfront_list)
            )
        )
        if principal > 0
        else 0.0
    )

    actual_apr_result = None
    disclosed_apr_effective: float | None = kfs.disclosed_apr_pct
    disclosed_apr_nominal: float | None = None
    cash_flows: list[float] = []

    if principal > 0 and emi > 0 and tenure > 0 and actual_net > 0:
        disclosed_res = calculate_disclosed_fee_apr(
            principal_inr=principal,
            emi_inr=emi,
            tenure_months=tenure,
            disclosed_upfront_fees=disclosed_upfront_list,
        )
        disclosed_apr_effective = round(disclosed_res.apr_effective_pct, 2)
        disclosed_apr_nominal = round(disclosed_res.apr_nominal_pct, 2)

        # Quantify undisclosed fee debits (R1/R2) before computing net-proceeds true APR.
        prelim_findings = evaluate_rules(
            case_id=case_id,
            extraction=extraction,
            analysis_version=analysis_version,
            actual_apr_result=None,
            disclosed_apr_effective_pct=disclosed_apr_effective,
        )
        prelim_undisclosed = compute_total_undisclosed_charges(prelim_findings)
        if 0.0 < prelim_undisclosed < actual_net:
            actual_net = actual_net - prelim_undisclosed

        cash_flows = build_cash_flows(actual_net, emi, tenure)
        actual_apr_result = calculate_apr(cash_flows)

    # Rules (authoritative, reading engine output without recomputing APR)
    findings = evaluate_rules(
        case_id=case_id,
        extraction=extraction,
        analysis_version=analysis_version,
        actual_apr_result=actual_apr_result,
        disclosed_apr_effective_pct=disclosed_apr_effective,
    )
    total_undisclosed = compute_total_undisclosed_charges(findings)
    eligibility = evaluate_eligibility(extraction.grievance_context)

    apr_eff_pct = (
        round(actual_apr_result.apr_effective_pct, 2) if actual_apr_result else None
    )
    apr_nom_pct = (
        round(actual_apr_result.apr_nominal_pct, 2) if actual_apr_result else None
    )
    variance_bps: int | None = None
    if apr_eff_pct is not None and disclosed_apr_effective is not None:
        variance_bps = round((apr_eff_pct - disclosed_apr_effective) * 100)

    analysis = Analysis(
        analysis_version=analysis_version,
        extraction_version=extraction.extraction_version,
        stale=False,
        apr_convention=APR_CONVENTION,
        disclosed_apr_pct=kfs.disclosed_apr_pct,
        disclosed_apr_effective_pct=disclosed_apr_effective,
        disclosed_apr_nominal_pct=disclosed_apr_nominal,
        apr_effective_pct=apr_eff_pct,
        apr_nominal_pct=apr_nom_pct,
        apr_variance_bps=variance_bps,
        monthly_irr=actual_apr_result.monthly_irr if actual_apr_result else None,
        net_disbursed_inr=round(actual_net, 2) if actual_net > 0 else None,
        total_undisclosed_charges_inr=round(total_undisclosed, 2),
        cash_flows_inr=cash_flows,
        solver_converged=actual_apr_result.converged if actual_apr_result else False,
        solver_iterations=actual_apr_result.iterations if actual_apr_result else 0,
        eligibility=eligibility,
        ai_summary=None,
    )

    # Explainer (isolated; failure must never break analysis)
    tool_calls: list[ToolCallTrace] = []
    explainer_status = "unavailable"
    explainer_flagged = False
    ai_summary: str | None = None

    if include_explainer:
        try:
            case_facts = {
                "principal_inr": principal,
                "emi_inr": emi,
                "tenure_months": tenure,
                "upfront_fees_inr": round(max(0.0, principal - actual_net), 2)
                if principal > 0
                else 0.0,
                "net_disbursed_inr": round(actual_net, 2) if actual_net > 0 else None,
                "disclosed_apr_pct": kfs.disclosed_apr_pct,
            }
            exp = explain_findings(
                analysis=analysis,
                findings=findings,
                case_facts=case_facts,
                config=cfg,
                client=explainer_client,
            )
            ai_summary = exp.explanation
            tool_calls = exp.tool_calls
            explainer_status = exp.explainer_status
            explainer_flagged = exp.flagged
        except Exception:  # noqa: BLE001 — explainer failure must never break analysis
            ai_summary = None
            tool_calls = []
            explainer_status = "unavailable"
            explainer_flagged = False

    final_analysis = analysis.model_copy(update={"ai_summary": ai_summary})
    return AnalysisOutcome(
        analysis=final_analysis,
        findings=findings,
        tool_calls=tool_calls,
        explainer_status=explainer_status,
        explainer_flagged=explainer_flagged,
    )


def run_analysis(
    case: Any,
    *,
    config: AppConfig | None = None,
    explainer_client: Any | None = None,
    include_explainer: bool = True,
) -> Analysis:
    """Single orchestration function returning the authoritative ``Analysis``."""
    return run_analysis_full(
        case,
        config=config,
        explainer_client=explainer_client,
        include_explainer=include_explainer,
    ).analysis
