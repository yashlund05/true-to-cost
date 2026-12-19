"""Synthetic document generator for True-To-Cost Hero Case A.

Data-generation tool (NOT application code). Reads data/synthetic/case_a_params.json
and produces:
  - data/synthetic/kfs.pdf (2 pages, RBI-style Key Facts Statement)
  - data/synthetic/statement.pdf (2 pages, Sahyadri Co-operative Bank statement)
  - data/synthetic/app_screenshot.png (1080x2340 KuberQuick mobile checkout screen)
  - data/synthetic/kfs_scanned_skewed.jpg (150 dpi rotated/noisy phone-scan of KFS page 1)
  - data/synthetic/_previews/{kfs,statement}_page{1,2}.png (PNG previews for inspection)

Usage:
  python data/synthetic/_tools/make_docs.py
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz  # pymupdf
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]  # data/synthetic
PARAMS_PATH = ROOT / "case_a_params.json"
PREVIEWS_DIR = ROOT / "_previews"

LENDER_NAME = "Kuber QuickFin NBFC Pvt Ltd"
APP_NAME = "KuberQuick"
BANK_NAME = "Sahyadri Co-operative Bank"
BORROWER_NAME = "Ananya R. Deshpande"
FAKE_ACCOUNT_NO = "409281736514"
WATERMARK_TEXT = "SYNTHETIC – FOR DEMO"

NAVY = colors.HexColor("#0F2942")
TEAL = colors.HexColor("#0D9488")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
MUTED = colors.HexColor("#475569")


def register_fonts() -> tuple[str, str]:
    """Register Unicode-capable TTF fonts (for ₹ and ✓) from Windows Fonts."""
    font_candidates = [
        ("AppSans", "AppSans-Bold", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        ("AppSans", "AppSans-Bold", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ]
    for reg, bold, reg_path, bold_path in font_candidates:
        if Path(reg_path).exists() and Path(bold_path).exists():
            pdfmetrics.registerFont(TTFont(reg, reg_path))
            pdfmetrics.registerFont(TTFont(bold, bold_path))
            return reg, bold
    return "Helvetica", "Helvetica-Bold"


def fmt_inr(amount: float, decimals: int = 2) -> str:
    """Format number in Indian numbering system with ₹ prefix (e.g., ₹5,00,000.00)."""
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    if decimals > 0:
        whole, frac = f"{amount:.{decimals}f}".split(".")
    else:
        whole, frac = f"{round(amount)}", ""
    if len(whole) > 3:
        last3 = whole[-3:]
        rest = whole[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last3
    else:
        formatted = whole
    return f"{sign}₹{formatted}.{frac}" if decimals > 0 else f"{sign}₹{formatted}"


def fmt_date_in(iso_date: str) -> str:
    """Convert YYYY-MM-DD to DD-MM-YYYY."""
    y, m, d = iso_date.split("-")
    return f"{d}-{m}-{y}"


def draw_watermark(canvas_obj, doc, font_bold: str) -> None:
    """Draw diagonal watermark + page footer on every PDF page."""
    canvas_obj.saveState()
    w, h = A4
    canvas_obj.translate(w / 2, h / 2)
    canvas_obj.rotate(38)
    canvas_obj.setFont(font_bold, 44)
    canvas_obj.setFillColor(colors.Color(0.75, 0.15, 0.15, alpha=0.11))
    canvas_obj.drawCentredString(0, 0, WATERMARK_TEXT)
    canvas_obj.restoreState()

    canvas_obj.saveState()
    canvas_obj.setFont(font_bold, 7.5)
    canvas_obj.setFillColor(MUTED)
    canvas_obj.drawString(16 * mm, 10 * mm, f"{WATERMARK_TEXT} · Fictional entities & numbers for True-To-Cost demo")
    canvas_obj.drawRightString(w - 16 * mm, 10 * mm, f"Page {doc.page} of 2")
    canvas_obj.restoreState()


def compute_amortization_rows(principal: int, annual_rate_pct: float, emi: int, tenure: int) -> list[tuple[int, float, float, float, float]]:
    """Compute reducing-balance schedule: (inst_no, opening, principal_paid, interest_paid, closing)."""
    r = (annual_rate_pct / 100.0) / 12.0
    bal = float(principal)
    rows = []
    for t in range(1, tenure + 1):
        interest = round(bal * r, 2)
        if t < tenure:
            prin = round(emi - interest, 2)
            closing = round(bal - prin, 2)
        else:
            # Final instalment balances remaining principal
            prin = round(bal, 2)
            closing = 0.0
        rows.append((t, round(bal, 2), prin, interest, closing))
        bal = closing
    return rows


def build_kfs_pdf(params: dict, out_path: Path, font_reg: str, font_bold: str) -> None:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("TitleCustom", parent=styles["Normal"], fontName=font_bold, fontSize=13, leading=16, textColor=colors.white)
    s_sub = ParagraphStyle("SubCustom", parent=styles["Normal"], fontName=font_reg, fontSize=8.5, leading=11, textColor=colors.HexColor("#E2E8F0"))
    s_h2 = ParagraphStyle("H2Custom", parent=styles["Normal"], fontName=font_bold, fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=8, spaceAfter=4)
    s_body = ParagraphStyle("BodyCustom", parent=styles["Normal"], fontName=font_reg, fontSize=8.5, leading=12, textColor=colors.HexColor("#1E293B"))
    s_bold = ParagraphStyle("BoldCustom", parent=styles["Normal"], fontName=font_bold, fontSize=8.5, leading=12, textColor=colors.HexColor("#0F172A"))

    disclosed_fees = [f for f in params["fees"] if f["disclosed"]]
    pf = disclosed_fees[0]
    principal = params["principal"]
    tenure = params["tenure_months"]
    rate = params["nominal_rate_pa"]
    emi = params["emi"]
    disclosed_apr = params["expected"]["disclosed_apr_pct"]
    net_disclosed = params["net_disbursed_disclosed"]
    total_repay = params["totals"]["total_emi_repayments"]

    story = []

    # Header Banner
    banner = Table(
        [[
            Paragraph(f"{LENDER_NAME.upper()}<br/><font size='8.5'>KEY FACTS STATEMENT (KFS) — RETAIL PERSONAL LOAN (RBI KFS FORMAT)</font>", s_title),
            Paragraph("CIN: U65999MH2019PTC000000<br/>KFS Ref: KQF-KFS-2026-8841<br/>Date: 05-09-2026", s_sub),
        ]],
        colWidths=[122 * mm, 56 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(banner)
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph("Part 1: Interest Rate and Fees/Charges", s_h2))

    part1_rows = [
        [Paragraph("<b>Sr.</b>", s_bold), Paragraph("<b>Parameter</b>", s_bold), Paragraph("<b>Details</b>", s_bold)],
        ["1", "Loan Proposal / Account No.", "KQF-PL-2026-0905-8841"],
        ["2", "Name of Borrower", BORROWER_NAME],
        ["3", "Type of Loan", "Unsecured Personal Loan (Salaried)"],
        ["4", "Sanctioned Loan Amount (Principal)", fmt_inr(principal)],
        ["5", "Disbursal Schedule & Date", f"100% upfront disbursal on {fmt_date_in(params['disbursal_date'])}"],
        ["6", "Loan Term (Tenure)", f"{tenure} months"],
        ["7", "Instalment Details (Monthly EMI)", f"36 monthly instalments of {fmt_inr(emi)} each"],
        ["8", "Commencement of Repayment (First EMI)", f"{fmt_date_in(params['first_emi_date'])} (Last EMI: {fmt_date_in(params['last_emi_date'])})"],
        ["9", "Interest Rate & Type", f"{rate:.2f}% p.a. (Fixed, Reducing Balance)"],
        ["10", "Annual Percentage Rate (APR)", Paragraph(f"<b>{disclosed_apr:.2f}% (computed on net disbursed amount, monthly IRR × 12)</b>", s_bold)],
        ["11", "Net Disbursed Amount (Loan minus Disclosed Fees)", fmt_inr(net_disclosed)],
        ["12", "Total Amount to be Paid by Borrower", f"{fmt_inr(total_repay)} (36 × {fmt_inr(emi)})"],
    ]
    t1 = Table(part1_rows, colWidths=[12 * mm, 76 * mm, 90 * mm])
    t1.setStyle(TableStyle([
        ("FONTNAME", (0, 1), (-1, -1), font_reg),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("BACKGROUND", (0, 10), (-1, 10), colors.HexColor("#CCFBF1")),
        ("FONTNAME", (2, 10), (2, 10), font_bold),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t1)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Disclosed Fees & Charges (Payable to Lender / Routed through Lender)", s_h2))
    fee_rows = [
        [
            Paragraph("<b>Fee Type</b>", s_bold),
            Paragraph("<b>Basis</b>", s_bold),
            Paragraph("<b>Base Amount</b>", s_bold),
            Paragraph("<b>GST (18%)</b>", s_bold),
            Paragraph("<b>Total Fee</b>", s_bold),
        ],
        [
            "Processing Fee",
            "1.00% of Principal (One-time, upfront)",
            fmt_inr(pf["base"]),
            fmt_inr(pf["gst"]),
            fmt_inr(pf["total"]),
        ],
        [
            Paragraph("<b>Total Disclosed Upfront Fees</b>", s_bold),
            "Deducted from sanctioned loan",
            Paragraph(f"<b>{fmt_inr(pf['base'])}</b>", s_bold),
            Paragraph(f"<b>{fmt_inr(pf['gst'])}</b>", s_bold),
            Paragraph(f"<b>{fmt_inr(pf['total'])}</b>", s_bold),
        ],
    ]
    t_fee = Table(fee_rows, colWidths=[40 * mm, 56 * mm, 28 * mm, 26 * mm, 28 * mm])
    t_fee.setStyle(TableStyle([
        ("FONTNAME", (0, 1), (-1, -1), font_reg),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#F8FAFC")),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_fee)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Cooling-Off / Look-Up Period & Recovery Clause", s_h2))
    clauses = [
        ["Cooling-off / Look-up Period", "3 days from the date of disbursal (05-09-2026 to 08-09-2026). Borrower may exit the loan during this period without penalty by repaying principal plus proportionate APR."],
        ["Recovery Agents Clause", "Kuber QuickFin NBFC Pvt Ltd may engage RBI-compliant authorised recovery agents in case of default. List of empanelled agencies is published at www.kuberquickfin.example/recovery."],
        ["Other Charges Declaration", "No other upfront charges are disclosed in this KFS. Penal charges on overdue EMI: 2% p.m. on overdue amount only."],
    ]
    t_cl = Table(
        [[Paragraph(f"<b>{k}</b>", s_bold), Paragraph(v, s_body)] for k, v in clauses],
        colWidths=[50 * mm, 128 * mm],
    )
    t_cl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_cl)

    # Page 2
    story.append(PageBreak())
    story.append(Paragraph("Part 2: Grievance Redressal & Other Qualitative Information", s_h2))

    gro_rows = [
        [Paragraph("<b>Escalation Level</b>", s_bold), Paragraph("<b>Officer Details</b>", s_bold)],
        [
            Paragraph("<b>Grievance Redressal Officer (GRO)</b>", s_bold),
            Paragraph(
                "Name: Mr. Rajesh K. Kulkarni (Principal Grievance Redressal Officer)<br/>"
                "Email: grievance@kuberquickfin.example · Phone: +91-22-4000-8812<br/>"
                "Address: Kuber QuickFin NBFC Pvt Ltd, 7th Floor, FinHub Tower, BKC, Mumbai 400051",
                s_body,
            ),
        ],
        [
            Paragraph("<b>Principal Nodal Officer</b>", s_bold),
            Paragraph(
                "Name: Ms. Meera S. Nair (Nodal Officer – Customer Protection)<br/>"
                "Email: nodalofficer@kuberquickfin.example · Phone: +91-22-4000-8899",
                s_body,
            ),
        ],
        [
            Paragraph("<b>RBI Ombudsman Escalation</b>", s_bold),
            Paragraph(
                "If your grievance is not resolved within 30 days, or if you are dissatisfied with our reply, "
                "you may file a complaint under the Reserve Bank – Integrated Ombudsman Scheme (RB-IOS 2026) "
                "at https://cms.rbi.org.in within 90 days of the 30-day expiry or our last reply, whichever is later.",
                s_body,
            ),
        ],
    ]
    t_gro = Table(gro_rows, colWidths=[52 * mm, 126 * mm])
    t_gro.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_gro)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("Annex C: Illustrative Repayment Schedule (First 6 Instalments & Final Instalment)", s_h2))
    amort = compute_amortization_rows(principal, rate, emi, tenure)
    sched_dates = params["schedule_dates"]
    sched_rows = [[
        Paragraph("<b>Inst. No.</b>", s_bold),
        Paragraph("<b>Due Date</b>", s_bold),
        Paragraph("<b>Opening Principal</b>", s_bold),
        Paragraph("<b>Principal (₹)</b>", s_bold),
        Paragraph("<b>Interest (₹)</b>", s_bold),
        Paragraph("<b>Instalment (₹)</b>", s_bold),
        Paragraph("<b>Closing Principal</b>", s_bold),
    ]]
    for idx in [0, 1, 2, 3, 4, 5]:
        t_no, op, pr, intr, cl = amort[idx]
        sched_rows.append([
            str(t_no),
            fmt_date_in(sched_dates[idx]),
            fmt_inr(op),
            fmt_inr(pr),
            fmt_inr(intr),
            fmt_inr(emi),
            fmt_inr(cl),
        ])
    sched_rows.append(["...", "Instalments 7 to 35", "—", "—", "—", fmt_inr(emi), "—"])
    t_no, op, pr, intr, cl = amort[-1]
    sched_rows.append([
        str(t_no),
        fmt_date_in(sched_dates[-1]),
        fmt_inr(op),
        fmt_inr(pr),
        fmt_inr(intr),
        fmt_inr(round(pr + intr, 2)),
        fmt_inr(cl),
    ])

    t_sched = Table(sched_rows, colWidths=[16 * mm, 29 * mm, 28 * mm, 25 * mm, 23 * mm, 28 * mm, 29 * mm])
    t_sched.setStyle(TableStyle([
        ("FONTNAME", (0, 1), (-1, -1), font_reg),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#F8FAFC")),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_sched)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "<b>Borrower Acknowledgement:</b> I acknowledge receipt of this Key Facts Statement prior to execution of the loan agreement. "
        "Any fee not listed in Part 1 cannot be charged without my explicit consent (RBI KFS Circular, Para 8).",
        s_body,
    ))

    doc.build(
        story,
        onFirstPage=lambda c, d: draw_watermark(c, d, font_bold),
        onLaterPages=lambda c, d: draw_watermark(c, d, font_bold),
    )


def build_statement_pdf(params: dict, out_path: Path, font_reg: str, font_bold: str) -> None:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("BankTitle", parent=styles["Normal"], fontName=font_bold, fontSize=13, leading=16, textColor=colors.white)
    s_sub = ParagraphStyle("BankSub", parent=styles["Normal"], fontName=font_reg, fontSize=8.5, leading=11, textColor=colors.HexColor("#E2E8F0"))
    s_h2 = ParagraphStyle("BankH2", parent=styles["Normal"], fontName=font_bold, fontSize=10, leading=13, textColor=NAVY, spaceBefore=6, spaceAfter=4)
    s_bold = ParagraphStyle("BankBold", parent=styles["Normal"], fontName=font_bold, fontSize=8, leading=11, textColor=colors.HexColor("#0F172A"))
    s_th = ParagraphStyle("BankTH", parent=styles["Normal"], fontName=font_bold, fontSize=8, leading=11, textColor=colors.white)
    s_cell = ParagraphStyle("BankCell", parent=styles["Normal"], fontName=font_reg, fontSize=7.8, leading=10.5, textColor=colors.HexColor("#1E293B"))

    opening_bal = 42850.00
    net_disclosed = float(params["net_disbursed_disclosed"])
    emi = float(params["emi"])

    # (date, narration, debit, credit)
    txns = [
        ("01-09-2026", "NEFT/CR/TECHVISTA SYSTEMS SALARY AUG26", 0.0, 115000.00),
        ("02-09-2026", "UPI/DR/DMART READY GROCERIES PUNE", 4280.00, 0.0),
        ("04-09-2026", "UPI/DR/MSEDCL ELECTRICITY BILL", 2640.00, 0.0),
        ("05-09-2026", "NEFT/CR/KUBER QUICKFIN NBFC/LOAN DISB", 0.0, net_disclosed),
        ("05-09-2026", "ACH/DR/KQF CREDIT SHIELD PREM INCL GST", 17700.00, 0.0),
        ("05-09-2026", "ACH/DR/KQF PLATFORM CONV FEE INCL GST", 4720.00, 0.0),
        ("05-09-2026", "ACH/DR/KQF DOC FEE INCL GST", 4000.00, 0.0),
        ("05-09-2026", "ACH/DR/KQF STAMP DUTY FRANKING CHG", 300.00, 0.0),
        ("09-09-2026", "UPI/DR/HPCL FUEL STATION SHIVAJINAGAR", 3150.00, 0.0),
        ("14-09-2026", "UPI/DR/JIOFIBER BROADBAND AUTOPAY", 1179.00, 0.0),
        ("21-09-2026", "UPI/DR/SWIGGY INSTAMART PUNE", 1845.00, 0.0),
        ("01-10-2026", "NEFT/CR/TECHVISTA SYSTEMS SALARY SEP26", 0.0, 115000.00),
        ("05-10-2026", "NACH/DR/KUBER QUICKFIN EMI 01", emi, 0.0),
        ("08-10-2026", "UPI/DR/BIGBASKET DAILY GROCERIES", 3420.00, 0.0),
        ("15-10-2026", "UPI/DR/APOLLO PHARMACY FC ROAD", 1290.00, 0.0),
        ("24-10-2026", "UPI/DR/MSEDCL ELECTRICITY BILL", 2410.00, 0.0),
        ("01-11-2026", "NEFT/CR/TECHVISTA SYSTEMS SALARY OCT26", 0.0, 115000.00),
        ("05-11-2026", "NACH/DR/KUBER QUICKFIN EMI 02", emi, 0.0),
        ("11-11-2026", "UPI/DR/ZOMATO DINING BANER", 1650.00, 0.0),
        ("19-11-2026", "UPI/DR/INDANE LPG GAS REFILL", 905.00, 0.0),
        ("01-12-2026", "NEFT/CR/TECHVISTA SYSTEMS SALARY NOV26", 0.0, 115000.00),
        ("05-12-2026", "NACH/DR/KUBER QUICKFIN EMI 03", emi, 0.0),
        ("08-12-2026", "UPI/DR/DMART READY GROCERIES PUNE", 3890.00, 0.0),
    ]

    # Compute exact running balance
    rows_with_bal = []
    bal = opening_bal
    for dt, narr, dr, cr in txns:
        bal = round(bal - dr + cr, 2)
        rows_with_bal.append((dt, narr, dr, cr, bal))

    story = []
    banner = Table(
        [[
            Paragraph(f"{BANK_NAME.upper()}<br/><font size='8.5'>SAVINGS ACCOUNT STATEMENT (01-09-2026 TO 10-12-2026)</font>", s_title),
            Paragraph("Branch: Deccan Gymkhana, Pune<br/>IFSC: SAHY0000104<br/>Currency: INR (₹)", s_sub),
        ]],
        colWidths=[124 * mm, 56 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1E3A5F")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(banner)
    story.append(Spacer(1, 4 * mm))

    meta_tbl = Table(
        [
            [Paragraph("<b>Account Holder:</b>", s_bold), Paragraph(BORROWER_NAME, s_cell), Paragraph("<b>Account Number:</b>", s_bold), Paragraph(FAKE_ACCOUNT_NO, s_cell)],
            [Paragraph("<b>Account Type:</b>", s_bold), Paragraph("Savings Regular", s_cell), Paragraph("<b>Opening Balance (01-09-2026):</b>", s_bold), Paragraph(fmt_inr(opening_bal), s_cell)],
            [Paragraph("<b>Statement Period:</b>", s_bold), Paragraph("01-09-2026 to 10-12-2026", s_cell), Paragraph("<b>Closing Balance (10-12-2026):</b>", s_bold), Paragraph(fmt_inr(bal), s_cell)],
        ],
        colWidths=[34 * mm, 52 * mm, 48 * mm, 46 * mm],
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 4 * mm))

    def make_txn_table(slice_rows: list[tuple[str, str, float, float, float]], include_opening: bool = False) -> Table:
        header = [
            Paragraph("<b>Date</b>", s_th),
            Paragraph("<b>Narration / Particulars</b>", s_th),
            Paragraph("<b>Debit (₹)</b>", s_th),
            Paragraph("<b>Credit (₹)</b>", s_th),
            Paragraph("<b>Balance (₹)</b>", s_th),
        ]
        data = [header]
        if include_opening:
            data.append(["01-09-2026", "OPENING BALANCE BROUGHT FORWARD", "—", "—", fmt_inr(opening_bal)])
        for dt, narr, dr, cr, b in slice_rows:
            data.append([
                dt,
                narr,
                fmt_inr(dr) if dr > 0 else "—",
                fmt_inr(cr) if cr > 0 else "—",
                fmt_inr(b),
            ])
        tbl = Table(data, colWidths=[22 * mm, 76 * mm, 26 * mm, 26 * mm, 30 * mm])
        style_cmds = [
            ("FONTNAME", (0, 1), (-1, -1), font_reg),
            ("FONTSIZE", (0, 1), (-1, -1), 7.8),
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ]
        # Subtle highlight for KQF loan rows
        for r_idx, row in enumerate(data[1:], start=1):
            narr_str = str(row[1])
            if "KQF " in narr_str:
                style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#FEF3C7")))
            elif "LOAN DISB" in narr_str:
                style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#ECFDF5")))
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    story.append(Paragraph("Transaction Details (Page 1)", s_h2))
    story.append(make_txn_table(rows_with_bal[:12], include_opening=True))

    story.append(PageBreak())
    story.append(Paragraph("Transaction Details (Continued — Page 2)", s_h2))
    story.append(make_txn_table(rows_with_bal[12:], include_opening=False))
    story.append(Spacer(1, 6 * mm))

    total_dr = sum(r[2] for r in rows_with_bal)
    total_cr = sum(r[3] for r in rows_with_bal)
    summary = Table(
        [
            [Paragraph("<b>Statement Summary</b>", s_bold), Paragraph("<b>Total Debits</b>", s_bold), Paragraph("<b>Total Credits</b>", s_bold), Paragraph("<b>Closing Balance</b>", s_bold)],
            ["23 transactions", fmt_inr(total_dr), fmt_inr(total_cr), fmt_inr(bal)],
        ],
        colWidths=[54 * mm, 42 * mm, 42 * mm, 42 * mm],
    )
    summary.setStyle(TableStyle([
        ("FONTNAME", (0, 1), (-1, -1), font_bold),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(summary)

    doc.build(
        story,
        onFirstPage=lambda c, d: draw_watermark(c, d, font_bold),
        onLaterPages=lambda c, d: draw_watermark(c, d, font_bold),
    )


def load_pil_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_app_screenshot(params: dict, out_path: Path) -> None:
    W, H = 1080, 2340
    img = Image.new("RGBA", (W, H), (244, 247, 251, 255))
    draw = ImageDraw.Draw(img)

    f_status = load_pil_font(34, bold=True)
    f_brand = load_pil_font(54, bold=True)
    f_sub = load_pil_font(34, bold=False)
    f_h1 = load_pil_font(48, bold=True)
    f_big = load_pil_font(86, bold=True)
    f_label = load_pil_font(34, bold=False)
    f_val = load_pil_font(42, bold=True)
    f_badge = load_pil_font(42, bold=True)
    f_small = load_pil_font(30, bold=False)
    f_btn = load_pil_font(48, bold=True)
    f_wm = load_pil_font(76, bold=True)

    # Top Navy Header
    draw.rectangle([0, 0, W, 380], fill=(15, 41, 66, 255))
    # Status bar
    draw.text((64, 42), "9:41", font=f_status, fill=(255, 255, 255, 255))
    draw.text((W - 220, 42), "5G  98%", font=f_status, fill=(255, 255, 255, 255))
    # Brand & Title
    draw.text((64, 145), APP_NAME, font=f_brand, fill=(255, 255, 255, 255))
    draw.text((64, 222), f"Instant Personal Loan · {LENDER_NAME}", font=f_sub, fill=(186, 230, 253, 255))
    draw.text((64, 290), f"Approved for {BORROWER_NAME}", font=f_sub, fill=(226, 232, 240, 255))

    # Main Offer Card
    card_x0, card_y0, card_x1, card_y1 = 56, 430, W - 56, 1340
    draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=36, fill=(255, 255, 255, 255), outline=(203, 213, 225, 255), width=3)

    draw.text((104, 480), "Pre-Approved Loan Offer", font=f_label, fill=(71, 85, 105, 255))
    draw.text((104, 535), fmt_inr(params["principal"], decimals=0), font=f_big, fill=(15, 41, 66, 255))

    # Bold green badge: "Zero hidden charges ✓" (vector checkmark for crisp rendering)
    bx0, by0, bx1, by1 = 104, 675, 700, 775
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=50, fill=(22, 163, 74, 255))
    draw.text((146, 696), "Zero hidden charges", font=f_badge, fill=(255, 255, 255, 255))
    # Vector checkmark inside green badge
    draw.line([(608, 728), (624, 744), (656, 708)], fill=(255, 255, 255, 255), width=8, joint="curve")

    # Divider
    draw.line([104, 830, W - 104, 830], fill=(226, 232, 240, 255), width=3)

    # Key details rows
    rows = [
        ("Monthly EMI", f"{fmt_inr(params['emi'], decimals=0)} / month"),
        ("Loan Tenure", f"{params['tenure_months']} months"),
        ("Interest Rate", f"{params['nominal_rate_pa']:.2f}% p.a."),
        ("Processing fee", "Processing fee: as applicable"),
        ("Disbursal", "Instant bank transfer"),
    ]
    y = 875
    for k, v in rows:
        draw.text((104, y), k, font=f_label, fill=(100, 116, 139, 255))
        bbox = draw.textbbox((0, 0), v, font=f_val if k != "Processing fee" else f_small)
        tw = bbox[2] - bbox[0]
        draw.text((W - 104 - tw, y + (4 if k == "Processing fee" else 0)), v, font=f_val if k != "Processing fee" else f_small, fill=(15, 23, 42, 255))
        y += 88

    # Info box
    draw.rounded_rectangle([56, 1390, W - 56, 1590], radius=28, fill=(240, 253, 250, 255), outline=(153, 246, 228, 255), width=3)
    draw.text((104, 1430), "Direct credit to your Sahyadri Co-operative Bank a/c", font=f_sub, fill=(15, 118, 110, 255))
    draw.text((104, 1490), "Fast digital approval · Paperless KYC · 100% online", font=f_small, fill=(71, 85, 105, 255))

    # Small pre-ticked checkbox: "I agree to T&C" (vector checkmark)
    cb_x, cb_y, cb_s = 76, 1730, 44
    draw.rounded_rectangle([cb_x, cb_y, cb_x + cb_s, cb_y + cb_s], radius=8, fill=(13, 148, 136, 255), outline=(13, 148, 136, 255), width=3)
    draw.line([(cb_x + 9, cb_y + 23), (cb_x + 19, cb_y + 33), (cb_x + 35, cb_y + 12)], fill=(255, 255, 255, 255), width=5, joint="curve")
    draw.text((cb_x + 68, cb_y + 2), "I agree to T&C, Privacy Policy & Partner Offers", font=f_small, fill=(51, 65, 85, 255))

    # CTA Button: "Get Money Now"
    draw.rounded_rectangle([56, 1845, W - 56, 1995], radius=32, fill=(13, 148, 136, 255))
    btn_txt = "Get Money Now"
    bbox = draw.textbbox((0, 0), btn_txt, font=f_btn)
    draw.text(((W - (bbox[2] - bbox[0])) / 2, 1888), btn_txt, font=f_btn, fill=(255, 255, 255, 255))

    # Footer note
    draw.text((160, 2140), f"{WATERMARK_TEXT} · Fictional App UI", font=f_small, fill=(100, 116, 139, 255))

    # Diagonal watermark overlay
    wm_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wm_draw = ImageDraw.Draw(wm_layer)
    for y_off in [520, 1170, 1820]:
        bbox = wm_draw.textbbox((0, 0), WATERMARK_TEXT, font=f_wm)
        tw = bbox[2] - bbox[0]
        wm_draw.text(((W - tw) / 2, y_off), WATERMARK_TEXT, font=f_wm, fill=(190, 38, 38, 42))
    wm_layer = wm_layer.rotate(32, resample=Image.BICUBIC, center=(W // 2, H // 2))
    combined = Image.alpha_composite(img, wm_layer).convert("RGB")
    combined.save(out_path, "PNG")


def render_pdf_previews_and_scan(kfs_pdf: Path, stmt_pdf: Path, scan_out: Path, previews_dir: Path) -> None:
    previews_dir.mkdir(parents=True, exist_ok=True)
    dpi = 150
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    # Render KFS pages
    kfs_doc = fitz.open(kfs_pdf)
    kfs_page1_img = None
    for idx, page in enumerate(kfs_doc, start=1):
        pix = page.get_pixmap(matrix=mat, alpha=False)
        out_png = previews_dir / f"kfs_page{idx}.png"
        pix.save(out_png)
        if idx == 1:
            kfs_page1_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    kfs_doc.close()

    # Render Statement pages
    stmt_doc = fitz.open(stmt_pdf)
    for idx, page in enumerate(stmt_doc, start=1):
        pix = page.get_pixmap(matrix=mat, alpha=False)
        out_png = previews_dir / f"statement_page{idx}.png"
        pix.save(out_png)
    stmt_doc.close()

    # Create kfs_scanned_skewed.jpg from page 1
    assert kfs_page1_img is not None
    paper_grey = (224, 222, 217)
    rotated = kfs_page1_img.rotate(3.5, resample=Image.BICUBIC, expand=True, fillcolor=paper_grey)
    # Slight blur + subtle sensor noise
    blurred = rotated.filter(ImageFilter.GaussianBlur(radius=0.55))
    arr = np.array(blurred, dtype=np.float32)
    rng = np.random.default_rng(20261219)
    noise = rng.normal(0.0, 5.5, size=arr.shape)
    noisy = np.clip(arr * 0.96 + 6.0 + noise, 0, 255).astype(np.uint8)
    Image.fromarray(noisy).save(scan_out, "JPEG", quality=72)


def main() -> None:
    params = json.loads(PARAMS_PATH.read_text(encoding="utf-8"))
    font_reg, font_bold = register_fonts()

    kfs_pdf = ROOT / "kfs.pdf"
    stmt_pdf = ROOT / "statement.pdf"
    screenshot_png = ROOT / "app_screenshot.png"
    scan_jpg = ROOT / "kfs_scanned_skewed.jpg"

    build_kfs_pdf(params, kfs_pdf, font_reg, font_bold)
    build_statement_pdf(params, stmt_pdf, font_reg, font_bold)
    build_app_screenshot(params, screenshot_png)
    render_pdf_previews_and_scan(kfs_pdf, stmt_pdf, scan_jpg, PREVIEWS_DIR)

    print("Generated synthetic documents:")
    for p in [kfs_pdf, stmt_pdf, screenshot_png, scan_jpg, PREVIEWS_DIR / "kfs_page1.png", PREVIEWS_DIR / "kfs_page2.png", PREVIEWS_DIR / "statement_page1.png", PREVIEWS_DIR / "statement_page2.png"]:
        print(f"  - {p.relative_to(ROOT.parent.parent)} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
