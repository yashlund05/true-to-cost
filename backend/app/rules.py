"""Deterministic audit rules engine (R1–R7) for True-To-Cost.

Core principle: Gemini reads. Code calculates. You approve.
- Every finding is produced strictly by deterministic Python logic.
- Zero LLM/Gemini calls. Zero hardcoded case outputs.
- ``NOT_FOUND`` means no record of disclosure/consent was located in uploaded
  documents — it is never presented as proof that consent was never obtained.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
import re
from typing import Any

from .engine.apr import APRResult, calculate_apr
from .engine.cashflows import build_cash_flows, calculate_net_disbursed_amount
from .engine.dates import parse_iso_date
from .schemas import (
    ConsentStatus,
    Extraction,
    FeeItem,
    Finding,
    FindingLifecycle,
    FindingSeverity,
    SourceRef,
    StatementTransaction,
)

# Tolerance thresholds
FEE_MATCH_TOLERANCE_INR = 0.01
NET_DISBURSAL_TOLERANCE_INR = 1.00
APR_DISCREPANCY_THRESHOLD_PP = 0.50

# Normalized fee category token groups used for deterministic matching between
# KFS disclosed fee items and bank statement debits.
_FEE_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("processing", ("processing", "proc fee", "origination")),
    ("documentation", ("documentation", "doc fee", "doc & file", "file fee", "file charge")),
    ("insurance", ("insurance", "credit shield", "credit protect", "shieldguard", "ins ")),
    ("platform_tech", ("platform", "tech fee", "facilitation", "convenience", "app fee")),
    ("legal_verification", ("legal", "verification", "field check", "valuation", "inspection")),
    ("mandate_admin", ("mandate", "admin", "ecs", "nach setup", "administrative", "setup charge")),
    ("stamp_duty", ("stamp duty", "franking")),
    ("gst", ("gst", "cgst", "sgst", "igst")),
)

_NON_CHARGE_CATEGORIES = frozenset({"disbursal", "emi", "repayment", "interest", "principal"})
_CHARGE_CATEGORIES = frozenset({"fee", "insurance", "doc_fee", "charge"})

_NO_HIDDEN_CHARGE_PATTERNS = (
    re.compile(r"\bzero\s+hidden\s+(?:charges?|fees?)\b", re.IGNORECASE),
    re.compile(r"\bno\s+hidden\s+(?:charges?|fees?)\b", re.IGNORECASE),
    re.compile(r"\bno\s+surprise\s+(?:deductions?|charges?|fees?)\b", re.IGNORECASE),
    re.compile(r"\b100%\s+transparent\s+pricing\b", re.IGNORECASE),
)
_ZERO_PROCESSING_PATTERNS = (
    re.compile(r"\bzero\s+processing\s+fee\b", re.IGNORECASE),
    re.compile(r"\bno\s+processing\s+fee\b", re.IGNORECASE),
    re.compile(r"\b0%\s+processing\s+fee\b", re.IGNORECASE),
)
_APR_PROMISE_PATTERNS = (
    re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:p\.?a\.?\s*)?(?:apr|all[- ]inclusive)", re.IGNORECASE),
)


def _format_inr(amount: float) -> str:
    """Format INR value deterministically to 2 decimal places."""
    return f"Rs. {amount:,.2f}"


def _classify_fee_bucket(text: str, category: str | None = None) -> str | None:
    """Return a canonical fee bucket name if text/category matches known keywords."""
    combined = f"{category or ''} {text}".lower()
    if category and category.lower() in {"doc_fee"}:
        return "documentation"
    if category and category.lower() in {"insurance"}:
        return "insurance"
    for bucket, keywords in _FEE_CATEGORY_KEYWORDS:
        if any(kw in combined for kw in keywords):
            return bucket
    return None


def _is_loan_linked_charge_debit(tx: StatementTransaction) -> bool:
    """Return True if a statement transaction represents a fee/charge debit."""
    if tx.debit_inr <= FEE_MATCH_TOLERANCE_INR:
        return False
    cat = (tx.category or "").strip().lower()
    if cat in _NON_CHARGE_CATEGORIES:
        return False
    if tx.is_suspicious_charge or cat in _CHARGE_CATEGORIES:
        return True
    return _classify_fee_bucket(tx.description, tx.category) is not None


def _safe_parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return parse_iso_date(value)
    except (ValueError, TypeError):
        return None


def _match_kfs_fee(
    tx: StatementTransaction,
    upfront_fees: list[FeeItem],
    recurring_fees: list[FeeItem],
) -> FeeItem | None:
    """Find a matching positive-amount KFS fee item for a statement debit."""
    tx_bucket = _classify_fee_bucket(tx.description, tx.category)
    tx_desc_low = tx.description.lower()

    for fee in (*upfront_fees, *recurring_fees):
        if fee.amount_inr <= FEE_MATCH_TOLERANCE_INR:
            continue
        fee_label_low = fee.label.strip().lower()
        if fee_label_low and fee_label_low in tx_desc_low:
            return fee
        fee_bucket = _classify_fee_bucket(fee.label)
        if tx_bucket is not None and fee_bucket is not None and tx_bucket == fee_bucket:
            return fee
    return None


def _normalize_consent_override(
    overrides: Mapping[str, ConsentStatus | str] | None,
    tx: StatementTransaction,
    index: int,
) -> ConsentStatus:
    """Resolve optional caller-provided consent status without inventing proof."""
    if not overrides:
        return ConsentStatus.NOT_FOUND
    candidates = [
        tx.description,
        f"{tx.tx_date}:{tx.description}",
        f"tx_{index}",
    ]
    if tx.source_ref and tx.source_ref.document_id:
        candidates.append(tx.source_ref.document_id)
    for key in candidates:
        if key in overrides:
            val = overrides[key]
            if isinstance(val, ConsentStatus):
                return val
            try:
                return ConsentStatus(str(val).upper())
            except ValueError:
                continue
    return ConsentStatus.NOT_FOUND


def _consent_phrase(status: ConsentStatus) -> str:
    if status == ConsentStatus.CONFIRMED:
        return "Explicit consent record is present in the uploaded documents (CONFIRMED)."
    if status == ConsentStatus.DISPUTED:
        return "The borrower has marked this charge as disputed/unauthorized (DISPUTED)."
    if status == ConsentStatus.UNKNOWN:
        return (
            "Uploaded documents are insufficient or ambiguous to verify whether explicit "
            "consent was captured (UNKNOWN). Please clarify with documentary evidence."
        )
    return (
        "No record of explicit consent for this charge was found in the uploaded documents "
        "(NOT_FOUND). This is not proof that consent was never obtained; please provide "
        "documentary proof of consent or review this debit."
    )


def _compute_apr_comparison(
    extraction: Extraction,
    undisclosed_and_excess_total: float,
    *,
    actual_apr_result: APRResult | None = None,
    disclosed_apr_effective_pct: float | None = None,
) -> tuple[float | None, float | None, float | None, float | None]:
    """Return ``(disclosed_eff, actual_eff, disclosed_nom, actual_nom)`` dynamically."""
    kfs = extraction.kfs
    disclosed_eff = disclosed_apr_effective_pct
    disclosed_nom: float | None = None
    actual_eff: float | None = actual_apr_result.apr_effective_pct if actual_apr_result else None
    actual_nom: float | None = actual_apr_result.apr_nominal_pct if actual_apr_result else None

    if (
        kfs.principal_amount_inr
        and kfs.emi_amount_inr
        and kfs.tenure_months
    ):
        upfront_amounts = [f.amount_inr for f in kfs.upfront_fees]
        recurring_total = sum(f.amount_inr for f in kfs.recurring_fees)
        try:
            kfs_net = (
                kfs.net_disbursed_amount_inr
                if kfs.net_disbursed_amount_inr is not None and kfs.net_disbursed_amount_inr > 0
                else calculate_net_disbursed_amount(kfs.principal_amount_inr, upfront_amounts)
            )
            if disclosed_eff is None:
                kfs_flows = build_cash_flows(
                    kfs_net,
                    kfs.emi_amount_inr,
                    kfs.tenure_months,
                    recurring_fees_per_period=recurring_total,
                )
                kfs_res = calculate_apr(kfs_flows)
                disclosed_eff = kfs_res.apr_effective_pct
                disclosed_nom = kfs_res.apr_nominal_pct

            if actual_eff is None:
                base_disbursed = (
                    extraction.statement.disbursal_amount_inr
                    if extraction.statement.disbursal_amount_inr is not None
                    and extraction.statement.disbursal_amount_inr > 0
                    else kfs_net
                )
                effective_proceeds = base_disbursed - undisclosed_and_excess_total
                if effective_proceeds > 0:
                    actual_flows = build_cash_flows(
                        effective_proceeds,
                        kfs.emi_amount_inr,
                        kfs.tenure_months,
                        recurring_fees_per_period=recurring_total,
                    )
                    act_res = calculate_apr(actual_flows)
                    actual_eff = act_res.apr_effective_pct
                    actual_nom = act_res.apr_nominal_pct
        except ValueError:
            pass

    if disclosed_eff is None and kfs.disclosed_apr_pct is not None:
        disclosed_eff = kfs.disclosed_apr_pct

    return disclosed_eff, actual_eff, disclosed_nom, actual_nom


def compute_total_undisclosed_charges(findings: list[Finding]) -> float:
    """Sum ``amount_impact_inr`` across R1 (absent) and R2 (overcharge) findings."""
    total = 0.0
    for f in findings:
        if f.rule_id in {"R1", "R2"} and f.amount_impact_inr is not None:
            total += f.amount_impact_inr
    return round(total, 2)


def evaluate_rules(
    *,
    case_id: str,
    extraction: Extraction,
    analysis_version: int = 1,
    actual_apr_result: APRResult | None = None,
    disclosed_apr_effective_pct: float | None = None,
    consent_overrides: Mapping[str, ConsentStatus | str] | None = None,
) -> list[Finding]:
    """Evaluate deterministic rules R1–R7 and return structured ``Finding`` records.

    No LLM calls are made and no case-specific outputs are hardcoded.
    """
    findings: list[Finding] = []
    kfs = extraction.kfs
    statement = extraction.statement
    screenshot = extraction.screenshot

    r1_findings: list[Finding] = []
    r2_findings: list[Finding] = []
    r1_seq = 0
    r2_seq = 0

    # ------------------------------------------------------------------
    # R1 & R2: Statement fee debits absent from KFS or exceeding KFS fees
    # ------------------------------------------------------------------
    for idx, tx in enumerate(statement.transactions):
        if not _is_loan_linked_charge_debit(tx):
            continue

        matched_kfs_fee = _match_kfs_fee(tx, kfs.upfront_fees, kfs.recurring_fees)
        refs: list[SourceRef] = []
        if tx.source_ref is not None:
            refs.append(tx.source_ref)

        if matched_kfs_fee is not None:
            # R2: Debited fee exceeds KFS-disclosed amount
            excess = tx.debit_inr - matched_kfs_fee.amount_inr
            if excess > FEE_MATCH_TOLERANCE_INR:
                r2_seq += 1
                if matched_kfs_fee.source_ref is not None:
                    refs.append(matched_kfs_fee.source_ref)
                consent_status = _normalize_consent_override(consent_overrides, tx, idx)
                severity = FindingSeverity.HIGH if excess >= 1000.0 else FindingSeverity.MEDIUM
                r2_findings.append(
                    Finding(
                        finding_id=f"fnd_R2_{r2_seq:02d}",
                        case_id=case_id,
                        analysis_version=analysis_version,
                        rule_id="R2",
                        title=f"Debited fee exceeds KFS-disclosed amount ({matched_kfs_fee.label})",
                        severity=severity,
                        consent_status=consent_status,
                        lifecycle_status=FindingLifecycle.ACTIVE,
                        stale=False,
                        amount_impact_inr=round(excess, 2),
                        summary=(
                            f"Statement debit on {tx.tx_date} ('{tx.description}') reflects "
                            f"{_format_inr(tx.debit_inr)}, which exceeds the KFS-disclosed "
                            f"'{matched_kfs_fee.label}' amount of {_format_inr(matched_kfs_fee.amount_inr)} "
                            f"by {_format_inr(excess)}. {_consent_phrase(consent_status)}"
                        ),
                        regulatory_basis="RBI_KFS_2024",
                        source_refs=refs,
                        approved=False,
                    )
                )
        else:
            # R1: Statement debit absent from KFS fees
            r1_seq += 1
            consent_status = _normalize_consent_override(consent_overrides, tx, idx)
            severity = FindingSeverity.HIGH if tx.debit_inr >= 5000.0 else FindingSeverity.MEDIUM
            r1_findings.append(
                Finding(
                    finding_id=f"fnd_R1_{r1_seq:02d}",
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R1",
                    title=f"Statement debit absent from KFS ({tx.description[:48]})",
                    severity=severity,
                    consent_status=consent_status,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=round(tx.debit_inr, 2),
                    summary=(
                        f"Statement debit of {_format_inr(tx.debit_inr)} on {tx.tx_date} "
                        f"('{tx.description}') was not located in the uploaded Key Facts Statement (KFS). "
                        f"{_consent_phrase(consent_status)}"
                    ),
                    regulatory_basis="RBI_KFS_2024",
                    source_refs=refs,
                    approved=False,
                )
            )

    findings.extend(r1_findings)
    findings.extend(r2_findings)

    undisclosed_total = compute_total_undisclosed_charges(findings)

    # ------------------------------------------------------------------
    # R4: Calculated effective APR differs from disclosed effective APR > 0.5 pp
    # (Evaluated before R3 so apr_promise claims can reference R4 evidence.)
    # ------------------------------------------------------------------
    disclosed_eff, actual_eff, disclosed_nom, actual_nom = _compute_apr_comparison(
        extraction,
        undisclosed_total,
        actual_apr_result=actual_apr_result,
        disclosed_apr_effective_pct=disclosed_apr_effective_pct,
    )
    r4_finding: Finding | None = None
    if disclosed_eff is not None and actual_eff is not None:
        gap_pp = actual_eff - disclosed_eff
        if abs(gap_pp) > APR_DISCREPANCY_THRESHOLD_PP:
            gap_bps = round(gap_pp * 100)
            apr_refs: list[SourceRef] = [
                r for r in kfs.source_refs if r.quote and "apr" in r.quote.lower()
            ]
            nominal_note = ""
            if actual_nom is not None and disclosed_nom is not None:
                nominal_note = (
                    f" For comparison only, nominal (12 x r_m) values are "
                    f"{actual_nom:.2f}% (calculated, nominal) vs. {disclosed_nom:.2f}% "
                    f"(KFS-basis, nominal)."
                )
            severity = FindingSeverity.HIGH if abs(gap_pp) >= 1.0 else FindingSeverity.MEDIUM
            r4_finding = Finding(
                finding_id="fnd_R4_01",
                case_id=case_id,
                analysis_version=analysis_version,
                rule_id="R4",
                title="Calculated effective APR differs from disclosed effective APR",
                severity=severity,
                consent_status=ConsentStatus.CONFIRMED,
                lifecycle_status=FindingLifecycle.ACTIVE,
                stale=False,
                amount_impact_inr=round(undisclosed_total, 2) if undisclosed_total > 0 else None,
                summary=(
                    f"Calculated effective APR ({actual_eff:.2f}%) differs from the KFS-basis "
                    f"effective APR ({disclosed_eff:.2f}%) by {gap_pp:+.2f} percentage points "
                    f"({gap_bps:+d} bps), exceeding the {APR_DISCREPANCY_THRESHOLD_PP:.2f} pp threshold. "
                    f"Primary convention: IRR on net disbursed amount, monthly cash flows, "
                    f"effective annualisation ((1 + r_m)^12 - 1), tolerance 1e-10.{nominal_note}"
                ),
                regulatory_basis="RBI_KFS_2024",
                source_refs=apr_refs,
                approved=False,
            )

    # ------------------------------------------------------------------
    # R3: Marketing claim contradicted by available evidence
    # ------------------------------------------------------------------
    r3_seq = 0
    for claim in screenshot.claims:
        claim_text = claim.claim_text.strip()
        claim_cat = (claim.claim_category or "").strip().lower()
        contradiction: str | None = None
        impact_inr: float | None = None
        extra_refs: list[SourceRef] = []

        is_no_hidden = (
            claim_cat == "no_hidden_charges"
            or any(p.search(claim_text) for p in _NO_HIDDEN_CHARGE_PATTERNS)
        )
        is_zero_proc = (
            claim_cat == "zero_processing_fee"
            or any(p.search(claim_text) for p in _ZERO_PROCESSING_PATTERNS)
        )
        is_apr_promise = claim_cat == "apr_promise" or any(
            p.search(claim_text) for p in _APR_PROMISE_PATTERNS
        )

        if is_no_hidden and (r1_findings or r2_findings):
            contradiction = (
                f"The uploaded screenshot displays the claim '{claim_text}', which appears "
                f"inconsistent with {_format_inr(undisclosed_total)} across "
                f"{len(r1_findings) + len(r2_findings)} fee/charge discrepancy item(s) "
                f"observed in the bank statement."
            )
            impact_inr = undisclosed_total
            for f in (*r1_findings, *r2_findings):
                extra_refs.extend(f.source_refs)
        elif is_zero_proc:
            proc_fees = [
                f.amount_inr
                for f in kfs.upfront_fees
                if _classify_fee_bucket(f.label) == "processing" and f.amount_inr > 0
            ]
            proc_debits = [
                tx.debit_inr
                for tx in statement.transactions
                if _is_loan_linked_charge_debit(tx)
                and _classify_fee_bucket(tx.description, tx.category) == "processing"
            ]
            total_proc = sum(proc_fees) if proc_fees else sum(proc_debits)
            if total_proc > FEE_MATCH_TOLERANCE_INR:
                contradiction = (
                    f"The uploaded screenshot displays the claim '{claim_text}', which appears "
                    f"inconsistent with processing fee amount(s) totalling {_format_inr(total_proc)}."
                )
                impact_inr = round(total_proc, 2)
        elif is_apr_promise and r4_finding is not None:
            contradiction = (
                f"The uploaded screenshot displays the claim '{claim_text}', which appears "
                f"inconsistent with the calculated effective APR of {actual_eff:.2f}%."
            )
            extra_refs.extend(r4_finding.source_refs)

        if contradiction is not None:
            r3_seq += 1
            refs = []
            if claim.source_ref is not None:
                refs.append(claim.source_ref)
            refs.extend(extra_refs[:3])
            findings.append(
                Finding(
                    finding_id=f"fnd_R3_{r3_seq:02d}",
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R3",
                    title=f"Marketing claim appears inconsistent with evidence ('{claim_text[:40]}')",
                    severity=FindingSeverity.HIGH,
                    consent_status=ConsentStatus.NOT_FOUND,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=impact_inr,
                    summary=contradiction,
                    regulatory_basis="RBI_DIGITAL_LENDING_2022",
                    source_refs=refs,
                    approved=False,
                )
            )

    if r4_finding is not None:
        findings.append(r4_finding)

    # ------------------------------------------------------------------
    # R5: Net disbursed amount does not reconcile with principal & disclosed fees
    # ------------------------------------------------------------------
    if kfs.principal_amount_inr is not None:
        disclosed_upfront_total = sum(f.amount_inr for f in kfs.upfront_fees)
        expected_net = kfs.principal_amount_inr - disclosed_upfront_total
        r5_issues: list[str] = []
        max_diff = 0.0
        r5_refs: list[SourceRef] = []

        if kfs.net_disbursed_amount_inr is not None:
            kfs_diff = kfs.net_disbursed_amount_inr - expected_net
            if abs(kfs_diff) > NET_DISBURSAL_TOLERANCE_INR:
                max_diff = max(max_diff, abs(kfs_diff))
                r5_issues.append(
                    f"KFS net disbursed amount ({_format_inr(kfs.net_disbursed_amount_inr)}) "
                    f"differs from principal minus disclosed upfront fees "
                    f"({_format_inr(expected_net)}) by {_format_inr(abs(kfs_diff))}."
                )

        if statement.disbursal_amount_inr is not None:
            stmt_diff = statement.disbursal_amount_inr - expected_net
            if abs(stmt_diff) > NET_DISBURSAL_TOLERANCE_INR:
                max_diff = max(max_diff, abs(stmt_diff))
                r5_issues.append(
                    f"Statement disbursal credit ({_format_inr(statement.disbursal_amount_inr)}) "
                    f"differs from principal minus disclosed upfront fees "
                    f"({_format_inr(expected_net)}) by {_format_inr(abs(stmt_diff))}."
                )
                r5_refs.extend(statement.source_refs[:1])

        if r5_issues:
            r5_refs.extend(
                [r for r in kfs.source_refs if r.quote and "net disbursed" in r.quote.lower()][:1]
            )
            findings.append(
                Finding(
                    finding_id="fnd_R5_01",
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R5",
                    title="Net disbursed amount does not reconcile with principal and disclosed fees",
                    severity=FindingSeverity.HIGH if max_diff >= 1000.0 else FindingSeverity.MEDIUM,
                    consent_status=ConsentStatus.UNKNOWN,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=round(max_diff, 2),
                    summary=" ".join(r5_issues)
                    + f" Expected net disbursed = {_format_inr(kfs.principal_amount_inr)} - "
                    f"{_format_inr(disclosed_upfront_total)} = {_format_inr(expected_net)}.",
                    regulatory_basis="RBI_KFS_2024",
                    source_refs=r5_refs,
                    approved=False,
                )
            )

    # ------------------------------------------------------------------
    # R6: Charge taken inside cooling-off period or before disbursal
    # ------------------------------------------------------------------
    disbursal_dt = _safe_parse_date(statement.disbursal_date)
    if disbursal_dt is not None:
        cooling_days = kfs.cooling_off_days or 0
        flagged_txs: list[tuple[StatementTransaction, int, str]] = []
        for tx in statement.transactions:
            if not _is_loan_linked_charge_debit(tx):
                continue
            tx_dt = _safe_parse_date(tx.tx_date)
            if tx_dt is None:
                continue
            delta_days = (tx_dt - disbursal_dt).days
            if delta_days < 0:
                flagged_txs.append((tx, delta_days, "before_disbursal"))
            elif cooling_days > 0 and 0 <= delta_days <= cooling_days:
                flagged_txs.append((tx, delta_days, "inside_cooling_off"))

        if flagged_txs:
            total_r6 = sum(item[0].debit_inr for item in flagged_txs)
            before_count = sum(1 for item in flagged_txs if item[2] == "before_disbursal")
            cooling_count = sum(1 for item in flagged_txs if item[2] == "inside_cooling_off")
            details = []
            if before_count:
                details.append(f"{before_count} charge(s) debited before disbursal date ({statement.disbursal_date})")
            if cooling_count:
                details.append(
                    f"{cooling_count} charge(s) debited within the {cooling_days}-day cooling-off "
                    f"period starting {statement.disbursal_date}"
                )
            refs = [item[0].source_ref for item in flagged_txs if item[0].source_ref is not None]
            findings.append(
                Finding(
                    finding_id="fnd_R6_01",
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R6",
                    title="Charges debited before disbursal or within cooling-off period",
                    severity=FindingSeverity.MEDIUM,
                    consent_status=ConsentStatus.NOT_FOUND,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=round(total_r6, 2),
                    summary=(
                        f"{'; '.join(details)}. Total amount: {_format_inr(total_r6)}. "
                        f"Please verify whether these debits were authorised and consistent with "
                        f"the stated cooling-off terms. {_consent_phrase(ConsentStatus.NOT_FOUND)}"
                    ),
                    regulatory_basis="RBI_DIGITAL_LENDING_2022",
                    source_refs=refs[:5],
                    approved=False,
                )
            )

    # ------------------------------------------------------------------
    # R7: Missing grievance officer details
    # ------------------------------------------------------------------
    gro_value = (kfs.grievance_officer or "").strip()
    if not gro_value:
        findings.append(
            Finding(
                finding_id="fnd_R7_01",
                case_id=case_id,
                analysis_version=analysis_version,
                rule_id="R7",
                title="Grievance Redressal Officer details missing from KFS",
                severity=FindingSeverity.MEDIUM,
                consent_status=ConsentStatus.NOT_FOUND,
                lifecycle_status=FindingLifecycle.ACTIVE,
                stale=False,
                amount_impact_inr=None,
                summary=(
                    "No Grievance Redressal Officer (name, email, or phone) was found in the "
                    "uploaded Key Facts Statement (KFS). Borrowers should confirm the lender's "
                    "official grievance contact details before submitting a written complaint."
                ),
                regulatory_basis="RBI_KFS_2024",
                source_refs=kfs.source_refs[:1],
                approved=False,
            )
        )

    return findings


def summarize_findings(findings: list[Finding]) -> dict[str, Any]:
    """Return a concise deterministic summary dict of active findings."""
    active = [f for f in findings if f.lifecycle_status == FindingLifecycle.ACTIVE and not f.stale]
    by_rule: dict[str, int] = {}
    for f in active:
        by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1
    return {
        "total_findings": len(active),
        "by_rule": by_rule,
        "total_undisclosed_charges_inr": compute_total_undisclosed_charges(active),
        "high_severity_count": sum(1 for f in active if f.severity == FindingSeverity.HIGH),
    }
