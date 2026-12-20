"""Deterministic cached-extraction fallback loader for demo mode (ADR-008).

CRITICAL HONESTY RULES:
- Loads `data/synthetic/golden.json` ONLY when demo fallback is explicitly active.
- Always marks output with `mode=ExecutionMode.demo_fallback`, `is_live_gemini=False`,
  `fallback_used=True`, and `data_source="synthetic_demo"`.
- NEVER fabricates a live Gemini `ToolCallTrace`.
- Callers MUST still execute the REAL deterministic Python APR & rules engines.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import AppConfig, get_config
from ..schemas import (
    KFS,
    DocumentType,
    ExecutionMode,
    Extraction,
    FeeItem,
    MarketingClaim,
    Screenshot,
    SourceRef,
    Statement,
    StatementTransaction,
)


@dataclass(frozen=True)
class FallbackExtractionResult:
    """Result envelope returned by cached-extraction demo fallback."""

    extraction: Extraction
    mode: ExecutionMode = ExecutionMode.demo_fallback
    is_live_gemini: bool = False
    fallback_used: bool = True
    fallback_reason: str = "demo_fallback"
    data_source: str = "synthetic_demo"
    badge: str = "DEMO FALLBACK — Cached Synthetic Extraction (No Live Gemini Call)"
    warnings: list[str] = field(default_factory=list)


def _format_officer(officer: Any) -> str | None:
    if isinstance(officer, str):
        return officer
    if isinstance(officer, dict):
        parts = [
            str(officer.get("name") or "").strip(),
            str(officer.get("email") or "").strip(),
            str(officer.get("phone") or "").strip(),
        ]
        joined = " | ".join(p for p in parts if p)
        return joined or None
    return None


def _mask_loan_ref(value: str | None) -> str | None:
    if not value:
        return None
    if "XXXX" in value or len(value) <= 4:
        return value
    return f"XXXX-{value[-4:]}"


def _build_source_ref(
    raw: dict[str, Any] | None, doc_type: DocumentType, fallback_doc_id: str
) -> SourceRef | None:
    if not isinstance(raw, dict):
        return None
    doc_id = str(raw.get("doc_id") or raw.get("document_id") or fallback_doc_id)
    page = raw.get("page")
    if not isinstance(page, int) or isinstance(page, bool) or page < 1:
        page = None
    quote = raw.get("quote")
    if isinstance(quote, str):
        quote = quote[:500]
    else:
        quote = None
    bbox = raw.get("bbox")
    if isinstance(bbox, list) and len(bbox) == 4:
        try:
            floats = [float(x) for x in bbox]
            if all(0.0 <= x <= 1.0 for x in floats):
                bbox = floats
            else:
                bbox = None
        except (TypeError, ValueError):
            bbox = None
    else:
        bbox = None
    confidence = raw.get("confidence")
    if (
        isinstance(confidence, (int, float))
        and not isinstance(confidence, bool)
        and 0.0 <= float(confidence) <= 1.0
    ):
        confidence = float(confidence)
    else:
        confidence = None
    return SourceRef(
        document_id=doc_id,
        doc_type=doc_type,
        page=page,
        quote=quote,
        bbox=bbox,
        confidence=confidence,
    )


def _map_golden_to_extraction(
    golden: dict[str, Any], *, fallback_reason: str
) -> Extraction:
    extracted = golden.get("extracted", {})
    raw_kfs = extracted.get("kfs", {})
    raw_stmt = extracted.get("statement", {})
    raw_shot = extracted.get("screenshot", {})

    # KFS
    kfs_refs: list[SourceRef] = []
    for ref in raw_kfs.get("source_refs", []):
        mapped = _build_source_ref(ref, DocumentType.kfs, "doc-kfs")
        if mapped:
            kfs_refs.append(mapped)

    upfront_fees: list[FeeItem] = []
    proc_fee = raw_kfs.get("disclosed_processing_fee_inr")
    if isinstance(proc_fee, (int, float)) and proc_fee > 0:
        upfront_fees.append(
            FeeItem(
                label="Processing Fee (incl. GST)",
                amount_inr=float(proc_fee),
                payable_to="lender",
                timing="upfront",
                source_ref=kfs_refs[2] if len(kfs_refs) > 2 else None,
            )
        )
    doc_fee = raw_kfs.get("disclosed_documentation_fee_inr")
    if isinstance(doc_fee, (int, float)) and doc_fee > 0:
        upfront_fees.append(
            FeeItem(
                label="Documentation Fee",
                amount_inr=float(doc_fee),
                payable_to="lender",
                timing="upfront",
            )
        )
    other_fee = raw_kfs.get("disclosed_other_upfront_fees_inr")
    if isinstance(other_fee, (int, float)) and other_fee > 0:
        upfront_fees.append(
            FeeItem(
                label="Other Upfront Fees",
                amount_inr=float(other_fee),
                payable_to="unknown",
                timing="upfront",
            )
        )

    kfs = KFS(
        lender_name=raw_kfs.get("lender_name"),
        borrower_name=raw_kfs.get("borrower_name"),
        loan_account_masked=_mask_loan_ref(raw_kfs.get("loan_account_no")),
        principal_amount_inr=raw_kfs.get("principal_amount_inr")
        or raw_kfs.get("principal_inr"),
        net_disbursed_amount_inr=raw_kfs.get("net_disbursed_kfs_inr"),
        tenure_months=raw_kfs.get("tenure_months"),
        interest_rate_pct=raw_kfs.get("interest_rate_annual_pct"),
        interest_type=raw_kfs.get("interest_rate_type"),
        disclosed_apr_pct=raw_kfs.get("disclosed_apr_pct"),
        emi_amount_inr=raw_kfs.get("emi_inr"),
        first_emi_date=raw_kfs.get("first_emi_date"),
        upfront_fees=upfront_fees,
        recurring_fees=[],
        cooling_off_days=raw_kfs.get("cooling_off_days"),
        grievance_officer=_format_officer(raw_kfs.get("grievance_officer")),
        nodal_officer=_format_officer(raw_kfs.get("nodal_officer")),
        source_refs=kfs_refs,
    )

    # Statement
    transactions: list[StatementTransaction] = []
    stmt_refs: list[SourceRef] = []

    disb_date = raw_stmt.get("disbursal_date")
    disb_amt = raw_stmt.get("disbursal_amount_inr")
    if disb_date and isinstance(disb_amt, (int, float)) and disb_amt > 0:
        transactions.append(
            StatementTransaction(
                tx_date=str(disb_date),
                description=f"LOAN DISBURSAL / REF {raw_stmt.get('disbursal_ref') or 'DISB'}",
                debit_inr=0.0,
                credit_inr=float(disb_amt),
                category="disbursal",
                is_suspicious_charge=False,
            )
        )

    for debit in raw_stmt.get("undisclosed_debits", []):
        ref = _build_source_ref(
            debit.get("source_ref"), DocumentType.statement, "doc-statement"
        )
        if ref:
            stmt_refs.append(ref)
        transactions.append(
            StatementTransaction(
                tx_date=str(debit.get("date") or ""),
                description=str(
                    debit.get("description") or debit.get("label") or "Charge"
                ),
                debit_inr=float(debit.get("amount_inr") or 0.0),
                credit_inr=0.0,
                category="undisclosed_charge"
                if not debit.get("kfs_disclosed", False)
                else "disclosed_fee",
                is_suspicious_charge=not bool(debit.get("kfs_disclosed", False)),
                source_ref=ref,
            )
        )

    statement = Statement(
        bank_name=raw_stmt.get("bank_name"),
        account_id_masked=raw_stmt.get("masked_account_id"),
        period_start=raw_stmt.get("period_start"),
        period_end=raw_stmt.get("period_end"),
        disbursal_date=disb_date,
        disbursal_amount_inr=disb_amt,
        transactions=transactions,
        source_refs=stmt_refs,
    )

    # Screenshot
    claims: list[MarketingClaim] = []
    shot_refs: list[SourceRef] = []
    for item in raw_shot.get("marketing_claims", []):
        ref = _build_source_ref(
            item.get("source_ref"), DocumentType.screenshot, "doc-screenshot"
        )
        if ref:
            shot_refs.append(ref)
        claims.append(
            MarketingClaim(
                claim_text=str(item.get("quote") or ""),
                claim_category="zero_hidden_charges"
                if "hidden" in str(item.get("quote") or "").lower()
                else "other",
                timestamp_text=raw_shot.get("captured_date"),
                source_ref=ref,
            )
        )

    screenshot = Screenshot(
        app_or_platform=raw_shot.get("app_name"),
        claims=claims,
        source_refs=shot_refs,
    )

    warnings = [
        f"DEMO FALLBACK ({fallback_reason}): Loaded cached synthetic extraction from golden.json. No live Gemini call was made."
    ]
    return Extraction(
        extraction_version=1,
        kfs=kfs,
        statement=statement,
        screenshot=screenshot,
        user_confirmed=False,
        modified_fields=[],
        warnings=warnings,
    )


def load_demo_fallback_extraction(
    *,
    config: AppConfig | None = None,
    golden_path: Path | None = None,
    fallback_reason: str = "demo_fallback",
) -> FallbackExtractionResult:
    """Load synthetic cached extraction from ``data/synthetic/golden.json``.

    Never fabricates a live Gemini call or ToolCallTrace.
    """
    cfg = config or get_config()
    path = golden_path or (cfg.resolve_synthetic_data_dir() / "golden.json")
    if not path.is_file():
        raise FileNotFoundError(f"Synthetic golden fixture not found at: {path}")

    with path.open("r", encoding="utf-8") as handle:
        golden: dict[str, Any] = json.load(handle)

    extraction = _map_golden_to_extraction(golden, fallback_reason=fallback_reason)
    return FallbackExtractionResult(
        extraction=extraction,
        mode=ExecutionMode.demo_fallback,
        is_live_gemini=False,
        fallback_used=True,
        fallback_reason=fallback_reason,
        data_source="synthetic_demo",
        warnings=list(extraction.warnings),
    )
