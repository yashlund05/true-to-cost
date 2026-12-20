"""Clean ReportLab PDF exporter for True-To-Cost approved drafts."""

from __future__ import annotations

import re
from io import BytesIO
from xml.sax.saxutils import escape  # nosec B406 - output escaping, never XML parsing

from ..schemas import MANDATORY_DISCLAIMER, Draft, EligibilityDecision, Finding


def _sanitize_for_pdf(text: str) -> str:
    """Replace unsupported glyphs (e.g. ₹ in standard Helvetica) cleanly."""
    cleaned = text.replace("\u20b9", "Rs. ")
    return escape(cleaned)


def _markdown_inline_to_rl(text: str) -> str:
    """Convert basic bold/code markdown inline markers into ReportLab XML."""
    safe = _sanitize_for_pdf(text)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", safe)
    return safe


def export_draft_pdf(
    draft: Draft,
    *,
    case_title: str = "Loan Cost Audit",
    lender_name: str | None = None,
    masked_account_id: str | None = None,
    findings: list[Finding] | None = None,
    eligibility: EligibilityDecision | None = None,
) -> bytes:
    """Render an approved ``Draft`` to a clean navy/teal PDF and return bytes."""
    # ReportLab is an optional export dependency. Import it only when PDF export
    # is requested so health checks, analysis, and app startup remain available
    # in minimal environments.
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    navy = colors.HexColor("#0F2747")
    teal = colors.HexColor("#0D9488")
    light_bg = colors.HexColor("#F1F5F9")
    border = colors.HexColor("#CBD5E1")
    text_dark = colors.HexColor("#1E293B")
    text_muted = colors.HexColor("#475569")
    amber_bg = colors.HexColor("#FEF3C7")
    amber_border = colors.HexColor("#D97706")

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=draft.subject,
        author="True-To-Cost",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TTC_Title",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=navy,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "TTC_Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=teal,
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "TTC_H2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=navy,
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "TTC_Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=text_dark,
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "TTC_Bullet",
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=3,
    )
    meta_style = ParagraphStyle(
        "TTC_Meta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=text_dark,
    )
    disclaimer_style = ParagraphStyle(
        "TTC_Disclaimer",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=text_muted,
        spaceBefore=8,
    )

    story: list = []

    # Header bar
    story.append(
        Paragraph(_sanitize_for_pdf(f"True-To-Cost — {case_title}"), title_style)
    )
    story.append(
        Paragraph(
            _sanitize_for_pdf(
                f"Draft Type: {draft.draft_type.value}  |  "
                f"Eligibility: {draft.eligibility_status.value}  |  "
                f"Mode: {draft.draft_mode.value}"
            ),
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=teal, spaceAfter=8))

    # Approval & Metadata summary table
    meta_rows = [
        ["Subject", _sanitize_for_pdf(draft.subject)],
        [
            "Draft ID / Approval ID",
            _sanitize_for_pdf(f"{draft.draft_id} / {draft.approval_id}"),
        ],
        ["Analysis Version", f"v{draft.analysis_version}"],
        [
            "Approved Finding IDs",
            _sanitize_for_pdf(", ".join(draft.approved_finding_ids)),
        ],
    ]
    if lender_name:
        meta_rows.append(["Regulated Entity", _sanitize_for_pdf(lender_name)])
    if masked_account_id:
        meta_rows.append(["Masked Account ID", _sanitize_for_pdf(masked_account_id)])

    meta_table = Table(
        [
            [Paragraph(f"<b>{k}</b>", meta_style), Paragraph(v, meta_style)]
            for k, v in meta_rows
        ],
        colWidths=[48 * mm, 126 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # Eligibility status box if preliminary
    if eligibility is not None and draft.draft_mode.value == "PRELIMINARY_DRAFT":
        warn_text = (
            f"<b>PRELIMINARY DRAFT — DO NOT FILE YET ({escape(eligibility.eligibility_status.value)})</b><br/>"
            f"{_sanitize_for_pdf(eligibility.reason)}"
        )
        warn_table = Table([[Paragraph(warn_text, meta_style)]], colWidths=[174 * mm])
        warn_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), amber_bg),
                    ("BOX", (0, 0), (-1, -1), 1.0, amber_border),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(warn_table)
        story.append(Spacer(1, 8))

    # Evidence / approved findings summary table if provided
    if findings:
        approved_set = set(draft.approved_finding_ids)
        relevant = [f for f in findings if f.finding_id in approved_set]
        if relevant:
            story.append(Paragraph("Approved Evidence Summary", h2_style))
            f_rows = [
                [
                    Paragraph("<b>Finding ID</b>", meta_style),
                    Paragraph("<b>Rule</b>", meta_style),
                    Paragraph("<b>Consent</b>", meta_style),
                    Paragraph("<b>Amount (INR)</b>", meta_style),
                    Paragraph("<b>Title</b>", meta_style),
                ]
            ]
            for f in relevant:
                amt = (
                    f"Rs. {f.amount_impact_inr:,.2f}"
                    if f.amount_impact_inr is not None
                    else "—"
                )
                f_rows.append(
                    [
                        Paragraph(_sanitize_for_pdf(f.finding_id), meta_style),
                        Paragraph(_sanitize_for_pdf(f.rule_id), meta_style),
                        Paragraph(
                            _sanitize_for_pdf(f.consent_status.value), meta_style
                        ),
                        Paragraph(_sanitize_for_pdf(amt), meta_style),
                        Paragraph(_sanitize_for_pdf(f.title), meta_style),
                    ]
                )
            f_table = Table(
                f_rows,
                colWidths=[24 * mm, 14 * mm, 24 * mm, 28 * mm, 84 * mm],
                repeatRows=1,
            )
            f_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), navy),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, border),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(f_table)
            story.append(Spacer(1, 8))

    # Render draft markdown body
    for raw_line in draft.body_markdown.splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 3))
            continue
        if line == "---":
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=0.5,
                    color=border,
                    spaceBefore=4,
                    spaceAfter=4,
                )
            )
            continue
        if line.startswith("# "):
            story.append(Paragraph(_markdown_inline_to_rl(line[2:]), title_style))
        elif line.startswith("## "):
            story.append(Paragraph(_markdown_inline_to_rl(line[3:]), h2_style))
        elif line.startswith("> "):
            story.append(Paragraph(_markdown_inline_to_rl(line[2:]), meta_style))
        elif line.startswith("- "):
            story.append(
                Paragraph(f"&bull; {_markdown_inline_to_rl(line[2:])}", bullet_style)
            )
        else:
            story.append(Paragraph(_markdown_inline_to_rl(line), body_style))

    # Mandatory disclaimer footer (always explicitly rendered)
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=0.8, color=navy, spaceAfter=4))
    story.append(
        Paragraph(
            _sanitize_for_pdf(draft.disclaimer or MANDATORY_DISCLAIMER),
            disclaimer_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
