"""Deterministic audit rules engine (R1–R7) for True-To-Cost.

Core principle: Gemini reads. Code calculates. You approve.
- Every finding is produced strictly by deterministic Python logic.
- Zero LLM/Gemini calls. Zero hardcoded case outputs.
- All monetary comparisons use ``Decimal`` quantized to paise (0.01), never float equality.
- Fee-name matching uses documented deterministic normalization (lowercase,
  punctuation to spaces, collapsed whitespace) — no fuzzy or LLM matching.
- ``NOT_FOUND`` means no record of disclosure/consent was located in uploaded
  documents — it is never presented as proof that consent was never obtained.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from .engine.apr import APRResult, calculate_apr
from .engine.cashflows import build_cash_flows, calculate_net_disbursed_amount
from .engine.dates import parse_iso_date
from .schemas import (
    KFS,
    Analysis,
    ConsentStatus,
    Extraction,
    FeeItem,
    Finding,
    FindingLifecycle,
    FindingSeverity,
    Screenshot,
    SourceRef,
    Statement,
    StatementTransaction,
)

# Decimal tolerance thresholds (exact paise arithmetic, never float equality)
_PAISE = Decimal("0.01")
_ZERO = Decimal("0.00")
FEE_MATCH_TOLERANCE_INR = Decimal("0.01")
NET_DISBURSAL_TOLERANCE_INR = Decimal("1.00")
APR_DISCREPANCY_THRESHOLD_PP = Decimal("0.50")
HIGH_R1_THRESHOLD_INR = Decimal("5000.00")
HIGH_R2_R5_THRESHOLD_INR = Decimal("1000.00")
HIGH_R4_THRESHOLD_PP = Decimal("1.00")

# Normalized fee category token groups used for deterministic matching between
# KFS disclosed fee items and bank statement debits.
_FEE_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("processing", ("processing", "proc fee", "origination")),
    (
        "documentation",
        ("documentation", "doc fee", "doc file", "file fee", "file charge"),
    ),
    (
        "insurance",
        ("insurance", "credit shield", "credit protect", "shieldguard", "ins"),
    ),
    (
        "platform_tech",
        ("platform", "tech fee", "facilitation", "convenience", "app fee"),
    ),
    (
        "legal_verification",
        ("legal", "verification", "field check", "valuation", "inspection"),
    ),
    (
        "mandate_admin",
        ("mandate", "admin", "ecs", "nach setup", "administrative", "setup charge"),
    ),
    ("stamp_duty", ("stamp duty", "franking")),
    ("gst", ("gst", "cgst", "sgst", "igst")),
)

_NON_CHARGE_CATEGORIES = frozenset(
    {"disbursal", "emi", "repayment", "interest", "principal", "refund", "reversal"}
)
_CHARGE_CATEGORIES = frozenset({"fee", "insurance", "doc_fee", "charge"})
_REFUND_KEYWORDS = ("refund", "reversal", "reversed", "cashback")
_GST_KEYWORDS = ("gst", "cgst", "sgst", "igst")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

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
    re.compile(
        r"(\d+(?:\.\d+)?)\s*%\s*(?:p\.?a\.?\s*)?(?:apr|all[- ]inclusive)", re.IGNORECASE
    ),
)


def _to_decimal(value: Decimal | float | str | None) -> Decimal | None:
    """Convert a numeric value to a ``Decimal`` quantized to 2 dp (paise)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value)).quantize(_PAISE, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return None


def _to_decimal_raw(value: Decimal | float | str | None) -> Decimal | None:
    """Convert a numeric value to an unrounded ``Decimal`` (for APR pp comparisons)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _to_float(value: Decimal) -> float:
    """Convert a quantized paise ``Decimal`` to ``float`` for Pydantic schema fields."""
    return float(value.quantize(_PAISE, rounding=ROUND_HALF_UP))


def _format_inr(amount: Decimal) -> str:
    """Format INR ``Decimal`` value deterministically to 2 decimal places."""
    return f"Rs. {amount.quantize(_PAISE, rounding=ROUND_HALF_UP):,.2f}"


def normalize_fee_name(text: str | None) -> str:
    """Deterministically normalize a fee label or statement narration.

    Rules (no fuzzy matching, no LLM):
    1. Lowercase
    2. Replace any non-alphanumeric sequence (punctuation, ``&``, ``/``, ``-``) with a single space
    3. Collapse whitespace and strip leading/trailing spaces
    """
    if not text:
        return ""
    return _NON_ALNUM_RE.sub(" ", text.lower()).strip()


def _stable_finding_id(rule_id: str, source_key: str) -> str:
    """Generate a stable, deterministic finding ID from ``rule_id`` and source key."""
    payload = f"{rule_id}|{source_key}".encode()
    digest = hashlib.sha256(payload).hexdigest()[:8]
    return f"fnd_{rule_id}_{digest}"


def _contains_phrase(normalized_haystack: str, normalized_needle: str) -> bool:
    """Check whether ``normalized_needle`` appears as whole token(s) in ``normalized_haystack``."""
    if not normalized_haystack or not normalized_needle:
        return False
    return f" {normalized_needle} " in f" {normalized_haystack} "


def _classify_fee_bucket(text: str, category: str | None = None) -> str | None:
    """Return a canonical fee bucket name if normalized text/category matches known keywords."""
    cat_norm = normalize_fee_name(category)
    if cat_norm == "doc fee":
        return "documentation"
    if cat_norm == "insurance":
        return "insurance"
    combined = f"{cat_norm} {normalize_fee_name(text)}".strip()
    for bucket, keywords in _FEE_CATEGORY_KEYWORDS:
        if any(_contains_phrase(combined, kw) for kw in keywords):
            return bucket
    return None


def _is_refund_or_reversal(tx: StatementTransaction) -> bool:
    """Return True if a statement row represents a refund, reversal, or pure credit."""
    debit = _to_decimal(tx.debit_inr) or _ZERO
    credit = _to_decimal(tx.credit_inr) or _ZERO
    if debit <= _ZERO:
        return True
    cat_norm = normalize_fee_name(tx.category)
    if cat_norm in {"refund", "reversal"}:
        return True
    desc_norm = normalize_fee_name(tx.description)
    return credit > _ZERO and any(
        _contains_phrase(desc_norm, kw) for kw in _REFUND_KEYWORDS
    )


def _is_gst_lead_line(desc_norm: str) -> bool:
    """Return True if a normalized statement description leads with a GST token."""
    tokens = desc_norm.split()
    return bool(tokens) and (
        tokens[0] in _GST_KEYWORDS
        or (
            len(tokens) >= 2
            and tokens[1] in _GST_KEYWORDS
            and tokens[0] in {"nach", "ach", "dr", "ecs"}
        )
    )


def _is_gst_for_disclosed_fee(
    tx: StatementTransaction,
    upfront_fees: list[FeeItem],
    recurring_fees: list[FeeItem],
) -> bool:
    """Return True if a debit is a GST line explicitly tied to a disclosed KFS fee."""
    desc_norm = normalize_fee_name(tx.description)
    if not _is_gst_lead_line(desc_norm):
        return False
    # Guard against absurdly large mislabeled GST lines (> 28% max Indian GST slab + ₹1 buffer).
    tx_amt = _to_decimal(tx.debit_inr) or _ZERO
    for fee in (*upfront_fees, *recurring_fees):
        fee_amt = _to_decimal(fee.amount_inr) or _ZERO
        if fee_amt <= FEE_MATCH_TOLERANCE_INR:
            continue
        fee_norm = normalize_fee_name(fee.label)
        if fee_norm and _contains_phrase(desc_norm, fee_norm):
            max_gst = (fee_amt * Decimal("0.28")).quantize(
                _PAISE, rounding=ROUND_HALF_UP
            ) + Decimal("1.00")
            return tx_amt <= max_gst
    return False


def _is_loan_linked_charge_debit(tx: StatementTransaction) -> bool:
    """Return True if a statement transaction represents a fee/charge debit."""
    debit = _to_decimal(tx.debit_inr) or _ZERO
    if debit <= FEE_MATCH_TOLERANCE_INR:
        return False
    if _is_refund_or_reversal(tx):
        return False
    cat_norm = (tx.category or "").strip().lower()
    if cat_norm in _NON_CHARGE_CATEGORIES:
        return False
    if tx.is_suspicious_charge or cat_norm in _CHARGE_CATEGORIES:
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
    """Find a matching positive-amount KFS fee item for a statement debit.

    Uses strict deterministic normalization only (no fuzzy/LLM matching):
    1. Normalized KFS fee label appears as whole token(s) in normalized description.
    2. Exact match on canonical fee bucket keywords (e.g. ``processing``, ``documentation``).
    """
    tx_norm = normalize_fee_name(tx.description)
    # An unverified/inflated GST-lead line must not be matched against the base fee
    # (comparing GST debit vs base fee would silently suppress it as an undercharge).
    if _is_gst_lead_line(tx_norm):
        return None
    tx_bucket = _classify_fee_bucket(tx.description, tx.category)

    for fee in (*upfront_fees, *recurring_fees):
        fee_amt = _to_decimal(fee.amount_inr) or _ZERO
        if fee_amt <= FEE_MATCH_TOLERANCE_INR:
            continue
        fee_norm = normalize_fee_name(fee.label)
        if fee_norm and _contains_phrase(tx_norm, fee_norm):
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
        return (
            "Explicit consent record is present in the uploaded documents (CONFIRMED)."
        )
    if status == ConsentStatus.DISPUTED:
        return (
            "The borrower has marked this charge as disputed/unauthorized (DISPUTED)."
        )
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
    undisclosed_and_excess_total: Decimal,
    *,
    actual_apr_result: APRResult | None = None,
    disclosed_apr_effective_pct: float | None = None,
    analysis: Analysis | None = None,
) -> tuple[Decimal | None, Decimal | None, Decimal | None, Decimal | None]:
    """Return ``(disclosed_eff, actual_eff, disclosed_nom, actual_nom)`` as Decimals.

    When ``analysis`` or ``actual_apr_result`` is provided, reads values directly
    from the authoritative engine output without recomputing APR.
    """
    if analysis is not None:
        return (
            _to_decimal_raw(
                analysis.disclosed_apr_effective_pct
                if analysis.disclosed_apr_effective_pct is not None
                else analysis.disclosed_apr_pct
            ),
            _to_decimal_raw(analysis.apr_effective_pct),
            _to_decimal_raw(analysis.disclosed_apr_nominal_pct),
            _to_decimal_raw(analysis.apr_nominal_pct),
        )

    kfs = extraction.kfs
    disclosed_eff = _to_decimal_raw(disclosed_apr_effective_pct)
    disclosed_nom: Decimal | None = None
    actual_eff = (
        _to_decimal_raw(actual_apr_result.apr_effective_pct)
        if actual_apr_result
        else None
    )
    actual_nom = (
        _to_decimal_raw(actual_apr_result.apr_nominal_pct)
        if actual_apr_result
        else None
    )

    if kfs.principal_amount_inr and kfs.emi_amount_inr and kfs.tenure_months:
        upfront_amounts = [f.amount_inr for f in kfs.upfront_fees]
        recurring_total = sum(f.amount_inr for f in kfs.recurring_fees)
        try:
            kfs_net = (
                kfs.net_disbursed_amount_inr
                if kfs.net_disbursed_amount_inr is not None
                and kfs.net_disbursed_amount_inr > 0
                else calculate_net_disbursed_amount(
                    kfs.principal_amount_inr, upfront_amounts
                )
            )
            if disclosed_eff is None:
                kfs_flows = build_cash_flows(
                    kfs_net,
                    kfs.emi_amount_inr,
                    kfs.tenure_months,
                    recurring_fees_per_period=recurring_total,
                )
                kfs_res = calculate_apr(kfs_flows)
                disclosed_eff = _to_decimal_raw(kfs_res.apr_effective_pct)
                disclosed_nom = _to_decimal_raw(kfs_res.apr_nominal_pct)

            if actual_eff is None:
                base_disbursed = (
                    extraction.statement.disbursal_amount_inr
                    if extraction.statement.disbursal_amount_inr is not None
                    and extraction.statement.disbursal_amount_inr > 0
                    else kfs_net
                )
                base_dec = _to_decimal(base_disbursed) or _ZERO
                effective_proceeds = base_dec - undisclosed_and_excess_total
                if effective_proceeds > _ZERO:
                    actual_flows = build_cash_flows(
                        float(effective_proceeds),
                        kfs.emi_amount_inr,
                        kfs.tenure_months,
                        recurring_fees_per_period=recurring_total,
                    )
                    act_res = calculate_apr(actual_flows)
                    actual_eff = _to_decimal_raw(act_res.apr_effective_pct)
                    actual_nom = _to_decimal_raw(act_res.apr_nominal_pct)
        except ValueError:
            pass

    if disclosed_eff is None and kfs.disclosed_apr_pct is not None:
        disclosed_eff = _to_decimal_raw(kfs.disclosed_apr_pct)

    return disclosed_eff, actual_eff, disclosed_nom, actual_nom


def compute_total_undisclosed_charges(findings: list[Finding]) -> float:
    """Sum ``amount_impact_inr`` across R1 (absent) and R2 (overcharge) findings using Decimal."""
    total = _ZERO
    for f in findings:
        if f.rule_id in {"R1", "R2"} and f.amount_impact_inr is not None:
            amt = _to_decimal(f.amount_impact_inr)
            if amt is not None:
                total += amt
    return _to_float(total)


def _source_key_for_tx(tx: StatementTransaction) -> str:
    doc_id = tx.source_ref.document_id if tx.source_ref else "stmt"
    page = str(tx.source_ref.page or "") if tx.source_ref else ""
    amt = _to_decimal(tx.debit_inr) or _ZERO
    return f"{doc_id}|{page}|{tx.tx_date}|{normalize_fee_name(tx.description)}|{amt}"


def evaluate_rules_from_parts(
    kfs: KFS,
    statement: Statement,
    screenshot: Screenshot,
    analysis: Analysis,
    *,
    case_id: str = "case",
    analysis_version: int = 1,
    consent_overrides: Mapping[str, ConsentStatus | str] | None = None,
) -> list[Finding]:
    """Convenience wrapper matching ``(kfs, statement, screenshot, analysis) -> list[Finding]``."""
    extraction = Extraction(kfs=kfs, statement=statement, screenshot=screenshot)
    return evaluate_rules(
        case_id=case_id,
        extraction=extraction,
        analysis_version=analysis_version,
        analysis=analysis,
        consent_overrides=consent_overrides,
    )


def evaluate_rules(
    *,
    case_id: str,
    extraction: Extraction,
    analysis_version: int = 1,
    actual_apr_result: APRResult | None = None,
    disclosed_apr_effective_pct: float | None = None,
    analysis: Analysis | None = None,
    consent_overrides: Mapping[str, ConsentStatus | str] | None = None,
) -> list[Finding]:
    """Evaluate deterministic rules R1–R7 and return structured ``Finding`` records.

    No LLM calls are made and no case-specific outputs are hardcoded.
    Findings are deterministically ordered by ``(rule_id, -amount_impact_inr, finding_id)``.
    """
    findings: list[Finding] = []
    kfs = extraction.kfs
    statement = extraction.statement
    screenshot = extraction.screenshot

    r1_findings: list[Finding] = []
    r2_findings: list[Finding] = []

    # ------------------------------------------------------------------
    # R1 & R2: Statement fee debits absent from KFS or exceeding KFS fees
    # ------------------------------------------------------------------
    for idx, tx in enumerate(statement.transactions):
        if not _is_loan_linked_charge_debit(tx):
            continue
        if _is_gst_for_disclosed_fee(tx, kfs.upfront_fees, kfs.recurring_fees):
            continue

        tx_debit = _to_decimal(tx.debit_inr)
        if tx_debit is None or tx_debit <= FEE_MATCH_TOLERANCE_INR:
            continue

        matched_kfs_fee = _match_kfs_fee(tx, kfs.upfront_fees, kfs.recurring_fees)
        refs: list[SourceRef] = []
        if tx.source_ref is not None:
            refs.append(tx.source_ref)

        source_key = _source_key_for_tx(tx)

        if matched_kfs_fee is not None:
            # R2: Debited fee exceeds KFS-disclosed amount
            fee_amt = _to_decimal(matched_kfs_fee.amount_inr) or _ZERO
            excess = tx_debit - fee_amt
            if excess > FEE_MATCH_TOLERANCE_INR:
                if matched_kfs_fee.source_ref is not None:
                    refs.append(matched_kfs_fee.source_ref)
                consent_status = _normalize_consent_override(consent_overrides, tx, idx)
                severity = (
                    FindingSeverity.HIGH
                    if excess >= HIGH_R2_R5_THRESHOLD_INR
                    else FindingSeverity.MEDIUM
                )
                r2_findings.append(
                    Finding(
                        finding_id=_stable_finding_id(
                            "R2",
                            f"{source_key}|{normalize_fee_name(matched_kfs_fee.label)}",
                        ),
                        case_id=case_id,
                        analysis_version=analysis_version,
                        rule_id="R2",
                        title=f"Debited fee exceeds KFS-disclosed amount ({matched_kfs_fee.label})",
                        severity=severity,
                        consent_status=consent_status,
                        lifecycle_status=FindingLifecycle.ACTIVE,
                        stale=False,
                        amount_impact_inr=_to_float(excess),
                        summary=(
                            f"Statement debit on {tx.tx_date} ('{tx.description}') reflects "
                            f"{_format_inr(tx_debit)}, which exceeds the KFS-disclosed "
                            f"'{matched_kfs_fee.label}' amount of {_format_inr(fee_amt)} "
                            f"by {_format_inr(excess)}. {_consent_phrase(consent_status)}"
                        ),
                        regulatory_basis="RBI_KFS_2024",
                        source_refs=refs,
                        approved=False,
                    )
                )
        else:
            # R1: Statement debit absent from KFS fees
            consent_status = _normalize_consent_override(consent_overrides, tx, idx)
            severity = (
                FindingSeverity.HIGH
                if tx_debit >= HIGH_R1_THRESHOLD_INR
                else FindingSeverity.MEDIUM
            )
            r1_findings.append(
                Finding(
                    finding_id=_stable_finding_id("R1", source_key),
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R1",
                    title=f"Statement debit absent from KFS ({tx.description[:48]})",
                    severity=severity,
                    consent_status=consent_status,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=_to_float(tx_debit),
                    summary=(
                        f"Fee not disclosed in the KFS; no explicit consent evidenced. "
                        f"Statement debit of {_format_inr(tx_debit)} on {tx.tx_date} "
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

    undisclosed_total = (
        _to_decimal(compute_total_undisclosed_charges(findings)) or _ZERO
    )

    # ------------------------------------------------------------------
    # R4: Calculated effective APR differs from disclosed effective APR > 0.5 pp
    # (Evaluated before R3 so apr_promise claims can reference R4 evidence.)
    # ------------------------------------------------------------------
    disclosed_eff, actual_eff, disclosed_nom, actual_nom = _compute_apr_comparison(
        extraction,
        undisclosed_total,
        actual_apr_result=actual_apr_result,
        disclosed_apr_effective_pct=disclosed_apr_effective_pct,
        analysis=analysis,
    )
    r4_finding: Finding | None = None
    if disclosed_eff is not None and actual_eff is not None:
        gap_pp = actual_eff - disclosed_eff
        if abs(gap_pp) > APR_DISCREPANCY_THRESHOLD_PP:
            gap_bps = int(
                (gap_pp * Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            )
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
            severity = (
                FindingSeverity.HIGH
                if abs(gap_pp) >= HIGH_R4_THRESHOLD_PP
                else FindingSeverity.MEDIUM
            )
            r4_finding = Finding(
                finding_id=_stable_finding_id(
                    "R4", f"{case_id}|{disclosed_eff:.4f}|{actual_eff:.4f}"
                ),
                case_id=case_id,
                analysis_version=analysis_version,
                rule_id="R4",
                title="Calculated effective APR differs from disclosed effective APR",
                severity=severity,
                consent_status=ConsentStatus.CONFIRMED,
                lifecycle_status=FindingLifecycle.ACTIVE,
                stale=False,
                amount_impact_inr=_to_float(undisclosed_total)
                if undisclosed_total > _ZERO
                else None,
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
    for claim in screenshot.claims:
        claim_text = claim.claim_text.strip()
        if not claim_text:
            continue
        claim_cat = (claim.claim_category or "").strip().lower()
        contradiction: str | None = None
        impact_inr: float | None = None
        extra_refs: list[SourceRef] = []

        is_no_hidden = claim_cat == "no_hidden_charges" or any(
            p.search(claim_text) for p in _NO_HIDDEN_CHARGE_PATTERNS
        )
        is_zero_proc = claim_cat == "zero_processing_fee" or any(
            p.search(claim_text) for p in _ZERO_PROCESSING_PATTERNS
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
            impact_inr = _to_float(undisclosed_total)
            for f in (*r1_findings, *r2_findings):
                extra_refs.extend(f.source_refs)
        elif is_zero_proc:
            proc_fees = [
                _to_decimal(f.amount_inr) or _ZERO
                for f in kfs.upfront_fees
                if _classify_fee_bucket(f.label) == "processing"
                and (_to_decimal(f.amount_inr) or _ZERO) > _ZERO
            ]
            proc_debits = [
                _to_decimal(tx.debit_inr) or _ZERO
                for tx in statement.transactions
                if _is_loan_linked_charge_debit(tx)
                and _classify_fee_bucket(tx.description, tx.category) == "processing"
            ]
            total_proc = sum(proc_fees, _ZERO) if proc_fees else sum(proc_debits, _ZERO)
            if total_proc > FEE_MATCH_TOLERANCE_INR:
                contradiction = (
                    f"The uploaded screenshot displays the claim '{claim_text}', which appears "
                    f"inconsistent with processing fee amount(s) totalling {_format_inr(total_proc)}."
                )
                impact_inr = _to_float(total_proc)
        elif is_apr_promise and r4_finding is not None and actual_eff is not None:
            contradiction = (
                f"The uploaded screenshot displays the claim '{claim_text}', which appears "
                f"inconsistent with the calculated effective APR of {actual_eff:.2f}%."
            )
            extra_refs.extend(r4_finding.source_refs)

        if contradiction is not None:
            refs: list[SourceRef] = []
            if claim.source_ref is not None:
                refs.append(claim.source_ref)
            refs.extend(extra_refs[:3])
            claim_doc = (
                claim.source_ref.document_id if claim.source_ref else "screenshot"
            )
            findings.append(
                Finding(
                    finding_id=_stable_finding_id(
                        "R3",
                        f"{claim_doc}|{claim_cat}|{normalize_fee_name(claim_text)}",
                    ),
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
    principal_dec = _to_decimal(kfs.principal_amount_inr)
    if principal_dec is not None:
        disclosed_upfront_total = sum(
            (_to_decimal(f.amount_inr) or _ZERO for f in kfs.upfront_fees), _ZERO
        )
        expected_net = principal_dec - disclosed_upfront_total
        r5_issues: list[str] = []
        max_diff = _ZERO
        r5_refs: list[SourceRef] = []

        kfs_net_dec = _to_decimal(kfs.net_disbursed_amount_inr)
        if kfs_net_dec is not None:
            kfs_diff = kfs_net_dec - expected_net
            if abs(kfs_diff) > NET_DISBURSAL_TOLERANCE_INR:
                max_diff = max(max_diff, abs(kfs_diff))
                r5_issues.append(
                    f"KFS net disbursed amount ({_format_inr(kfs_net_dec)}) "
                    f"differs from principal minus disclosed upfront fees "
                    f"({_format_inr(expected_net)}) by {_format_inr(abs(kfs_diff))}."
                )

        stmt_disb_dec = _to_decimal(statement.disbursal_amount_inr)
        if stmt_disb_dec is not None:
            stmt_diff = stmt_disb_dec - expected_net
            if abs(stmt_diff) > NET_DISBURSAL_TOLERANCE_INR:
                max_diff = max(max_diff, abs(stmt_diff))
                r5_issues.append(
                    f"Statement disbursal credit ({_format_inr(stmt_disb_dec)}) "
                    f"differs from principal minus disclosed upfront fees "
                    f"({_format_inr(expected_net)}) by {_format_inr(abs(stmt_diff))}."
                )
                r5_refs.extend(statement.source_refs[:1])

        if r5_issues:
            r5_refs.extend(
                [
                    r
                    for r in kfs.source_refs
                    if r.quote and "net disbursed" in r.quote.lower()
                ][:1]
            )
            findings.append(
                Finding(
                    finding_id=_stable_finding_id(
                        "R5", f"{case_id}|{expected_net}|{max_diff}"
                    ),
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R5",
                    title="Net disbursed amount does not reconcile with principal and disclosed fees",
                    severity=FindingSeverity.HIGH
                    if max_diff >= HIGH_R2_R5_THRESHOLD_INR
                    else FindingSeverity.MEDIUM,
                    consent_status=ConsentStatus.UNKNOWN,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=_to_float(max_diff),
                    summary=" ".join(r5_issues)
                    + f" Expected net disbursed = {_format_inr(principal_dec)} - "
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
            total_r6 = sum(
                (_to_decimal(item[0].debit_inr) or _ZERO for item in flagged_txs), _ZERO
            )
            before_count = sum(
                1 for item in flagged_txs if item[2] == "before_disbursal"
            )
            cooling_count = sum(
                1 for item in flagged_txs if item[2] == "inside_cooling_off"
            )
            details = []
            if before_count:
                details.append(
                    f"{before_count} charge(s) debited before disbursal date ({statement.disbursal_date})"
                )
            if cooling_count:
                details.append(
                    f"{cooling_count} charge(s) debited within the {cooling_days}-day cooling-off "
                    f"period starting {statement.disbursal_date}"
                )
            refs = [
                item[0].source_ref
                for item in flagged_txs
                if item[0].source_ref is not None
            ]
            r6_key = "|".join(_source_key_for_tx(item[0]) for item in flagged_txs)
            findings.append(
                Finding(
                    finding_id=_stable_finding_id("R6", r6_key),
                    case_id=case_id,
                    analysis_version=analysis_version,
                    rule_id="R6",
                    title="Charges debited before disbursal or within cooling-off period",
                    severity=FindingSeverity.MEDIUM,
                    consent_status=ConsentStatus.NOT_FOUND,
                    lifecycle_status=FindingLifecycle.ACTIVE,
                    stale=False,
                    amount_impact_inr=_to_float(total_r6),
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
                finding_id=_stable_finding_id("R7", f"{case_id}|missing_gro"),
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

    # Deterministic ordering: by rule_id, then descending amount, then stable finding_id
    findings.sort(
        key=lambda f: (
            f.rule_id,
            -(_to_decimal(f.amount_impact_inr) or Decimal(-1)),
            f.finding_id,
        )
    )
    return findings


def summarize_findings(findings: list[Finding]) -> dict[str, Any]:
    """Return a concise deterministic summary dict of active findings."""
    active = [
        f
        for f in findings
        if f.lifecycle_status == FindingLifecycle.ACTIVE and not f.stale
    ]
    by_rule: dict[str, int] = {}
    for f in active:
        by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1
    return {
        "total_findings": len(active),
        "by_rule": by_rule,
        "total_undisclosed_charges_inr": compute_total_undisclosed_charges(active),
        "high_severity_count": sum(
            1 for f in active if f.severity == FindingSeverity.HIGH
        ),
    }
