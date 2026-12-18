"""Deterministic complaint drafting & post-generation traceability validator.

Core rules:
- Accepts ONLY explicitly approved, active, non-stale findings.
- Generates template-based Markdown drafts for both ``bank_grievance`` and
  ``rbi_ombudsman`` without relying on an LLM.
- Supports an optional Gemini prose refinement hook when a live key is
  configured, ALWAYS validated by ``validate_draft_traceability``.
- Blocks drafts that contain untraced currency amounts, APR/percentages, dates,
  unapproved finding IDs, claims of filing with RBI, or missing disclaimer.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timezone
import re
from typing import Any
import uuid

from .config import get_config
from .schemas import (
    APR_CONVENTION,
    Analysis,
    Approval,
    Draft,
    DraftMode,
    DraftType,
    EligibilityDecision,
    EligibilityStatus,
    Extraction,
    Finding,
    FindingLifecycle,
    MANDATORY_DISCLAIMER,
    SourceRef,
    utc_now_iso,
)

RBI_CMS_URL = "https://cms.rbi.org.in"

_FINDING_ID_RE = re.compile(r"\bfnd_[A-Za-z0-9_]+\b")
_CURRENCY_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE
)
_PERCENT_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*%")
_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")

_FILED_CLAIM_PATTERNS = (
    re.compile(r"\b(?:has been|have been|was|is)\s+(?:officially\s+)?filed\s+with\s+(?:the\s+)?rbi\b", re.IGNORECASE),
    re.compile(r"\b(?:has been|have been|was|is)\s+(?:officially\s+)?submitted\s+to\s+(?:the\s+)?rbi\b", re.IGNORECASE),
    re.compile(r"\bsuccessfully\s+filed\s+(?:with|on)\s+(?:the\s+)?(?:rbi|cms)\b", re.IGNORECASE),
    re.compile(r"\bwe\s+have\s+filed\s+your\s+complaint\b", re.IGNORECASE),
)

_NUMBER_IN_TEXT_RE = re.compile(r"[0-9][0-9,]*(?:\.[0-9]+)?")


class DraftBlockedError(PermissionError):
    """Raised when drafting is blocked due to missing or invalid approval."""


class DraftTraceabilityError(ValueError):
    """Raised when generated draft fails post-generation traceability validation."""

    def __init__(self, message: str, violations: list[str] | None = None) -> None:
        super().__init__(message)
        self.violations = violations or []


def _format_inr(amount: float) -> str:
    return f"Rs. {amount:,.2f}"


def _parse_numeric(token: str) -> float | None:
    cleaned = token.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _collect_allowed_values(
    *,
    draft_date: str,
    extraction: Extraction,
    analysis: Analysis,
    eligibility: EligibilityDecision,
    approved_findings: list[Finding],
) -> tuple[set[float], set[float], set[str], set[str]]:
    """Collect allowed (amounts, percents, iso_dates, finding_ids) from verified inputs."""
    allowed_amounts: set[float] = {0.0}
    allowed_percents: set[float] = set()
    allowed_dates: set[str] = {draft_date}
    allowed_finding_ids: set[str] = set()

    def _add_amount(val: float | None) -> None:
        if val is not None:
            allowed_amounts.add(round(float(val), 2))
            allowed_amounts.add(round(abs(float(val)), 2))

    def _add_pct(val: float | None) -> None:
        if val is not None:
            allowed_percents.add(round(float(val), 2))
            allowed_percents.add(round(abs(float(val)), 2))

    def _scan_text(text: str | None) -> None:
        if not text:
            return
        for m in _CURRENCY_RE.finditer(text):
            num = _parse_numeric(m.group(1))
            if num is not None:
                _add_amount(num)
        for m in _PERCENT_RE.finditer(text):
            num = _parse_numeric(m.group(1))
            if num is not None:
                _add_pct(num)
        for m in _ISO_DATE_RE.finditer(text):
            allowed_dates.add(m.group(1))
        for m in _NUMBER_IN_TEXT_RE.finditer(text):
            num = _parse_numeric(m.group(0))
            if num is not None and num >= 1.0:
                _add_amount(num)

    # KFS data
    kfs = extraction.kfs
    _add_amount(kfs.principal_amount_inr)
    _add_amount(kfs.net_disbursed_amount_inr)
    _add_amount(kfs.emi_amount_inr)
    _add_pct(kfs.interest_rate_pct)
    _add_pct(kfs.disclosed_apr_pct)
    if kfs.first_emi_date:
        allowed_dates.add(kfs.first_emi_date)
    for fee in (*kfs.upfront_fees, *kfs.recurring_fees):
        _add_amount(fee.amount_inr)
        if fee.source_ref:
            _scan_text(fee.source_ref.quote)
    _add_amount(sum(f.amount_inr for f in kfs.upfront_fees))
    for ref in kfs.source_refs:
        _scan_text(ref.quote)

    # Statement data
    stmt = extraction.statement
    _add_amount(stmt.disbursal_amount_inr)
    for d in (stmt.period_start, stmt.period_end, stmt.disbursal_date):
        if d:
            allowed_dates.add(d)
    for tx in stmt.transactions:
        _add_amount(tx.debit_inr)
        _add_amount(tx.credit_inr)
        _add_amount(tx.balance_inr)
        if tx.tx_date:
            allowed_dates.add(tx.tx_date)
        _scan_text(tx.description)
        if tx.source_ref:
            _scan_text(tx.source_ref.quote)

    # Screenshot claims
    for claim in extraction.screenshot.claims:
        _scan_text(claim.claim_text)
        _scan_text(claim.timestamp_text)

    # Analysis data
    _add_amount(analysis.net_disbursed_inr)
    _add_amount(analysis.total_undisclosed_charges_inr)
    _add_pct(analysis.disclosed_apr_pct)
    _add_pct(analysis.disclosed_apr_effective_pct)
    _add_pct(analysis.disclosed_apr_nominal_pct)
    _add_pct(analysis.apr_effective_pct)
    _add_pct(analysis.apr_nominal_pct)
    if analysis.apr_variance_bps is not None:
        _add_pct(abs(analysis.apr_variance_bps) / 100.0)
    if analysis.apr_effective_pct is not None and (
        analysis.disclosed_apr_effective_pct is not None or analysis.disclosed_apr_pct is not None
    ):
        base = (
            analysis.disclosed_apr_effective_pct
            if analysis.disclosed_apr_effective_pct is not None
            else analysis.disclosed_apr_pct
        )
        if base is not None:
            _add_pct(analysis.apr_effective_pct - base)
    if analysis.analyzed_at and len(analysis.analyzed_at) >= 10:
        allowed_dates.add(analysis.analyzed_at[:10])

    # Eligibility dates & reason
    for key, value in eligibility.relevant_dates.items():
        if isinstance(value, str) and _ISO_DATE_RE.fullmatch(value):
            allowed_dates.add(value)
    _scan_text(eligibility.reason)

    # Approved findings
    approved_total = 0.0
    for f in approved_findings:
        allowed_finding_ids.add(f.finding_id)
        if f.amount_impact_inr is not None:
            _add_amount(f.amount_impact_inr)
            if f.rule_id in {"R1", "R2"}:
                approved_total += f.amount_impact_inr
        _scan_text(f.title)
        _scan_text(f.summary)
        for ref in f.source_refs:
            _scan_text(ref.quote)
    _add_amount(approved_total)

    return allowed_amounts, allowed_percents, allowed_dates, allowed_finding_ids


def validate_draft_traceability(
    body_markdown: str,
    *,
    draft_date: str,
    extraction: Extraction,
    analysis: Analysis,
    eligibility: EligibilityDecision,
    approved_findings: list[Finding],
    disclaimer: str = MANDATORY_DISCLAIMER,
) -> list[str]:
    """Validate that every finding ID, currency figure, percent, and date is traceable.

    Returns a list of violation strings (empty list means valid).
    """
    violations: list[str] = []

    if MANDATORY_DISCLAIMER not in body_markdown or disclaimer != MANDATORY_DISCLAIMER:
        violations.append("Missing mandatory verbatim legal disclaimer in draft body.")

    for pattern in _FILED_CLAIM_PATTERNS:
        if pattern.search(body_markdown):
            violations.append(
                f"Draft appears to claim it has already been filed with RBI: '{pattern.pattern}'."
            )

    allowed_amounts, allowed_percents, allowed_dates, allowed_finding_ids = (
        _collect_allowed_values(
            draft_date=draft_date,
            extraction=extraction,
            analysis=analysis,
            eligibility=eligibility,
            approved_findings=approved_findings,
        )
    )

    for m in _FINDING_ID_RE.finditer(body_markdown):
        fid = m.group(0)
        if fid not in allowed_finding_ids:
            violations.append(f"Unapproved or unknown finding ID referenced: '{fid}'.")

    for m in _CURRENCY_RE.finditer(body_markdown):
        num = _parse_numeric(m.group(1))
        if num is None:
            continue
        rounded = round(num, 2)
        if not any(abs(rounded - allowed) <= 0.01 for allowed in allowed_amounts):
            violations.append(f"Untraced currency figure in draft: '{m.group(0)}'.")

    for m in _PERCENT_RE.finditer(body_markdown):
        num = _parse_numeric(m.group(1))
        if num is None:
            continue
        rounded = round(num, 2)
        if not any(abs(rounded - allowed) <= 0.02 for allowed in allowed_percents):
            violations.append(f"Untraced percentage/APR figure in draft: '{m.group(0)}'.")

    for m in _ISO_DATE_RE.finditer(body_markdown):
        dt_str = m.group(1)
        if dt_str not in allowed_dates:
            violations.append(f"Untraced ISO date in draft: '{dt_str}'.")

    return violations


def _filter_approved_findings(
    *,
    requested_finding_ids: list[str],
    all_findings: list[Finding],
    approval: Approval | None,
    analysis: Analysis,
) -> list[Finding]:
    """Strictly verify explicit non-stale approval and return approved findings."""
    if approval is None:
        raise DraftBlockedError(
            "Explicit borrower approval is required before generating any draft."
        )
    if approval.stale:
        raise DraftBlockedError(
            "The recorded approval is stale because extraction or analysis was updated. "
            "Please re-approve the current findings."
        )
    if not approval.confirmed_accuracy:
        raise DraftBlockedError("Approval must confirm accuracy of reviewed findings.")
    if approval.analysis_version != analysis.analysis_version:
        raise DraftBlockedError(
            "Approval analysis_version does not match the active analysis version."
        )
    if not approval.approved_finding_ids:
        raise DraftBlockedError(
            "At least one finding must be explicitly approved before drafting."
        )
    if not requested_finding_ids:
        raise DraftBlockedError("Draft request must specify at least one approved finding ID.")

    approved_set = set(approval.approved_finding_ids)
    by_id = {f.finding_id: f for f in all_findings}

    selected: list[Finding] = []
    for fid in requested_finding_ids:
        if fid not in approved_set:
            raise DraftBlockedError(
                f"Finding '{fid}' has not been explicitly approved by the borrower."
            )
        f = by_id.get(fid)
        if f is None:
            raise DraftBlockedError(f"Finding '{fid}' does not exist on this case.")
        if f.stale or f.lifecycle_status != FindingLifecycle.ACTIVE:
            raise DraftBlockedError(f"Finding '{fid}' is stale or superseded.")
        if f.analysis_version != analysis.analysis_version:
            raise DraftBlockedError(
                f"Finding '{fid}' belongs to an older analysis version."
            )
        if not f.approved:
            raise DraftBlockedError(f"Finding '{fid}' is not marked approved.")
        selected.append(f)

    return selected


def _dedupe_refs(findings: list[Finding]) -> list[SourceRef]:
    seen: set[tuple[str, int | None, str | None]] = set()
    result: list[SourceRef] = []
    for f in findings:
        for ref in f.source_refs:
            key = (ref.document_id, ref.page, ref.quote)
            if key not in seen:
                seen.add(key)
                result.append(ref)
    return result


def _eligibility_banner(eligibility: EligibilityDecision) -> str:
    if eligibility.draft_mode == DraftMode.READY_TO_FILE and eligibility.eligibility_status == EligibilityStatus.ELIGIBLE:
        deadline = eligibility.relevant_dates.get("filing_deadline_date") or "[TO BE VERIFIED]"
        return (
            f"> **READY-TO-FILE DRAFT (Eligibility: {eligibility.eligibility_status.value} — "
            "BASED ON BORROWER-ENTERED TIMELINE; VERIFY BEFORE SUBMISSION)**\n"
            f"> Appears eligible for manual submission at {RBI_CMS_URL} on or before {deadline}. "
            "True-To-Cost does NOT file complaints with the RBI Ombudsman on your behalf. "
            "Final maintainability and outcome are determined solely by the RBI Ombudsman."
        )
    return (
        f"> **PRELIMINARY DRAFT — DO NOT FILE YET (Eligibility: {eligibility.eligibility_status.value})**\n"
        f"> Reason: {eligibility.reason}\n"
        "> True-To-Cost does NOT file complaints with the RBI Ombudsman on your behalf."
    )


def _format_apr_summary_lines(analysis: Analysis) -> list[str]:
    lines: list[str] = []
    if analysis.apr_effective_pct is not None:
        lines.append(f"- Calculated Effective APR (primary, RBI-compliant): **{analysis.apr_effective_pct:.2f}%**")
    if analysis.disclosed_apr_effective_pct is not None:
        lines.append(f"- KFS-basis Effective APR: **{analysis.disclosed_apr_effective_pct:.2f}%**")
    elif analysis.disclosed_apr_pct is not None:
        lines.append(f"- Disclosed APR (per KFS): **{analysis.disclosed_apr_pct:.2f}%**")
    if analysis.apr_nominal_pct is not None:
        lines.append(
            f"- Calculated APR (nominal, 12 x r_m — comparison only): {analysis.apr_nominal_pct:.2f}%"
        )
    lines.append(f"- Calculation Convention: `{APR_CONVENTION}`")
    return lines


def _build_bank_grievance_markdown(
    *,
    draft_date: str,
    borrower_name: str,
    lender_name: str,
    masked_account_id: str,
    grievance_officer: str,
    extraction: Extraction,
    analysis: Analysis,
    approved_findings: list[Finding],
    tone: str,
) -> tuple[str, str]:
    approved_total = sum(
        f.amount_impact_inr for f in approved_findings if f.rule_id in {"R1", "R2"} and f.amount_impact_inr is not None
    )
    subject = (
        f"Written Grievance — Request for Reconciliation of Loan Charges & APR "
        f"(Account {masked_account_id})"
    )

    lines: list[str] = [
        f"# First-Level Grievance Letter ({lender_name})",
        "",
        f"**Date:** {draft_date}",
        f"**To:** {grievance_officer}",
        f"**Regulated Entity:** {lender_name}",
        f"**Loan Account Reference:** {masked_account_id}",
        f"**Subject:** {subject}",
        "",
        "Dear Grievance Redressal Officer,",
        "",
        (
            f"I am writing as the borrower for loan account **{masked_account_id}** to request "
            "a formal written reconciliation of certain charges and cost disclosures observed "
            "in my uploaded loan records (Key Facts Statement, bank statement, and supporting "
            "screenshots). Please treat this as a formal written grievance and share a complaint "
            "ticket/reference number."
        ),
        "",
        "## Factual Cost Summary",
        "",
    ]

    if extraction.kfs.principal_amount_inr is not None:
        lines.append(f"- Sanctioned Principal: {_format_inr(extraction.kfs.principal_amount_inr)}")
    if analysis.net_disbursed_inr is not None:
        lines.append(f"- Net Disbursed Amount (effective proceeds): {_format_inr(analysis.net_disbursed_inr)}")
    if approved_total > 0:
        lines.append(f"- Total Approved Disputed/Undisclosed Charges: **{_format_inr(approved_total)}**")
    lines.extend(_format_apr_summary_lines(analysis))
    lines.extend(["", "## Borrower-Approved Discrepancies for Review", ""])

    for idx, f in enumerate(approved_findings, start=1):
        impact_str = f" | Amount: {_format_inr(f.amount_impact_inr)}" if f.amount_impact_inr is not None else ""
        lines.append(f"{idx}. **{f.finding_id} — {f.title}** (Consent Status: `{f.consent_status.value}`{impact_str})")
        lines.append(f"   {f.summary}")
        if f.source_refs:
            ref = f.source_refs[0]
            page_info = f", page {ref.page}" if ref.page else ""
            quote_info = f' — "{ref.quote}"' if ref.quote else ""
            lines.append(f"   *Source:* `{ref.doc_type.value}` (`{ref.document_id}`{page_info}){quote_info}")
        lines.append("")

    lines.extend(
        [
            "## Specific Requests",
            "",
            "1. Please provide an itemised written reconciliation and documentary basis (including any consent records) for each item listed above.",
            "2. Where charges were not disclosed in the Key Facts Statement, please review them for appropriate refund or adjustment.",
            "3. Please issue a revised Key Facts Statement reflecting accurate upfront fees and effective APR, if applicable.",
            "4. Please provide a written response with a grievance reference number within your published redressal timeline.",
            "",
            "## Supporting Enclosures",
            "",
            "- Copy of Key Facts Statement (KFS)",
            "- Masked bank statement excerpt highlighting referenced debits",
            "- Supporting offer/app screenshot (if applicable)",
            "",
            "Sincerely,",
            f"**{borrower_name}**",
            "[BORROWER EMAIL / PHONE — TO BE FILLED BY BORROWER]",
            "",
            "---",
            f"*{MANDATORY_DISCLAIMER}*",
        ]
    )
    return subject, "\n".join(lines)


def _build_rbi_ombudsman_markdown(
    *,
    draft_date: str,
    borrower_name: str,
    lender_name: str,
    masked_account_id: str,
    extraction: Extraction,
    analysis: Analysis,
    eligibility: EligibilityDecision,
    approved_findings: list[Finding],
    tone: str,
) -> tuple[str, str]:
    approved_total = sum(
        f.amount_impact_inr for f in approved_findings if f.rule_id in {"R1", "R2"} and f.amount_impact_inr is not None
    )
    subject = (
        f"Draft Complaint Preparation under RB-IOS, 2026 — {lender_name} "
        f"(Account {masked_account_id})"
    )

    banner = _eligibility_banner(eligibility)
    dates = eligibility.relevant_dates
    lines: list[str] = [
        banner,
        "",
        "# RBI Ombudsman Complaint Preparation Draft (RB-IOS, 2026)",
        "",
        f"**Draft Date:** {draft_date}",
        f"**Eligibility Status (Deterministic):** `{eligibility.eligibility_status.value}`",
        f"**Draft Mode:** `{eligibility.draft_mode.value}`",
        f"**Rule Applied:** `{eligibility.rule_applied}`",
        f"**Manual Filing Portal (Borrower Action Required):** {RBI_CMS_URL}",
        "",
        "## Regulated Entity & Complaint Details",
        "",
        f"- **Complainant:** {borrower_name}",
        f"- **Regulated Entity (RE):** {lender_name}",
        f"- **Masked Loan Account ID:** {masked_account_id}",
        f"- **Initial RE Grievance Date:** {dates.get('initial_grievance_date') or '[TO BE FILLED BY BORROWER]'}",
        f"- **Applicable Waiting Period (days):** {dates.get('applicable_wait_days')}",
        f"- **Wait Expiry Date:** {dates.get('wait_expiry_date') or '[PENDING]'}",
        f"- **Last RE Communication Date:** {dates.get('re_last_communication_date') or '[NONE / PENDING]'}",
        f"- **90-Day Filing Deadline:** {dates.get('filing_deadline_date') or '[PENDING]'}",
        "",
        "## Factual Cost Summary",
        "",
    ]

    if extraction.kfs.principal_amount_inr is not None:
        lines.append(f"- Sanctioned Principal: {_format_inr(extraction.kfs.principal_amount_inr)}")
    if analysis.net_disbursed_inr is not None:
        lines.append(f"- Net Disbursed Amount (effective proceeds): {_format_inr(analysis.net_disbursed_inr)}")
    if approved_total > 0:
        lines.append(f"- Total Approved Disputed/Undisclosed Charges: **{_format_inr(approved_total)}**")
    lines.extend(_format_apr_summary_lines(analysis))
    lines.extend(["", "## Summary of Borrower-Approved Discrepancies", ""])

    for idx, f in enumerate(approved_findings, start=1):
        impact_str = f" | Amount: {_format_inr(f.amount_impact_inr)}" if f.amount_impact_inr is not None else ""
        lines.append(f"{idx}. **{f.finding_id} — {f.title}** (Consent Status: `{f.consent_status.value}`{impact_str})")
        lines.append(f"   {f.summary}")
        if f.source_refs:
            ref = f.source_refs[0]
            page_info = f", page {ref.page}" if ref.page else ""
            quote_info = f' — "{ref.quote}"' if ref.quote else ""
            lines.append(f"   *Source:* `{ref.doc_type.value}` (`{ref.document_id}`{page_info}){quote_info}")
        lines.append("")

    lines.extend(
        [
            "## Relief Sought (For Borrower Review)",
            "",
            "1. Review and written reconciliation of the approved fee and APR discrepancies listed above.",
            "2. Appropriate refund/adjustment of any charges found unsupported by disclosure or explicit consent, if upheld by the Ombudsman.",
            "3. Revised Key Facts Statement reflecting accurate effective APR, if applicable.",
            "",
            "## Enclosures Checklist",
            "",
            "- Copy of Key Facts Statement (KFS)",
            "- Masked bank statement excerpt",
            "- Copy of initial written complaint lodged with the Regulated Entity",
            "- Copy of Regulated Entity reply (if any)",
            "- Supporting offer/app screenshot (if applicable)",
            "",
            "---",
            "**Note:** This draft is strictly for borrower review, editing, and manual submission. True-To-Cost never files complaints automatically.",
            "",
            f"*{MANDATORY_DISCLAIMER}*",
        ]
    )
    return subject, "\n".join(lines)


def generate_draft(
    *,
    case_id: str,
    draft_type: DraftType,
    finding_ids: list[str],
    extraction: Extraction,
    analysis: Analysis,
    all_findings: list[Finding],
    approval: Approval | None,
    eligibility: EligibilityDecision | None = None,
    tone: str = "formal_borrower",
    draft_date: str | date | None = None,
    gemini_refiner: Callable[[str, dict[str, Any]], str] | None = None,
) -> Draft:
    """Generate a traceable, approval-gated complaint draft.

    Raises:
        DraftBlockedError: If approval is missing, stale, or does not cover
            every requested finding ID.
        DraftTraceabilityError: If post-generation traceability validation fails.
    """
    approved_findings = _filter_approved_findings(
        requested_finding_ids=finding_ids,
        all_findings=all_findings,
        approval=approval,
        analysis=analysis,
    )
    assert approval is not None  # narrowed by _filter_approved_findings

    effective_eligibility = eligibility or analysis.eligibility
    if isinstance(draft_date, date):
        draft_date_str = draft_date.isoformat()
    elif isinstance(draft_date, str) and draft_date.strip():
        draft_date_str = draft_date.strip()
    else:
        draft_date_str = datetime.now(timezone.utc).date().isoformat()

    borrower_name = (
        approval.borrower_name
        or extraction.kfs.borrower_name
        or "[BORROWER NAME — TO BE FILLED BY BORROWER]"
    )
    lender_name = extraction.kfs.lender_name or "[LENDER NAME — TO BE FILLED BY BORROWER]"
    masked_account_id = (
        extraction.kfs.loan_account_masked
        or extraction.statement.account_id_masked
        or "[MASKED ACCOUNT ID]"
    )
    grievance_officer = (
        extraction.kfs.grievance_officer
        or "[GRIEVANCE REDRESSAL OFFICER DETAILS — TO BE FILLED BY BORROWER]"
    )

    if draft_type == DraftType.bank_grievance:
        subject, body_markdown = _build_bank_grievance_markdown(
            draft_date=draft_date_str,
            borrower_name=borrower_name,
            lender_name=lender_name,
            masked_account_id=masked_account_id,
            grievance_officer=grievance_officer,
            extraction=extraction,
            analysis=analysis,
            approved_findings=approved_findings,
            tone=tone,
        )
    else:
        subject, body_markdown = _build_rbi_ombudsman_markdown(
            draft_date=draft_date_str,
            borrower_name=borrower_name,
            lender_name=lender_name,
            masked_account_id=masked_account_id,
            extraction=extraction,
            analysis=analysis,
            eligibility=effective_eligibility,
            approved_findings=approved_findings,
            tone=tone,
        )

    # Optional Gemini prose refinement hook (only when explicitly passed and live key configured)
    if gemini_refiner is not None and get_config().gemini_configured:
        context_payload = {
            "case_id": case_id,
            "draft_type": draft_type.value,
            "draft_date": draft_date_str,
            "eligibility_status": effective_eligibility.eligibility_status.value,
            "draft_mode": effective_eligibility.draft_mode.value,
            "approved_finding_ids": [f.finding_id for f in approved_findings],
            "tone": tone,
        }
        refined = gemini_refiner(body_markdown, context_payload)
        if refined and isinstance(refined, str):
            body_markdown = refined

    violations = validate_draft_traceability(
        body_markdown,
        draft_date=draft_date_str,
        extraction=extraction,
        analysis=analysis,
        eligibility=effective_eligibility,
        approved_findings=approved_findings,
        disclaimer=MANDATORY_DISCLAIMER,
    )
    if violations:
        raise DraftTraceabilityError(
            "Draft blocked by post-generation traceability validator: "
            + "; ".join(violations),
            violations=violations,
        )

    return Draft(
        draft_id=f"drf_{uuid.uuid4().hex[:12]}",
        draft_type=draft_type,
        analysis_version=analysis.analysis_version,
        eligibility_status=effective_eligibility.eligibility_status,
        draft_mode=effective_eligibility.draft_mode,
        subject=subject,
        body_markdown=body_markdown,
        approved_finding_ids=[f.finding_id for f in approved_findings],
        evidence_refs=_dedupe_refs(approved_findings),
        approval_id=approval.approval_id,
        disclaimer=MANDATORY_DISCLAIMER,
        created_at=utc_now_iso(),
    )
