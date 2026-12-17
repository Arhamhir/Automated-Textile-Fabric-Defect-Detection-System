#!/usr/bin/env python3
"""Build the theme-matched DOCX report and convert it to PDF with LibreOffice."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
DOCS = ROOT / "docs"
OUT_DOCX = DOCS / "REPORT.docx"
OUT_PDF = DOCS / "REPORT.pdf"

INK = "0F172A"
MUTED = "5B6B82"
LINE = "E3E9F2"
ACCENT = "0F766E"
ACCENT_SOFT = "E6F4F1"
ACCENT_BRIGHT = "14B8A6"
TEAL_LIGHT = "5EEAD4"
AMBER = "B45309"
AMBER_BG = "FFF7ED"
SLATE_BG = "F1F5F9"
WHITE = "FFFFFF"
PASS = "15803D"

CONTENT_W = 6.97
FONT = "Inter"
MONO = "DejaVu Sans Mono"

TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")


# --------------------------------------------------------------------------- #
# low-level XML helpers
# --------------------------------------------------------------------------- #
def _rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def set_run_font(run, name=FONT, size=9.5, color=INK, bold=False, italic=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = _rgb(color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), name)


def shade_run(run, fill: str):
    rPr = run._element.get_or_add_rPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    rPr.append(shd)


def shade_cell(cell, fill: str):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in tcPr.findall(qn("w:shd")):
        tcPr.remove(el)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_cell_margins(cell, top=0.055, left=0.08, bottom=0.055, right=0.08):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(el)
    mar = OxmlElement("w:tcMar")
    for edge, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), str(int(val * 1440)))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


def set_table_borders(table, color=LINE, size=4):
    tblPr = table._tbl.tblPr
    for el in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(el)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        if color is None:
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def set_cell_borders(cell, spec: dict):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(el)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        if edge in spec:
            sz, color = spec[edge]
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        else:
            el.set(qn("w:val"), "nil")
        borders.append(el)
    tcPr.append(borders)


def set_fixed_layout(table, widths):
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        for el in tblPr.findall(qn(tag)):
            tblPr.remove(el)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(sum(widths) * 1440)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    grid = table._tbl.tblGrid
    for i, col in enumerate(grid.findall(qn("w:gridCol"))):
        if i < len(widths):
            col.set(qn("w:w"), str(int(widths[i] * 1440)))
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
        for idx, cell in enumerate(row.cells):
            if idx < len(widths):
                cell.width = Inches(widths[idx])


def set_cell_padding_top_bottom(cell, top, bottom):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = tcPr.find(qn("w:tcMar"))
    if mar is None:
        set_cell_margins(cell, top=top, bottom=bottom)
        return
    for edge, val in (("top", top), ("bottom", bottom)):
        el = mar.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            mar.append(el)
        el.set(qn("w:w"), str(int(val * 1440)))
        el.set(qn("w:type"), "dxa")


def para_bottom_border(p, color=LINE, sz=6, space=4):
    pPr = p._p.get_or_add_pPr()
    for el in pPr.findall(qn("w:pBdr")):
        pPr.remove(el)
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(sz))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    pPr.append(pbdr)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def add_field(paragraph, instruction, size=7.5, color=MUTED):
    def run_with(child):
        r = paragraph.add_run()
        set_run_font(r, size=size, color=color)
        r._r.append(child)
        return r

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for child in (begin, instr, sep, txt, end):
        run_with(child)


# --------------------------------------------------------------------------- #
# document building blocks
# --------------------------------------------------------------------------- #
def add_rich(p, text, size=9.5, color=INK, bold=False):
    for part in TOKEN_RE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2])
            set_run_font(r, size=size, color=color, bold=True)
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1])
            set_run_font(r, name=MONO, size=size * 0.88, color=ACCENT, bold=bold)
        else:
            r = p.add_run(part)
            set_run_font(r, size=size, color=color, bold=bold)


def spacer(doc, pts=4):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.0
    r = p.add_run("")
    set_run_font(r, size=max(1, pts * 0.5))


def add_body(doc, text, size=9.5, color=INK, after=5, before=0, keep_next=False, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.22
    pf.keep_with_next = keep_next
    if align is not None:
        p.alignment = align
    add_rich(p, text, size=size, color=color)
    return p


def add_h1(doc, num, title, new_page=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.page_break_before = new_page
    pf.space_before = Pt(0 if new_page else 15)
    pf.space_after = Pt(7)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    r = p.add_run(f"{num}  ")
    set_run_font(r, size=10.5, color=ACCENT, bold=True)
    r2 = p.add_run(title)
    set_run_font(r2, size=17, color=INK, bold=True)
    para_bottom_border(p, color=LINE, sz=8, space=5)
    return p


def add_h2(doc, title):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(9)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size=11, color=ACCENT, bold=True)
    return p


def add_bullets(doc, items, size=9.4, after=2.5, color=INK):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        pf = p.paragraph_format
        pf.left_indent = Inches(0.22)
        pf.first_line_indent = Inches(-0.15)
        pf.space_before = Pt(0)
        pf.space_after = Pt(after)
        pf.line_spacing = 1.18
        add_rich(p, item, size=size, color=color)


def add_numbered(doc, items, size=9.4, after=3):
    for idx, item in enumerate(items, 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.26)
        pf.first_line_indent = Inches(-0.26)
        pf.space_before = Pt(0)
        pf.space_after = Pt(after)
        pf.line_spacing = 1.2
        r = p.add_run(f"{idx}.  ")
        set_run_font(r, size=size, color=ACCENT, bold=True)
        add_rich(p, item, size=size, color=INK)


def table_caption(doc, num, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    r = p.add_run(f"TABLE {num}   ")
    set_run_font(r, size=7.4, color=ACCENT, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, size=8.2, color=MUTED, bold=True)


def figure_caption(doc, num, text, align=WD_ALIGN_PARAGRAPH.CENTER, before=2, after=8):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.1
    r = p.add_run(f"FIGURE {num}   ")
    set_run_font(r, size=7.3, color=ACCENT, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, size=8.0, color=MUTED)


def add_figure(doc, path, width, num, caption, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(0)
    pf.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    figure_caption(doc, num, caption, after=after)


def add_table(doc, num, caption, headers, rows, widths, aligns=None, highlight=(), size=8.3, header_size=8.0, header_bg=ACCENT, zebra=True):
    table_caption(doc, num, caption)
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, LINE, 4)
    if aligns is None:
        aligns = ["left"] * len(headers)
    align_map = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    for j, head in enumerate(headers):
        cell = table.cell(0, j)
        shade_cell(cell, header_bg)
        set_cell_margins(cell, top=0.075, bottom=0.075)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = align_map[aligns[j]]
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.05
        r = p.add_run(head)
        set_run_font(r, size=header_size, color=WHITE, bold=True)
    repeat_header(table.rows[0])
    for i, row in enumerate(rows):
        hi = i in highlight
        for j, val in enumerate(row):
            cell = table.cell(i + 1, j)
            shade_cell(cell, ACCENT_SOFT if hi else ("F7FAFC" if zebra and i % 2 == 1 else WHITE))
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = align_map[aligns[j]]
            pf = p.paragraph_format
            pf.space_before = Pt(0.5)
            pf.space_after = Pt(0.5)
            pf.line_spacing = 1.08
            bold = hi or (j == 0)
            color = ACCENT if hi and j == 0 else INK
            r = p.add_run(str(val))
            set_run_font(r, size=size, color=color, bold=bold)
    set_fixed_layout(table, widths)
    spacer(doc, 5)
    return table


def add_callout(doc, title, lines, bg=ACCENT_SOFT, border=ACCENT, title_color=ACCENT, size=9.0):
    table = doc.add_table(rows=1, cols=1)
    set_table_borders(table, None)
    cell = table.cell(0, 0)
    shade_cell(cell, bg)
    set_cell_margins(cell, top=0.13, left=0.2, bottom=0.13, right=0.18)
    set_cell_borders(cell, {"left": (24, border)})
    p = cell.paragraphs[0]
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    r = p.add_run(title.upper())
    set_run_font(r, size=7.6, color=title_color, bold=True)
    for line in lines:
        q = cell.add_paragraph()
        qf = q.paragraph_format
        qf.space_before = Pt(0)
        qf.space_after = Pt(2.5)
        qf.line_spacing = 1.2
        if line.startswith("- "):
            q.paragraph_format.left_indent = Inches(0.14)
            q.paragraph_format.first_line_indent = Inches(-0.14)
            r = q.add_run("•  ")
            set_run_font(r, size=size, color=border, bold=True)
            add_rich(q, line[2:], size=size, color=INK)
        else:
            add_rich(q, line, size=size, color=INK)
    set_fixed_layout(table, [CONTENT_W])
    spacer(doc, 6)
    return table


def add_code_block(doc, lines):
    table = doc.add_table(rows=1, cols=1)
    set_table_borders(table, None)
    cell = table.cell(0, 0)
    shade_cell(cell, INK)
    set_cell_margins(cell, top=0.14, left=0.2, bottom=0.14, right=0.18)
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(1.5)
        pf.line_spacing = 1.12
        r = p.add_run(line)
        set_run_font(r, name=MONO, size=7.9, color="E2E8F0" if not line.strip().startswith("#") else TEAL_LIGHT, bold=False)
    set_fixed_layout(table, [CONTENT_W])
    spacer(doc, 6)


# --------------------------------------------------------------------------- #
# document setup
# --------------------------------------------------------------------------- #
def build_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.left_margin = Inches(0.65)
    sec.right_margin = Inches(0.65)
    sec.top_margin = Inches(0.6)
    sec.bottom_margin = Inches(0.55)
    sec.header_distance = Inches(0.3)
    sec.footer_distance = Inches(0.28)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = _rgb(INK)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.22

    # header (non-cover pages) — a 2-cell table keeps left/right text aligned in LibreOffice
    hdr = sec.header
    hp = hdr.paragraphs[0]
    hp._element.getparent().remove(hp._element)
    ht = hdr.add_table(rows=1, cols=2, width=Inches(CONTENT_W))
    set_table_borders(ht, None)
    for idx, txt, align, color in (
        (0, "AUTOMATED TEXTILE FABRIC DEFECT DETECTION SYSTEM", WD_ALIGN_PARAGRAPH.LEFT, MUTED),
        (1, "PROJECT 9  ·  PROJECT REPORT", WD_ALIGN_PARAGRAPH.RIGHT, ACCENT),
    ):
        c = ht.cell(0, idx)
        set_cell_margins(c, top=0.0, left=0.0, bottom=0.04, right=0.0)
        set_cell_borders(c, {"bottom": (4, LINE)})
        q = c.paragraphs[0]
        q.alignment = align
        q.paragraph_format.space_before = Pt(0)
        q.paragraph_format.space_after = Pt(0)
        q.paragraph_format.line_spacing = 1.0
        r = q.add_run(txt)
        set_run_font(r, size=7.0, color=color, bold=True)
    set_fixed_layout(ht, [4.57, 2.4])
    tail = hdr.add_paragraph()
    tail.paragraph_format.space_before = Pt(0)
    tail.paragraph_format.space_after = Pt(0)
    tail.paragraph_format.line_spacing = 1.0
    set_run_font(tail.add_run(""), size=1)

    # footer (non-cover pages)
    ftr = sec.footer
    fp = ftr.paragraphs[0]
    fp._element.getparent().remove(fp._element)
    ft = ftr.add_table(rows=1, cols=2, width=Inches(CONTENT_W))
    set_table_borders(ft, None)
    lc, rc = ft.cell(0, 0), ft.cell(0, 1)
    for c in (lc, rc):
        set_cell_margins(c, top=0.05, left=0.0, bottom=0.0, right=0.0)
        set_cell_borders(c, {"top": (4, LINE)})
    q = lc.paragraphs[0]
    q.paragraph_format.space_before = Pt(0)
    q.paragraph_format.space_after = Pt(0)
    q.paragraph_format.line_spacing = 1.0
    r = q.add_run("MobileNetV3-Small  ·  leakage-aware evaluation  ·  τ* = 0.06")
    set_run_font(r, size=7.2, color=MUTED)
    q = rc.paragraphs[0]
    q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    q.paragraph_format.space_before = Pt(0)
    q.paragraph_format.space_after = Pt(0)
    q.paragraph_format.line_spacing = 1.0
    r = q.add_run("Page ")
    set_run_font(r, size=7.2, color=MUTED)
    add_field(q, "PAGE", size=7.2, color=ACCENT)
    r = q.add_run(" of ")
    set_run_font(r, size=7.2, color=MUTED)
    add_field(q, "NUMPAGES", size=7.2, color=ACCENT)
    set_fixed_layout(ft, [4.9, 2.07])
    tail = ftr.add_paragraph()
    tail.paragraph_format.space_before = Pt(0)
    tail.paragraph_format.space_after = Pt(0)
    tail.paragraph_format.line_spacing = 1.0
    set_run_font(tail.add_run(""), size=1)

    cp = doc.core_properties
    cp.title = "Automated Textile Fabric Defect Detection System — Project Report"
    cp.author = "Muhammad Arham Tahir; Muhammad Bilal; Syed Ashtar Ali Zaidi"
    cp.subject = "Project 9 — Fabric defect detection with leakage-aware evaluation"
    cp.keywords = "fabric defect detection, MobileNetV3, leakage-aware split, FastAPI, Grad-CAM"
    return doc


# --------------------------------------------------------------------------- #
# cover page
# --------------------------------------------------------------------------- #
def build_cover(doc):
    p = doc.add_paragraph()
    p.paragraph_format.tab_stops.add_tab_stop(Inches(CONTENT_W), WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run(" FD ")
    set_run_font(r, size=10.0, color=WHITE, bold=True)
    shade_run(r, ACCENT)
    r = p.add_run("   FABRIC DEFECT DETECTION")
    set_run_font(r, size=9.2, color=INK, bold=True)
    r = p.add_run("\tPROJECT 9  ·  2026")
    set_run_font(r, size=7.8, color=MUTED, bold=True)

    # hero band
    hero = doc.add_table(rows=1, cols=1)
    set_table_borders(hero, None)
    cell = hero.cell(0, 0)
    shade_cell(cell, INK)
    set_cell_margins(cell, top=0.32, left=0.36, bottom=0.30, right=0.36)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("PROJECT 9   ·   PROJECT REPORT")
    set_run_font(r, size=8.0, color=TEAL_LIGHT, bold=True)

    p = cell.add_paragraph()
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.03
    r = p.add_run("Automated Textile\nFabric Defect Detection\nSystem")
    set_run_font(r, size=31, color=WHITE, bold=True)

    p = cell.add_paragraph()
    p.paragraph_format.space_after = Pt(15)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(
        "Leakage-aware comparison of a from-scratch CNN and MobileNetV3-Small, "
        "with a live FastAPI + React inspection studio."
    )
    set_run_font(r, size=10.5, color="CBD5E1")

    p = cell.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("94.2% test accuracy   ·   0.893 macro-F1   ·   100% defect recall at τ* = 0.06")
    set_run_font(r, size=8.8, color=TEAL_LIGHT, bold=True)
    set_fixed_layout(hero, [CONTENT_W])
    spacer(doc, 16)

    # KPI cards
    kpis = [
        ("94.2%", "TEST ACCURACY", "Held-out 417-image test split"),
        ("0.893", "MACRO-F1", "9 classes, imbalance-aware"),
        ("100%", "DEFECT RECALL", "4.6% false rejects at τ*"),
        ("5.9 ms", "CPU LATENCY", "169 img/s · ~84× line headroom"),
    ]
    kt = doc.add_table(rows=1, cols=4)
    set_table_borders(kt, None)
    for i, (val, label, sub) in enumerate(kpis):
        c = kt.cell(0, i)
        shade_cell(c, "F7FAFC")
        set_cell_margins(c, top=0.15, left=0.15, bottom=0.14, right=0.12)
        set_cell_borders(c, {"top": (20, ACCENT), "left": (4, LINE), "right": (4, LINE), "bottom": (4, LINE)})
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(val)
        set_run_font(r, size=21, color=ACCENT, bold=True)
        p = c.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(label)
        set_run_font(r, size=7.2, color=INK, bold=True)
        p = c.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.12
        r = p.add_run(sub)
        set_run_font(r, size=7.5, color=MUTED)
    set_fixed_layout(kt, [1.7425] * 4)
    spacer(doc, 16)

    # team
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("PREPARED BY")
    set_run_font(r, size=7.6, color=MUTED, bold=True)
    members = [
        ("Muhammad Arham Tahir", "FA23-BAI-027"),
        ("Muhammad Bilal", "FA23-BAI-029"),
        ("Syed Ashtar Ali Zaidi", "FA23-BAI-049"),
    ]
    mt = doc.add_table(rows=1, cols=3)
    set_table_borders(mt, LINE, 4)
    for i, (name, sid) in enumerate(members):
        c = mt.cell(0, i)
        shade_cell(c, WHITE)
        set_cell_margins(c, top=0.11, left=0.14, bottom=0.11, right=0.12)
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(name)
        set_run_font(r, size=9.6, color=INK, bold=True)
        p = c.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(sid)
        set_run_font(r, name=MONO, size=8.0, color=ACCENT, bold=True)
    set_fixed_layout(mt, [CONTENT_W / 3] * 3)
    spacer(doc, 14)

    add_callout(
        doc,
        "At a glance",
        [
            "We compared a from-scratch CNN with a lightweight ImageNet-pretrained **MobileNetV3-Small** on **3,067 real production-line fabric images** across nine classes. After removing near-duplicate leakage with a grouped chronological split, the transfer model reached **94.2% test accuracy**, **0.893 macro-F1**, and **100% defect recall** at a validation-selected threshold (4.6% false rejects), while running in about **6 ms per image on CPU**.",
            "The trained checkpoint is served through **FastAPI** and a dedicated **React inspection studio** supporting drag-and-drop, file picking, direct clipboard paste, held-out test samples, a three-step inspection flow, PASS/REJECT decisions and Grad-CAM overlays.",
        ],
        size=9.2,
    )

    # compact contents block fills the cover and aids navigation
    spacer(doc, 8)
    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(0)
    rule.paragraph_format.space_after = Pt(5)
    para_bottom_border(rule, color=LINE, sz=4, space=0)
    set_run_font(rule.add_run(""), size=1)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("CONTENTS")
    set_run_font(r, size=7.6, color=MUTED, bold=True)
    sections = [
        ("01", "Objective"),
        ("02", "Dataset and leakage audit"),
        ("03", "Methodology"),
        ("04", "Results"),
        ("05", "Error analysis and Grad-CAM"),
        ("06", "Deployment: FastAPI and dashboard"),
        ("07", "Limitations and future work"),
        ("08", "Conclusion"),
        ("A", "Appendix — reproduction and files"),
    ]
    cols = [sections[:5], sections[5:]]
    ct = doc.add_table(rows=5, cols=2)
    set_table_borders(ct, None)
    for col in range(2):
        for row in range(5):
            c = ct.cell(row, col)
            set_cell_margins(c, top=0.025, left=0.0, bottom=0.025, right=0.1)
            q = c.paragraphs[0]
            q.paragraph_format.space_before = Pt(0)
            q.paragraph_format.space_after = Pt(0)
            q.paragraph_format.line_spacing = 1.0
            if row < len(cols[col]):
                num, title = cols[col][row]
                r = q.add_run(f"{num}   ")
                set_run_font(r, size=8.0, color=ACCENT, bold=True)
                r = q.add_run(title)
                set_run_font(r, size=8.6, color=INK, bold=False)
    set_fixed_layout(ct, [3.35, 3.62])


# --------------------------------------------------------------------------- #
# report body
# --------------------------------------------------------------------------- #
def build_body(doc):
    # 01 Objective
    add_h1(doc, "01", "Objective", new_page=True)
    add_body(
        doc,
        "Build a reliable fabric-defect classifier that **(a)** avoids leakage from a messy, heterogeneous dataset, "
        "**(b)** compares a conventional CNN against transfer learning fairly, **(c)** reports class-wise behaviour "
        "rather than a single accuracy number, and **(d)** provides a usable inspection demo and deployment path.",
    )

    # 02 Dataset and leakage audit
    add_h1(doc, "02", "Dataset and leakage audit")
    add_body(
        doc,
        "Source: Kaggle `ziya07/multi-class-fabric-defect-detection-dataset` (CC0). The folder is a merge of 5+ capture "
        "sources with mixed resolutions, and it has **no bounding boxes or masks**. The nine classes are strongly "
        "imbalanced — defect-free images alone account for 54.3% of the dataset.",
    )
    add_table(
        doc,
        "1",
        "Class distribution across the 3,067 images",
        ["Class", "Images", "Share", "Class", "Images", "Share"],
        [
            ["defect free", "1,666", "54.3%", "horizontal", "136", "4.4%"],
            ["stain", "398", "13.0%", "Broken stitch", "112", "3.7%"],
            ["hole", "281", "9.2%", "Needle mark", "108", "3.5%"],
            ["lines", "157", "5.1%", "Pinched fabric", "108", "3.5%"],
            ["Vertical", "101", "3.3%", "Total", "3,067", "100%"],
        ],
        [1.9, 0.78, 0.78, 1.9, 0.78, 0.83],
        aligns=["left", "right", "right", "left", "right", "right"],
        highlight=(4,),
        size=8.3,
    )
    add_callout(
        doc,
        "Why a random split is invalid",
        [
            "The data contains 17 exact-MD5 duplicate groups (34 images), `_processed` / `(1)` / `- Copy` variants, "
            "consecutive video frames (`A_*` series), 7-frame roll crops, paired clean/stained samples "
            "(`defect free/N.jpg` ↔ `stain/N.jpg`), and timestamp sessions. We build filename-derived dependency groups "
            "and keep every group inside one split; chronological sequences are split 70/15/15 in time order with "
            "**2 guard frames withheld** between train→val and val→test. Remaining images use "
            "`StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=42)`.",
        ],
        bg=ACCENT_SOFT,
        border=ACCENT,
        title_color=ACCENT,
    )
    add_table(
        doc,
        "2",
        "Leakage check: test images sharing a dependency group with train",
        ["Split strategy", "Test images sharing a group with train"],
        [
            ["Random stratified split (10 draws, mean ± std)", "23.6% ± 1.5%"],
            ["Our leakage-aware split (selected)", "0.0%"],
        ],
        [4.6, 2.37],
        aligns=["left", "right"],
        highlight=(1,),
        size=8.6,
    )
    add_callout(
        doc,
        "Final split and important caveat",
        [
            "Train **2,183** images · validation **441** · test **417** · guard withheld **26**.",
            "Some capture sources map almost one-to-one to labels (`single_capture` is exclusively defect-free; "
            "`A_video_sequence` contains only three defect types). Source-wise accuracy is therefore treated as a "
            "shortcut check, not just a score.",
        ],
        bg=AMBER_BG,
        border="D97706",
        title_color=AMBER,
    )
    add_figure(
        doc,
        FIG / "leakage_evidence.png",
        5.55,
        "1",
        "Leakage evidence: processed copies, clean/stained pairs, consecutive frames and roll crops.",
    )

    # 03 Methodology
    add_h1(doc, "03", "Methodology")
    add_bullets(
        doc,
        [
            "**Preprocess:** convert to RGB, resize once to 224×224, cache in RAM (~460 MB), ImageNet normalisation.",
            "**Augment:** random resized crop (zoom 0.7–1.0, aspect ±10%) + mild colour jitter. **No flips or rotations**, "
            "because `horizontal` and `Vertical` are distinct labels.",
            "**Imbalance:** inverse-frequency class weights computed on the training split only; used only in the "
            "`+ weights` runs.",
            "**Train four configurations, one variable at a time:**",
        ],
    )
    add_table(
        doc,
        "3",
        "Controlled training configurations",
        ["#", "Configuration", "Backbone", "Augmentation", "Class weights"],
        [
            ["1", "CNN baseline", "SimpleCNN from scratch (~0.39 M)", "no", "no"],
            ["2", "CNN + aug + weights", "same SimpleCNN", "yes", "yes"],
            ["3", "MobileNetV3 (transfer)", "ImageNet MobileNetV3-Small (~1.53 M)", "yes", "no"],
            ["4", "MobileNetV3 + weights", "same MobileNetV3-Small", "yes", "yes"],
        ],
        [0.35, 1.95, 2.2, 1.35, 1.12],
        aligns=["center", "left", "left", "center", "center"],
        highlight=(2,),
        size=8.2,
    )
    add_body(
        doc,
        "**Optimisation:** AdamW (`weight_decay=1e-4`), cosine schedule, batch size 32; CNN 15 epochs at `1e-3`; "
        "MobileNetV3 2 frozen-head warm-up epochs at `1e-3` followed by 10 fine-tune epochs at `1e-4`. The best "
        "checkpoint per model is selected on **validation macro-F1** only; the test split is evaluated once.",
    )
    add_body(
        doc,
        "**Evaluation:** per-class precision/recall/F1, confusion matrix, source-wise accuracy, Grad-CAM "
        "(qualitative), latency, and a validation-selected reject threshold on `p(defect) = 1 − p(defect free)`.",
    )

    # 04 Results
    add_h1(doc, "04", "Results")
    add_h2(doc, "4.1  Model comparison")
    add_table(
        doc,
        "4",
        "Test-split comparison of the four trained configurations",
        ["Model", "Params", "Val macro-F1", "Test acc", "Test bal. acc", "Test macro-F1", "Defect recall", "Defect-free recall"],
        [
            ["CNN baseline", "0.39 M", "0.797", "90.9%", "0.828", "0.837", "0.811", "0.958"],
            ["CNN + aug + weights", "0.39 M", "0.740", "85.6%", "0.767", "0.746", "0.749", "0.908"],
            ["MobileNetV3 (transfer) — selected", "1.53 M", "0.845", "94.2%", "0.894", "0.893", "0.883", "0.983"],
            ["MobileNetV3 + weights", "1.53 M", "0.826", "94.0%", "0.900", "0.888", "0.893", "0.958"],
        ],
        [1.82, 0.6, 0.82, 0.68, 0.8, 0.83, 0.72, 0.7],
        aligns=["left", "right", "right", "right", "right", "right", "right", "right"],
        highlight=(2,),
        size=7.7,
        header_size=7.1,
    )
    add_callout(
        doc,
        "Takeaways",
        [
            "- Transfer learning improves accuracy by **+4.5–5 pp** and macro-F1 by **+5–8 pp** over the from-scratch CNN.",
            "- On the small CNN, class weighting + augmentation **hurt** (90.9% → 85.6% accuracy); with limited capacity, "
            "minority up-weighting adds too much optimisation noise. We report this negative result.",
            "- On MobileNetV3, weighting slightly increased defect recall (0.883 → 0.893) but reduced defect-free recall "
            "(0.983 → 0.958) and macro-F1 (0.893 → 0.888), so the unweighted transfer model was selected.",
        ],
        bg="F7FAFC",
        border=ACCENT,
        title_color=ACCENT,
        size=8.8,
    )

    add_h2(doc, "4.2  Per-class performance (selected model, test split)")
    add_table(
        doc,
        "5",
        "Per-class test metrics for the selected MobileNetV3 (transfer) model",
        ["Class", "Support", "Precision", "Recall", "F1"],
        [
            ["Broken stitch", "13", "1.000", "0.615", "0.762"],
            ["Needle mark", "12", "0.706", "1.000", "0.828"],
            ["Pinched fabric", "12", "1.000", "1.000", "1.000"],
            ["Vertical", "16", "0.789", "0.938", "0.857"],
            ["defect free", "238", "0.971", "0.983", "0.977"],
            ["hole", "36", "0.944", "0.944", "0.944"],
            ["horizontal", "16", "0.923", "0.750", "0.828"],
            ["lines", "17", "0.941", "0.941", "0.941"],
            ["stain", "57", "0.926", "0.877", "0.901"],
        ],
        [2.45, 1.08, 1.14, 1.12, 1.18],
        aligns=["left", "right", "right", "right", "right"],
        highlight=(4,),
        size=8.2,
    )
    add_bullets(
        doc,
        [
            "Accuracy is dominated by 238 defect-free images; **macro-F1 (0.893)** and **balanced accuracy (0.894)** "
            "expose rare-class weakness.",
            "Rare-class test supports are only 12–16 images, so one error moves a class score by several points.",
            "Top confusions (true → predicted): `stain → defect free` (7), `Broken stitch → Needle mark` (5), "
            "`horizontal → Vertical` (4), `defect free → stain` (4); remaining pairs are single images.",
        ],
    )
    add_figure(
        doc,
        FIG / "confusion_matrix.png",
        6.45,
        "2",
        "Counts and row-normalised confusion matrices for the selected MobileNetV3 (transfer) model.",
    )

    add_h2(doc, "4.3  Source-wise accuracy (shortcut check)")
    add_table(
        doc,
        "6",
        "Accuracy by capture source on the test split",
        ["Source", "Test images", "Accuracy"],
        [
            ["single_capture", "207", "100.0%"],
            ["paired_defectfree_stain", "67", "83.6%"],
            ["numbered_with_processed", "60", "90.0%"],
            ["A_video_sequence", "37", "86.5%"],
            ["defect_free_roll", "21", "100.0%"],
            ["timestamp_chrono", "19", "100.0%"],
            ["timestamp_session", "6", "66.7%"],
        ],
        [3.4, 1.75, 1.82],
        aligns=["left", "right", "right"],
        size=8.3,
    )
    add_body(
        doc,
        "`single_capture` and `defect_free_roll` are exclusively defect-free in this dataset, so 100% there partly "
        "reflects source separation. Harder mixed sources (paired clean/stain, A-video, timestamp sessions) are the "
        "honest stress test.",
    )

    add_h2(doc, "4.4  Latency")
    add_table(
        doc,
        "8",
        "Single-image and batched inference latency (RTX 3060 laptop GPU and CPU)",
        ["Device", "Single image", "Throughput", "Batch 32 per image", "Throughput"],
        [
            ["GPU (RTX 3060 laptop)", "4.87 ms", "205 img/s", "0.19 ms", "5,393 img/s"],
            ["CPU", "5.93 ms", "169 img/s", "3.36 ms", "297 img/s"],
        ],
        [2.05, 1.12, 1.12, 1.42, 1.26],
        aligns=["left", "right", "right", "right", "right"],
        size=8.3,
    )
    add_body(
        doc,
        "A 2 fps line allows 500 ms/frame, giving ~**84× headroom** even on CPU. Production bottlenecks would be "
        "camera I/O, decoding and manual review, not classifier inference.",
    )

    add_h2(doc, "4.5  Reject threshold and calibration")
    add_body(
        doc,
        "The threshold τ is chosen on **validation only** by minimising `10 × missed defects + 1 × false reject`. "
        "This selected **τ* = 0.06**.",
    )
    add_table(
        doc,
        "7",
        "Operating rules evaluated on the held-out test split",
        ["Rule on test", "Defect recall", "Missed defects", "False reject rate", "Defect precision"],
        [
            ["Validation-selected τ* = 0.06", "100.0%", "0.0%", "4.6%", "94.2%"],
            ["Default argmax rule", "96.1%", "3.9%", "1.7%", "97.7%"],
        ],
        [2.45, 1.12, 1.1, 1.18, 1.12],
        aligns=["left", "right", "right", "right", "right"],
        highlight=(0,),
        size=8.3,
    )
    add_body(
        doc,
        "Expected calibration error (ECE) on test is **0.016**: defect probabilities are well calibrated and the "
        "operating curve has a wide flat safe region. On a real line, τ should be re-selected on that line's own "
        "labelled validation images and cost ratio.",
    )
    add_figure(
        doc,
        FIG / "threshold_tradeoff.png",
        4.35,
        "3",
        "Threshold trade-off curves on the test split; τ* is selected on validation only.",
    )

    # 05 Error analysis and Grad-CAM
    add_h1(doc, "05", "Error analysis and Grad-CAM")
    two = doc.add_table(rows=1, cols=2)
    set_table_borders(two, None)
    left, right = two.cell(0, 0), two.cell(0, 1)
    for c in (left, right):
        set_cell_margins(c, top=0.0, left=0.0, bottom=0.0, right=0.1)
        c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    p = left.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(FIG / "gradcam_examples.png"), width=Inches(2.2))
    cap = left.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(0)
    cap.paragraph_format.line_spacing = 1.08
    r = cap.add_run("FIGURE 4   ")
    set_run_font(r, size=7.0, color=ACCENT, bold=True)
    r = cap.add_run("Grad-CAM on correct and incorrect test images (qualitative only).")
    set_run_font(r, size=7.8, color=MUTED)

    add_bullets(
        right,
        [
            "**Stain vs defect-free** errors are low-contrast illumination/surface cases.",
            "**Broken stitch vs Needle mark** are visually similar seam disruptions; **Horizontal vs Vertical** are "
            "orientation mix-ups.",
            "**Grad-CAM** (no ground-truth masks exist, so qualitative only) shows attention on the seam/defect region "
            "for both correct predictions and the Broken-stitch → Needle-mark errors, suggesting the model learned "
            "relevant texture cues rather than only background style.",
            "The full error gallery is shown below; remaining mistakes follow the same three visual families.",
        ],
        size=8.9,
        after=3,
    )
    p = right.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(FIG / "misclassified_examples.png"), width=Inches(3.65))
    cap = right.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(0)
    cap.paragraph_format.line_spacing = 1.08
    r = cap.add_run("FIGURE 5   ")
    set_run_font(r, size=7.0, color=ACCENT, bold=True)
    r = cap.add_run("Misclassified test examples with true and predicted labels.")
    set_run_font(r, size=7.8, color=MUTED)
    set_fixed_layout(two, [2.4, 4.57])
    spacer(doc, 6)

    # 06 Deployment
    add_h1(doc, "06", "Deployment: FastAPI service and inspection dashboard")
    add_body(
        doc,
        "The selected checkpoint (`outputs/final_model.pt`) is served by **FastAPI** (`backend/app.py`):",
    )
    add_bullets(
        doc,
        [
            "`GET /api/health` — service status, model name, architecture, device, classes and threshold.",
            "`POST /api/predict` — multipart image upload; returns predicted class, confidence, top-3 probabilities, "
            "`p(defect)`, PASS/REJECT decision at τ*, latency, and a base64 Grad-CAM overlay.",
            "Image uploads are validated (type, size ≤ 12 MB, decodable image); inference is serialised with a lock "
            "for safe Grad-CAM hooks.",
            "The same FastAPI app serves the built React dashboard from `frontend/dist`.",
        ],
    )
    add_body(
        doc,
        "The dashboard shows the dataset audit, model comparison, per-class bars, confusions, source-wise accuracy, "
        "an interactive threshold explorer and error/Grad-CAM figures. A dedicated **Inspect fabric** studio "
        "separates the upload section, model/decision summary and inspection-result section. Users can drag-and-drop, "
        "pick a file, paste directly from the clipboard (`Ctrl+V` or the **Paste image** button), or load one of six "
        "held-out test samples. A three-step workflow, scanning animation, confidence ring and downloadable JSON "
        "result make the inspection flow feel like a real line-side tool. Soft hover lifts, scroll-reveal animations, "
        "a scrollspy navigation bar and `prefers-reduced-motion` support keep the experience responsive.",
    )
    add_code_block(
        doc,
        [
            "# backend + built UI",
            "uvicorn backend.app:app --host 0.0.0.0 --port 8000",
            "# open http://localhost:8000",
            "",
            "# or dev mode with hot reload",
            "uvicorn backend.app:app --port 8000",
            "cd frontend && npm run dev   # Vite proxies /api to port 8000",
        ],
    )
    add_figure(
        doc,
        ROOT / "docs" / "assets" / "inspect_studio.png",
        6.2,
        "6",
        "Live inspection outcome for a held-out stain sample: PASS/REJECT verdict, defect-probability meter, "
        "confidence ring, top-3 probabilities and Grad-CAM. The report palette mirrors this UI.",
    )

    # 07 Limitations
    add_h1(doc, "07", "Limitations and future work")
    add_numbered(
        doc,
        [
            "**Small rare-class test support** (12–16 images) makes per-class metrics noisy; multi-seed / group k-fold "
            "confidence intervals are future work.",
            "**Source-class correlation** means some accuracy can come from capture style; new camera/lighting setups "
            "should expect domain shift and threshold recalibration.",
            "**Compilation dataset** is not a controlled multi-line benchmark.",
            "**No localisation supervision**; Grad-CAM is qualitative only.",
            "**Single seed** (`SEED = 42`) and one split; determinism is ensured but variance is not quantified.",
            "**Inference deployment** uses a local PyTorch/FastAPI service; ONNX Runtime / TF.js in-browser inference "
            "would remove the backend dependency.",
        ],
        size=9.0,
        after=2.5,
    )
    add_body(
        doc,
        "**Next steps:** quantify variance across seeds, collect or simulate target-line validation data to recalibrate "
        "τ, explore a lightweight localisation model if masks can be annotated, and optionally export ONNX for edge "
        "deployment.",
        before=3,
    )

    # 08 Conclusion
    add_h1(doc, "08", "Conclusion")
    add_body(
        doc,
        "With a leakage-aware split and an honest held-out evaluation, a compact 1.53 M-parameter MobileNetV3-Small "
        "outperforms a from-scratch CNN on every headline metric (94.2% test accuracy, 0.893 macro-F1) while running "
        "in milliseconds. A validation-selected threshold reaches 100% defect recall at 4.6% false rejects, and the "
        "FastAPI + React stack turns the experiment into a working inspection demo.",
    )
    add_callout(
        doc,
        "Main lesson",
        [
            "**Careful dataset auditing and class-wise reporting matter as much as the model:** a random split would "
            "have inflated every score by hiding near-duplicate leakage (23.6% of test images would have shared a "
            "dependency group with training data).",
        ],
        bg=ACCENT_SOFT,
        border=ACCENT,
        title_color=ACCENT,
        size=9.2,
    )

    # Appendix
    add_h1(doc, "A", "Appendix — reproduction and files")
    add_bullets(
        doc,
        [
            "**Notebook:** `notebook/Fabric_Defect_Detection.ipynb` — executed, 31 cells, deterministic `SEED = 42`; "
            "downloads the Kaggle dataset automatically in Colab if absent.",
            "**Artifacts:** `outputs/results_summary.json` / `.md`, `splits.csv`, `test_predictions.csv`, "
            "`per_class_metrics.csv`, `source_accuracy.csv`, `threshold_analysis.json`, `timings.json`, figures in "
            "`outputs/figures/`, checkpoint `outputs/final_model.pt`.",
            "**Backend:** `backend/app.py`, `backend/requirements.txt`.",
            "**Frontend:** `frontend/src/App.jsx`, `frontend/src/styles.css`, built into `frontend/dist`; sample test "
            "images in `frontend/public/samples/`.",
            "**Deeper notes:** `docs/DATASET_ANALYSIS.md`, `docs/SOLUTION_DESIGN.md`, `docs/VIVA_NOTES.md`.",
            "**This PDF:** generated from `scripts/build_themed_report.py` as a themed DOCX and converted with "
            "LibreOffice; palette matches the inspection dashboard (`#0F766E` teal, `#0F172A` ink, soft slate surfaces).",
        ],
        size=9.1,
        after=3.5,
    )


def main():
    DOCS.mkdir(exist_ok=True)
    doc = build_document()
    build_cover(doc)
    build_body(doc)
    doc.save(OUT_DOCX)

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise SystemExit("LibreOffice is not installed")
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(DOCS), str(OUT_DOCX)],
        check=True,
        timeout=180,
    )
    if not OUT_PDF.exists():
        raise SystemExit("PDF conversion failed")
    print(f"DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.0f} KB)")
    print(f"PDF:  {OUT_PDF} ({OUT_PDF.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
