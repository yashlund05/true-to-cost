"""Clean python-docx exporter for True-To-Cost approved drafts."""

from __future__ import annotations

import re
from io import BytesIO

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor

from ..schemas import MANDATORY_DISCLAIMER, Draft, EligibilityDecision, Finding

NAVY_RGB = RGBColor(0x0F, 0x27, 0x47)
TEAL_RGB = RGBColor(0x0D, 0x94, 0x88)
MUTED_RGB = RGBColor(0x47, 0x55, 0x69)


def _strip_md_bold(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text).replace("`", "")


def export_draft_docx(
    draft: Draft,
    *,
    case_title: str = "Loan Cost Audit",
    lender_name: str | None = None,
    masked_account_id: str | None = None,
    findings: list[Finding] | None = None,
    eligibility: EligibilityDecision | None = None,
) -> bytes:
    """Render an approved ``Draft`` to a formatted DOCX document and return bytes."""
    doc = Document()

    # Configure base Normal style
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)

    # Header
    title_p = doc.add_heading(f"True-To-Cost — {case_title}", level=1)
    for run in title_p.runs:
        run.font.color.rgb = NAVY_RGB

    sub_p = doc.add_paragraph()
    sub_run = sub_p.add_run(
        f"Draft Type: {draft.draft_type.value}  |  "
        f"Eligibility: {draft.eligibility_status.value}  |  "
        f"Mode: {draft.draft_mode.value}"
    )
    sub_run.font.color.rgb = TEAL_RGB
    sub_run.font.bold = True
    sub_run.font.size = Pt(9.5)

    # Metadata summary table
    meta_rows = [
        ("Subject", draft.subject),
        ("Draft ID / Approval ID", f"{draft.draft_id} / {draft.approval_id}"),
        ("Analysis Version", f"v{draft.analysis_version}"),
        ("Approved Finding IDs", ", ".join(draft.approved_finding_ids)),
    ]
    if lender_name:
        meta_rows.append(("Regulated Entity", lender_name))
    if masked_account_id:
        meta_rows.append(("Masked Account ID", masked_account_id))

    table = doc.add_table(rows=len(meta_rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.style = "Table Grid"
    for row_idx, (label, value) in enumerate(meta_rows):
        cells = table.rows[row_idx].cells
        cells[0].width = Inches(2.0)
        cells[1].width = Inches(4.5)
        r0 = cells[0].paragraphs[0].add_run(label)
        r0.bold = True
        r0.font.color.rgb = NAVY_RGB
        r0.font.size = Pt(9.5)
        r1 = cells[1].paragraphs[0].add_run(value)
        r1.font.size = Pt(9.5)

    # Preliminary notice if applicable
    if eligibility is not None and draft.draft_mode.value == "PRELIMINARY_DRAFT":
        p_warn = doc.add_paragraph()
        p_warn.paragraph_format.space_before = Pt(8)
        r_warn = p_warn.add_run(
            f"PRELIMINARY DRAFT — DO NOT FILE YET ({eligibility.eligibility_status.value}): "
            f"{eligibility.reason}"
        )
        r_warn.bold = True
        r_warn.font.size = Pt(9.5)
        r_warn.font.color.rgb = RGBColor(0x92, 0x40, 0x0E)

    # Approved findings table
    if findings:
        approved_set = set(draft.approved_finding_ids)
        relevant = [f for f in findings if f.finding_id in approved_set]
        if relevant:
            h = doc.add_heading("Approved Evidence Summary", level=2)
            for run in h.runs:
                run.font.color.rgb = NAVY_RGB
            f_table = doc.add_table(rows=len(relevant) + 1, cols=5)
            f_table.style = "Table Grid"
            headers = ["Finding ID", "Rule", "Consent", "Amount (INR)", "Title"]
            for c_idx, text in enumerate(headers):
                cell_r = f_table.rows[0].cells[c_idx].paragraphs[0].add_run(text)
                cell_r.bold = True
                cell_r.font.color.rgb = NAVY_RGB
                cell_r.font.size = Pt(9)
            for r_idx, f in enumerate(relevant, start=1):
                amt = (
                    f"Rs. {f.amount_impact_inr:,.2f}"
                    if f.amount_impact_inr is not None
                    else "—"
                )
                vals = [f.finding_id, f.rule_id, f.consent_status.value, amt, f.title]
                for c_idx, val in enumerate(vals):
                    cr = f_table.rows[r_idx].cells[c_idx].paragraphs[0].add_run(val)
                    cr.font.size = Pt(8.5)

    # Draft markdown body
    for raw_line in draft.body_markdown.splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        if line.startswith("# "):
            hp = doc.add_heading(_strip_md_bold(line[2:]), level=1)
            for run in hp.runs:
                run.font.color.rgb = NAVY_RGB
        elif line.startswith("## "):
            hp = doc.add_heading(_strip_md_bold(line[3:]), level=2)
            for run in hp.runs:
                run.font.color.rgb = NAVY_RGB
        elif line.startswith("> "):
            p = doc.add_paragraph(_strip_md_bold(line[2:]))
            for run in p.runs:
                run.italic = True
                run.font.size = Pt(9.5)
        elif line.startswith("- "):
            doc.add_paragraph(_strip_md_bold(line[2:]), style="List Bullet")
        else:
            doc.add_paragraph(_strip_md_bold(line))

    # Mandatory disclaimer footer
    disc_p = doc.add_paragraph()
    disc_p.paragraph_format.space_before = Pt(12)
    disc_run = disc_p.add_run(draft.disclaimer or MANDATORY_DISCLAIMER)
    disc_run.italic = True
    disc_run.font.size = Pt(8.5)
    disc_run.font.color.rgb = MUTED_RGB

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
