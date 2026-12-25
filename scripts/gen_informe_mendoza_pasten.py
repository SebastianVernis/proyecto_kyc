#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe de expediente: MARICARMEN MENDOZA PASTEN. Entrega PDF + DOCX."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from fpdf import FPDF

REPORTES = Path("/mnt/disco2/projects/kyc/proyecto_kyc/reportes")
REPORTES.mkdir(parents=True, exist_ok=True)
STEM = "MENDOZA_PASTEN_MARICARMEN_expediente"
PDF_PATH = REPORTES / (STEM + ".pdf")
DOCX_PATH = REPORTES / (STEM + ".docx")

TITULO = "Expediente KYC / OSINT - Maricarmen Mendoza Pasten"

AZUL_OSCURO = RGBColor(0x1E, 0x3C, 0x78)
AZUL_CLARO = RGBColor(0xEE, 0xF2, 0xFA)
GRIS_TEXTO = RGBColor(0x33, 0x33, 0x33)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
ROJO_ACENTO = RGBColor(0xB5, 0x43, 0x2D)

SUJETO = {
    "nombre": "MARICARMEN MENDOZA PASTEN",
    "nombre_acta": "MARI CARMEN MENDOZA PASTEN (dos nombres, según acta)",
    "curp": "MEPM740618MDFNSR00",
    "fecnac": "18 de junio de 1974 (52 años al corte)",
    "sexo": "Mujer",
    "nacimiento": "DISTRITO FEDERAL - registro en Iztapalapa (entidad 09, municipio 007)",
    "acta": "Acta de nacimiento 00028, año 1974, juzgado de Iztapalapa",
    "rfc": "No localizado. Prefijo base MEPM740618 (derivado de la CURP)",
    "nss": "No resuelto (servicio sin respuesta). Sin registro en el corte de asegurados 2025",
    "domicilio": "C GRANJEROS 273, COL PROGRESO DEL SUR, CP 09810, IZTAPALAPA, CDMX",
    "seccion": "Sección 2344, manzana 17, clave de elector MNPSMR74061809M400",
    "folio": "Folio de credencial 70804242, credencial 1 (lista nominal 2018, edad declarada 37)",
}

PRESENCIA = [
    ("Padrón electoral (88,402,547 filas)", "SÍ",
     "1 fila por CURP exacta. C GRANJEROS 273, COL PROGRESO DEL SUR, 09810, IZTAPALAPA. "
     "Sección 2344, manzana 17, folio 70804242."),
    ("Lista nominal INE 2018 - corte CDMX", "SÍ",
     "Dos filas, una por cada esquema del mismo corte. Mismo folio, credencial 1, "
     "edad declarada 37 años."),
    ("Lista nominal INE 2018 - barrido CURP parcial", "HOMÓNIMA",
     "Una persona con la misma fecha de nacimiento y nombre, apellido materno distinto. "
     "Se separa en la sección 4."),
    ("Registro de medidores CFE (66,003,291 filas)", "NO a su nombre",
     "El inmueble donde reside tiene dos suministros a nombre de integrantes de la familia "
     "PASTEN. Ningún medidor a nombre de la sujeto."),
    ("Asegurados IMSS 2025 (57,760,242 filas)", "NO",
     "Sin registro patronal. Dos hermanos sí figuran: CINTHYA (NSS 37886905977) y "
     "CÉSAR IVAHN (NSS 39917017632)."),
    ("Consulta de NSS por CURP", "SIN RESPUESTA",
     "El servicio devolvió error interno en dos intentos consecutivos. Sin dato."),
    ("Consulta de AFORE por CURP", "NO",
     "El proveedor respondió que no existe registro de afore para la CURP. Concuerda con "
     "la ausencia en el corte de asegurados."),
    ("Validación de CURP ante RENAPO", "SÍ",
     "CURP vigente, datos registrales completos: nombres, fecha, sexo, entidad y acta."),
    ("Telcel (cinco cortes de la base)", "NO a su nombre",
     "Siete líneas del grupo familiar a nombre de hermanos y co-residentes, dos de ellas "
     "registradas en el domicilio. Ninguna a nombre del sujeto."),
    ("ATT", "NO",
     "Las diez primeras posiciones de su RFC aparecen asociadas a otra persona en "
     "Monterrey. Se documenta en la sección 4."),
    ("Banca (Santander v1 a v7 y demás bases bancarias)", "NO",
     "Sin cuenta a su nombre. Sí hay cuentas y teléfonos de tres hermanos."),
    ("REPUVE (1,745,627 filas)", "NO",
     "Sin vehículo registrado a su nombre ni con su RFC."),
    ("ISSSTE, docentes, hospitales, COVID, empleadores", "NO",
     "Sin coincidencia por CURP ni por apellidos compuestos dentro de esos acervos."),
    ("Acervo de fotografías (14,942 registros)", "NO",
     "Sin imágenes asociadas a su RFC."),
]

IDENTIDAD_DOC = [
    ("CURP validada ante RENAPO", "Vigente. Nombres, primer apellido, segundo apellido, fecha de "
     "nacimiento, sexo y entidad coinciden con el padrón y con la lista nominal."),
    ("Nombre registral", "MARI CARMEN, en dos nombres. El padrón y la credencial lo asientan "
     "como una sola palabra: MARICARMEN."),
    ("Lugar de registro", "Entidad 09 (Distrito Federal), municipio 007 (Iztapalapa). El acta se "
     "levantó en la misma demarcación donde se le localiza residiendo."),
    ("Documento probatorio", "Acta de nacimiento 00028 del año 1974, tomo y foja sin captura. "
     "El ejemplar no se ha extraído."),
    ("Continuidad documental", "El domicilio de la credencial 2018 (GRANJEROS 273) es el mismo "
     "que reporta el padrón vigente: sin cambio de domicilio entre ambos cortes."),
]

HOMONIMA = [
    ("CURP", "MEPM740618MDFNSR00", "MEPM740618MDFNXR00"),
    ("Apellidos", "MENDOZA PASTEN", "MENDOZA PEÑA"),
    ("Nacimiento", "18/06/1974", "18/06/1974"),
    ("Domicilio (padrón)", "C GRANJEROS 273, Progreso del Sur, 09810",
     "C JACARANDAS 69, Subestación, 10900"),
    ("Sección / manzana", "2344 / 17", "3104 / 7"),
    ("Folio de credencial", "70804242 (credencial 1)", "73819542 (credencial 2)"),
    ("Suministro eléctrico", "Sin medidor a su nombre",
     "Medidor en OPICHEM MZ 112 LT 6, Pedregal de San Nicolás"),
    ("Registro clínico", "Sin registro", "Registro 16173448, 05/03/2022, docentes, "
     "La Magdalena Contreras"),
]

HERMANOS = [
    ("JOSÉ MENDOZA PASTEN", "18/06/1967", "MEPJ670618HDFNSS07",
     "C GRANJEROS 273, Progreso del Sur, 09810",
     "Co-residente en el domicilio del sujeto. Línea 5514811312 registrada en esa misma "
     "dirección; segunda línea 5559910866. Nacido en DF."),
    ("CINTHYA MENDOZA PASTEN", "18/01/1969", "MEPC690118MDFNSN09",
     "C ORIENTE 172, Banjidal, 09450 (padrón); CASCADA 829, Banjidal (telco)",
     "NSS 37886905977; empleador GREGORIO PIKU JIMENO MENDOZA, Iztapalapa. Líneas 5534559496 "
     "y 5545667468. Cuenta Santander 740000919970."),
    ("JULIETA MENDOZA PASTEN", "30/07/1969", "No asentada en el padrón",
     "C GRANJEROS 273, Progreso del Sur, 09810",
     "Co-residente. Clave de elector MNPSJL69073009M601; nacida en DF. Línea 5535192395 a su "
     "nombre, con domicilio distinto (Valle de Luces)."),
    ("CÉSAR IVAHN MENDOZA PASTEN", "30/03/1970", "MEPC700330HDFNSS04",
     "AV NEVADO 69 INT 03, Portales, 03300",
     "NSS 39917017632; empleador BOARD & CFO SOLUTIONS, Benito Juárez. Línea 5532335556. "
     "Medidor CFE 967200701036 en BARRANCA DEL MUERTO 47, Coyoacán."),
    ("OSWALDO MENDOZA PASTEN", "26/11/1973", "MEPO731126HDFNSS06",
     "RTNO LLANO REAL 3 B, Cofradía de San Miguel, 54715, Cuautitlán Izcalli",
     "Cuenta Santander 750060940930; teléfono 55658304. RFC MEPO731126FVA."),
    ("MARICARMEN MENDOZA PASTEN (sujeto)", "18/06/1974", "MEPM740618MDFNSR00",
     "C GRANJEROS 273, Progreso del Sur, 09810",
     "Sin medidor, línea, cuenta ni registro patronal a su nombre."),
]

CO_RESIDENTES = [
    ("MARÍA ESTELA DÍAZ ALBA", "21/08/1943", "M", "Co-residente. Sin vínculo probado."),
    ("CARMEN PASTEN GUTIÉRREZ", "16/07/1946", "M",
     "Titular del suministro principal de CFE del inmueble. Probable madre (inferido)."),
    ("ANTONIO PASTEN DÍAZ", "13/06/1962", "H", "Co-residente. Sin vínculo probado."),
    ("FEDERICO SALGADO SALGADO", "25/03/1966", "H", "Co-residente. Sin vínculo probado."),
    ("JOSÉ MENDOZA PASTEN", "18/06/1967", "H", "Hermano (coincidencia plena de apellidos)."),
    ("MARIO PASTEN DÍAZ", "03/06/1968", "H", "Co-residente. Sin vínculo probado."),
    ("JULIETA MENDOZA PASTEN", "30/07/1969", "M", "Hermana (coincidencia plena de apellidos)."),
    ("MARICARMEN MENDOZA PASTEN", "18/06/1974", "M", "SUJETO DEL EXPEDIENTE."),
    ("ANTONIO JONATHAN PASTEN JIMÉNEZ", "02/03/1987", "H", "Co-residente. Sin vínculo probado."),
    ("KAREN ALEXANDRA PASTEN OLIVARES", "17/12/1994", "M",
     "Co-residente. Titular de la línea 5533354832 registrada en el domicilio."),
    ("MICHELLE ANDREA PASTEN OLIVARES", "19/03/1999", "M", "Co-residente. Sin vínculo probado."),
]

CFE_INMUEBLE = [
    ("992690200140", "CARMEN PASTEN G", "GRANJEROS 273", "PROGRESO DEL SUR", "Principal"),
    ("992730300118", "PASTEN GUTIERREZ JORGE", "GRANJEROS 273 2", "PROGRESO DEL SUR",
     "Segundo suministro"),
]

TELEFONOS = [
    ("5514811312", "JOSÉ MENDOZA PASTEN", "GRANJEROS 273 S/N, Progreso del Sur, 09810",
     "Telcel"),
    ("5533354832", "KAREN A. PASTEN OLIVARES", "GRANJEROS 273, Progreso del Sur, 09810",
     "Telcel"),
    ("5535192395", "JULIETA MENDOZA PASTEN", "CLLE HALO EDIF F4 304, Valle de Luces", "Telcel"),
    ("5559910866", "JOSÉ MENDOZA PASTEN", "693 C NO. 28, Paseos de Taxqueña", "Telcel"),
    ("5532335556", "CÉSAR IVAHN MENDOZA PASTEN", "NEVADO 69 INT 03, Portales, 03300", "Telcel"),
    ("5534559496", "CINTHYA MENDOZA PASTEN", "CASCADA 829, Banjidal, 09450", "Telcel"),
    ("5545667468", "CINTHYA MENDOZA PASTEN", "CASCADA 829, Banjidal, 09450", "Telcel"),
    ("5521486722", "OSWALDO MENDOZA PASTEN", "LLANO REAL, San Miguel", "Telcel"),
    ("55658304", "OSWALDO MENDOZA PASTEN", "RTNO LLANO REAL 3 B, Cuautitlán Izcalli", "Banca"),
    ("56726930", "CINTHYA MENDOZA PASTEN", "NEVADO 69 INT 703, Portales", "Banca"),
]

DESCARTADOS = [
    ("FELIPE AARÓN MENDOZA PASTEN", "24/04/1986", "MEPF860424HMCNSL09",
     "BENITO JUÁREZ 1, San Antonio Mazapa, Calpulalpan, Tlaxcala, 90220",
     "CURP con entidad de nacimiento Michoacán; 12 años menor; radica en Tlaxcala. "
     "Grupo familiar distinto."),
    ("MÓNICA MARLEM MENDOZA PASTEN", "21/03/1987", "MEPM870321MTLNSN03",
     "FRANCISCO I MADERO 11, San Antonio Mazapa, Calpulalpan, Tlaxcala, 90220",
     "CURP con entidad de nacimiento Tlaxcala; comparte colonia con el anterior. "
     "Grupo familiar distinto."),
    ("JHEIMI MENDOZA PASTEN", "01/01/1995", "MEPJ950101MHGNSH01",
     "C HIDALGO S/N, Centro, 42190, Mineral de la Reforma, Hidalgo",
     "CURP con entidad de nacimiento Hidalgo; sin vínculo con el domicilio ni con el grupo."),
    ("MA GUADALUPE MENDOZA PEREZ", "18/06/1974", "RFC MEPM740618BK9",
     "ESPINOSA PTE, Centro, Monterrey, Nuevo León",
     "Coincide en las diez primeras posiciones del RFC y en la fecha de nacimiento, "
     "pero el apellido materno y la geografía son distintos. Persona distinta."),
]

LIMITES = [
    "El padrón no expone parentesco. La hermandad se afirma por coincidencia plena de ambos "
    "apellidos, misma entidad de nacimiento en la CURP (Distrito Federal) y co-residencia o "
    "historial documental compartido. No sustituye a un acta.",
    "La filiación materna es inferencia: CARMEN PASTEN GUTIÉRREZ es la titular del suministro "
    "principal del inmueble, tiene el apellido materno del grupo y 28 años más que la hija "
    "mayor. No hay acta que lo confirme.",
    "No se localizó al padre. Ningún varón de apellido MENDOZA reside en el inmueble ni aparece "
    "ligado al grupo en las bases consultadas. El acta de nacimiento 00028 de 1974 resolvería "
    "ambos nombres y sigue pendiente de extracción.",
    "El NSS no se pudo resolver: el servicio devolvió error interno en dos intentos. La ausencia "
    "en el corte de asegurados 2025 apunta a falta de empleo formal registrado, no a ausencia "
    "de número de seguridad social.",
    "La consulta de AFORE respondió sin registro. Es coherente con lo anterior, pero ambas "
    "ausencias se refieren a un solo corte y a un solo proveedor.",
    "CFE no tiene medidor a su nombre. La base no trae fechas de alta ni de baja, de modo que "
    "la titularidad del inmueble no se puede fechar, y el titular del contrato no es "
    "necesariamente quien lo habita.",
    "Las bases telefónicas y bancarias dejan la CURP vacía en la mayoría de sus filas: la "
    "ausencia de línea o de cuenta a su nombre no prueba que no las tenga.",
    "La lista nominal de 2018 no cubre todas las entidades del país. Para la Ciudad de México "
    "sí hay cobertura, y el sujeto aparece en dos de sus esquemas.",
    "Existe una homónima con idéntica fecha de nacimiento y nombre (apellido materno PEÑA). Sus "
    "registros —suministro eléctrico, atención clínica, actividad docente— no se le atribuyen y "
    "se documentan aparte para impedir contaminación del expediente.",
    "No se localizó fotografía asociada a su RFC en el acervo de imágenes disponible.",
]

NOTA = (
    "Barrido efectuado sobre 63 archivos de bases locales, con la CURP exacta como llave "
    "primaria y dos llaves secundarias —CURP parcial de diez posiciones y RFC base de diez— "
    "para detectar homónimos y variantes. Los nombres se buscaron por palabra completa con "
    "normalización de acentos y fronteras de palabra; los teléfonos se normalizaron a dígitos. "
    "Todas las consultas se ejecutaron en modo de sólo lectura. La CURP se validó ante el "
    "registro nacional, y la lista nominal se contrastó en todos sus esquemas. Los acervos "
    "consultados suman 88.4 millones de registros de padrón, 66.0 millones de medidores, 57.8 "
    "millones de asegurados, 4.6 millones de registros del corte electoral de la capital y 1.7 "
    "millones de vehículos. Corte del expediente: 4 de noviembre de 2026."
)


class PDF(FPDF):
    def __init__(self):
        super().__init__("P", "mm", "A4")
        self.set_auto_page_break(auto=True, margin=20)
        self.add_font("LibS", "", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")
        self.add_font("LibS", "B", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")
        self.add_font("LibS", "I", "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf")
        self.add_font("Serif", "B", "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf")
        self.add_font("Serif", "", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf")
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("LibS", "", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 5, "Expediente KYC / OSINT - " + SUJETO["nombre"], align="L")
        self.cell(0, 5, "Página " + str(self.page_no()) + " de {nb}", align="R",
                  new_x="LMARGIN", new_y="NEXT")
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-15)
        self.set_font("LibS", "", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 5, "Uso interno - " + datetime.now().strftime("%Y-%m-%d"), align="C")

    def titulo(self, texto):
        if self.get_y() > self.h - 45:
            self.add_page()
        self.set_font("Serif", "B", 12)
        self.set_text_color(*BLANCO)
        self.set_fill_color(*ROJO_ACENTO)
        x, y = self.l_margin, self.get_y()
        self.rect(x, y, self.epw, 8, "F")
        self.set_xy(x + 2, y + 1.4)
        self.cell(self.epw - 4, 5.4, texto.upper())
        self.set_y(y + 11)
        self.set_text_color(*GRIS_TEXTO)

    def parrafo(self, texto, size=9, negrita=False, sangria=0, espacio=2):
        self.set_font("LibS", "B" if negrita else "", size)
        self.set_x(self.l_margin + sangria)
        self.multi_cell(self.epw - sangria, 5, texto, new_x="LMARGIN", new_y="NEXT")
        self.ln(espacio)

    def kv(self, etiqueta, valor):
        self.set_font("LibS", "B", 8.5)
        self.set_x(self.l_margin)
        self.cell(48, 5.5, etiqueta + ":")
        self.set_font("LibS", "", 8.5)
        self.multi_cell(self.epw - 48, 5.5, valor, new_x="LMARGIN", new_y="NEXT")
        self.ln(0.8)

    def tabla(self, anchos, cabecera, filas, size=7.6):
        if self.get_y() + 12 > self.h - 22:
            self.add_page()
        self._cabecera(anchos, cabecera, size)
        for k, fila in enumerate(filas):
            self.set_font("LibS", "", size)
            lineas = 1
            for i, c in enumerate(fila):
                lineas = max(lineas, len(self.multi_cell(anchos[i] - 2, 5.2, str(c),
                                                         dry_run=True, output="LINES")))
            rh = 5.2 * lineas + 2
            if self.get_y() + rh > self.h - 22:
                self.add_page()
                self._cabecera(anchos, cabecera, size)
                self.set_font("LibS", "", size)
            y0 = self.get_y()
            x0 = self.l_margin
            self.set_fill_color(*(AZUL_CLARO if k % 2 else RGBColor(255, 255, 255)))
            self.rect(x0, y0, sum(anchos), rh, "F")
            for i, c in enumerate(fila):
                self.set_xy(x0 + sum(anchos[:i]), y0 + 1)
                self.multi_cell(anchos[i] - 2, 5.2, str(c), align="L")
            self.set_y(y0 + rh)
        self.ln(4)

    def _cabecera(self, anchos, cabecera, size):
        self.set_font("LibS", "B", size)
        self.set_fill_color(*AZUL_OSCURO)
        self.set_text_color(*BLANCO)
        lineas = 1
        for i, h in enumerate(cabecera):
            lineas = max(lineas, len(self.multi_cell(anchos[i] - 2, 5.2, h, dry_run=True,
                                                     output="LINES")))
        rh = 5.2 * lineas + 2
        x0, y0 = self.l_margin, self.get_y()
        self.rect(x0, y0, sum(anchos), rh, "F")
        for i, h in enumerate(cabecera):
            self.set_xy(x0 + sum(anchos[:i]), y0 + 1)
            self.multi_cell(anchos[i] - 2, 5.2, h, align="L")
        self.set_y(y0 + rh)
        self.set_text_color(*GRIS_TEXTO)


def build_pdf():
    p = PDF()
    p.set_margins(14, 14, 14)
    p.add_page()
    p.set_fill_color(22, 27, 38)
    p.rect(0, 0, 210, 297, "F")
    p.set_draw_color(*ROJO_ACENTO)
    p.set_line_width(0.6)
    p.line(14, 60, 196, 60)
    p.set_font("Serif", "B", 26)
    p.set_text_color(*BLANCO)
    p.set_xy(14, 66)
    p.cell(0, 13, "EXPEDIENTE KYC / OSINT", align="C", new_x="LMARGIN", new_y="NEXT")
    p.set_font("Serif", "", 19)
    p.cell(0, 11, "MARICARMEN MENDOZA PASTEN", align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(5)
    p.set_font("LibS", "", 10.5)
    p.set_text_color(185, 185, 185)
    p.cell(0, 7, "CURP: MEPM740618MDFNSR00", align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "Nacimiento: 18 de junio de 1974   |   Sexo: mujer", align="C",
           new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "Domicilio: C Granjeros 273, Progreso del Sur, 09810, Iztapalapa, CDMX",
           align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(40)
    p.set_draw_color(*ROJO_ACENTO)
    p.line(14, p.get_y(), 196, p.get_y())
    p.ln(6)
    p.set_font("LibS", "", 9)
    p.cell(0, 6, "Corte del expediente: 4 de noviembre de 2026", align="C",
           new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 6, "Clasificación: uso interno", align="C", new_x="LMARGIN", new_y="NEXT")

    p.add_page()
    p.titulo("1. Identificación del sujeto")
    p.kv("Nombre completo", SUJETO["nombre"])
    p.kv("Nombre registral", SUJETO["nombre_acta"])
    p.kv("CURP", SUJETO["curp"] + "  (validada ante el registro nacional)")
    p.kv("Fecha de nacimiento", SUJETO["fecnac"])
    p.kv("Sexo", SUJETO["sexo"])
    p.kv("Nacimiento y registro", SUJETO["nacimiento"])
    p.kv("Acta de nacimiento", SUJETO["acta"])
    p.kv("RFC", SUJETO["rfc"])
    p.kv("NSS", SUJETO["nss"])
    p.kv("Domicilio declarado", SUJETO["domicilio"])
    p.kv("Datos electorales", SUJETO["seccion"] + ". " + SUJETO["folio"])

    p.add_page()
    p.titulo("2. Presencia por base de datos")
    p.parrafo("Se contrastó la CURP exacta contra todos los acervos del corpus, y los "
              "apellidos contra las columnas de nombre. La columna «Hit» indica si la fuente "
              "contiene a la persona, no si la fuente cubre su perfil.", size=8.5)
    p.tabla([62, 22, p.epw - 84], ["Acervo", "Hit", "Detalle"], PRESENCIA)

    p.add_page()
    p.titulo("3. Identidad documental")
    p.parrafo("La CURP se validó ante el registro nacional, cuyo resultado se compara abajo "
              "con lo asentado en el padrón y en la credencial.", size=8.5)
    for etq, val in IDENTIDAD_DOC:
        p.kv(etq, val)

    p.titulo("4. Homónimos: registros que NO corresponden al sujeto")
    p.parrafo("En la Ciudad de México existe otra mujer con el mismo nombre y la misma fecha "
              "de nacimiento, y un homónimo varón fuera de la capital que comparte las diez "
              "primeras posiciones del RFC. Confundirlos contamina cualquier expediente, así "
              "que se separan con sus datos completos.", size=8.5)
    p.tabla([34, 52, p.epw - 86], ["Campo", "Sujeto", "Homónima (MENDOZA PEÑA)"], HOMONIMA)
    p.parrafo("Segundo homónimo, detectado por RFC base:", negrita=True, size=8.5)
    p.parrafo("MA GUADALUPE MENDOZA PEREZ, nacida el 18 de junio de 1974, RFC MEPM740618BK9, "
              "domicilio en Espinosa Pte., Centro, Monterrey, Nuevo León; teléfonos 8110529343 "
              "y 8110277269. Comparte la fecha de nacimiento y las diez primeras posiciones del "
              "RFC, pero el apellido materno, el nombre de pila y la geografía son distintos: "
              "persona distinta. Ninguno de sus registros se atribuye al sujeto.", size=8.5)

    p.titulo("5. Núcleo familiar")
    p.parrafo("El padrón no declara parentesco. La hermandad se sostiene en cuatro indicios "
              "concurrentes: coincidencia plena de los dos apellidos, misma entidad de "
              "nacimiento en la CURP, domicilio compartido o historial documental común, y "
              "edad compatible con una misma pareja de padres.", size=8.5)
    p.parrafo("5.1  Hermanos", negrita=True, size=9.5)
    p.tabla([40, 20, 40, 45, p.epw - 145],
            ["Nombre", "Nacimiento", "CURP", "Domicilio", "Evidencia adicional"], HERMANOS)
    p.parrafo("5.2  Hogar en C Granjeros 273 (once co-residentes censados)", negrita=True, size=9.5)
    p.tabla([58, 20, 12, p.epw - 90], ["Nombre", "Nacimiento", "Sexo", "Lectura"], CO_RESIDENTES)

    p.parrafo("5.3  Titulares del servicio eléctrico del inmueble", negrita=True, size=9.5)
    p.parrafo("El domicilio tiene dos suministros, ambos a nombre de integrantes de la familia "
              "PASTEN. Ninguno está a nombre del sujeto ni de sus hermanos de apellido MENDOZA, "
              "lo que confirma que el inmueble es propiedad o posesión del lado materno.", size=8.5)
    p.tabla([30, 52, 44, 40, p.epw - 166],
            ["N.º de servicio", "Titular", "Dirección", "Colonia", "Tipo"], CFE_INMUEBLE)

    p.parrafo("5.4  Líneas telefónicas del grupo familiar", negrita=True, size=9.5)
    p.parrafo("Siete líneas telefónicas y tres números de contacto bancario quedan a nombre de "
              "los hermanos y de una sobrina. Dos de esas líneas —la de JOSÉ y la de KAREN— "
              "están registradas en Granjeros 273, lo que confirma el domicilio como residencia "
              "efectiva y no sólo declarada. Ninguna línea está a nombre del sujeto.", size=8.5)
    p.tabla([26, 52, 62, p.epw - 140], ["Teléfono", "Titular", "Domicilio registrado", "Fuente"],
            TELEFONOS)

    p.parrafo("5.5  Padres", negrita=True, size=9.5)
    p.parrafo("Madre probable: CARMEN PASTEN GUTIÉRREZ, nacida el 16 de julio de 1946, residente "
              "del mismo domicilio y titular del suministro eléctrico principal. Tres datos "
              "concurren: el apellido materno del grupo es PASTEN, la diferencia de edad (21 años "
              "al nacer el primer hijo, 28 al nacer el sujeto) es la de una madre, y es la "
              "persona de mayor edad que figura como titular del inmueble. Es una inferencia, no "
              "un hecho documentado.", size=8.5)
    p.parrafo("Padre: no localizado. Ningún varón de apellido MENDOZA reside en Granjeros 273 ni "
              "aparece ligado al grupo en los acervos consultados. Los seis hermanos nacieron "
              "entre 1967 y 1974, de modo que la pareja se formó hacia 1966. El acta de "
              "nacimiento del sujeto resolvería ambos nombres.", size=8.5)

    p.titulo("6. Patrimonio, servicios y huella administrativa")
    p.parrafo("El sujeto no aparece como titular de ningún suministro eléctrico, línea "
              "telefónica, cuenta bancaria, vehículo, registro patronal ni afore en los acervos "
              "consultados. Su huella administrativa se reduce a dos registros: el padrón "
              "electoral y la lista nominal de 2018, ambos con el mismo domicilio y sin cambio "
              "entre cortes.", size=8.5)
    p.parrafo("Ese silencio es en sí un dato: quien no figura como asegurado ni como titular de "
              "servicios en un corte de 57.8 millones de asegurados y 66 millones de medidores "
              "corresponde, con alta probabilidad, a un perfil sin empleo formal registrado y sin "
              "patrimonio a su nombre, no a una omisión de las bases. La verificación de esa "
              "hipótesis requiere el acta y, con ella, la constancia de la CURP completa y la "
              "consulta de seguridad social.", size=8.5)

    p.titulo("7. Coincidencias examinadas y descartadas")
    p.parrafo("Se revisaron todos los registros del corpus con los dos apellidos del sujeto. "
              "Los siguientes comparten apellidos compuestos pero pertenecen a otros grupos "
              "familiares, por entidad de nacimiento y geografía.", size=8.5)
    p.tabla([42, 20, 40, 42, p.epw - 144],
            ["Nombre", "Nacimiento", "CURP", "Domicilio", "Motivo del descarte"], DESCARTADOS)

    p.titulo("8. Límites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        p.set_font("LibS", "", 8.5)
        p.set_x(p.l_margin + 4)
        p.multi_cell(p.epw - 4, 5, str(i) + ".  " + lim, new_x="LMARGIN", new_y="NEXT")
        p.ln(1.2)

    p.titulo("9. Nota metodológica")
    p.parrafo(NOTA, size=8.5)

    for setter in ("set_title", "set_author", "set_creator", "set_producer", "set_subject",
                   "set_keywords"):
        try:
            getattr(p, setter)("" if setter != "set_title" else TITULO)
        except Exception:
            pass

    p.output(str(PDF_PATH))
    print("PDF ->", PDF_PATH)


def sombrear(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def build_docx():
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10)
    st.font.color.rgb = GRIS_TEXTO
    for sec in doc.sections:
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.0)
        sec.right_margin = Cm(2.0)

    for _ in range(5):
        doc.add_paragraph("")
    tabla = doc.add_table(rows=1, cols=1)
    tabla.style = "Table Grid"
    c = tabla.cell(0, 0)
    sombrear(c, "161B26")
    par = c.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = par.add_run("EXPEDIENTE KYC / OSINT\n")
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    r = par.add_run("MARICARMEN MENDOZA PASTEN\n")
    r.bold = True
    r.font.size = Pt(17)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    for linea in ("CURP: MEPM740618MDFNSR00\n", "Nacimiento: 18 de junio de 1974   |   Sexo: mujer\n",
                  "Domicilio: C Granjeros 273, Progreso del Sur, 09810, Iztapalapa, CDMX\n\n",
                  "Corte del expediente: 4 de noviembre de 2026   |   Clasificación: uso interno"):
        r = par.add_run(linea)
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0xC8, 0xC8, 0xC8)
    doc.add_page_break()

    def titulo(texto):
        par = doc.add_paragraph()
        par.paragraph_format.space_before = Pt(12)
        par.paragraph_format.space_after = Pt(6)
        r = par.add_run(texto.upper())
        r.bold = True
        r.font.size = Pt(12)
        r.font.name = "Liberation Serif"
        r.font.color.rgb = ROJO_ACENTO

    def parrafo(texto, negrita=False, size=9.5):
        par = doc.add_paragraph()
        par.paragraph_format.space_after = Pt(5)
        r = par.add_run(texto)
        r.bold = negrita
        r.font.size = Pt(size)

    def kv(etq, val):
        par = doc.add_paragraph()
        par.paragraph_format.space_after = Pt(1)
        r = par.add_run(etq + ": ")
        r.bold = True
        r.font.size = Pt(9.5)
        r = par.add_run(val)
        r.font.size = Pt(9.5)

    def tabla_doc(cabecera, filas, anchos=None):
        t = doc.add_table(rows=1, cols=len(cabecera))
        t.style = "Table Grid"
        for i, h in enumerate(cabecera):
            cell = t.rows[0].cells[i]
            sombrear(cell, "1E3C78")
            p = cell.paragraphs[0]
            r = p.add_run(h)
            r.bold = True
            r.font.size = Pt(8)
            r.font.color.rgb = BLANCO
        for k, fila in enumerate(filas):
            cells = t.add_row().cells
            for i, v in enumerate(fila):
                if k % 2:
                    sombrear(cells[i], "EEF2FA")
                p = cells[i].paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                r = p.add_run(str(v))
                r.font.size = Pt(8)
        if anchos:
            for row in t.rows:
                for i, w in enumerate(anchos):
                    row.cells[i].width = Cm(w)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    titulo("1. Identificación del sujeto")
    kv("Nombre completo", SUJETO["nombre"])
    kv("Nombre registral", SUJETO["nombre_acta"])
    kv("CURP", SUJETO["curp"] + "  (validada ante el registro nacional)")
    kv("Fecha de nacimiento", SUJETO["fecnac"])
    kv("Sexo", SUJETO["sexo"])
    kv("Nacimiento y registro", SUJETO["nacimiento"])
    kv("Acta de nacimiento", SUJETO["acta"])
    kv("RFC", SUJETO["rfc"])
    kv("NSS", SUJETO["nss"])
    kv("Domicilio declarado", SUJETO["domicilio"])
    kv("Datos electorales", SUJETO["seccion"] + ". " + SUJETO["folio"])

    titulo("2. Presencia por base de datos")
    parrafo("Se contrastó la CURP exacta contra todos los acervos del corpus, y los apellidos "
            "contra las columnas de nombre. La columna «Hit» indica si la fuente contiene a la "
            "persona, no si la fuente cubre su perfil.")
    tabla_doc(["Acervo", "Hit", "Detalle"], PRESENCIA, [5.0, 2.2, 9.5])

    doc.add_page_break()
    titulo("3. Identidad documental")
    parrafo("La CURP se validó ante el registro nacional, cuyo resultado se compara abajo con lo "
            "asentado en el padrón y en la credencial.")
    for etq, val in IDENTIDAD_DOC:
        kv(etq, val)

    titulo("4. Homónimos: registros que NO corresponden al sujeto")
    parrafo("En la Ciudad de México existe otra mujer con el mismo nombre y la misma fecha de "
            "nacimiento, y un homónimo varón fuera de la capital que comparte las diez primeras "
            "posiciones del RFC. Confundirlos contamina cualquier expediente, así que se separan "
            "con sus datos completos.")
    tabla_doc(["Campo", "Sujeto", "Homónima (MENDOZA PEÑA)"], HOMONIMA, [4.0, 6.2, 6.5])
    parrafo("Segundo homónimo, detectado por RFC base:", negrita=True)
    parrafo("MA GUADALUPE MENDOZA PEREZ, nacida el 18 de junio de 1974, RFC MEPM740618BK9, "
            "domicilio en Espinosa Pte., Centro, Monterrey, Nuevo León; teléfonos 8110529343 y "
            "8110277269. Comparte la fecha de nacimiento y las diez primeras posiciones del RFC, "
            "pero el apellido materno, el nombre de pila y la geografía son distintos: persona "
            "distinta. Ninguno de sus registros se atribuye al sujeto.")

    titulo("5. Núcleo familiar")
    parrafo("El padrón no declara parentesco. La hermandad se sostiene en cuatro indicios "
            "concurrentes: coincidencia plena de los dos apellidos, misma entidad de nacimiento "
            "en la CURP, domicilio compartido o historial documental común, y edad compatible con "
            "una misma pareja de padres.")
    parrafo("5.1  Hermanos", negrita=True, size=10)
    tabla_doc(["Nombre", "Nacimiento", "CURP", "Domicilio", "Evidencia adicional"], HERMANOS,
              [3.4, 1.9, 3.3, 3.9, 4.2])
    parrafo("5.2  Hogar en C Granjeros 273 (once co-residentes censados)", negrita=True, size=10)
    tabla_doc(["Nombre", "Nacimiento", "Sexo", "Lectura"], CO_RESIDENTES, [5.2, 2.0, 1.2, 8.3])

    parrafo("5.3  Titulares del servicio eléctrico del inmueble", negrita=True, size=10)
    parrafo("El domicilio tiene dos suministros, ambos a nombre de integrantes de la familia "
            "PASTEN. Ninguno está a nombre del sujeto ni de sus hermanos de apellido MENDOZA, lo "
            "que confirma que el inmueble es propiedad o posesión del lado materno.")
    tabla_doc(["N.º de servicio", "Titular", "Dirección", "Colonia", "Tipo"], CFE_INMUEBLE,
              [2.8, 4.4, 3.6, 3.4, 2.5])

    parrafo("5.4  Líneas telefónicas del grupo familiar", negrita=True, size=10)
    parrafo("Siete líneas telefónicas y tres números de contacto bancario quedan a nombre de los "
            "hermanos y de una sobrina. Dos de esas líneas —la de JOSÉ y la de KAREN— están "
            "registradas en Granjeros 273, lo que confirma el domicilio como residencia efectiva "
            "y no sólo declarada. Ninguna línea está a nombre del sujeto.")
    tabla_doc(["Teléfono", "Titular", "Domicilio registrado", "Fuente"], TELEFONOS,
              [2.4, 4.4, 5.4, 2.0])

    parrafo("5.5  Padres", negrita=True, size=10)
    parrafo("Madre probable: CARMEN PASTEN GUTIÉRREZ, nacida el 16 de julio de 1946, residente del "
            "mismo domicilio y titular del suministro eléctrico principal. Tres datos concurren: "
            "el apellido materno del grupo es PASTEN, la diferencia de edad (21 años al nacer el "
            "primer hijo, 28 al nacer el sujeto) es la de una madre, y es la persona de mayor "
            "edad que figura como titular del inmueble. Es una inferencia, no un hecho "
            "documentado.")
    parrafo("Padre: no localizado. Ningún varón de apellido MENDOZA reside en Granjeros 273 ni "
            "aparece ligado al grupo en los acervos consultados. Los seis hermanos nacieron entre "
            "1967 y 1974, de modo que la pareja se formó hacia 1966. El acta de nacimiento del "
            "sujeto resolvería ambos nombres.")

    titulo("6. Patrimonio, servicios y huella administrativa")
    parrafo("El sujeto no aparece como titular de ningún suministro eléctrico, línea telefónica, "
            "cuenta bancaria, vehículo, registro patronal ni afore en los acervos consultados. Su "
            "huella administrativa se reduce a dos registros: el padrón electoral y la lista "
            "nominal de 2018, ambos con el mismo domicilio y sin cambio entre cortes.")
    parrafo("Ese silencio es en sí un dato: quien no figura como asegurado ni como titular de "
            "servicios en un corte de 57.8 millones de asegurados y 66 millones de medidores "
            "corresponde, con alta probabilidad, a un perfil sin empleo formal registrado y sin "
            "patrimonio a su nombre, no a una omisión de las bases. La verificación de esa "
            "hipótesis requiere el acta y, con ella, la constancia de la CURP completa y la "
            "consulta de seguridad social.")

    titulo("7. Coincidencias examinadas y descartadas")
    parrafo("Se revisaron todos los registros del corpus con los dos apellidos del sujeto. Los "
            "siguientes comparten apellidos compuestos pero pertenecen a otros grupos familiares, "
            "por entidad de nacimiento y geografía.")
    tabla_doc(["Nombre", "Nacimiento", "CURP", "Domicilio", "Motivo del descarte"], DESCARTADOS,
              [3.6, 1.9, 3.2, 3.5, 4.5])

    titulo("8. Límites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        parrafo(str(i) + ".  " + lim, size=9)

    titulo("9. Nota metodológica")
    parrafo(NOTA)

    cp = doc.core_properties
    cp.title = TITULO
    cp.author = ""
    cp.last_modified_by = ""
    cp.comments = ""
    cp.subject = ""
    cp.keywords = ""
    cp.category = ""
    cp.revision = 1

    doc.save(str(DOCX_PATH))
    print("DOCX ->", DOCX_PATH)


if __name__ == "__main__":
    build_pdf()
    build_docx()
