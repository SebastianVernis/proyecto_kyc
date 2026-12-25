#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generador de informe: SANCHEZ ALVARADO CARLOS AZEEM
CURP: SAAC920121HDFNLR06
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

STEM = "SANCHEZ_ALVARADO_CARLOS_AZEEM_mapeo"
PDF_PATH = REPORTES / (STEM + ".pdf")
DOCX_PATH = REPORTES / (STEM + ".docx")

AZUL_OSCURO = RGBColor(0x1E, 0x3C, 0x78)
AZUL_CLARO  = RGBColor(0xEE, 0xF2, 0xFA)
GRIS_TEXTO  = RGBColor(0x33, 0x33, 0x33)
BLANCO      = RGBColor(0xFF, 0xFF, 0xFF)
ROJO_ACENTO = RGBColor(0xB5, 0x43, 0x2D)

SUJETO = {
    "nombre": "CARLOS AZEEM SANCHEZ ALVARADO",
    "curp": "SAAC920121HDFNLR06",
    "rfc": "SAAC920121A22",
    "fecnac": "1992-01-21",
    "domicilio": "C GENERAL ANAYA 144 A, BARR SANTA BARBARA, CP 09000, Iztapalapa, CDMX",
}

PRESENCIA_BASES = [
    ("padron.duckdb (INE)", "SI", "CURP exacto - 1 fila (edad 34, credencial electoral)"),
    ("padron_v1.duckdb", "SI", "Gemelo de contenido de padron.duckdb"),
    ("ine_2018.duckdb (Df1 y Df3)", "SI", "CURP exacto - 2 filas (dos esquemas DF), con detalle electoral"),
    ("telcel_master_v2.duckdb (telcel_46m_proc)", "SI", "2 lineas: 5520811016 y 5523030590, ambas con domicilio GENERAL ANAYA 144"),
    ("telcel_v3.duckdb (personas / telcel_46m_proc)", "SI", "Gemelo de contenido de telcel_master_v2"),
    ("imss_asegurados.duckdb", "NO", "CURP exacto sin registro patronal"),
    ("imss_segmentacion.duckdb", "NO", "CURP no presente"),
    ("cfe.duckdb", "NO", "Sin medidor a nombre del sujeto ni de sus apellidos; el inmueble tiene 5 servicios, todos de terceros (seccion 6)"),
    ("att.duckdb", "NO", "Sin coincidencia (base sin columna de CP)"),
    ("repuve.duckdb", "NO", "Sin vehiculo a su nombre"),
    ("issste.duckdb", "NO", "Sin coincidencia (sin columna CURP en ISSSTE)"),
    ("covid23_master.duckdb", "NO", "Sin registro clinico propio (su hermano si aparece)"),
    ("bancos (amex, bancomer, bancoppel, banorte, citibanamex, hsbc, santander v1-v7, clavijero, docentes, hospital_angeles)", "NO", "Sin cuenta a su nombre"),
    ("empleadores.duckdb", "NO", "Sin registro como empleador o contacto"),
    ("fotos.duckdb", "NO", "Sin fotos asociadas a RFC"),
    ("Validacion externa: RFC ante el SAT (via directa)", "SI", "RFC SAAC920121A22 existe y es valido; el CP 09000 no coincide con el registrado en el RFC"),
    ("Validacion externa: CURP ante RENAPO (via directa)", "SI", "CURP vigente; acta de nacimiento 01368, Iztapalapa, DF, ano 1992"),
    ("Consulta externa: AFORE (via directa)", "SI", "AFORE AZTECA; contacto registrado: telefono 5578191888 y correo silverioimelda74@gmail.com"),
    ("Consulta externa: operador del 5578191888 (IFETEL)", "SI", "Linea movil de AT&T"),
]

EXTERNO = {
    "rfc": "SAAC920121A22",
    "fuente_rfc": "SAT rfc_search (via directa del proveedor, sin pasar por la plataforma)",
    "rfc_sat": "Existe y es valido ante el SAT. Aviso del propio SAT: el codigo postal declarado (09000) NO coincide con el registrado en el RFC.",
    "renapo": "CARLOS AZEEM SANCHEZ ALVARADO, 1992-01-21, H, DISTRITO FEDERAL",
    "acta": "Nacimiento registrado en IZTAPALAPA, DISTRITO FEDERAL, ano 1992, acta numero 01368",
    "nss": "No obtenido. El proveedor del IMSS contesta error 500 ('algo fallo durante la consulta'), que es un fallo del servicio y no un 'no existe'.",
    "fecha": "2026-10-13",
}

AFORE_CONTACTO = {
    "afore": "AFORE AZTECA",
    "telefono": "5578191888",
    "correo": "silverioimelda74@gmail.com",
    "operador": "linea MOVIL de AT&T (consulta IFETEL del mismo numero)",
    "barrrido": "Ninguno de los dos aparece en ninguna de las 69 bases del corpus, ni como titular ni como contacto de cuenta.",
}

CANDIDATAS_IMELDA = [
    ("IMELDA SILVERIO ITURBIDE", "SIII770129MDFLTM05", "1977-01-29",
     "C JUAN DE DIOS PEZA MZA 81 LT 28, COL TENORIOS, CP 09680, Iztapalapa, CDMX",
     "Padron y base telco (dos lineas: 5585738057 y 5539605107)"),
    ("IMELDA SILVERIO GRANADOS", "SIGI800310MDFLRM01", "1980-03-10",
     "ING MANUEL ACUNA MZ 7 LT 4, COL JUSTO SIERRA, CP 01260, CDMX",
     "Padron y base clinica COVID (telefono 5524777899)"),
    ("CLAUDIA IMELDA SILVERIO MARTINEZ", "SIMC940829MPLLRL09", "1994-08-29",
     "C 7 SUR 902, LOC CIUDAD SERDAN, CP 75520, Puebla",
     "Padron y base telco (linea 2454509129)"),
    ("IMELDA GRANDE SILVERIO", "GASI861115MQTRLM05", "1986-11-15",
     "C JUAN ALDAMA S/N, LOC LIRA, CP 76708, Queretaro",
     "Padron y base clinica COVID (telefono 4481110675)"),
]

CFE_TITULARES = [
    ("HERNANDEZ VILLEGAS VICTOR MANU", "C GRAL ANAYA 144 HAB", "993880100211"),
    ("MA DE JESUS FLORES", "CALALE GRAL ANAYA 144 ALTS HAB", "993890700186"),
    ("JAVIER R LUNA", "C GENERAL ANAYA 144 BJS HAB", "993890700178"),
    ("OFELIA VIEYRA C", "G ANAYA 144 M16 L9 BJS HAB", "993960200321"),
    ("MA ROSA HERNANDEZ V", "6 GRAL ANAYA 144 HAB 1 BJS", "993000700346"),
]

TELEFONOS = [
    {"numero": "5520811016", "titular_en_base": "AZEEM SANCHEZ ALVARADO",
     "domicilio_en_base": "CLLE GENERAL ANAYA 144, STA BARBARA, MEXICO D.F.",
     "fuente": "telcel_master_v2 / telcel_v3 (telcel_46m_proc)"},
    {"numero": "5523030590", "titular_en_base": "CARLOSAZEEM SANCHEZ ALVARADO",
     "domicilio_en_base": "CLLE GENERAL ANAYA 144-A, SANTA BARBARA, MEXICO D.F.",
     "fuente": "telcel_master_v2 / telcel_v3 (telcel_46m_proc)"},
]

NUCLEO = [
    {"nombre": "ALEJANDRO SANCHEZ ALVARADO", "curp": "SAAA891009HDFNLL07",
     "fecnac": "1989-10-09", "relacion": "Hermano",
     "evidencia": "Mismos apellidos compuestos (SANCHEZ ALVARADO) y mismo domicilio exacto C GENERAL ANAYA 144 A, BARR SANTA BARBARA, CP 09000",
     "huella": "Aparece en la base clinica COVID con domicilio declarado en PIÑA Y PALACIOS S/N, SAN MATEO XALPA, CP 16800, CDMX. Sin registro en IMSS."},
    {"nombre": "ALEJANDRO SANCHEZ SODI", "curp": "SASA620822HDFNDL01",
     "fecnac": "1962-08-22", "relacion": "Padre (inferido)",
     "evidencia": "Paterno SANCHEZ y mismo domicilio exacto C GENERAL ANAYA 144 A; compatible con los apellidos de los hijos (SANCHEZ ALVARADO)",
     "huella": "IMSS: NSS 10786095231, patron 'INCORPORACION VOLUNTARIA PARA PERSONAS TRABAJADORAS INDEPENDIENTES', Benito Juarez, CDMX. Segmentacion: RFC IMS421231I45, UMF 46 Soriano."},
    {"nombre": "JULIETA ALVARADO ROSAS", "curp": "AARJ590730MDFLSL02",
     "fecnac": "1959-07-30", "relacion": "Madre (inferida)",
     "evidencia": "Paterno ALVARADO y mismo domicilio exacto C GENERAL ANAYA 144 A; compatible con el segundo apellido de los hijos (ALVARADO)",
     "huella": "Sin registro en IMSS asegurados ni en la segmentacion."},
]

CO_RESIDENTES = [
    ("MERIAM LIZBETH HERNANDEZ DOMINGUEZ", "1982-03-19", "HERNANDEZ DOMINGUEZ"),
    ("WENDY NEFERTARI HERNANDEZ DOMINGUEZ", "1993-11-20", "HERNANDEZ DOMINGUEZ"),
    ("JONATHAN ALBERT HERNANDEZ DOMINGUEZ", "1985-02-01", "HERNANDEZ DOMINGUEZ"),
    ("MERCEDES TABATA HERNANDEZ DOMINGUEZ", "1980-01-25", "HERNANDEZ DOMINGUEZ"),
    ("JAVIER ROBERTO LUNA SANCHEZ", "1952-09-14", "LUNA SANCHEZ"),
    ("IRMA ARIANA LUNA FLORES", "1982-08-07", "LUNA FLORES"),
    ("SELENE LUNA FLORES", "1976-08-01", "LUNA FLORES"),
    ("NATHALY DALLAN VIEYRA OLVERA", "1992-07-02", "VIEYRA OLVERA"),
    ("ALBERTO HERNANDEZ VILLEGAS", "1958-03-16", "HERNANDEZ VILLEGAS"),
]

LIMITES = [
    "El CURP SAAC920121HDFNLR06 aparece en padron.duckdb y en ine_2018.duckdb (esquemas Df1 y Df3). El padron 2018 no cubre Oaxaca; para este sujeto (CDMX) si hay cobertura.",
    "El RFC SAAC920121A22 no existe en ninguna base del corpus: se obtuvo y valido por via externa directa contra el SAT, que lo reporta como existente. El SAT advierte que el codigo postal declarado (09000) no coincide con el registrado en el RFC: el RFC guarda otro domicilio fiscal. Eso no invalida el RFC; es un dato de la fuente.",
    "El NSS no se obtuvo por ninguna via. La consulta al servicio del IMSS contesta error 500 del proveedor, que es un fallo del servicio y NO un 'no existe'. Queda pendiente, no descartado.",
    "Las dos lineas Telcel se le atribuyen por NOMBRE + DOMICILIO identico (GENERAL ANAYA 144 / 144-A, SANTA BARBARA), porque la base telco deja la columna CURP vacia. Es una atribucion por coincidencia de nombre y domicilio, no por identificador.",
    "CFE: ningun medidor del inmueble esta a nombre del sujeto ni de sus apellidos. Los cinco servicios del numero 144 estan a nombre de terceros (seccion 6), lo que es compatible con arrendamiento o con una vecindad de varios hogares. La base CFE no trae fechas de alta ni de baja, de modo que no se puede fechar ninguna titularidad.",
    "Banca (14 bases), REPUVE, ISSSTE, COVID y empleadores: sin coincidencias propias. Su hermano Alejandro si tiene registro clinico COVID.",
    "El telefono y el correo que la AFORE tiene registrados no aparecen en ninguna de las 69 bases del corpus, ni como titular ni como contacto de cuenta. Son datos del registro administrativo de la AFORE: no estan corroborados por ninguna fuente local y no se pueden atribuir a una persona del expediente.",
    "El correo registrado apunta onomasticamente a un tercero (Imelda Silverio). Las candidatas que existen en el corpus (seccion 8) no comparten domicilio ni telefono con el sujeto: se listan como candidatas NO confirmadas, no como familiares ni como contactos.",
    "IFETEL devuelve del telefono solo el tipo y la compania (movil AT&T); no devuelve titular, de modo que el numero no queda atribuido a persona alguna por esa via.",
    "La base ATT del corpus no arroja coincidencia para el telefono de la AFORE, aunque esa base solo cubre su propia cartera y no lleva codigo postal.",
    "El padron no expone parentesco: las relaciones de hermano, padre y madre son INFERIDAS por identidad de apellidos compuestos y por domicilio exacto compartido. Se marcan como tales.",
    "La base perfil_completo.duckdb esta bloqueada por el servidor (lock de escritura) y solo es accesible por API; no se consulto aqui. El perfil guardado ahi para este CURP sigue sin RFC y sin NSS.",
    "cfe_SIN_ESTADO-003.duckdb no tiene tablas (exportacion huerfana).",
    "El token AZEEM se rastreo base por base en todo el corpus: no aparece en CFE, ATT, banca, docentes, clavijero, hospital, empleadores ni fotos, de modo que las ausencias no se deben a un esquema supuesto.",
]

NOTA_METODOLOGICA = (
    "Barrido sobre 65 bases (69 archivos, 149 tablas) del corpus de investigacion, por CURP exacto "
    "SAAC920121HDFNLR06 y por el compuesto de apellidos. Criterio de match: CURP como dato de 18 caracteres; "
    "nombre por palabra completa con frontera de palabra; telefono normalizado a solo digitos y probado con y "
    "sin lada. Los tres telefonos del expediente se barrieron contra las 69 bases: los dos del sujeto aparecen "
    "solo en las bases telco gemelas; el de la AFORE no aparece en ninguna. "
    "El token AZEEM se conto base por base para separar las ausencias reales de los ceros por esquema supuesto. "
    "Las bases gemelas de contenido verificadas se reportan pero no se suman dos veces. "
    "La validacion de identidad se hizo por via externa DIRECTA, contra los proveedores del proyecto (RENAPO y "
    "SAT para la CURP y el RFC, consulta unica para la AFORE y el NSS, IFETEL para el operador de la linea): "
    "cada consulta se cobra por credito y queda registrada en la bitacora del servicio. El servicio alterno "
    "de RFC del expediente se encontro sin saldo, por lo que ese camino no se uso. "
    "Todas las consultas al corpus se hicieron en modo solo-lectura. Fecha del barrido: 2026-10-13."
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
        lw = 50
        self.set_x(self.l_margin)
        self.cell(lw, 6, label + ":")
        self.set_font("LibS", "", 9)
        self.multi_cell(self.epw - lw, 6, value if value else "-", new_x="LMARGIN", new_y="NEXT")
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
    p.cell(0, 7, "Fecha de nacimiento: " + SUJETO["fecnac"] + "   |   Sexo: Hombre", align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "CDMX (entidad de nacimiento, nac=9)", align="C", new_x="LMARGIN", new_y="NEXT")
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
    p.kv_row("Fecha de nacimiento", SUJETO["fecnac"])
    p.kv_row("Sexo", "Hombre")
    p.kv_row("Entidad de nacimiento", "CDMX (codigo nac=9 en el padron)")
    p.kv_row("Domicilio (padron INE)", SUJETO["domicilio"])
    p.kv_row("RFC", SUJETO["rfc"] + "  (validado externamente; no existe en ninguna base del corpus)")
    p.kv_row("NSS", "No obtenido: el proveedor del IMSS contesta error 500. No hay registro patronal en el corpus")

    p.section_title("2. Presencia por base de datos")
    widths = [66, 13, p.epw - 79]
    p.table_header(widths, ["Base / Fuente", "Hit", "Detalle"])
    for i, (base, hit, det) in enumerate(PRESENCIA_BASES):
        p.table_row(widths, [base, hit, det], fill=(i % 2 == 1))
    p.ln(3)

    p.section_title("3. Lineas telefonicas asociadas (Telcel)")
    widths = [26, 46, p.epw - 72]
    p.table_header(widths, ["Numero", "Titular en la base", "Domicilio declarado en la base"])
    for i, t in enumerate(TELEFONOS):
        p.table_row(widths, [t["numero"], t["titular_en_base"], t["domicilio_en_base"]], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "Ambas lineas se atribuyen al sujeto por coincidencia de nombre y de domicilio exacto "
                       "(GENERAL ANAYA 144 / 144-A, SANTA BARBARA). La base telco no almacena CURP, por lo que la "
                       "atribucion no se apoya en un identificador oficial.", new_x="LMARGIN", new_y="NEXT")
    p.ln(3)

    p.section_title("4. Nucleo familiar (inferido)")
    for i, n in enumerate(NUCLEO):
        p.set_font("LibS", "B", 9)
        p.multi_cell(0, 5, n["relacion"].upper() + ": " + n["nombre"], new_x="LMARGIN", new_y="NEXT")
        p.set_font("LibS", "", 9)
        p.multi_cell(0, 5, "   CURP: " + n["curp"] + "   |   Nacimiento: " + n["fecnac"], new_x="LMARGIN", new_y="NEXT")
        p.multi_cell(0, 5, "   Evidencia: " + n["evidencia"], new_x="LMARGIN", new_y="NEXT")
        p.multi_cell(0, 5, "   Antecedentes: " + n["huella"], new_x="LMARGIN", new_y="NEXT")
        p.ln(2)

    p.section_title("5. Co-residentes en el mismo numero (GENERAL ANAYA 144)")
    widths = [62, 24, p.epw - 86]
    p.table_header(widths, ["Nombre", "Nacimiento", "Apellidos"])
    for i, (nom, fec, ap) in enumerate(CO_RESIDENTES):
        p.table_row(widths, [nom, fec, ap], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "El padron consolidado no expone parentesco ni un identificador de vivienda; la lista reune "
                       "a quienes declaran el mismo numero (144) o su letra A. No todos son familia: varios son "
                       "vecinos del mismo inmueble o de la casa contigua.", new_x="LMARGIN", new_y="NEXT")
    p.ln(3)

    p.section_title("6. Patrimonio / Suministro electrico (CFE)")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "No hay medidor a nombre del sujeto ni de sus apellidos (SANCHEZ ALVARADO, SANCHEZ SODI) "
                       "en la base CFE. El numero 144 de la calle si tiene servicio: cinco medidores, todos a "
                       "nombre de TERCEROS, cada uno con su numero de servicio. El titular del suministro no es "
                       "el residente: la base CFE no trae fechas de alta ni de baja, de modo que no se puede "
                       "fechar ninguna titularidad ni afirmar quien vivia ahi cuando.",
                 new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    widths = [52, 62, p.epw - 114]
    p.table_header(widths, ["Titular del servicio (CFE)", "Direccion en la base", "No. de servicio"])
    for i, (tit, dir_, ns) in enumerate(CFE_TITULARES):
        p.table_row(widths, [tit, dir_, ns], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "Los titulares coinciden con co-residentes del mismo numero en el padron (LUNA, HERNANDEZ, "
                       "VIEYRA), lo que apunta a una vecindad de varios hogares en el mismo predio, no a un "
                       "unico dueno. No se les atribuye parentesco con el sujeto.",
                 new_x="LMARGIN", new_y="NEXT")
    p.ln(3)

    p.section_title("7. Validacion externa de identidad (RENAPO y SAT)")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "La identidad se valido por via DIRECTA contra los proveedores del proyecto, sin pasar por "
                       "la plataforma. Ni el RFC ni el NSS existen en ninguna base del corpus, de modo que ambos "
                       "se resolvieron por consulta externa. Resultado:", new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    widths = [40, p.epw - 40]
    p.table_header(widths, ["Campo", "Valor devuelto"])
    filas_ext = [
        ("CURP ante RENAPO", "Vigente (status RCN). " + EXTERNO["renapo"]),
        ("Acta de nacimiento", EXTERNO["acta"]),
        ("RFC ante el SAT", EXTERNO["rfc"] + " - existe y es valido"),
        ("Fuente del RFC", EXTERNO["fuente_rfc"]),
        ("Aviso del SAT", EXTERNO["rfc_sat"]),
        ("NSS", EXTERNO["nss"]),
        ("Fecha de la consulta", EXTERNO["fecha"]),
    ]
    for i, (k, v) in enumerate(filas_ext):
        p.table_row(widths, [k, v], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "El CURP y los apellidos coinciden exactamente con el registro del padron y con la "
                       "respuesta de RENAPO, y el RFC validado en el SAT corresponde al mismo nombre, fecha de "
                       "nacimiento y entidad: la identidad queda confirmada por dos fuentes externas distintas "
                       "a la local. El NSS no se pudo obtener por un fallo del proveedor del IMSS, de modo que "
                       "sigue pendiente; no es un descarte.",
                 new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    p.set_font("LibS", "B", 9)
    p.multi_cell(0, 5, "Comprobacion estructural de los identificadores:", new_x="LMARGIN", new_y="NEXT")
    p.set_font("LibS", "", 9)
    for linea in [
        "RFC: el digito verificador calculado con la suma ponderada sobre sus doce primeros caracteres "
        "(modulo 11) coincide con el ultimo caracter del RFC entregado por la fuente; la cadena es coherente consigo misma.",
        "CURP: los seis digitos de fecha codifican 1992-01-21 y coinciden con la fecha de nacimiento del padron; "
        "la posicion de sexo marca hombre y la de entidad marca Ciudad de Mexico; la primera consonante interna "
        "corresponde al apellido paterno SANCHEZ y el homoclave es el propio de un nacimiento anterior al ano 2000.",
    ]:
        p.set_x(p.l_margin + 5)
        p.multi_cell(p.epw - 5, 5, linea, new_x="LMARGIN", new_y="NEXT")
        p.ln(1)
    p.ln(2)

    p.section_title("8. Contacto registrado ante la AFORE (linea de cruce)")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "La consulta de AFORE por CURP devuelve, ademas del afore, un telefono y un correo que el "
                       "trabajador tiene registrados. Es el unico dato de contacto del expediente y el hilo que "
                       "abre hogar y vinculos cuando aparece en otra fuente.", new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    widths = [34, p.epw - 34]
    p.table_header(widths, ["Campo", "Valor"])
    for i, (k, v) in enumerate([
        ("AFORE", AFORE_CONTACTO["afore"]),
        ("Telefono registrado", AFORE_CONTACTO["telefono"] + " - " + AFORE_CONTACTO["operador"]),
        ("Correo registrado", AFORE_CONTACTO["correo"]),
        ("Barrido del telefono", AFORE_CONTACTO["barrrido"]),
    ]):
        p.table_row(widths, [k, v], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "El correo nombra a un tercero (Imelda Silverio). En el corpus existen varias personas con "
                       "ese nombre; se listan como CANDIDATAS NO CONFIRMADAS, sin vinculo probado con el sujeto: "
                       "ninguna comparte domicilio, telefono ni registro con el, y un correo por si solo no "
                       "identifica a nadie.", new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    widths = [40, 40, 20, p.epw - 100]
    p.table_header(widths, ["Candidata", "CURP", "Nacimiento", "Domicilio en el corpus"])
    for i, (nom, curp, fec, dom, fuente) in enumerate(CANDIDATAS_IMELDA):
        p.table_row(widths, [nom, curp, fec, dom], fill=(i % 2 == 1))
    p.ln(2)
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, "Fuente de cada candidata: " + " | ".join(f"{c[0]}: {c[4]}" for c in CANDIDATAS_IMELDA) + ".",
                 new_x="LMARGIN", new_y="NEXT")
    p.ln(2)

    p.section_title("9. Limites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        p.set_font("LibS", "", 9)
        p.set_x(p.l_margin + 5)
        p.multi_cell(p.epw - 5, 5, str(i) + ". " + lim, new_x="LMARGIN", new_y="NEXT")
        p.ln(1)

    p.section_title("10. Nota metodologica")
    p.set_font("LibS", "", 9)
    p.multi_cell(0, 5, NOTA_METODOLOGICA, new_x="LMARGIN", new_y="NEXT")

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
    par = cell.paragraphs[0]
    par.alignment = 1
    r = par.add_run("EXPEDIENTE KYC / OSINT\n")
    r.bold = True
    r.font.size = Pt(24)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    r = par.add_run(SUJETO["nombre"] + "\n")
    r.bold = True
    r.font.size = Pt(16)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    for line in ("CURP: " + SUJETO["curp"] + "\n",
                 "Nacimiento: " + SUJETO["fecnac"] + "   |   Sexo: Hombre\n",
                 "CDMX (nac=9)"):
        r = par.add_run(line)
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
        par2 = doc.add_paragraph()
        run = par2.add_run(text.upper())
        run.bold = True
        run.font.size = Pt(12)
        run.font.color.rgb = BLANCO
        run.font.name = "Liberation Serif"
        par2.paragraph_format.space_before = Pt(6)
        par2.paragraph_format.space_after = Pt(2)
        pPr = par2._p.get_or_add_pPr()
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
            par3 = c.paragraphs[0]
            run = par3.add_run(h)
            run.bold = True
            run.font.size = Pt(8)
            run.font.color.rgb = BLANCO
            run.font.name = "Liberation Sans"
            par3.alignment = 1
            add_shading(c, "1E3C78")
            set_cell_width(c, col_widths_cm[i])
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                c = t.rows[ri + 1].cells[ci]
                c.text = ""
                par3 = c.paragraphs[0]
                run = par3.add_run(str(val))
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
        ("Fecha de nacimiento", SUJETO["fecnac"]),
        ("Sexo", "Hombre"),
        ("Entidad de nacimiento", "CDMX (nac=9)"),
        ("Domicilio (padron INE)", SUJETO["domicilio"]),
        ("RFC", SUJETO["rfc"] + " (validado externamente; no existe en ninguna base del corpus)"),
        ("NSS", "No obtenido: fallo 500 del proveedor del IMSS. Sin registro patronal en el corpus"),
    ]
    add_table(["Campo", "Valor"], ident, [4.6, 12.4])

    section_bar("2. Presencia por base de datos")
    add_table(["Base / Fuente", "Hit", "Detalle"], PRESENCIA_BASES, [6.2, 1.3, 9.5])

    section_bar("3. Lineas telefonicas asociadas (Telcel)")
    rows = [[t["numero"], t["titular_en_base"], t["domicilio_en_base"]] for t in TELEFONOS]
    add_table(["Numero", "Titular en la base", "Domicilio declarado"], rows, [2.6, 5.0, 9.4])
    p = doc.add_paragraph()
    p.add_run("Ambas lineas se atribuyen al sujeto por coincidencia de nombre y de domicilio exacto "
              "(GENERAL ANAYA 144 / 144-A, SANTA BARBARA). La base telco no almacena CURP.").font.size = Pt(9.5)

    section_bar("4. Nucleo familiar (inferido)")
    for n in NUCLEO:
        p = doc.add_paragraph()
        r = p.add_run(n["relacion"].upper() + ": " + n["nombre"])
        r.bold = True
        r.font.size = Pt(9.5)
        p = doc.add_paragraph()
        r = p.add_run("CURP: " + n["curp"] + "   |   Nacimiento: " + n["fecnac"])
        r.font.size = Pt(9.5)
        p = doc.add_paragraph()
        r = p.add_run("Evidencia: " + n["evidencia"])
        r.font.size = Pt(9.5)
        p = doc.add_paragraph()
        r = p.add_run("Antecedentes: " + n["huella"])
        r.font.size = Pt(9.5)

    section_bar("5. Co-residentes en el mismo numero (GENERAL ANAYA 144)")
    add_table(["Nombre", "Nacimiento", "Apellidos"], CO_RESIDENTES, [7.0, 3.0, 7.0])
    p = doc.add_paragraph()
    p.add_run("El padron consolidado no expone parentesco ni un identificador de vivienda; la lista reune a "
              "quienes declaran el mismo numero (144) o su letra A. No todos son familia.").font.size = Pt(9.5)

    section_bar("6. Patrimonio / Suministro electrico (CFE)")
    p = doc.add_paragraph()
    p.add_run("No hay medidor a nombre del sujeto ni de sus apellidos (SANCHEZ ALVARADO, SANCHEZ SODI) en la base "
              "CFE. El numero 144 de la calle si tiene servicio: cinco medidores, todos a nombre de TERCEROS. "
              "El titular del suministro no es el residente y la base CFE no trae fechas de alta ni de baja.").font.size = Pt(9.5)
    add_table(["Titular del servicio (CFE)", "Direccion en la base", "No. de servicio"],
              CFE_TITULARES, [6.0, 6.4, 4.6])
    p = doc.add_paragraph()
    p.add_run("Los titulares coinciden con co-residentes del mismo numero en el padron (LUNA, HERNANDEZ, VIEYRA): "
              "una vecindad de varios hogares en el mismo predio, no un unico dueno. No se les atribuye "
              "parentesco con el sujeto.").font.size = Pt(9.5)

    section_bar("7. Validacion externa de identidad (RENAPO y SAT)")
    p = doc.add_paragraph()
    p.add_run("La identidad se valido por via DIRECTA contra los proveedores del proyecto, sin pasar por la "
              "plataforma. Ni el RFC ni el NSS existen en ninguna base del corpus, de modo que ambos se "
              "resolvieron por consulta externa.").font.size = Pt(9.5)
    add_table(["Campo", "Valor devuelto"], [
        ("CURP ante RENAPO", "Vigente (status RCN). " + EXTERNO["renapo"]),
        ("Acta de nacimiento", EXTERNO["acta"]),
        ("RFC ante el SAT", EXTERNO["rfc"] + " - existe y es valido"),
        ("Fuente del RFC", EXTERNO["fuente_rfc"]),
        ("Aviso del SAT", EXTERNO["rfc_sat"]),
        ("NSS", EXTERNO["nss"]),
        ("Fecha de la consulta", EXTERNO["fecha"]),
    ], [4.6, 12.4])
    p = doc.add_paragraph()
    p.add_run("El CURP y los apellidos coinciden exactamente con el registro del padron y con la respuesta de "
              "RENAPO, y el RFC validado en el SAT corresponde al mismo nombre, fecha de nacimiento y entidad: la "
              "identidad queda confirmada por dos fuentes externas distintas a la local. El NSS sigue pendiente "
              "por un fallo del proveedor del IMSS; no es un descarte.").font.size = Pt(9.5)
    p = doc.add_paragraph()
    r = p.add_run("Comprobacion estructural de los identificadores:")
    r.bold = True
    r.font.size = Pt(9.5)
    for linea in [
        "RFC: el digito verificador calculado con la suma ponderada sobre sus doce primeros caracteres (modulo 11) "
        "coincide con el ultimo caracter del RFC entregado por la fuente.",
        "CURP: los seis digitos de fecha codifican 1992-01-21 y coinciden con la fecha de nacimiento del padron; la "
        "posicion de sexo marca hombre y la de entidad marca Ciudad de Mexico; la primera consonante interna "
        "corresponde al apellido paterno SANCHEZ.",
    ]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(linea).font.size = Pt(9.5)

    section_bar("8. Contacto registrado ante la AFORE (linea de cruce)")
    p = doc.add_paragraph()
    p.add_run("La consulta de AFORE por CURP devuelve, ademas del afore, un telefono y un correo que el trabajador "
              "tiene registrados. Es el unico dato de contacto del expediente y el hilo que abre hogar y vinculos "
              "cuando aparece en otra fuente.").font.size = Pt(9.5)
    add_table(["Campo", "Valor"], [
        ("AFORE", AFORE_CONTACTO["afore"]),
        ("Telefono registrado", AFORE_CONTACTO["telefono"] + " - " + AFORE_CONTACTO["operador"]),
        ("Correo registrado", AFORE_CONTACTO["correo"]),
        ("Barrido del telefono", AFORE_CONTACTO["barrrido"]),
    ], [4.6, 12.4])
    p = doc.add_paragraph()
    p.add_run("El correo nombra a un tercero (Imelda Silverio). En el corpus existen varias personas con ese "
              "nombre; se listan como CANDIDATAS NO CONFIRMADAS, sin vinculo probado con el sujeto: ninguna "
              "comparte domicilio, telefono ni registro con el, y un correo por si solo no identifica a nadie.").font.size = Pt(9.5)
    add_table(["Candidata", "CURP", "Nacimiento", "Domicilio en el corpus"],
              [(c[0], c[1], c[2], c[3]) for c in CANDIDATAS_IMELDA], [4.0, 4.2, 1.8, 7.0])
    p = doc.add_paragraph()
    p.add_run("Fuente de cada candidata: " + " | ".join(f"{c[0]}: {c[4]}" for c in CANDIDATAS_IMELDA) + ".").font.size = Pt(9)

    section_bar("9. Limites de la evidencia")
    for lim in LIMITES:
        p = doc.add_paragraph(style="List Number")
        p.add_run(lim).font.size = Pt(9.5)

    section_bar("10. Nota metodologica")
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
