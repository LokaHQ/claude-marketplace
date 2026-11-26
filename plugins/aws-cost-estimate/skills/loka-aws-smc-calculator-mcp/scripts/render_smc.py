#!/usr/bin/env python3
"""Render an AWS SMC (Simple Monthly Calculator) estimate from a single intermediate.

Reads one `line_items.json` and writes BOTH artifacts from it, so the spreadsheet
and the document can never disagree:
  - {client}_smc_calculator.xlsx  — editable itemised calculator with live total formulas
  - {client}_smc_estimate.docx    — formatted estimate mirroring the AWS Pricing Calculator export

The JSON is the single source of truth. Totals are always recomputed here from the
line items (upfront sum, monthly sum, 12-month = upfront + monthly * months) — never
trusted from the input — so the two renders are guaranteed consistent.

Usage:
  uv run --with openpyxl --with python-docx python render_smc.py line_items.json [out_dir]

Intermediate schema (line_items.json):
{
  "client_name": "Example Client",          # used for output filenames
  "project_name": "Example Project",         # shown on both artifacts
  "currency": "USD",
  "months": 12,                              # term for the total-cost column
  "export_date": "MM/DD/YYYY",               # free text, shown verbatim
  "line_items": [
    {
      "name": "Amazon Simple Storage Service (S3)",
      "group": "Example Group",              # workstream / architecture component
      "region": "US West (Oregon)",
      "description": "Short label",
      "config_summary": "S3 Standard storage (6 GB) ...",
      "upfront": 0.0,                         # USD, computed by the caller from MCP pricing
      "monthly": 0.0,                         # USD, computed by the caller from MCP pricing
      "assumptions": ["text [ASSUMED-DEFAULT]"],  # optional; flagged inferred inputs
      "pricing_basis": "AmazonS3 / formula / MCP refs"  # optional; how the cost was derived
    }
  ]
}
"""

import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor

# --- AWS Pricing Calculator export palette (neutral, matches the familiar estimate look) ---
HEADER_FILL = PatternFill(start_color="232F3E", end_color="232F3E", fill_type="solid")  # AWS squid ink
SUMMARY_FILL = PatternFill(start_color="EAEDED", end_color="EAEDED", fill_type="solid")  # light gray
TOTAL_FILL = PatternFill(start_color="FF9900", end_color="FF9900", fill_type="solid")  # AWS orange
WHITE = "FFFFFF"
ORANGE_RGB = RGBColor(0xFF, 0x99, 0x00)
INK_RGB = RGBColor(0x23, 0x2F, 0x3E)

THIN = Side(style="thin", color="BBBBBB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# xlsx column order -> (header, width)
COLUMNS = [
    ("Name", 30),
    ("Group", 24),
    ("Region", 18),
    ("Description", 26),
    ("Config summary", 60),
    ("Upfront (USD)", 14),
    ("Monthly (USD)", 14),
    ("12-mo (USD)", 14),
    ("Assumptions", 40),
    ("Pricing basis", 40),
]


def _totals(items, months):
    upfront = round(sum(float(i.get("upfront", 0) or 0) for i in items), 2)
    monthly = round(sum(float(i.get("monthly", 0) or 0) for i in items), 2)
    total = round(upfront + monthly * months, 2)
    return upfront, monthly, total


def build_xlsx(data, out_path):
    items = data["line_items"]
    months = int(data.get("months", 12))
    wb = Workbook()
    ws = wb.active
    ws.title = "SMC"

    # --- Title + estimate summary block ---
    ws["A1"] = f"{data.get('client_name', '')} — {data.get('project_name', '')}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"AWS SMC estimate | Export date: {data.get('export_date', '')} | Currency: {data.get('currency', 'USD')}"
    ws["A2"].font = Font(italic=True, size=10, color="666666")

    up, mo, tot = _totals(items, months)
    ws["A4"] = "Estimate summary"
    ws["A4"].font = Font(bold=True, size=12)
    summary = [("Upfront cost", up), ("Monthly cost", mo), (f"Total {months} months cost", tot)]
    for idx, (label, _val) in enumerate(summary):
        c_label = ws.cell(row=5, column=1 + idx * 2, value=label)
        c_label.font = Font(bold=True)
        c_label.fill = SUMMARY_FILL

    header_row = 7
    first_data_row = header_row + 1

    # Summary value cells reference the totals row (set after we know it).
    # --- Detailed estimate table ---
    for col_idx, (title, width) in enumerate(COLUMNS, start=1):
        c = ws.cell(row=header_row, column=col_idx, value=title)
        c.font = Font(bold=True, color=WHITE)
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    r = first_data_row
    for it in items:
        vals = [
            it.get("name", ""),
            it.get("group", ""),
            it.get("region", ""),
            it.get("description", ""),
            it.get("config_summary", ""),
            round(float(it.get("upfront", 0) or 0), 2),
            round(float(it.get("monthly", 0) or 0), 2),
            None,  # 12-mo formula
            "\n".join(it.get("assumptions", []) or []),
            it.get("pricing_basis", ""),
        ]
        for col_idx, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=col_idx, value=v)
            c.border = BORDER
            c.alignment = Alignment(vertical="top", wrap_text=col_idx in (4, 5, 9, 10))
            if col_idx in (6, 7, 8):
                c.number_format = "#,##0.00"
        # live 12-month formula: upfront + monthly * months
        ws.cell(row=r, column=8).value = f"=F{r}+G{r}*{months}"
        r += 1

    # --- Totals row with SUM formulas (live) ---
    last = r - 1
    total_row = r
    tcell = ws.cell(row=total_row, column=1, value="TOTAL")
    tcell.font = Font(bold=True, color=WHITE)
    tcell.fill = TOTAL_FILL
    for col_idx in range(2, 6):
        ws.cell(row=total_row, column=col_idx).fill = TOTAL_FILL
    for col_letter, col_idx in (("F", 6), ("G", 7), ("H", 8)):
        c = ws.cell(row=total_row, column=col_idx,
                    value=f"=SUM({col_letter}{first_data_row}:{col_letter}{last})")
        c.font = Font(bold=True, color=WHITE)
        c.fill = TOTAL_FILL
        c.number_format = "#,##0.00"
        c.border = BORDER

    # Wire summary value cells to the totals row so the summary stays live too.
    ws.cell(row=6, column=1, value=f"=F{total_row}").number_format = "#,##0.00"
    ws.cell(row=6, column=3, value=f"=G{total_row}").number_format = "#,##0.00"
    ws.cell(row=6, column=5, value=f"=H{total_row}").number_format = "#,##0.00"
    for col in (1, 3, 5):
        ws.cell(row=6, column=col).font = Font(bold=True)

    ws.freeze_panes = f"A{first_data_row}"
    wb.save(out_path)


def _set_cell_shading(cell, color_hex):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color_hex)
    shd.set(qn("w:val"), "clear")
    cell._tc.get_or_add_tcPr().append(shd)


def _hdr_cell(cell, text):
    cell.text = ""
    run = cell.paragraphs[0].add_run(text)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    run.font.size = Pt(10)
    _set_cell_shading(cell, "232F3E")


def build_docx(data, out_path):
    items = data["line_items"]
    months = int(data.get("months", 12))
    up, mo, tot = _totals(items, months)
    cur = data.get("currency", "USD")

    doc = Document()
    doc.styles["Normal"].font.size = Pt(10)

    title = doc.add_paragraph()
    run = title.add_run(f"{data.get('client_name', '')} — {data.get('project_name', '')}")
    run.font.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = INK_RGB
    sub = doc.add_paragraph()
    s = sub.add_run(f"AWS SMC estimate  ·  Export date: {data.get('export_date', '')}")
    s.font.italic = True
    s.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    doc.add_heading("Estimate summary", level=1)
    st = doc.add_table(rows=1, cols=3)
    st.alignment = 1
    for i, (label, val) in enumerate(
        [("Upfront cost", up), ("Monthly cost", mo), (f"Total {months} months cost", tot)]
    ):
        cell = st.rows[0].cells[i]
        p = cell.paragraphs[0]
        p.add_run(f"{label}\n").bold = True
        big = p.add_run(f"{val:,.2f} {cur}")
        big.font.size = Pt(13)
        big.font.color.rgb = ORANGE_RGB
        _set_cell_shading(cell, "EAEDED")

    doc.add_heading("Detailed estimate", level=1)
    for it in items:
        t = doc.add_table(rows=2, cols=5)
        t.style = "Table Grid"
        labels = ["Name", "Group", "Region", "Upfront cost", "Monthly cost"]
        values = [
            it.get("name", ""),
            it.get("group", ""),
            it.get("region", ""),
            f"{float(it.get('upfront', 0) or 0):,.2f} {cur}",
            f"{float(it.get('monthly', 0) or 0):,.2f} {cur}",
        ]
        for i, lab in enumerate(labels):
            _hdr_cell(t.rows[0].cells[i], lab)
        for i, v in enumerate(values):
            t.rows[1].cells[i].text = v
        desc = it.get("description", "") or "-"
        p = doc.add_paragraph()
        p.add_run("Description: ").bold = True
        p.add_run(desc)
        p = doc.add_paragraph()
        p.add_run("Config summary: ").bold = True
        p.add_run(it.get("config_summary", ""))
        doc.add_paragraph("")

    # --- Assumptions appendix: every flagged default in one place ---
    flagged = [(it.get("name", ""), a) for it in items for a in (it.get("assumptions", []) or [])]
    if flagged:
        doc.add_heading("Assumptions & inferred inputs", level=1)
        note = doc.add_paragraph()
        note.add_run(
            "Values marked [ASSUMED-DEFAULT] were not specified in the SOW and use "
            "industry defaults. Verify before sharing with the client."
        ).italic = True
        for name, a in flagged:
            doc.add_paragraph(f"{name}: {a}", style="List Bullet")

    doc.add_heading("Acknowledgement", level=2)
    ack = doc.add_paragraph(
        "This estimate is generated from the AWS Price List API and provides only an "
        "estimate of AWS fees. It excludes taxes and depends on actual usage."
    )
    ack.runs[0].font.size = Pt(8)
    ack.runs[0].font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    doc.save(out_path)


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: render_smc.py line_items.json [out_dir]")
    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else src.parent
    data = json.loads(src.read_text())
    slug = (data.get("client_name") or "client").lower().replace(" ", "_")
    xlsx_path = out_dir / f"{slug}_smc_calculator.xlsx"
    docx_path = out_dir / f"{slug}_smc_estimate.docx"
    build_xlsx(data, xlsx_path)
    build_docx(data, docx_path)
    up, mo, tot = _totals(data["line_items"], int(data.get("months", 12)))
    print(f"wrote {xlsx_path}")
    print(f"wrote {docx_path}")
    print(f"totals: upfront={up:,.2f} monthly={mo:,.2f} {data.get('months', 12)}mo={tot:,.2f}")


if __name__ == "__main__":
    main()
