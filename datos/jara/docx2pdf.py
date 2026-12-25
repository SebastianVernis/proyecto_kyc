#!/usr/bin/env python3
"""Renderiza el informe DOCX a PDF con reportlab, respetando orden, tablas y saltos."""
import sys

from docx import Document
from docx.oxml.ns import qn
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

SRC = sys.argv[1] if len(sys.argv) > 1 else '/tmp/informe_jara.docx'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/tmp/informe_jara.pdf'

VERDE = colors.HexColor('#1F3B33')
GRIS = colors.HexColor('#55605B')
ANCHO = 21 * cm - 4.6 * cm

S = {
    'body': ParagraphStyle('body', fontName='Helvetica', fontSize=10.5, leading=14.2, spaceAfter=6,
                           alignment=TA_JUSTIFY, textColor=colors.HexColor('#111111')),
    'bullet': ParagraphStyle('bullet', fontName='Helvetica', fontSize=10.5, leading=14, spaceAfter=3,
                             leftIndent=14, bulletIndent=4, alignment=TA_LEFT),
    'h2': ParagraphStyle('h2', fontName='Helvetica-Bold', fontSize=13, leading=16, spaceBefore=14,
                         spaceAfter=6, textColor=VERDE),
    'h3': ParagraphStyle('h3', fontName='Helvetica-Bold', fontSize=11, leading=14, spaceBefore=9,
                         spaceAfter=3, textColor=VERDE),
    'title': ParagraphStyle('title', fontName='Helvetica-Bold', fontSize=23, leading=28, spaceAfter=10,
                            textColor=VERDE),
    'sub': ParagraphStyle('sub', fontName='Helvetica', fontSize=12, leading=16, textColor=GRIS, spaceAfter=10),
    'kicker': ParagraphStyle('kicker', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=GRIS,
                             spaceAfter=8),
    'nota': ParagraphStyle('nota', fontName='Helvetica-Oblique', fontSize=8.8, leading=11.5, spaceAfter=8,
                           textColor=GRIS, alignment=TA_LEFT),
    'cell': ParagraphStyle('cell', fontName='Helvetica', fontSize=9, leading=11.5),
    'cellh': ParagraphStyle('cellh', fontName='Helvetica-Bold', fontSize=9, leading=11.5,
                            textColor=colors.white),
    'cellr': ParagraphStyle('cellr', fontName='Helvetica', fontSize=9, leading=11.5, alignment=TA_RIGHT),
    'cellc': ParagraphStyle('cellc', fontName='Helvetica', fontSize=9, leading=11.5, alignment=TA_CENTER),
    'cellhc': ParagraphStyle('cellhc', fontName='Helvetica-Bold', fontSize=9, leading=11.5,
                             textColor=colors.white, alignment=TA_CENTER),
}


def has_page_break(p):
    for br in p._p.iter(qn('w:br')):
        if br.get(qn('w:type')) == 'page':
            return True
    return False


def run_props(p):
    runs = [r for r in p.runs if r.text.strip()]
    if not runs:
        return None, False
    r = runs[0]
    size = r.font.size.pt if r.font.size else 10.5
    return size, bool(r.bold)


def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def celda_tabla(tbl):
    def fill_de(row, col=0):
        tc = row.cells[col]._tc
        tcPr = tc.tcPr
        if tcPr is None:
            return None
        shd = tcPr.find(qn('w:shd'))
        return shd.get(qn('w:fill')) if shd is not None else None

    primera_sombreada = fill_de(tbl.rows[0]) not in (None, 'auto', 'FFFFFF')
    es_dato = (len(tbl.rows) > 1) and not primera_sombreada
    data, aligns = [], []
    for i, row in enumerate(tbl.rows):
        cells = []
        al = []
        for j, c in enumerate(row.cells):
            txt = ' '.join(par.text for par in c.paragraphs).strip()
            p0 = c.paragraphs[0]
            a = p0.alignment
            if i == 0 and es_dato:
                st = S['cellhc'] if j else S['cellh']
            elif a is not None and a.value == 2:  # right
                st = S['cellr']
            elif a is not None and a.value == 1:
                st = S['cellc']
            else:
                st = S['cell']
            cells.append(Paragraph(esc(txt), st))
            al.append(st.alignment)
        data.append(cells)
        aligns.append(al)
    widths = None
    if tbl.columns:
        try:
            ws = [c.width.cm for c in tbl.columns]
            if all(ws) and sum(ws) > 5:
                scale = ANCHO / cm / sum(ws)
                widths = [w * scale * cm for w in ws]
        except Exception:
            widths = None
    t = Table(data, colWidths=widths, repeatRows=1 if es_dato else 0, hAlign='CENTER')
    estilo = [
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#B9C4BF')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
    ]
    if es_dato:
        estilo.append(('BACKGROUND', (0, 0), (-1, 0), VERDE))
    for r in range(0, len(data)):
        f = fill_de(tbl.rows[r])
        if f not in (None, 'auto', 'FFFFFF'):
            estilo.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor('#' + f)))
    t.setStyle(TableStyle(estilo))
    return t


def build():
    doc = Document(SRC)
    story = []
    body = doc.element.body
    idx = 0
    tbls = {id(t._tbl): t for t in doc.tables}
    for child in body.iterchildren():
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            from docx.text.paragraph import Paragraph as DP
            p = DP(child, doc)
            txt = p.text.strip()
            if has_page_break(p):
                story.append(PageBreak())
                if not txt:
                    continue
            if not txt:
                story.append(Spacer(1, 5))
                continue
            estilo = p.style.name
            size, bold = run_props(p)
            if estilo == 'List Bullet':
                story.append(Paragraph(esc(txt), S['bullet'], bulletText='•'))
            elif size and size >= 20:
                story.append(Paragraph(esc(txt), S['title']))
            elif size and 11.5 <= size < 20 and not bold:
                story.append(Paragraph(esc(txt), S['sub']))
            elif bold and size and size >= 12.5:
                story.append(Paragraph(esc(txt), S['h2']))
            elif bold and size and size >= 10.8:
                story.append(Paragraph(esc(txt), S['h3']))
            elif bold and size and size < 10:
                story.append(Paragraph(esc(txt), S['kicker']))
            elif p.runs and p.runs[0].italic and size and size < 9.5:
                story.append(Paragraph(esc(txt), S['nota']))
            else:
                story.append(Paragraph(esc(txt), S['body']))
        elif tag == 'tbl':
            t = tbls.get(id(child))
            if t is not None:
                story.append(celda_tabla(t))
                story.append(Spacer(1, 7))
        idx += 1

    def pie(canvas, docu):
        canvas.saveState()
        canvas.setFont('Helvetica', 7.5)
        canvas.setFillColor(GRIS)
        canvas.drawCentredString(A4[0] / 2, 1.25 * cm,
                                 f'Auditoría de publicidad digital · Salomón Jara Cruz · página {canvas.getPageNumber()}')
        canvas.restoreState()

    docpdf = BaseDocTemplate(OUT, pagesize=A4, leftMargin=2.3 * cm, rightMargin=2.3 * cm,
                             topMargin=2.3 * cm, bottomMargin=2.3 * cm,
                             title='Auditoría de publicidad digital — Salomón Jara Cruz',
                             author='Auditoría de datos públicos')
    frame = Frame(docpdf.leftMargin, docpdf.bottomMargin, docpdf.width, docpdf.height, id='normal')
    docpdf.addPageTemplates([PageTemplate(id='p', frames=[frame], onPage=pie)])
    docpdf.build(story)
    print('PDF listo:', OUT)


if __name__ == '__main__':
    build()
