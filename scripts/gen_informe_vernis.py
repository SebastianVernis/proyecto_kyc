#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generador de informe para: VERNIS MORA SEBASTIAN
CURP: VEMS980714HDFRRB04
NSS: 42149805758
Entrega: PDF + DOCX en el directorio reportes/ del proyecto.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fpdf import FPDF
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

REPORTES = Path("/mnt/disco2/projects/kyc/proyecto_kyc/reportes")
REPORTES.mkdir(parents=True, exist_ok=True)

STEM = "VERNIS_MORA_SEBASTIAN_mapeo"
PDF_PATH = REPORTES / (STEM + ".pdf")
DOCX_PATH = REPORTES / (STEM + ".docx")

AZUL_OSCURO = RGBColor(0x1E, 0x3C, 0x78)
AZUL_CLARO  = RGBColor(0xEE, 0xF2, 0xFA)
GRIS_TEXTO  = RGBColor(0x33, 0x33, 0x33)
BLANCO      = RGBColor(0xFF, 0xFF, 0xFF)
ROJO_ACENTO = RGBColor(0xB5, 0x43, 0x2D)

SUJETO = {
    "nombre": "SEBASTIAN VERNIS MORA",
    "curp": "VEMS980714HDFRRB04",
    "nss": "42149805758",
    "rfc": None,
    "fecnac": "1998-07-14",
    "sexo": "H",
    "domicilio_padron": "C MEDANOS 206, COL LAS AGUILAS, CP 01710, CDMX",
    "entidad_nacimiento": "CDMX (nac=9)",
}

PRESENCIA_BASES = [
    ("padron.duckdb (INE)", "SI", "CURP exacto - 1 fila"),
    ("padron_v1.duckdb", "SI", "Gemelo de contenido de padron.duckdb"),
    ("ine_2018.duckdb (Df2 y Df4)", "SI", "CURP exacto - 2 filas (dos esquemas DF)"),
    ("imss_asegurados.duckdb", "SI", "2 registros patronales (Y523734110, Y546355710) - NSS 42149805758"),
    ("imss_asegurados_v1.duckdb", "SI", "Gemelo de contenido"),
    ("imss_segmentacion.duckdb", "NO", "CURP no presente (solo Juan Pablo VERNIS MORA)"),
    ("cfe.duckdb", "NO", "Sin medidor a su nombre en COL LAS AGUILAS"),
    ("telcel1_master / telcel_mexico_master", "NO", "CURP no presente"),
    ("att.duckdb", "NO", "Sin coincidencia por apellidos VERNIS MORA"),
    ("repuve.duckdb", "NO", "Sin vehiculo a su nombre"),
    ("issste.duckdb", "NO", "Sin coincidencia (sin columna CURP en ISSSTE)"),
    ("covid23_master.duckdb", "NO", "Sin registro clinico a su nombre"),
    ("bancos (amex, bancomer, bancoppel, banorte, citibanamex, hsbc, santander v1-v7, clavijero, docentes, hospital_angeles)", "NO", "Sin cuenta a su nombre"),
    ("empleadores.duckdb", "NO", "Sin registro como empleador"),
    ("fotos.duckdb", "NO", "Sin fotos asociadas a RFC"),
]

HISTORIAL_LABORAL = [
    {
        "registro_patron": "Y523734110",
        "nss": "42149805758",
        "empleador": "PROFIELECTRA LATAM SA DE CV",
        "domicilio_patron": "RIO SAN JOAQUIN 406 INT PISO 3 OFICINA 3, MIGUEL HIDALGO, CDMX, CP 11529",
        "giro": "VENTA DE PAQUETES DE COMUNICACION",
        "sueldo": "262.33 pesos por dia",
    },
    {
        "registro_patron": "Y546355710",
        "nss": "42149805758",
        "empleador": "DOCTORALIA MEXICO SA DE CV",
        "domicilio_patron": "MANUEL AVILA CAMACHO 118 P 19 L DE CHAPUL, MIGUEL HIDALGO, CP 11000",
        "giro": "CREACION Y DIFUSION DE CONTENIDO EXCLUSIVO",
        "sueldo": "476.07 pesos por dia",
    },
]

HERMANO = {
    "nombre": "JUAN PABLO VERNIS MORA",
    "curp": "VEMJ951016HDFRRN04",
    "fecnac": "1995-10-16",
    "domicilio": "C GUILLERMO PRIETO 57 INT H 401, COL JAMAICA, CP 15800, CDMX",
    "nss": "12129542317",
    "empleos": [
        {"empleador": "CALL CENTER SERVICES SA DE CV", "rfc": "CCS0902243E5",
         "domicilio": "PASEO DE LA REFORMA 99 PISO 20 Y 21, CUAUHTEMOC, CP 06030",
         "giro": "SERVICIO DE ATENCION DE LLAMADAS TELEFONICAS"},
        {"empleador": "UNAM LICENCIATURA", "rfc": "-",
         "domicilio": "9 PISO DE TORRE RECTORIA CD UNIVERSITARIA, COYOACAN, CP 04510",
         "giro": "EDUCACION"},
    ],
}

VINCULOS_INFERIDOS = [
    {
        "tipo": "Hermano (apellidos compuestos identicos)",
        "sujeto": "JUAN PABLO VERNIS MORA",
        "curp": "VEMJ951016HDFRRN04",
        "nac": "1995-10-16",
        "evidencia": "Mismo paterno (VERNIS) y materno (MORA) en padron.duckdb; ambos nacidos en CDMX (nac=9); domicilios distintos - no co-residentes actuales",
        "grado": "Inferido por identidad de apellidos compuestos",
    },
    {
        "tipo": "Co-residencia en C MEDANOS 206",
        "sujeto": "BALBINA VASQUEZ PEREZ",
        "curp": "VAPB840627MOCSRL07",
        "nac": "1984-06-27",
        "evidencia": "Mismo domicilio exacto (calle MEDANOS, ext 206, COL LAS AGUILAS, CP 01710) en padron.duckdb",
        "grado": "Inferido por domicilio identico - sin parentesco declarable",
    },
]

LIMITES = [
    "El CURP VEMS980714HDFRRB04 aparece en padron.duckdb (consolidado) e ine_2018.duckdb (esquemas Df2 y Df4). El padron 2018 no cubre Oaxaca; para este sujeto (CDMX) si hay cobertura.",
    "imss_segmentacion.duckdb NO contiene a este CURP - solo a su hermano Juan Pablo. La segmentacion clinica no es censo universal de derechohabientes.",
    "CFE: no hay medidor a nombre VERNIS MORA en COL LAS AGUILAS. El titular del suministro en ese domicilio puede ser un tercero (arrendador, familiar no censado).",
    "Telcel / ATT: sin lineas a su CURP. Las bases telco dejan la columna curp vacia en la inmensa mayoria de filas; la ausencia no prueba que no tenga linea.",
    "Bancos: sin cuentas a su nombre en las 14 bases bancarias barridas (amex, bancomer, bancoppel, banorte, citibanamex, hsbc, santander v1-v7, clavijero, docentes, hospital_angeles).",
    "RFC: no se hallo en imss_segmentacion (campo rfc vacio para este CURP). El RFC de 13 digitos con homoclave no esta en el corpus para este sujeto.",
    "REPUVE / ISSSTE / COVID / empleadores: sin coincidencias.",
    "El padron no expone parentesco; los vinculos familiares son INFERIDOS por apellidos compuestos identicos y por domicilio compartido. Se marcan como tales.",
    "La base perfil_completo.duckdb esta bloqueada por el servidor (lock de escritura); su contenido solo es accesible por API. No se consulto aqui.",
    "cfe_SIN_ESTADO-003.duckdb no tiene tablas (exportacion huerfana).",
]

NOTA_METODOLOGICA = (
    "Barrido realizado sobre 65 bases (69 archivos, 149 tablas) del corpus de investigacion, "
    "usando el CURP exacto VEMS980714HDFRRB04. Criterio de match: CURP como dato de 18 caracteres; "
    "RFC por prefijo de 10 (persona fisica sin homoclave) o exacto de 13; telefono normalizado a solo digitos "
    "con variantes de 10, 12 y 13 digitos; nombre por palabra completa con frontera de palabra. "
    "Las bases gemelas de contenido verificadas se reportan pero no se suman dos veces. "
    "Todas las consultas se hicieron en modo solo-lectura. Fecha del barrido: 2026-10-13."
)


class PDF(FPDF):
    def __init__(self):
        super().__init__("P", "mm", "A4")
        self.set_auto_page_break(auto=True, margin=20)
        self.add_font("LibS", "", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", uni=True)
        self.add_font("LibS", "B", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", uni=True)
        self.add_font("LibSerif", "", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", uni=True)
        self.add_font("LibSerif", "B", "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", uni=True)
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("LibS", "", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 5, "Informe KYC/OSINT - " + SUJETO["nombre"], align="L")
        self.cell(0, 5, "Pagina " + str(self.page_no()) + " de {nb}", align="R", new_x="LMARGIN", new_y="NEXT")
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-15)
        self.set_font("LibS", "", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 5, "Argos OSINT - " + datetime.now().strftime("%Y-%m-%d"), align="C")

    def section_title(self, title):
        self.set_font("LibSerif", "B", 13)
        self.set_text_color(*ROJO_ACENTO)
        x = self.l_margin
        y = self.get_y()
        self.rect(x, y, self.epw, 8, "F")
        self.set_xy(x + 2, y + 1)
        self.cell(self.epw - 4, 6, title.upper())
        self.ln(10)
        self.set_text_color(*GRIS_TEXTO)

    def kv_row(self, label, value):
        self.set_font("LibS", "B", 9)
        lw = 55
        self.set_x(self.l_margin)
        self.cell(lw, 6, label + ":")
        self.set_font("LibS", "", 9)
        self.multi_cell(self.epw - lw, 6, value if value else "-")
        self.ln(1)

    def table_header(self, widths, headers):
        self.set_font("LibS", "B", 8)
        self.set_fill_color(*AZUL_OSCURO)
        self.set_text_color(*BLANCO)
        max_lines = 1
        for i, h in enumerate(headers):
            lines = self.multi_cell(widths[i] - 2, 5, h, dry_run=True, output="LINES")
            max_lines = max(max_lines, len(lines))
        rh = 5 * max_lines + 2
        y0 = self.get_y()
        x0 = self.l_margin
        self.rect(x0, y0, sum(widths), rh, "F")
        for i, h in enumerate(headers):
            self.set_xy(x0 + sum(widths[:i]), y0 + 1)
            self.multi_cell(widths[i] - 2, 5, h, align="C")
        self.set_y(y0 + rh)
        self.set_text_color(*GRIS_TEXTO)

    def table_row(self, widths, cells, fill=False):
        self.set_font("LibS", "", 8)
        if fill:
            self.set_fill_color(*AZUL_CLARO)
        else:
            self.set_fill_color(255, 255, 255)
        max_lines = 1
        for i, c in enumerate(cells):
            lines = self.multi_cell(widths[i] - 2, 5, str(c), dry_run=True, output="LINES")
            max_lines = max(max_lines, len(lines))
        rh = 5 * max_lines + 2
        if self.get_y() + rh > self.h - 20:
            self.add_page()
        y0 = self.get_y()
        x0 = self.l_margin
        self.rect(x0, y0, sum(widths), rh, "F")
        for i, c in enumerate(cells):
            self.set_xy(x0 + sum(widths[:i]), y0 + 1)
            self.multi_cell(widths[i] - 2, 5, str(c), align="L" if i > 0 else "C")
        self.set_y(y0 + rh)


def build_pdf():
    p = PDF()
    p.set_margins(14, 14, 14)

    p.add_page()
    p.set_fill_color(22, 27, 38)
    p.rect(0, 0, 210, 297, "F")
    p.set_draw_color(*ROJO_ACENTO)
    p.set_line_width(0.6)
    p.line(14, 45, 196, 45)
    p.set_font("LibSerif", "B", 28)
    p.set_text_color(*BLANCO)
    p.set_xy(14, 50)
    p.cell(0, 14, "EXPEDIENTE KYC / OSINT", align="C", new_x="LMARGIN", new_y="NEXT")
    p.set_font("LibSerif", "", 18)
    p.cell(0, 10, SUJETO["nombre"], align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(4)
    p.set_font("LibS", "", 11)
    p.set_text_color(180, 180, 180)
    p.cell(0, 7, "CURP: " + SUJETO["curp"], align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "NSS: " + SUJETO["nss"], align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "Fecha de nacimiento: " + SUJETO["fecnac"] + "   |   Sexo: Hombre", align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(8)
    p.set_draw_color(*ROJO_ACENTO)
    p.line(14, p.get_y(), 196, p.get_y())
    p.ln(6)
    p.set_font("LibS", "", 10)
    p.cell(0, 6, "Generado: " + datetime.now().strftime("%Y-%m-%d %H:%M") + "  |  Argos OSINT  |  Perfil: argos", align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 6, "Clasificacion: USO INTERNO", align="C", new_x="LMARGIN", new_y="NEXT")

    p.add_page()
    p.section_title("1. Identificacion del sujeto")
    p.kv_row("Nombre completo", SUJETO["nombre"])
    p.kv_row("CURP", SUJETO["curp"])
    p.kv_row("NSS (IMSS)", SUJETO["nss"])
    p.kv_row("RFC", SUJETO["rfc"] or "No hallado en el corpus (sin RFC para este CURP)")
    p.kv_row("Fecha de nacimiento", SUJETO["fecnac"])
    p.kv_row("Sexo", "Hombre")
    p.kv_row("Entidad de nacimiento (padron)", SUJETO["entidad_nacimiento"])
    p.kv_row("Domicilio (padron INE)", SUJETO["domicilio_padron"])

    p.section_title("2. Presencia por base de datos")
    widths = [70, 15, p.epw - 85]
    p.table_header(widths, ["Base / Fuente", "Hit", "Detalle"])
    for i, (base, hit, det) in enumerate(PRESENCIA_BASES):
        p.table_row(widths, [base, hit, det], fill=(i % 2 == 1))
    p.ln(3)

    p.section_title("3. Historial laboral (IMSS asegurados)")
    widths = [26, 26, 48, 40, p.epw - 140]
    p.table_header(widths, ["Reg. patron", "NSS", "Empleador", "Domicilio patron", "Giro / Sueldo"])
    for i, h in enumerate(HISTORIAL_LABORAL):
        p.table_row(widths, [
            h["registro_patron"], h["nss"], h["empleador"], h["domicilio_patron"],
            h["giro"] + "  |  " + h["sueldo"],
        ], fill=(i % 2 == 1))
    p.ln(3)

    p.section_title("4. Nucleo familiar (inferido)")
    p.set_font("LibS", "B", 9)
    p.cell(0, 6, "Hermano identificado por apellidos compuestos identicos (VERNIS MORA):")
    p.ln(7)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "  " + HERMANO["nombre"] + "  |  CURP: " + HERMANO["curp"] +
                 "  |  Nac: " + HERMANO["fecnac"] + "  |  NSS: " + HERMANO["nss"],
                 new_x="LMARGIN", new_y="NEXT")
    p.multi_cell(0, 5, "  Domicilio: " + HERMANO["domicilio"], new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    p.set_font("LibS", "B", 9)
    p.cell(0, 6, "Historial laboral del hermano (IMSS):")
    p.ln(6)
    widths = [44, 30, 50, p.epw - 124]
    p.table_header(widths, ["Empleador", "RFC", "Domicilio", "Giro"])
    for i, emp in enumerate(HERMANO["empleos"]):
        p.table_row(widths, [emp["empleador"], emp["rfc"], emp["domicilio"], emp["giro"]], fill=(i % 2 == 1))
    p.ln(4)

    p.set_font("LibS", "B", 9)
    p.cell(0, 6, "Co-residentes en C MEDANOS 206, COL LAS AGUILAS (padron):")
    p.ln(6)
    widths = [50, 40, 24, p.epw - 114]
    p.table_header(widths, ["Nombre", "CURP", "Nac.", "Relacion inferida"])
    for i, v in enumerate(VINCULOS_INFERIDOS):
        p.table_row(widths, [v["sujeto"], v["curp"], v["nac"], v["grado"]], fill=(i % 2 == 1))
    p.ln(3)

    p.section_title("5. Vinculos inferidos - resumen")
    widths = [40, 46, p.epw - 86]
    p.table_header(widths, ["Tipo de vinculo", "Sujeto relacionado", "Evidencia"])
    for i, v in enumerate(VINCULOS_INFERIDOS):
        p.table_row(widths, [v["tipo"], v["sujeto"], v["evidencia"]], fill=(i % 2 == 1))
    p.ln(3)

    p.section_title("6. Patrimonio / Suministro electrico (CFE)")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "No se localizo medidor a nombre VERNIS MORA (ni SEBASTIAN) en la base CFE "
                       "(cfe.duckdb, 66 millones de filas). La colonia COL LAS AGUILAS (CP 01710) tiene "
                       "medidores a nombre de terceros (CENCOM S DE RL DE CV, RAMIREZ GUILLERMO, "
                       "LOPEZ IGNACIO, entre otros). El titular del contrato no necesariamente es el "
                       "residente; puede ser arrendador o familiar no censado. La base CFE no trae fechas "
                       "de alta ni de baja, por lo que la titularidad no se puede fechar.")
    p.ln(3)

    p.section_title("7. Limites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        p.set_font("LibS", "", 9)
        p.set_x(p.l_margin + 5)
        p.multi_cell(p.epw - 5, 5, str(i) + ". " + lim)
        p.ln(1)

    p.section_title("8. Nota metodologica")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, NOTA_METODOLOGICA)

    for setter in ("set_title", "set_author", "set_creator", "set_producer", "set_subject", "set_keywords"):
        try:
            getattr(p, setter)("")
        except Exception:
            pass

    p.output(str(PDF_PATH))
    print("PDF ->", PDF_PATH)


def add_shading(cell, color_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), color_hex)
    tcPr.append(shd)


def set_cell_width(cell, cm):
    cell.width = Cm(cm)
    for p in cell.paragraphs:
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)


def build_docx():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    style.font.color.rgb = GRIS_TEXTO
    for sec in doc.sections:
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.0)
        sec.right_margin = Cm(2.0)

    for _ in range(6):
        doc.add_paragraph("")
    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    cell = tbl.cell(0, 0)
    add_shading(cell, "161B26")
    cp_par = cell.paragraphs[0]
    cp_par.alignment = 1
    r = cp_par.add_run("EXPEDIENTE KYC / OSINT\n")
    r.bold = True
    r.font.size = Pt(24)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    r = cp_par.add_run(SUJETO["nombre"] + "\n")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    for line in ("CURP: " + SUJETO["curp"] + "\n", "NSS: " + SUJETO["nss"] + "\n",
                 "Nacimiento: " + SUJETO["fecnac"] + "   |   Sexo: Hombre"):
        r = cp_par.add_run(line)
        r.font.size = Pt(11)
        r.font.color.rgb = RGBColor(0xB4, 0xB4, 0xB4)
        r.font.name = "Liberation Sans"

    doc.add_paragraph("")
    p = doc.add_paragraph()
    p.alignment = 1
    r = p.add_run("Generado: " + datetime.now().strftime("%Y-%m-%d %H:%M") + "  |  Argos OSINT  |  Perfil: argos\n")
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x90, 0x90, 0x90)
    r = p.add_run("Clasificacion: USO INTERNO")
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x90, 0x90, 0x90)
    doc.add_page_break()

    def section_bar(text):
        par = doc.add_paragraph()
        run = par.add_run(text.upper())
        run.bold = True
        run.font.size = Pt(12)
        run.font.color.rgb = BLANCO
        run.font.name = "Liberation Serif"
        par.paragraph_format.space_before = Pt(6)
        par.paragraph_format.space_after = Pt(2)
        pPr = par._p.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "18")
        left.set(qn("w:space"), "6")
        left.set(qn("w:color"), "B5432D")
        pBdr.append(left)
        pPr.append(pBdr)

    def add_table(headers, rows, col_widths_cm):
        t = doc.add_table(rows=1 + len(rows), cols=len(headers))
        t.style = "Table Grid"
        t.autofit = False
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            c.text = ""
            par = c.paragraphs[0]
            run = par.add_run(h)
            run.bold = True
            run.font.size = Pt(8)
            run.font.color.rgb = BLANCO
            run.font.name = "Liberation Sans"
            par.alignment = 1
            add_shading(c, "1E3C78")
            set_cell_width(c, col_widths_cm[i])
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                c = t.rows[ri + 1].cells[ci]
                c.text = ""
                par = c.paragraphs[0]
                run = par.add_run(str(val))
                run.font.size = Pt(8)
                run.font.color.rgb = GRIS_TEXTO
                run.font.name = "Liberation Sans"
                if ri % 2 == 1:
                    add_shading(c, "EEF2FA")
                set_cell_width(c, col_widths_cm[ci])
        doc.add_paragraph("")

    section_bar("1. Identificacion del sujeto")
    ident = [
        ("Nombre completo", SUJETO["nombre"]),
        ("CURP", SUJETO["curp"]),
        ("NSS (IMSS)", SUJETO["nss"]),
        ("RFC", SUJETO["rfc"] or "No hallado en el corpus"),
        ("Fecha de nacimiento", SUJETO["fecnac"]),
        ("Sexo", "Hombre"),
        ("Entidad de nacimiento (padron)", SUJETO["entidad_nacimiento"]),
        ("Domicilio (padron INE)", SUJETO["domicilio_padron"]),
    ]
    add_table(["Campo", "Valor"], ident, [4.5, 12.5])

    section_bar("2. Presencia por base de datos")
    add_table(["Base / Fuente", "Hit", "Detalle"], PRESENCIA_BASES, [6.5, 1.3, 9.2])

    section_bar("3. Historial laboral (IMSS asegurados)")
    rows = [[h["registro_patron"], h["nss"], h["empleador"], h["domicilio_patron"],
             h["giro"] + " | " + h["sueldo"]] for h in HISTORIAL_LABORAL]
    add_table(["Reg. patron", "NSS", "Empleador", "Domicilio patron", "Giro / Sueldo"], rows, [2.4, 2.4, 4.2, 4.2, 3.8])

    section_bar("4. Nucleo familiar (inferido)")
    p = doc.add_paragraph()
    r = p.add_run("Hermano identificado por apellidos compuestos identicos (VERNIS MORA):")
    r.bold = True
    r.font.size = Pt(9.5)
    p = doc.add_paragraph()
    r = p.add_run(HERMANO["nombre"] + "  |  CURP: " + HERMANO["curp"] + "  |  Nac: " + HERMANO["fecnac"] + "  |  NSS: " + HERMANO["nss"])
    r.font.size = Pt(9.5)
    p = doc.add_paragraph()
    r = p.add_run("Domicilio: " + HERMANO["domicilio"])
    r.font.size = Pt(9.5)
    doc.add_paragraph("")
    p = doc.add_paragraph()
    r = p.add_run("Historial laboral del hermano (IMSS):")
    r.bold = True
    r.font.size = Pt(9.5)
    rows = [[e["empleador"], e["rfc"], e["domicilio"], e["giro"]] for e in HERMANO["empleos"]]
    add_table(["Empleador", "RFC", "Domicilio", "Giro"], rows, [4.2, 2.3, 5.2, 5.3])

    p = doc.add_paragraph()
    r = p.add_run("Co-residentes en C MEDANOS 206, COL LAS AGUILAS (padron):")
    r.bold = True
    r.font.size = Pt(9.5)
    rows = [[v["sujeto"], v["curp"], v["nac"], v["grado"]] for v in VINCULOS_INFERIDOS]
    add_table(["Nombre", "CURP", "Nac.", "Relacion inferida"], rows, [4.6, 3.6, 2.2, 6.6])

    section_bar("5. Vinculos inferidos - resumen")
    rows = [[v["tipo"], v["sujeto"], v["evidencia"]] for v in VINCULOS_INFERIDOS]
    add_table(["Tipo de vinculo", "Sujeto relacionado", "Evidencia"], rows, [4.2, 4.4, 8.4])

    section_bar("6. Patrimonio / Suministro electrico (CFE)")
    p = doc.add_paragraph()
    p.add_run(
        "No se localizo medidor a nombre VERNIS MORA (ni SEBASTIAN) en la base CFE (cfe.duckdb, 66 millones de filas). "
        "La colonia COL LAS AGUILAS (CP 01710) tiene medidores a nombre de terceros (CENCOM S DE RL DE CV, RAMIREZ "
        "GUILLERMO, LOPEZ IGNACIO, entre otros). El titular del contrato no necesariamente es el residente; puede ser "
        "arrendador o familiar no censado. La base CFE no trae fechas de alta ni de baja, por lo que la titularidad "
        "no se puede fechar."
    ).font.size = Pt(9.5)

    section_bar("7. Limites de la evidencia")
    for lim in LIMITES:
        p = doc.add_paragraph(style="List Number")
        p.add_run(lim).font.size = Pt(9.5)

    section_bar("8. Nota metodologica")
    p = doc.add_paragraph()
    p.add_run(NOTA_METODOLOGICA).font.size = Pt(9.5)

    cp = doc.core_properties
    cp.author = ""
    cp.last_modified_by = ""
    cp.comments = ""
    cp.category = ""
    cp.subject = ""
    cp.keywords = ""

    doc.save(str(DOCX_PATH))
    print("DOCX ->", DOCX_PATH)


if __name__ == "__main__":
    build_pdf()
    build_docx()
    print("Listo. Ambos formatos en reportes/")
