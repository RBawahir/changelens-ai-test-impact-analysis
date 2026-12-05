"""Shared helpers for python-docx and openpyxl output."""
from __future__ import annotations

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NAVY = "1F3864"
YELLOW = "FFF2CC"
GREEN = "E2EFDA"
GREY = "E7E6E6"
RED = "FCE4E4"


def new_document(landscape: bool = True, header_text: str = "") -> Document:
    d = Document()
    sec = d.sections[0]
    if landscape:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Inches(11), Inches(8.5)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(0.7))
    st = d.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(9.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    for name, size in (("Title", 20), ("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 10.5)):
        s = d.styles[name]
        s.font.name = "Arial"
        s.font.size = Pt(size)
        s.font.color.rgb = RGBColor.from_string(NAVY)
        s.font.bold = True
    if header_text:
        p = sec.header.paragraphs[0]
        p.text = header_text
        p.runs[0].font.size = Pt(8)
        p.runs[0].font.color.rgb = RGBColor(0x80, 0x80, 0x80)
    _page_number_footer(sec)
    return d


def _page_number_footer(section) -> None:
    p = section.footer.paragraphs[0]
    p.alignment = 1
    run = p.add_run("Page ")
    run.font.size = Pt(8)
    r = p.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r._r.append(el)
    r.font.size = Pt(8)


def shade(cell, hex_fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def add_table(d: Document, header: list[str], rows: list[list], widths: list[float] | None = None,
              fills: list[str | None] | None = None, cell_fills: list[list[str | None]] | None = None,
              font_size: float = 8.0):
    t = d.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(str(h))
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], NAVY)
    # repeat header row on each page
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    trPr.append(th)
    for ri, r in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run("" if v is None else str(v))
            run.font.size = Pt(font_size)
            fill = None
            if cell_fills and cell_fills[ri][i]:
                fill = cell_fills[ri][i]
            elif fills and fills[ri]:
                fill = fills[ri]
            if fill:
                shade(cells[i], fill)
    if widths:
        set_widths(t, widths)
    d.add_paragraph()
    return t


def set_widths(t, widths: list[float]) -> None:
    """Fixed layout with explicit grid and cell widths (honoured by Word and LibreOffice)."""
    t.autofit = False
    tblPr = t._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    grid = t._tbl.tblGrid
    for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
        if i < len(widths):
            gc.set(qn("w:w"), str(int(widths[i] * 1440)))
    for row in t.rows:
        for i, w in enumerate(widths):
            if i < len(row.cells):
                row.cells[i].width = Inches(w)


def bullet(d: Document, text: str, bold_prefix: str = "") -> None:
    p = d.add_paragraph(style="List Bullet")
    if bold_prefix:
        p.add_run(bold_prefix).bold = True
    p.add_run(text)


def banner(d: Document, text: str, fill: str = RED) -> None:
    t = d.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    c = t.rows[0].cells[0]
    c.text = ""
    r = c.paragraphs[0].add_run(text)
    r.bold = True
    r.font.size = Pt(10)
    shade(c, fill)
    d.add_paragraph()


def j(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, bool):
        return "Yes" if v else "No"
    return str(v)


# ---- openpyxl ----
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def xl_sheet(wb, title: str, header: list[str], rows: list[list], widths: list[int] | None = None,
             fills: list[str | None] | None = None, cell_fills: list[list[str | None]] | None = None, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title[:31]
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.border = BORDER
    for ri, r in enumerate(rows):
        ws.append([j(v) if isinstance(v, (list, tuple, bool)) else v for v in r])
        for ci, c in enumerate(ws[ws.max_row]):
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
            f = (cell_fills[ri][ci] if cell_fills and cell_fills[ri][ci] else None) or (fills[ri] if fills else None)
            if f:
                c.fill = PatternFill("solid", fgColor=f)
    for i, w in enumerate(widths or [18] * len(header), start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(header))}{len(rows) + 1}"
    return ws
