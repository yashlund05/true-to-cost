"""Generate additional synthetic loan verification cases (Case B, C, D).

Uses the deterministic Python APR engine (backend.app.engine.apr) to compute
all authoritative APR and cash-flow values—never hardcoding financial outputs.
Does NOT touch frozen Case A files in data/synthetic/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.engine.apr import calculate_disclosed_fee_apr  # noqa: E402

OUTPUT_ROOT = REPO_ROOT / "data" / "synthetic" / "cases"


CASES: list[dict[str, Any]] = [
    {
        "case_key": "case_b_clean",
        "title": "Case B — Transparent Personal Loan (Clean Control)",
        "lender_name": "Sahyadri FinCorp Ltd.",
        "lender_short": "Sahyadri FinCorp",
        "rbi_reg": "N-13.02199 (Synthetic)",
        "borrower_name": "Priya Nair",
        "loan_account": "SFC-PL-2026-44108",
        "bank_name": "Konkan Urban Co-operative Bank",
        "bank_account_masked": "XXXX-XXXX-3109",
        "sanctioned_principal_inr": 300000.0,
        "disclosed_processing_fee_inr": 3000.0,
        "stated_interest_rate_pct": 12.00,
        "tenure_months": 24,
        "emi_inr": 14122.0,
        "disbursal_date": "2026-10-05",
        "first_emi_date": "2026-11-05",
        "undisclosed_debits": [],
        "screenshot_headline": "Sahyadri Instant Personal Loan",
        "screenshot_badge": "100% Transparent · All Fees Disclosed",
        "screenshot_rate_claim": "12.00% p.a. reducing · Processing Fee ₹3,000",
        "screenshot_preticked": False,
        "grievance_status": "No discrepancy detected — clean loan.",
    },
    {
        "case_key": "case_c_digital_micro",
        "title": "Case C — High-Fee Digital App Micro-Loan",
        "lender_name": "ZestCredit Digital NBFC Pvt. Ltd.",
        "lender_short": "ZestCredit",
        "rbi_reg": "N-14.03582 (Synthetic)",
        "borrower_name": "Rohan Kulkarni",
        "loan_account": "ZC-DIGI-2026-88214",
        "bank_name": "Deccan Metro Bank",
        "bank_account_masked": "XXXX-XXXX-7742",
        "sanctioned_principal_inr": 50000.0,
        "disclosed_processing_fee_inr": 1000.0,
        "stated_interest_rate_pct": 18.00,
        "tenure_months": 12,
        "emi_inr": 4584.0,
        "disbursal_date": "2026-09-10",
        "first_emi_date": "2026-10-10",
        "undisclosed_debits": [
            {
                "date": "2026-09-10",
                "narration": "ZESTCREDIT TECH PLATFORM FEE",
                "amount_inr": 2400.0,
                "category": "undisclosed_platform_fee",
            },
            {
                "date": "2026-09-10",
                "narration": "CREDIT SHIELD INSURANCE PREMIUM",
                "amount_inr": 1850.0,
                "category": "undisclosed_insurance",
            },
            {
                "date": "2026-09-10",
                "narration": "DOC VERIFICATION & E-MANDATE FEE",
                "amount_inr": 750.0,
                "category": "undisclosed_admin_fee",
            },
        ],
        "screenshot_headline": "ZestCredit Express Cash",
        "screenshot_badge": "Zero Hidden Charges · Instant 2-Min Credit",
        "screenshot_rate_claim": "Only 1.5% / month! Processing Fee: ₹1,000",
        "screenshot_preticked": True,
        "grievance_status": "Bank grievance raised 2026-10-20 (>30 days) — RB-IOS 2026 Eligible",
    },
    {
        "case_key": "case_d_bundled_insurance",
        "title": "Case D — Consumer Finance Loan with Bundled Insurance",
        "lender_name": "NavBharat Auto & Consumer Finance Ltd.",
        "lender_short": "NavBharat Finance",
        "rbi_reg": "N-15.01904 (Synthetic)",
        "borrower_name": "Ananya Deshmukh",
        "loan_account": "NBA-CF-2026-19305",
        "bank_name": "Sahyadri National Bank",
        "bank_account_masked": "XXXX-XXXX-5521",
        "sanctioned_principal_inr": 150000.0,
        "disclosed_processing_fee_inr": 2250.0,
        "stated_interest_rate_pct": 14.50,
        "tenure_months": 18,
        "emi_inr": 9317.0,
        "disbursal_date": "2026-11-01",
        "first_emi_date": "2026-12-01",
        "undisclosed_debits": [
            {
                "date": "2026-11-01",
                "narration": "NAVBHARAT GROUP CREDIT LIFE RIDER",
                "amount_inr": 6400.0,
                "category": "unconsented_bundled_insurance",
            },
            {
                "date": "2026-11-01",
                "narration": "STAMP DUTY & CERSAI ADMIN SURCHARGE",
                "amount_inr": 1350.0,
                "category": "undisclosed_surcharge",
            },
        ],
        "screenshot_headline": "NavBharat Easy Consumer Loan",
        "screenshot_badge": "Approved in 60s · Low EMI Guarantee",
        "screenshot_rate_claim": "14.50% p.a. · EMI ₹9,317/mo · Processing ₹2,250",
        "screenshot_preticked": True,
        "grievance_status": "Pending bank complaint — Preliminary draft mode",
    },
]


def _fmt_inr(value: float) -> str:
    return f"INR {value:,.2f}"


def _build_kfs_pdf(path: Path, case: dict[str, Any], disclosed_apr_eff: float) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("<b>KEY FACTS STATEMENT (SYNTHETIC — FOR DEMO)</b>", styles["Title"]),
        Paragraph(
            f"Lender: {case['lender_name']} | RBI Reg: {case['rbi_reg']}",
            styles["Normal"],
        ),
        Paragraph(
            f"Borrower: {case['borrower_name']} | Loan Account: {case['loan_account']}",
            styles["Normal"],
        ),
        Spacer(1, 8 * mm),
    ]

    disclosed_net = case["sanctioned_principal_inr"] - case["disclosed_processing_fee_inr"]
    rows = [
        ["Sr.", "Parameter", "Disclosed Value"],
        ["1", "Loan Amount Sanctioned", _fmt_inr(case["sanctioned_principal_inr"])],
        ["2", "Stated Rate of Interest (Reducing)", f"{case['stated_interest_rate_pct']:.2f}% p.a."],
        ["3", "Tenure", f"{case['tenure_months']} months"],
        ["4", "Equated Monthly Instalment (EMI)", _fmt_inr(case["emi_inr"])],
        ["5", "Disclosed Processing Fee", _fmt_inr(case["disclosed_processing_fee_inr"])],
        ["6", "Net Disbursed Amount (Disclosed)", _fmt_inr(disclosed_net)],
        ["7", "Disclosed Effective APR (RBI Method)", f"{disclosed_apr_eff:.2f}% p.a."],
        ["8", "Other Upfront Charges Disclosed", "INR 0.00 (None)"],
        ["9", "Disbursal Date", case["disbursal_date"]],
        ["10", "First EMI Date", case["first_emi_date"]],
    ]

    table = Table(rows, colWidths=[15 * mm, 85 * mm, 65 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 10 * mm))
    story.append(
        Paragraph(
            "<i>Note: 100% synthetic Key Facts Statement generated for True-To-Cost testing.</i>",
            styles["Normal"],
        )
    )
    doc.build(story)


def _build_statement_pdf(path: Path, case: dict[str, Any]) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("<b>BANK ACCOUNT STATEMENT (SYNTHETIC — FOR DEMO)</b>", styles["Title"]),
        Paragraph(
            f"Bank: {case['bank_name']} | Account: {case['bank_account_masked']}",
            styles["Normal"],
        ),
        Paragraph(f"Account Holder: {case['borrower_name']}", styles["Normal"]),
        Spacer(1, 8 * mm),
    ]

    disclosed_net = case["sanctioned_principal_inr"] - case["disclosed_processing_fee_inr"]
    balance = 18500.0 + disclosed_net

    rows = [
        ["Date", "Narration", "Debit", "Credit", "Balance"],
        ["2026-09-01", "OPENING BALANCE", "-", "-", _fmt_inr(18500.0)],
        [
            case["disbursal_date"],
            f"NEFT CR {case['lender_short'].upper()} LOAN DISBURSAL",
            "-",
            _fmt_inr(disclosed_net),
            _fmt_inr(balance),
        ],
    ]

    for debit in case["undisclosed_debits"]:
        balance -= debit["amount_inr"]
        rows.append(
            [
                debit["date"],
                debit["narration"],
                _fmt_inr(debit["amount_inr"]),
                "-",
                _fmt_inr(balance),
            ]
        )

    # Add 2 sample EMI debits and 1 unrelated noise transaction
    balance -= 1240.0
    rows.append(
        [
            case["disbursal_date"],
            "UPI/GROCERY MART/TXN9182",
            _fmt_inr(1240.0),
            "-",
            _fmt_inr(balance),
        ]
    )
    balance -= case["emi_inr"]
    rows.append(
        [
            case["first_emi_date"],
            f"NACH DR {case['lender_short'].upper()} EMI-01",
            _fmt_inr(case["emi_inr"]),
            "-",
            _fmt_inr(balance),
        ]
    )

    table = Table(rows, colWidths=[24 * mm, 66 * mm, 26 * mm, 26 * mm, 28 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 10 * mm))
    story.append(
        Paragraph(
            "<i>Note: 100% synthetic bank statement generated for True-To-Cost testing.</i>",
            styles["Normal"],
        )
    )
    doc.build(story)


def _build_screenshot_png(path: Path, case: dict[str, Any]) -> None:
    w, h = 900, 1600
    img = Image.new("RGB", (w, h), "#F7F8FA")
    draw = ImageDraw.Draw(img)
    font_lg = ImageFont.load_default()

    # Header bar
    draw.rectangle([0, 0, w, 220], fill="#0B172A")
    draw.text((50, 60), "SYNTHETIC LOAN APP CHECKOUT", fill="#C89B3C", font=font_lg)
    draw.text((50, 110), case["screenshot_headline"], fill="#FFFFFF", font=font_lg)

    # Card
    draw.rounded_rectangle([40, 260, w - 40, 960], radius=24, fill="#FFFFFF", outline="#CBD5E1", width=3)
    draw.text((80, 310), case["lender_name"], fill="#0B172A", font=font_lg)
    draw.text((80, 370), f"Sanctioned Amount: INR {case['sanctioned_principal_inr']:,.0f}", fill="#0B172A", font=font_lg)
    draw.text((80, 430), f"Monthly EMI: INR {case['emi_inr']:,.0f} x {case['tenure_months']} months", fill="#0B172A", font=font_lg)
    draw.text((80, 490), case["screenshot_rate_claim"], fill="#B45309", font=font_lg)
    draw.text((80, 560), case["screenshot_badge"], fill="#0F766E", font=font_lg)

    checkbox_text = (
        "[X] I agree to T&C and partner add-on charges (PRE-TICKED)"
        if case["screenshot_preticked"]
        else "[ ] Optional add-ons unchecked by default"
    )
    draw.text((80, 660), checkbox_text, fill="#B91C1C" if case["screenshot_preticked"] else "#0F766E", font=font_lg)

    # CTA button
    draw.rounded_rectangle([80, 790, w - 80, 890], radius=16, fill="#C89B3C")
    draw.text((310, 830), "ACCEPT & DISBURSE NOW", fill="#0B172A", font=font_lg)

    draw.text((50, 1500), "SYNTHETIC TEST FIXTURE - TRUE-TO-COST", fill="#64748B", font=font_lg)
    img.save(path)


def main() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []

    for case in CASES:
        case_dir = OUTPUT_ROOT / case["case_key"]
        case_dir.mkdir(parents=True, exist_ok=True)

        undisclosed_total = sum(d["amount_inr"] for d in case["undisclosed_debits"])
        disclosed_res = calculate_disclosed_fee_apr(
            case["sanctioned_principal_inr"],
            case["emi_inr"],
            case["tenure_months"],
            disclosed_upfront_fees=[case["disclosed_processing_fee_inr"]],
        )
        actual_res = calculate_disclosed_fee_apr(
            case["sanctioned_principal_inr"],
            case["emi_inr"],
            case["tenure_months"],
            disclosed_upfront_fees=[case["disclosed_processing_fee_inr"], undisclosed_total],
        )

        disclosed_net = case["sanctioned_principal_inr"] - case["disclosed_processing_fee_inr"]
        actual_net = disclosed_net - undisclosed_total
        apr_gap_pp = actual_res.apr_effective_pct - disclosed_res.apr_effective_pct
        apr_gap_bps = round(apr_gap_pp * 100)

        golden = {
            "case_key": case["case_key"],
            "title": case["title"],
            "synthetic_disclaimer": "100% synthetic test data generated for True-To-Cost.",
            "borrower_name": case["borrower_name"],
            "lender_name": case["lender_name"],
            "loan_account": case["loan_account"],
            "sanctioned_principal_inr": case["sanctioned_principal_inr"],
            "disclosed_processing_fee_inr": case["disclosed_processing_fee_inr"],
            "undisclosed_charges_total_inr": undisclosed_total,
            "undisclosed_debits": case["undisclosed_debits"],
            "disclosed_net_disbursed_inr": disclosed_net,
            "actual_net_disbursed_inr": actual_net,
            "emi_inr": case["emi_inr"],
            "tenure_months": case["tenure_months"],
            "apr_disclosed_effective_pct": round(disclosed_res.apr_effective_pct, 6),
            "apr_disclosed_nominal_pct": round(disclosed_res.apr_nominal_pct, 6),
            "apr_actual_effective_pct": round(actual_res.apr_effective_pct, 6),
            "apr_actual_nominal_pct": round(actual_res.apr_nominal_pct, 6),
            "apr_gap_effective_pp": round(apr_gap_pp, 6),
            "apr_gap_bps": apr_gap_bps,
            "grievance_status": case["grievance_status"],
            "engine_convention": actual_res.convention,
        }

        _build_kfs_pdf(case_dir / "kfs.pdf", case, disclosed_res.apr_effective_pct)
        _build_statement_pdf(case_dir / "statement.pdf", case)
        _build_screenshot_png(case_dir / "app_screenshot.png", case)
        (case_dir / "golden.json").write_text(json.dumps(golden, indent=2), encoding="utf-8")

        manifest.append(
            {
                "case_key": case["case_key"],
                "title": case["title"],
                "lender": case["lender_name"],
                "principal_inr": case["sanctioned_principal_inr"],
                "undisclosed_inr": undisclosed_total,
                "disclosed_effective_apr_pct": round(disclosed_res.apr_effective_pct, 2),
                "actual_effective_apr_pct": round(actual_res.apr_effective_pct, 2),
                "apr_gap_bps": apr_gap_bps,
            }
        )

    (OUTPUT_ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
