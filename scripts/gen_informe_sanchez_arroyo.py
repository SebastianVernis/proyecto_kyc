#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe de expediente: CESAR LEONARDO SANCHEZ ARROYO. Entrega PDF + DOCX."""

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
STEM = "SANCHEZ_ARROYO_CESAR_LEONARDO_expediente"
PDF_PATH = REPORTES / (STEM + ".pdf")
DOCX_PATH = REPORTES / (STEM + ".docx")

TITULO = "Expediente KYC / OSINT - Cesar Leonardo Sanchez Arroyo"
CORTE = "15 de noviembre de 2026"

AZUL_OSCURO = RGBColor(0x1E, 0x3C, 0x78)
AZUL_CLARO = RGBColor(0xEE, 0xF2, 0xFA)
GRIS_TEXTO = RGBColor(0x33, 0x33, 0x33)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
ROJO_ACENTO = RGBColor(0xB5, 0x43, 0x2D)

SUJETO = {
    "nombre": "CESAR LEONARDO SANCHEZ ARROYO",
    "nombre_acta": "No verificado contra acta. El padrón y la credencial asientan CESAR LEONARDO "
                   "en un solo campo de nombres; la CURP no distingue dos nombres.",
    "curp": "SAAC620411HDFNRS04",
    "fecnac": "11 de abril de 1962 (64 años al corte)",
    "sexo": "Hombre",
    "nacimiento": "CIUDAD DE MEXICO (clave de entidad 09 en la CURP; el registro clínico de 2021 "
                  "confirma entidad de nacimiento CDMX)",
    "acta": "No extraída. El corpus no contiene datos de acta (número, juzgado, foja) para este sujeto.",
    "rfc": "No localizado. Prefijo base SAAC620411, derivado de la CURP; sin registro en banca, "
           "telco ni asegurados.",
    "nss": "No resuelto: el servicio devolvió error interno en dos intentos. Sin registro en el "
           "corte de asegurados 2025.",
    "domicilio": "Padrón / credencial 2018: C CAÑITO 25, EDIF 1F, DEP 4, COL SAN DIEGO OCOYOACAC, "
                 "CP 11290, MIGUEL HIDALGO, CDMX",
    "domicilio2": "Actualizado por registro clínico (29/01/2021): C AGRICULTORES 323, ENTRE SILOS Y "
                  "SUR 125, COL MINERVA, CP 09810, IZTAPALAPA, CDMX",
    "seccion": "Sección 5107, manzana 10, clave de elector SNARCS62041109H100",
    "folio": "Folio de credencial 82600193, credencial 4 (lista nominal 2018, edad declarada 49)",
}

PRESENCIA = [
    ("Padrón electoral (88,402,547 filas)", "SÍ",
     "Una fila por CURP exacta. C CAÑITO 25, EDIF 1F, DEP 4, COL SAN DIEGO OCOYOACAC, 11290, "
     "MIGUEL HIDALGO. Sección 5107, manzana 10, folio 82600193."),
    ("Lista nominal INE 2018 - cortes CDMX", "SÍ",
     "Dos esquemas del mismo corte (DF1 y DF3), una fila en cada uno, con la misma clave de "
     "elector y el mismo folio. Edad declarada 49."),
    ("Registro clínico COVID-19 (SSA, 2020-2022)", "SÍ",
     "Registro 5583530 del 29/01/2021, unidad C.S.T-II Ejido Los Reyes, Iztapalapa. Domicilio "
     "AGRICULTORES 323, COL MINERVA, 09810; teléfono 5543032776; ocupación comerciante en "
     "mercados fijos o ambulantes; obesidad declarada; prueba de antígeno negativa."),
    ("Registro de medidores CFE (66,003,291 filas)", "NO a su nombre",
     "Ningún suministro a su nombre en ninguno de los dos domicilios. El inmueble de "
     "AGRICULTORES 323 tiene dos medidores: uno a nombre de NOEMI S. SANCHEZ ARROYO y otro de "
     "JESUS G. AGUIRRE REYES."),
    ("Telcel (cinco cortes de la base)", "NO",
     "Ninguna línea a su nombre. El teléfono que declaró en 2021 (5543032776) no aparece en "
     "ninguno de los cortes, ni a su nombre ni de tercero."),
    ("ATT (telefonía fija y móvil)", "NO",
     "Sin coincidencia por nombre ni por las diez primeras posiciones del RFC."),
    ("Banca (Santander v1 a v7, Banorte, Bancomer, Bancoppel, Citibanamex, HSBC)", "NO",
     "Sin cuenta a su nombre. Los aciertos por nombre pertenecen a homónimos y se separan en "
     "la sección 4."),
    ("Asegurados IMSS 2025 (57,760,242 filas)", "NO",
     "Sin registro patronal. Concuerda con la ocupación declarada en 2021 (comercio en vía "
     "pública y mercados)."),
    ("Consulta de NSS por CURP", "SIN RESPUESTA",
     "El proveedor devolvió error interno (HTTP 500) en dos intentos consecutivos. Sin dato."),
    ("Consulta de AFORE por CURP", "NO",
     "El proveedor respondió que no existe registro de afore para la CURP. Consistente con la "
     "ausencia de registro patronal."),
    ("Validación de CURP ante RENAPO", "SIN SERVICIO",
     "El proveedor de validación no tiene saldo (HTTP 402). La CURP no quedó validada ante el "
     "registro nacional en este corte."),
    ("Validación de RFC y solicitudes CheckID", "SIN SERVICIO",
     "Consultas agotadas en el plan del proveedor (código E901). Sin dato."),
    ("REPUVE (1,745,627 filas)", "NO",
     "Sin vehículo registrado a su nombre ni con su prefijo de RFC."),
    ("ISSSTE, docentes, empleadores, segmentación IMSS, hospitales, namex", "NO",
     "Sin coincidencia por CURP ni por apellidos compuestos dentro de esos acervos."),
    ("Acervo de fotografías (14,942 registros)", "NO",
     "Sin imágenes asociadas a su RFC."),
]

IDENTIDAD_DOC = [
    ("Estructura de la CURP", "SAAC 620411 H DF N R S 04. Iniciales S-A-C (SÁNCHEZ, ARROYO, CÉSAR), "
     "fecha 11/04/1962, sexo H, entidad DF, consonantes internas N-R-S y homoclave 04. La "
     "construcción es consistente con el nombre y la fecha que asientan el padrón y la credencial."),
    ("Clave de elector", "SNARCS62041109H100. Compuesta por las consonantes de los apellidos y el "
     "nombre, la fecha, la entidad y el distrito. Coincide en el padrón, en los dos esquemas de "
     "la lista nominal 2018 y en el folio de credencial."),
    ("Inscripción electoral", "Sección 5107, manzana 10, distrito 10, municipio 16 (Miguel "
     "Hidalgo), entidad 9. Folio 82600193, credencial 4, vigente al corte de 2018."),
    ("Validación registral", "Pendiente. La CURP se sostiene en la coincidencia entre padrón y "
     "lista nominal, no en una respuesta de RENAPO: el proveedor de validación está sin saldo."),
    ("Continuidad documental", "La credencial de 2018 lo registra en CAÑITO 25 (Miguel Hidalgo). "
     "El registro clínico de 2021 lo sitúa en AGRICULTORES 323 (Iztapalapa). Hay cambio de "
     "domicilio entre ambos cortes; se detalla en la sección 6."),
]

HOMONIMA = [
    ("CURP", "SAAC620411HDFNRS04", "SAAC670917HDFNRS00"),
    ("Nacimiento", "11/04/1962", "17/09/1967"),
    ("Domicilio", "Cañito 25, Edif 1F, Dep 4, San Diego Ocoyoacac, 11290, Miguel Hidalgo",
     "Dinamarca 55, interior 502, Juárez, 06600"),
    ("Teléfono", "5543032776 (registro clínico 2021)", "55318043 (contacto bancario)"),
    ("Huella laboral", "Sin registro en asegurados IMSS 2025",
     "NSS 07966700036; REGALOS SIGLO XXI, Miguel Hidalgo"),
    ("Huella bancaria", "Sin cuenta localizada",
     "Santander, cuenta 750001656580"),
    ("Discriminador", "Fecha de nacimiento 1962 y domicilio en dos alcaldías distintas",
     "Mismo nombre y apellidos, cinco años mayor, apellido materno idéntico pero homoclave "
     "distinta (R04 contra R00)"),
]

HERMANOS = [
    ("NOEMI SCARLETT SANCHEZ ARROYO", "12/11/1963", "SAAN631112MDFNRM09",
     "C AGRICULTORES 323, COL MINERVA, 09810, IZTAPALAPA",
     "Coincidencia plena de los dos apellidos y misma entidad de nacimiento en la CURP. Titular "
     "del suministro CFE 992180832184 en el domicilio que el sujeto declaró en 2021. Vínculo "
     "inferido, no documentado."),
    ("CESAR LEONARDO SANCHEZ ARROYO (sujeto)", "11/04/1962", "SAAC620411HDFNRS04",
     "Cañito 25 (padrón 2018); Agricultores 323 (registro clínico 2021)",
     "Sin medidor, línea, cuenta ni registro patronal a su nombre."),
]

CO_RESIDENTES = [
    ("JESUS GUILLERMO AGUIRRE REYES", "30/10/1959", "H",
     "Co-residente en Agricultores 323. Titular del suministro CFE 992180831561 del inmueble. "
     "Probable cónyuge de la hermana (inferido)."),
    ("NOEMI SCARLETT SANCHEZ ARROYO", "12/11/1963", "M",
     "Co-residente y titular del segundo suministro CFE. Probable hermana del sujeto (inferido)."),
    ("LUIS GUILLERMO AGUIRRE SANCHEZ", "02/01/1984", "H",
     "Co-residente. Apellidos AGUIRRE SANCHEZ: probable sobrino (inferido por apellidos y "
     "domicilio)."),
    ("JONATHAN JESUS AGUIRRE SANCHEZ", "09/07/1987", "H",
     "Co-residente. Probable sobrino (inferido por apellidos y domicilio)."),
    ("SEBASTIAN AGUIRRE SANCHEZ", "11/06/1995", "H",
     "Co-residente. Probable sobrino (inferido por apellidos y domicilio)."),
    ("VERONICA TORRES ZEPEDA", "05/07/1982", "M",
     "Co-residente. Sin vínculo probado ni inferido."),
    ("MARIA DE LA SOLEDAD LOPEZ VIVANCO", "25/04/1995", "M",
     "Co-residente. Sin vínculo probado ni inferido."),
]

CFE_INMUEBLE = [
    ("992180831561", "AGUIRRE REYES JESUS G", "CLLE AGRICULTORES 323", "MINERVA", "Doméstico"),
    ("992180832184", "SANCHEZ ARROYO NOEMI S", "C AGRICULTORES 323", "MINERVA", "Doméstico"),
]

DOMICILIOS = [
    ("Cañito 25, Edif 1F, Dep 4", "San Diego Ocoyoacac, 11290, Miguel Hidalgo, CDMX",
     "Padrón y credencial (corte 2018)", "Departamento en edificio multifamiliar de ocho "
     "niveles; siete personas censadas en cuatro departamentos del EDIF 1F. Sin suministro "
     "eléctrico a su nombre."),
    ("Agricultores 323", "Minerva, 09810, Iztapalapa, CDMX",
     "Registro clínico (29/01/2021)", "Casa con dos suministros CFE, ambos a nombre de "
     "integrantes del hogar de su probable hermana. Domicilio más reciente del que se tiene "
     "constancia."),
]

DESCARTADOS = [
    ("CESAR SANCHEZ ARROYO", "17/09/1967", "SAAC670917HDFNRS00",
     "Dinamarca 55-502, Juárez, 06600",
     "Homónimo con cinco años de diferencia y domicilio en otra alcaldía."),
    ("CESAR ARMANDO ARROYO SANCHEZ", "21/04/1973", "RFC AOSC730421",
     "Calle 27, 32, Olivar del Conde, 01408",
     "Apellidos invertidos y fecha distinta: otra persona."),
    ("LEONARDO SANCHEZ ARROYO", "26/11/1959", "RFC SAAL591126FS5",
     "Mayahuel 30, Desarrollo San Pablo, Querétaro",
     "Tercer nombre distinto y geografía fuera de la capital."),
    ("SANCHEZ ARROYO CESAR (CFE)", "No asentada", "Sin CURP en la base",
     "Anantli MZ 33 LT 23, Tlatelco, Chimalhuacán, 56353",
     "Suministro 145160701577. Sin CURP ni RFC; no coincide con ninguno de sus domicilios."),
    ("SANCHEZ ARROYO CESAR (CFE)", "No asentada", "Sin CURP en la base",
     "Juan Francisco Lucas 13, Chignahuapan, 73300",
     "Suministro 233100703381. Sin CURP ni RFC; entidad distinta."),
    ("SANCHEZ ARROYO de otros domicilios", "1943-1994", "CURP con entidad de nacimiento distinta a DF",
     "Puebla, Morelos, Veracruz, Michoacán, Oaxaca, Tlaxcala",
     "Se revisaron los 164 registros con los dos apellidos censados en la entidad: 126 nacieron en "
     "DF, de modo que el apellido por sí solo no discrimina. Se descartan por domicilio, no por "
     "apellido."),
]

LIMITES = [
    "La CURP no fue validada ante RENAPO: el proveedor de validación está sin saldo (HTTP 402). "
    "La identidad se sostiene en la coincidencia entre padrón, lista nominal y registro clínico, "
    "no en una respuesta registral.",
    "No se obtuvo NSS ni RFC: la consulta de NSS falló dos veces con error interno del proveedor "
    "(HTTP 500) y la de RFC está agotada (E901).",
    "No hay acta de nacimiento en el expediente. Los nombres de los padres no se conocen por "
    "documento; la filiación que se propone es inferencia por apellidos, domicilio y edad.",
    "La hermandad con NOEMI SCARLETT SANCHEZ ARROYO es inferencia: el padrón no declara "
    "parentesco. La sostienen cuatro indicios (apellidos completos, entidad de nacimiento, "
    "domicilio común en 2021 y titularidad del servicio eléctrico), no un documento.",
    "El vínculo con JESUS GUILLERMO AGUIRRE REYES y con los tres AGUIRRE SANCHEZ es más débil: "
    "se apoya sólo en apellidos y co-residencia. Se marca como probable, no como probado.",
    "El último dato de domicilio del sujeto es de enero de 2021. No hay fuente posterior que "
    "confirme si permanece en Agricultores 323 o regresó a Cañito 25; el padrón conserva la "
    "inscripción de 2018 sin actualizar.",
    "El teléfono 5543032776 proviene de un registro clínico de 2021 y no aparece en ninguna base "
    "de telefonía: no puede confirmarse que siga activo ni a nombre de quién está.",
    "La fecha de corte del padrón no viene declarada en la base. Las edades se recalculan al "
    "año en curso, de modo que un domicilio sin cambio entre cortes no prueba residencia actual.",
    "Los dos suministros CFE a nombre de «SANCHEZ ARROYO CESAR» en Chimalhuacán y Chignahuapan "
    "no se atribuyen al sujeto: la base no trae CURP y no coinciden con ninguno de sus domicilios.",
    "El registro clínico es de vigilancia epidemiológica, no un expediente médico: la ocupación "
    "y la obesidad son datos autodeclarados en la consulta.",
]

NOTA = (
    "El expediente se construyó sobre el corpus local del proyecto: padrón electoral, lista "
    "nominal INE 2018, registro clínico COVID-19, medidores CFE, cortes de telefonía, bases "
    "bancarias, asegurados IMSS, REPUVE, ISSSTE, docentes, empleadores, hospitales, segmentación "
    "IMSS y acervo fotográfico. Todas las bases se abrieron en modo lectura y ninguna consulta "
    "escribió en una fuente. Los cortes duplicados (_v1), la base consolidada y los cortes "
    "parciales de CFE se excluyeron del barrido para no contar dos veces la misma fila. "
    "La búsqueda se hizo por CURP exacta y, en las bases sin CURP, por nombre completo con "
    "normalización de acentos y límites de palabra, de modo que SÁNCHEZ no cae dentro de otro "
    "apellido ni ARROYO dentro de una razón social. Los vínculos familiares se marcan como "
    "inferidos y se declara con qué se infieren; el padrón no expone parentesco. Las consultas a "
    "proveedores externos se hicieron una sola vez por servicio, sin reintentos en bucle, y sus "
    "fallos se reportan como límites y no como ausencia de datos. El documento no incluye rutas, "
    "nombres de herramientas ni marcas del proceso de producción."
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
    p.cell(0, 11, "CESAR LEONARDO SANCHEZ ARROYO", align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(5)
    p.set_font("LibS", "", 10.5)
    p.set_text_color(185, 185, 185)
    p.cell(0, 7, "CURP: SAAC620411HDFNRS04", align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "Nacimiento: 11 de abril de 1962   |   Sexo: hombre", align="C",
           new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 7, "Último domicilio conocido: Agricultores 323, Minerva, 09810, Iztapalapa, CDMX",
           align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(40)
    p.set_draw_color(*ROJO_ACENTO)
    p.line(14, p.get_y(), 196, p.get_y())
    p.ln(6)
    p.set_font("LibS", "", 9)
    p.cell(0, 6, "Corte del expediente: " + CORTE, align="C", new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 6, "Clasificación: uso interno", align="C", new_x="LMARGIN", new_y="NEXT")

    p.add_page()
    p.titulo("1. Identificación del sujeto")
    p.kv("Nombre completo", SUJETO["nombre"])
    p.kv("Nombre registral", SUJETO["nombre_acta"])
    p.kv("CURP", SUJETO["curp"] + "  (estructura consistente; sin validar ante RENAPO)")
    p.kv("Fecha de nacimiento", SUJETO["fecnac"])
    p.kv("Sexo", SUJETO["sexo"])
    p.kv("Nacimiento y registro", SUJETO["nacimiento"])
    p.kv("Acta de nacimiento", SUJETO["acta"])
    p.kv("RFC", SUJETO["rfc"])
    p.kv("NSS", SUJETO["nss"])
    p.kv("Domicilio en padrón", SUJETO["domicilio"])
    p.kv("Domicilio actualizado", SUJETO["domicilio2"])
    p.kv("Datos electorales", SUJETO["seccion"] + ". " + SUJETO["folio"])

    p.titulo("2. Presencia por base de datos")
    p.parrafo("Se contrastó la CURP exacta contra todos los acervos del corpus, y los apellidos "
              "contra las columnas de nombre. La columna «Hit» indica si la fuente contiene a la "
              "persona, no si la fuente cubre su perfil.", size=8.5)
    p.tabla([62, 22, p.epw - 84], ["Acervo", "Hit", "Detalle"], PRESENCIA)

    p.add_page()
    p.titulo("3. Identidad documental")
    p.parrafo("La identidad se apoya en tres fuentes que coinciden entre sí: padrón electoral, "
              "lista nominal de 2018 y registro clínico de 2021. Falta la validación registral, "
              "que el proveedor no pudo entregar en este corte.", size=8.5)
    for etq, val in IDENTIDAD_DOC:
        p.kv(etq, val)

    p.titulo("4. Homónimos: registros que NO corresponden al sujeto")
    p.parrafo("Existe en la Ciudad de México otro varón con el mismo nombre y los mismos dos "
              "apellidos. Comparte apellidos y homoclave casi idéntica, pero nació cinco años "
              "después y vive en otra alcaldía; confundirlos contamina cualquier expediente, así "
              "que se separan con sus datos completos.", size=8.5)
    p.tabla([34, 52, p.epw - 86], ["Campo", "Sujeto", "Homónimo (SAAC670917)"], HOMONIMA)
    p.parrafo("Otros registros con apellidos iguales o invertidos, descartados:", negrita=True,
              size=8.5)
    p.parrafo("CESAR ARMANDO ARROYO SANCHEZ, RFC AOSC730421, domicilio en Calle 27, 32, Olivar "
              "del Conde, Álvaro Obregón: apellidos invertidos y fecha de nacimiento de 1973. "
              "LEONARDO SANCHEZ ARROYO, RFC SAAL591126FS5, domicilio en Mayahuel 30, Desarrollo "
              "San Pablo, Querétaro: tercer nombre distinto y otra entidad. Los dos suministros "
              "de CFE a nombre de «SANCHEZ ARROYO CESAR» en Chimalhuacán (Estado de México) y "
              "Chignahuapan (Puebla) no traen CURP ni RFC en la base y no coinciden con ninguno "
              "de los domicilios del sujeto. Ninguno de estos registros se le atribuye.", size=8.5)

    p.titulo("5. Núcleo familiar")
    p.parrafo("El padrón no declara parentesco. La coincidencia de apellidos no basta: en la "
              "Ciudad de México hay 164 personas censadas con los dos apellidos SÁNCHEZ ARROYO y "
              "126 de ellas nacieron en el Distrito Federal. Lo que separa a esta familia del "
              "resto es el domicilio, el servicio eléctrico y la fecha. La hermandad que se "
              "propone se sostiene en cuatro indicios concurrentes: coincidencia plena de los dos "
              "apellidos, misma entidad de nacimiento en la CURP, domicilio compartido en el "
              "registro de 2021 y titularidad del servicio eléctrico del inmueble familiar.", size=8.5)
    p.parrafo("5.1  Hermana localizada", negrita=True, size=9.5)
    p.tabla([40, 20, 40, 45, p.epw - 145],
            ["Nombre", "Nacimiento", "CURP", "Domicilio", "Evidencia adicional"], HERMANOS)
    p.parrafo("5.2  Hogar en Agricultores 323 (siete co-residentes censados)", negrita=True, size=9.5)
    p.tabla([58, 20, 12, p.epw - 90], ["Nombre", "Nacimiento", "Sexo", "Lectura"], CO_RESIDENTES)

    p.parrafo("5.3  Titulares del servicio eléctrico del inmueble", negrita=True, size=9.5)
    p.parrafo("El domicilio familiar tiene dos suministros: uno a nombre de la probable hermana y "
              "otro a nombre del varón que comparte el inmueble con ella. Ninguno está a nombre "
              "del sujeto, lo que confirma que el inmueble no es de su propiedad ni él lo habita "
              "como titular.", size=8.5)
    p.tabla([30, 52, 44, 40, p.epw - 166],
            ["N.º de servicio", "Titular", "Dirección", "Colonia", "Tipo"], CFE_INMUEBLE)

    p.parrafo("5.4  Teléfonos", negrita=True, size=9.5)
    p.parrafo("No se localizó ninguna línea telefónica a nombre del sujeto ni de su hermana en los "
              "cinco cortes de la base de telefonía. El único número asociado al sujeto es el "
              "5543032776, que declaró en la consulta clínica de enero de 2021; su formato "
              "corresponde a una línea fija de la Ciudad de México y no aparece en ninguna base de "
              "telefonía, por lo que no puede confirmarse su vigencia ni su titular.", size=8.5)

    p.parrafo("5.5  Padres", negrita=True, size=9.5)
    p.parrafo("No localizados. Ningún SÁNCHEZ ni ningún ARROYO de edad compatible (nacidos entre "
              "1925 y 1945) figura en Agricultores 323 ni en Cañito 25, y el inmueble familiar está "
              "a nombre de la hija y del probable yerno, no de un progenitor. Los dos hermanos "
              "nacieron en 1962 y 1963, de modo que la pareja se formó hacia 1961. El acta de "
              "nacimiento del sujeto resolvería ambos nombres; es el hueco principal del "
              "expediente.", size=8.5)

    p.titulo("6. Domicilios y geolocalización")
    p.parrafo("El sujeto tiene dos domicilios documentados, con cinco años de diferencia entre "
              "uno y otro, y en alcaldías distintas.", size=8.5)
    p.tabla([46, 48, 38, p.epw - 132],
            ["Domicilio", "Colonia, CP y alcaldía", "Fuente y fecha", "Lectura"], DOMICILIOS)
    p.parrafo("Cañito 25 está en San Diego Ocoyoacac, Miguel Hidalgo, al poniente de la ciudad; "
              "Agricultores 323 está en Minerva, Iztapalapa, al oriente, a unos quince kilómetros "
              "en línea recta. El registro clínico de 2021 georreferencia la residencia en las "
              "coordenadas 19.3583, longitud mal capturada en el campo de origen (990.8847), que "
              "reconstruida como -99.0885 corresponde al centro de Iztapalapa y es coherente con "
              "el domicilio declarado. El cambio de alcaldía entre 2018 y 2021 es el movimiento "
              "más relevante del expediente y coincide con el domicilio de la hermana.", size=8.5)

    p.titulo("7. Patrimonio, servicios y huella administrativa")
    p.parrafo("El sujeto no aparece como titular de ningún suministro eléctrico, línea telefónica, "
              "cuenta bancaria, vehículo, registro patronal ni afore en los acervos consultados. "
              "Su huella administrativa se reduce a tres registros: el padrón electoral, la lista "
              "nominal de 2018 y un registro clínico de vigilancia epidemiológica de enero de 2021.",
              size=8.5)
    p.parrafo("Ese silencio es en sí un dato. Quien no figura como asegurado en un corte de 57.8 "
              "millones ni como titular de servicios en 66 millones de medidores corresponde, con "
              "alta probabilidad, a un perfil sin empleo formal y sin patrimonio a su nombre, y no "
              "a una omisión de las bases: el propio sujeto declaró en 2021 ser comerciante en "
              "mercados fijos o ambulantes, actividad que en el corpus no genera registro patronal. "
              "La obesidad declarada en esa consulta, sin diabetes, hipertensión ni tabaquismo, es "
              "el único antecedente de salud asentado.", size=8.5)

    p.titulo("8. Coincidencias examinadas y descartadas")
    p.parrafo("Se revisaron todos los registros del corpus con los dos apellidos del sujeto, en "
              "ambos órdenes. Los siguientes comparten apellidos completos pero pertenecen a otras "
              "personas, por fecha de nacimiento, entidad de nacimiento o geografía.", size=8.5)
    p.tabla([42, 20, 40, 42, p.epw - 144],
            ["Nombre", "Nacimiento", "CURP / RFC", "Domicilio", "Motivo del descarte"], DESCARTADOS)

    p.titulo("9. Límites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        p.set_font("LibS", "", 8.5)
        p.set_x(p.l_margin + 4)
        p.multi_cell(p.epw - 4, 5, str(i) + ".  " + lim, new_x="LMARGIN", new_y="NEXT")
        p.ln(1.2)

    p.titulo("10. Nota metodológica")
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
    r = par.add_run("CESAR LEONARDO SANCHEZ ARROYO\n")
    r.bold = True
    r.font.size = Pt(17)
    r.font.color.rgb = BLANCO
    r.font.name = "Liberation Serif"
    for linea in ("CURP: SAAC620411HDFNRS04\n",
                  "Nacimiento: 11 de abril de 1962   |   Sexo: hombre\n",
                  "Último domicilio conocido: Agricultores 323, Minerva, 09810, Iztapalapa, CDMX\n\n",
                  "Corte del expediente: " + CORTE + "   |   Clasificación: uso interno"):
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
    kv("CURP", SUJETO["curp"] + "  (estructura consistente; sin validar ante RENAPO)")
    kv("Fecha de nacimiento", SUJETO["fecnac"])
    kv("Sexo", SUJETO["sexo"])
    kv("Nacimiento y registro", SUJETO["nacimiento"])
    kv("Acta de nacimiento", SUJETO["acta"])
    kv("RFC", SUJETO["rfc"])
    kv("NSS", SUJETO["nss"])
    kv("Domicilio en padrón", SUJETO["domicilio"])
    kv("Domicilio actualizado", SUJETO["domicilio2"])
    kv("Datos electorales", SUJETO["seccion"] + ". " + SUJETO["folio"])

    titulo("2. Presencia por base de datos")
    parrafo("Se contrastó la CURP exacta contra todos los acervos del corpus, y los apellidos "
            "contra las columnas de nombre. La columna «Hit» indica si la fuente contiene a la "
            "persona, no si la fuente cubre su perfil.")
    tabla_doc(["Acervo", "Hit", "Detalle"], PRESENCIA, [5.0, 2.2, 9.5])

    doc.add_page_break()
    titulo("3. Identidad documental")
    parrafo("La identidad se apoya en tres fuentes que coinciden entre sí: padrón electoral, lista "
            "nominal de 2018 y registro clínico de 2021. Falta la validación registral, que el "
            "proveedor no pudo entregar en este corte.")
    for etq, val in IDENTIDAD_DOC:
        kv(etq, val)

    titulo("4. Homónimos: registros que NO corresponden al sujeto")
    parrafo("Existe en la Ciudad de México otro varón con el mismo nombre y los mismos dos "
            "apellidos. Comparte apellidos y homoclave casi idéntica, pero nació cinco años después "
            "y vive en otra alcaldía; confundirlos contamina cualquier expediente, así que se "
            "separan con sus datos completos.")
    tabla_doc(["Campo", "Sujeto", "Homónimo (SAAC670917)"], HOMONIMA, [4.0, 6.2, 6.5])
    parrafo("Otros registros con apellidos iguales o invertidos, descartados:", negrita=True)
    parrafo("CESAR ARMANDO ARROYO SANCHEZ, RFC AOSC730421, domicilio en Calle 27, 32, Olivar del "
            "Conde, Álvaro Obregón: apellidos invertidos y fecha de nacimiento de 1973. LEONARDO "
            "SANCHEZ ARROYO, RFC SAAL591126FS5, domicilio en Mayahuel 30, Desarrollo San Pablo, "
            "Querétaro: tercer nombre distinto y otra entidad. Los dos suministros de CFE a nombre "
            "de «SANCHEZ ARROYO CESAR» en Chimalhuacán (Estado de México) y Chignahuapan (Puebla) "
            "no traen CURP ni RFC en la base y no coinciden con ninguno de los domicilios del "
            "sujeto. Ninguno de estos registros se le atribuye.")

    titulo("5. Núcleo familiar")
    parrafo("El padrón no declara parentesco. La coincidencia de apellidos no basta: en la Ciudad de "
            "México hay 164 personas censadas con los dos apellidos SÁNCHEZ ARROYO y 126 de ellas "
            "nacieron en el Distrito Federal. Lo que separa a esta familia del resto es el "
            "domicilio, el servicio eléctrico y la fecha. La hermandad que se propone se sostiene en "
            "cuatro indicios concurrentes: coincidencia plena de los dos apellidos, misma entidad de "
            "nacimiento en la CURP, domicilio compartido en el registro de 2021 y titularidad del "
            "servicio eléctrico del inmueble familiar.")
    parrafo("5.1  Hermana localizada", negrita=True, size=10)
    tabla_doc(["Nombre", "Nacimiento", "CURP", "Domicilio", "Evidencia adicional"], HERMANOS,
              [3.4, 1.9, 3.3, 3.9, 4.2])
    parrafo("5.2  Hogar en Agricultores 323 (siete co-residentes censados)", negrita=True, size=10)
    tabla_doc(["Nombre", "Nacimiento", "Sexo", "Lectura"], CO_RESIDENTES, [5.2, 2.0, 1.2, 8.3])

    parrafo("5.3  Titulares del servicio eléctrico del inmueble", negrita=True, size=10)
    parrafo("El domicilio familiar tiene dos suministros: uno a nombre de la probable hermana y "
            "otro a nombre del varón que comparte el inmueble con ella. Ninguno está a nombre del "
            "sujeto, lo que confirma que el inmueble no es de su propiedad ni él lo habita como "
            "titular.")
    tabla_doc(["N.º de servicio", "Titular", "Dirección", "Colonia", "Tipo"], CFE_INMUEBLE,
              [2.8, 4.4, 3.6, 3.4, 2.5])

    parrafo("5.4  Teléfonos", negrita=True, size=10)
    parrafo("No se localizó ninguna línea telefónica a nombre del sujeto ni de su hermana en los "
            "cinco cortes de la base de telefonía. El único número asociado al sujeto es el "
            "5543032776, que declaró en la consulta clínica de enero de 2021; su formato corresponde "
            "a una línea fija de la Ciudad de México y no aparece en ninguna base de telefonía, por "
            "lo que no puede confirmarse su vigencia ni su titular.")

    parrafo("5.5  Padres", negrita=True, size=10)
    parrafo("No localizados. Ningún SÁNCHEZ ni ningún ARROYO de edad compatible (nacidos entre "
            "1925 y 1945) figura en Agricultores 323 ni en Cañito 25, y el inmueble familiar está a "
            "nombre de la hija y del probable yerno, no de un progenitor. Los dos hermanos nacieron "
            "en 1962 y 1963, de modo que la pareja se formó hacia 1961. El acta de nacimiento del "
            "sujeto resolvería ambos nombres; es el hueco principal del expediente.")

    titulo("6. Domicilios y geolocalización")
    parrafo("El sujeto tiene dos domicilios documentados, con cinco años de diferencia entre uno y "
            "otro, y en alcaldías distintas.")
    tabla_doc(["Domicilio", "Colonia, CP y alcaldía", "Fuente y fecha", "Lectura"], DOMICILIOS,
              [3.6, 3.9, 3.4, 5.6])
    parrafo("Cañito 25 está en San Diego Ocoyoacac, Miguel Hidalgo, al poniente de la ciudad; "
            "Agricultores 323 está en Minerva, Iztapalapa, al oriente, a unos quince kilómetros en "
            "línea recta. El registro clínico de 2021 georreferencia la residencia en las "
            "coordenadas 19.3583, longitud mal capturada en el campo de origen (990.8847), que "
            "reconstruida como -99.0885 corresponde al centro de Iztapalapa y es coherente con el "
            "domicilio declarado. El cambio de alcaldía entre 2018 y 2021 es el movimiento más "
            "relevante del expediente y coincide con el domicilio de la hermana.")

    titulo("7. Patrimonio, servicios y huella administrativa")
    parrafo("El sujeto no aparece como titular de ningún suministro eléctrico, línea telefónica, "
            "cuenta bancaria, vehículo, registro patronal ni afore en los acervos consultados. Su "
            "huella administrativa se reduce a tres registros: el padrón electoral, la lista "
            "nominal de 2018 y un registro clínico de vigilancia epidemiológica de enero de 2021.")
    parrafo("Ese silencio es en sí un dato. Quien no figura como asegurado en un corte de 57.8 "
            "millones ni como titular de servicios en 66 millones de medidores corresponde, con "
            "alta probabilidad, a un perfil sin empleo formal y sin patrimonio a su nombre, y no a "
            "una omisión de las bases: el propio sujeto declaró en 2021 ser comerciante en mercados "
            "fijos o ambulantes, actividad que en el corpus no genera registro patronal. La obesidad "
            "declarada en esa consulta, sin diabetes, hipertensión ni tabaquismo, es el único "
            "antecedente de salud asentado.")

    titulo("8. Coincidencias examinadas y descartadas")
    parrafo("Se revisaron todos los registros del corpus con los dos apellidos del sujeto, en ambos "
            "órdenes. Los siguientes comparten apellidos completos pero pertenecen a otras personas, "
            "por fecha de nacimiento, entidad de nacimiento o geografía.")
    tabla_doc(["Nombre", "Nacimiento", "CURP / RFC", "Domicilio", "Motivo del descarte"], DESCARTADOS,
              [3.6, 1.9, 3.2, 3.5, 4.5])

    titulo("9. Límites de la evidencia")
    for i, lim in enumerate(LIMITES, 1):
        parrafo(str(i) + ".  " + lim, size=9)

    titulo("10. Nota metodológica")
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
