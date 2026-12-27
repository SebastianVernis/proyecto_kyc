#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reportlib.py — helpers compartidos de los dos informes de Memelero (PDF fpdf2 + DOCX + diagrama PIL)."""
import os

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FUENTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FUENTE_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


class Informe(FPDF):
    def __init__(self, titulo, pie):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.titulo = titulo
        self.pie = pie
        self.set_author("")
        self.set_creator("")
        self.set_producer("")
        self.set_subject("")
        self.set_keywords("")
        self.set_auto_page_break(False)
        self.set_margins(14, 14, 14)
        self.add_page()
        self.add_font("D", "", FUENTE)
        self.add_font("D", "B", FUENTE_B)
        self.alias_nb_pages()
        self.BOT = self.h - 16

    @property
    def ancho(self):
        return self.w - self.l_margin - self.r_margin

    def footer(self):
        self.set_y(-12)
        self.set_font("D", "", 7.5)
        self.set_text_color(130)
        f = self.pie.replace("{p}", str(self.page_no()))
        self.cell(0, 5, f, align="C")

    # ---------- utilidades ----------
    def need(self, h):
        if self.get_y() + h > self.BOT:
            self.add_page()

    def h1(self, t):
        self.need(20)
        self.ln(5)
        self.set_font("D", "B", 14)
        self.set_text_color(20, 45, 110)
        self.multi_cell(0, 8, t, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0)
        self.ln(2.6)

    def h2(self, t):
        self.need(16)
        self.ln(3)
        self.set_font("D", "B", 11)
        self.set_text_color(40, 70, 140)
        self.multi_cell(0, 6.5, t, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0)
        self.ln(0.5)

    def para(self, t, size=9.5):
        self.set_font("D", "", size)
        lines = self.multi_cell(0, 5.2, t, align="L", dry_run=True, output="LINES")
        self.need(len(lines) * 5.2 + 2)
        self.multi_cell(0, 5.2, t, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def kv(self, rows):
        lw = 52
        vw = self.ancho - lw
        for k, v in rows:
            self.set_font("D", "B", 9.5)
            kn = len(self.multi_cell(lw - 3, 5.2, k, align="L", dry_run=True, output="LINES"))
            self.set_font("D", "", 9.5)
            vn = len(self.multi_cell(vw - 1.5, 5.2, str(v), align="L", dry_run=True, output="LINES"))
            h = max(kn, vn, 1) * 5.2 + 1.9
            if self.get_y() + h > self.BOT:
                self.add_page()
            y0 = self.get_y()
            self.set_fill_color(238, 242, 250)
            self.rect(14, y0, lw, h, "F")
            self.set_font("D", "B", 9.5)
            self.set_xy(15.5, y0 + 0.9)
            self.multi_cell(lw - 3, 5.2, k, align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
            self.set_xy(14 + lw + 1.5, y0 + 0.9)
            self.set_font("D", "", 9.5)
            self.multi_cell(vw - 1.5, 5.2, str(v), align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_y(y0 + h)

    def tabla(self, head, rows, widths, fs=8.3, lh=4.6):
        s = self.ancho / sum(widths)
        widths = [w * s for w in widths]

        def head_row():
            hs = [len(self.multi_cell(w - 2.4, lh, str(c), align="L", dry_run=True, output="LINES")) for c, w in zip(head, widths)]
            hh = lh * max(hs) + 2.6
            self.set_font("D", "B", fs)
            self.set_fill_color(30, 60, 120)
            self.set_text_color(255)
            y0 = self.get_y()
            self.rect(14, y0, self.ancho, hh, "F")
            x = 14
            for c, w in zip(head, widths):
                self.set_xy(x + 1.2, y0 + 1.2)
                self.multi_cell(w - 2.4, lh, str(c), align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
                x += w
            self.set_xy(14, y0 + hh)
            self.set_text_color(0)

        self.need(lh + 8)
        head_row()
        fill = False
        for row in rows:
            self.set_font("D", "", fs)
            ls = [len(self.multi_cell(w - 2.4, lh, str(c), align="L", dry_run=True, output="LINES")) for c, w in zip(row, widths)]
            rh = lh * max(ls) + 2.6 + lh * 0.9
            if self.get_y() + rh > self.BOT:
                self.add_page()
                head_row()
            y0 = self.get_y()
            if fill:
                self.set_fill_color(243, 246, 252)
                self.rect(14, y0, self.ancho, rh, "F")
            x = 14
            for c, w in zip(row, widths):
                self.set_xy(x + 1.2, y0 + 1.2)
                self.multi_cell(w - 2.4, lh, str(c), align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
                x += w
            self.set_xy(14, y0 + rh)
            fill = not fill
        self.ln(2)

    def portada(self, kicker, titulo, subtitulo, datos):
        self.set_fill_color(20, 45, 110)
        self.rect(0, 0, 210, 34, "F")
        self.set_text_color(255)
        self.set_font("D", "B", 9)
        self.set_xy(14, 12)
        self.cell(0, 6, kicker.upper())
        self.set_xy(14, 44)
        self.set_text_color(20, 45, 110)
        self.set_font("D", "B", 20)
        self.multi_cell(0, 9.5, titulo, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(60)
        self.set_font("D", "B", 12)
        self.multi_cell(0, 7, subtitulo, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0)
        self.set_font("D", "", 10)
        self.ln(2)
        for k, v in datos:
            self.set_font("D", "B", 10)
            self.cell(48, 5.6, k)
            self.set_font("D", "", 10)
            self.multi_cell(0, 5.6, v, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(3)
        self.set_draw_color(20, 45, 110)
        self.set_line_width(0.6)
        self.line(14, self.get_y(), 196, self.get_y())
        self.ln(4)


# ---------------- DOCX ----------------
def docx_base(titulo, encabezado, fecha):
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    sec.left_margin = sec.right_margin = Cm(1.7)
    hp = sec.header.paragraphs[0]
    hp.text = encabezado
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for r in hp.runs:
        r.font.size = Pt(8)
        r.font.color.rgb = RGBColor(0x78, 0x82, 0x96)
    cp = doc.core_properties
    cp.author = ""
    cp.last_modified_by = ""
    cp.comments = ""
    cp.category = ""
    cp.subject = ""
    cp.keywords = ""
    cp.title = ""
    return doc


def d_h(doc, text, size=15, color=(0x14, 0x2D, 0x6E), space=8):
    from docx.shared import Pt, RGBColor
    hh = doc.add_paragraph()
    hh.paragraph_format.space_before = Pt(space)
    hh.paragraph_format.space_after = Pt(3)
    r = hh.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor(*color)
    return hh


def d_p(doc, text, bullet=False):
    from docx.shared import Cm, Pt
    pp = doc.add_paragraph(text)
    pp.paragraph_format.space_after = Pt(3)
    if bullet:
        pp.paragraph_format.left_indent = Cm(0.6)
    return pp


def d_kv(doc, rows):
    from docx.shared import Pt
    for k, v in rows:
        pp = doc.add_paragraph()
        pp.paragraph_format.space_after = Pt(2)
        r = pp.add_run(k + ": ")
        r.bold = True
        pp.add_run(str(v))


def d_tab(doc, head, rows, widths_cm, fs=8.5):
    from docx.shared import Pt, Cm, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.autofit = False
    for i, c in enumerate(t.rows[0].cells):
        c.text = ""
        rr = c.paragraphs[0].add_run(str(head[i]))
        rr.bold = True
        rr.font.size = Pt(9)
        rr.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        sh = OxmlElement("w:shd")
        sh.set(qn("w:val"), "clear")
        sh.set(qn("w:fill"), "1E3C78")
        c._tc.get_or_add_tcPr().append(sh)
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            rr = cells[i].paragraphs[0].add_run(str(val))
            rr.font.size = Pt(fs)
            if ri % 2 == 1:
                sh = OxmlElement("w:shd")
                sh.set(qn("w:val"), "clear")
                sh.set(qn("w:fill"), "EEF2FA")
                cells[i]._tc.get_or_add_tcPr().append(sh)
    for row in t.rows:
        for i, c in enumerate(row.cells):
            c.width = Cm(widths_cm[i])
    return t
