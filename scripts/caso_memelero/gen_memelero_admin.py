#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memelero — red completa con la estructura de administración (informe verificado en panel Meta).
Salida: reportes/MEMELERO_RED_ADMINISTRACION.pdf + .docx"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_RED_ADMINISTRACION"
FECHA = "18 de octubre de 2026 — corte 03:05 CST"
DIAG = os.path.join(AQUI, "red_memelero_admin.png")

a16 = json.load(open(os.path.join(AQUI, "a16_related.json")))
rel = {r["etiqueta"]: ((r.get("items") or [{}])[0] or {}) for r in a16["runs"]}


def lim(t, n=210):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:n]


ADMINS = [
    ("Farit Reyes Domínguez", "Operador principal", "FB 100004723685598 · IG @farit_r_do"),
    ("Tobías Maldonado", "Operador secundario", "FB 61588806821027"),
    ("Abigail Torres", "Administradora", "FB 61573810822256"),
    ("Gretel Martínez", "Administradora", "FB 61589043369180"),
    ("Chuy Pérez", "Administrador", "FB 61589318186837"),
    ("Norma Hernández López", "Administradora", "FB 100001551196784 · IG @norma_morocha"),
    ("Jade Colibrí", "Administrador(a)", "FB 100092592737933"),
    ("Natalia Martínez", "Administradora", "FB 61588914344446"),
    ("Liss Cartas", "Administradora", "FB 61589161173578"),
    ("Freddy Sílosive", "Administrador", "FB freddy.silosive"),
    ("Mari Legaliza", "Administradora", "FB 100080244115134"),
]

CONTACTOS = [
    ("Correos de la página", "faritreyesdominguez@gmail.com · faritreyes02@gmail.com · tobiasmaldonadorivera@gmail.com"),
    ("Teléfonos vinculados", "922 289 8301 · 951 611 9395"),
]

OPERADOR = [
    ("Nombre", "FARIT REYES DOMINGUEZ"),
    ("Nacimiento", "02-ene-1989 (37 años)"),
    ("RFC", "REDF890102HD7"),
    ("CURP", "REDF890102HOCYMR07"),
    ("Facebook", "facebook.com/100004723685598"),
    ("Instagram", "@farit_r_do"),
    ("Domicilio INE", "C Naranjos Mza G Lote Ext 9, Fracc Los Tamarindos, CP 70760, Oaxaca"),
]

ESPOSA = [
    ("Nombre", "NORMA LIZETH HERNANDEZ LOPEZ"),
    ("Nacimiento", "08-ago-1996 (30 años)"),
    ("RFC", "HELN960808"),
    ("CURP", "HELN960808MVZRPR07"),
    ("Facebook", "facebook.com/normalizeth.hernandezlopez · IG @norma_morocha"),
    ("Domicilio INE", "Álvaro Obregón 34, Santa Clara, CP 96730, Minatitlán, Veracruz"),
]

PAGINAS = []
NOMBRES_REL = [
    ("Colectivo Colibrí de Jade", "FB DEJADECOLIBRICOLECTIVO · IG colibri_jade_colectivo"),
    ("Memelerita Oaxaqueña", "FB 61574643520315"),
    ("Memelerito Oaxaqueño", "FB 61574756525999"),
    ("Pata de Guanaco", "FB pata.de.guanaco.2025 · IG patade_guanaco"),
    ("Chiquerito Oaxaqueño", "FB 61561237799044"),
    ("Memelero MX", "FB 61551055456823"),
    ("Jade Colibrí (perfil)", "FB jade.colibri.2025"),
    ("Espacio-Arte Psicoactivx", "FB 100064761188479"),
    ("Librería Arte y Artesanías", "FB elcuervoledijoalgatonegro"),
    ("Colectivo Cultural Minatitlán", "FB minatitlancolectivocultural"),
    ("El Ángel de Fuego", "FB 61550493594338"),
]
MESES = {"January": "ene", "February": "feb", "March": "mar", "April": "abr", "May": "may", "June": "jun",
         "July": "jul", "August": "ago", "September": "sep", "October": "oct", "November": "nov", "December": "dic"}


def fecha_es(t):
    t = (t or "").strip()
    for en, es in MESES.items():
        if t.startswith(en):
            resto = t[len(en):].strip().replace(",", "")
            partes = resto.split()
            if len(partes) == 2:
                return f"{partes[0]} {es} {partes[1]}"
    return t


for nombre, enlaces in NOMBRES_REL:
    it = rel.get(nombre, {})
    est = "NO DISPONIBLE" if it.get("error") == "not_available" else ("EXISTE" if it.get("title") else "SIN DATO")
    fol = it.get("followers")
    cre = fecha_es((it.get("creation_date") or "")[:20])
    PAGINAS.append((nombre, enlaces, est, (f"{fol:,}" if isinstance(fol, int) else "—"), cre or "—"))

CRUCES = [
    ("Abigail Torres", "Administradora (ID 61573810822256)", "Firma 69 posts del corpus como «Abigail Torres»", "Doble vínculo: autoría y administración"),
    ("Tobías Maldonado", "Operador secundario; correo tobiasmaldonadorivera@gmail.com", "Handle X @Mald82855Tobias («Mald» + «Tobias»)", "La cuenta de X queda atribuida al operador secundario"),
    ("Memelero MX", "Página relacionada en el informe", "Apareció en la búsqueda de perfiles FB del 17-oct; hoy «no disponible»", "Nodo satélite retirado"),
    ("Memelerita / Memelerito", "Páginas relacionadas", "4,200 y 4,278 seguidores · creadas el mismo día (30-mar-2025)", "Dos satélites espejo de la marca"),
    ("Jade Colibrí", "Administrador(a) y perfil personal", "552 seguidores; Colectivo Colibrí de Jade (307)", "Nodo cultural/activista en Oaxaca"),
    ("Norma Hernández López", "Administradora y esposa del operador principal", "Mismo núcleo familiar en la administración", "Administración familiar, no solo profesional"),
]

p = Informe("MEMELERO — RED Y ADMINISTRACIÓN", "Red y administración · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Informe de red — documento restringido",
          "MEMELERO OAXAQUENO\nRED COMPLETA CON ADMINISTRACIÓN",
          "Quién opera la página, qué cuentas comparten administración y cómo se conecta la red satélite",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuentes", "Informe de administración verificado en el panel de Meta (aportado) · verificación pública con Apify"),
           ("Criterio", "Los roles y datos de identidad provienen del informe de administración; la existencia y métricas de las páginas, de Apify")])

p.h1("1. Resumen")
for t in [
    "La página no es una operación anónima: tiene un administrador principal identificado, Farit Reyes Domínguez, y un operador secundario, Tobías Maldonado.",
    "La administración es de once perfiles, con un núcleo familiar: Norma Lizeth Hernández López, esposa del operador principal, también es administradora.",
    "La página declara tres correos y dos teléfonos de contacto; uno de los correos (tobiasmaldonadorivera@gmail.com) corresponde al operador secundario y explica el handle X @Mald82855Tobias.",
    "Once páginas o cuentas están relacionadas por coadministración o por los mismos operadores. Dos satélites de marca, Memelerita y Memelerito Oaxaqueño, se crearon el mismo día (30-mar-2025) y suman más de 8,400 seguidores.",
    "Abigail Torres, una de las tres firmas del contenido, es además administradora de la página: el vínculo autoría-administración queda cerrado.",
    "El operador principal tiene domicilio registrado en Oaxaca (CP 70760) y un domicilio probable en Minatitlán, Veracruz, mismo municipio del Colectivo Cultural Minatitlán y del núcleo familiar.",
]:
    p.para("• " + t)

p.h1("2. Ficha de la página y contactos")
p.kv([("Nombre", "MEMELERO OAXAQUEÑO"), ("Facebook", "facebook.com/memelero.oaxaqueno"),
      ("Instagram", "instagram.com/memelero_oaxaqueno"), ("ID de página", "100087551287379")] + CONTACTOS)

p.h1("3. Estructura de administración (11 perfiles)")
p.tabla(["Nombre", "Rol", "Perfiles identificados"], ADMINS, [2.6, 2.0, 5.7], fs=7.4)

p.h1("4. Operador principal")
p.kv(OPERADOR)
p.h2("4.1 Esposa del administrador principal (también administradora)")
p.kv(ESPOSA)
p.para("Domicilio probable del administrador principal: Álvaro Obregón 34, Santa Clara, CP 96730, Minatitlán, Veracruz. "
       "El informe de origen lo vincula al domicilio de la esposa y al núcleo de páginas culturales de Minatitlán.")

p.h1("5. Páginas y cuentas relacionadas")
p.tabla(["Página / cuenta", "Enlaces", "Estado", "Seguidores", "Creada"], PAGINAS, [2.3, 3.6, 1.5, 1.1, 1.3], fs=6.9)
p.para("Estado y métricas verificados con Apify el 18-oct-2026. «No disponible» significa que la página ya no es accesible públicamente.")

p.h1("6. Cruces con la evidencia pública")
p.tabla(["Nodo", "Según administración", "Evidencia pública", "Lectura"], CRUCES, [1.9, 3.0, 3.2, 2.2], fs=6.9)

p.h1("7. La red completa")
for t in [
    "Núcleo: página FB (36,000 seguidores) + Instagram (114) + Revista El Memelero + #clubmemeleros.",
    "Administración: Farit Reyes Domínguez (principal) + Tobías Maldonado (secundario) + 9 administradores, entre ellos Abigail Torres y Norma Hernández López.",
    "Satélites de marca: Memelerita (4,200) y Memelerito (4,278) Oaxaqueños, creados el 30-mar-2025; Chiquerito Oaxaqueño (87); Memelero MX (hoy no disponible).",
    "Nodos culturales: Colectivo Colibrí de Jade (307) y el perfil de Jade Colibrí (552); Librería Arte y Artesanías (194); Colectivo Cultural Minatitlán (838); Pata de Guanaco (216); El Ángel de Fuego (121).",
    "Difusión: grupo Noticias de los Valles Centrales de Oaxaca de Juárez (100,800 miembros) y las páginas Entérate Oaxaca Nuevo León (24,016) y Red de Denuncia Ciudadana Oaxaca (4,511).",
    "Externo: X @Mald82855Tobias (289 seguidores), atribuido al operador secundario por el correo y el handle.",
]:
    p.para("• " + t)

p.h1("8. Confirmado por el informe vs por la evidencia pública")
p.tabla(["Dato", "Fuente", "Estado"],
        [("Identidad del administrador principal y roles", "Informe de administración (panel Meta)", "CONFIRMADO (documento aportado)"),
         ("Correos y teléfonos de la página", "Informe de administración", "CONFIRMADO (documento aportado)"),
         ("Once páginas relacionadas", "Informe de administración", "CONFIRMADO (documento) + existencia pública verificada"),
         ("Métricas y fechas de creación de las páginas", "Apify pages-scraper", "CONFIRMADO"),
         ("Abigail Torres = firma y administradora", "Corpus + informe", "CONFIRMADO (coincidencia de nombre y rol)"),
         ("X @Mald82855Tobias = Tobías Maldonado", "Correo + handle", "ALTA (no verificable por API de X)")],
        [4.4, 3.4, 2.9], fs=7.2)

p.h1("9. Metodología y nota de uso")
for t in [
    "Los roles, identidades, RFC/CURP y domicilios provienen del informe de administración aportado, que declara verificación en el panel de Meta y bases oficiales; este documento no los revalida.",
    "La existencia, métricas y fechas de las páginas relacionadas se verificaron con facebook-pages-scraper (Apify) el 18-oct-2026.",
    "El informe de origen es confidencial y contiene datos personales: este documento debe tratarse como restringido y no difundirse fuera del análisis.",
    "No se incluyen datos de contacto de personas distintas de las que figuran en el informe de administración; no se infieren vínculos adicionales.",
]:
    p.para("• " + t)


def diag(path):
    W, H = 1680, 1080
    img = Image.new("RGB", (W, H), "#0F1B33")
    d = ImageDraw.Draw(img)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        fb = f = fs = ImageFont.load_default()

    def caja(x, y, w, h, texto, color, fuente=f):
        d.rounded_rectangle([x, y, x + w, y + h], 12, fill=color, outline="#0B1226", width=2)
        bb = d.multiline_textbbox((0, 0), texto, font=fuente, spacing=4, align="center")
        d.multiline_text((x + (w - (bb[2] - bb[0])) / 2, y + (h - (bb[3] - bb[1])) / 2), texto,
                         font=fuente, fill="#FFFFFF", spacing=4, align="center")

    def linea(x1, y1, x2, y2, color="#5B7BB5", w=2):
        d.line([x1, y1, x2, y2], fill=color, width=w)

    d.text((34, 22), "RED MEMELERO — ADMINISTRACIÓN, SATÉLITES Y DIFUSIÓN", font=fb, fill="#FFFFFF")
    d.text((34, 60), "Roles: informe de administración (panel Meta) · métricas: Apify 18-oct-2026", font=fs, fill="#A9BEE0")

    # núcleo
    caja(620, 100, 440, 96, "MEMELERO OAXAQUENO\n36,000 seguidores", "#B0243A", fb)

    # operadores (izquierda)
    caja(40, 250, 400, 110, "FARIT REYES DOMÍNGUEZ\nOperador principal\nRFC REDF890102HD7", "#B08A3E")
    caja(40, 390, 400, 110, "NORMA L. HERNÁNDEZ LÓPEZ\nAdministradora · esposa\nCURP HELN960808MVZRPR07", "#7A5C2E")
    linea(440, 305, 620, 150, "#B08A3E", 3)
    linea(440, 445, 620, 185, "#7A5C2E", 3)

    # administradores (derecha, 4 columnas x 3 filas)
    adm = ["Tobías Maldonado\nsecundario", "Abigail Torres", "Gretel Martínez", "Chuy Pérez",
           "Jade Colibrí", "Natalia Martínez", "Liss Cartas", "Freddy Sílosive",
           "Mari Legaliza", "Norma Hernández", "", ""]
    for i, nombre in enumerate([a for a in adm if a]):
        col, fila = i % 4, i // 4
        caja(1060 + col * 150, 240 + fila * 96, 140, 82, nombre, "#3A4A6B", fs)
    linea(1060, 288, 1060 - 20, 196, "#3A4A6B", 2)

    # satélites (2 filas x 3)
    sat = [("Memelerita Oaxaqueña\n4,200", "#2E6B57"), ("Memelerito Oaxaqueño\n4,278", "#2E6B57"),
           ("Chiquerito Oaxaqueño\n87", "#2E6B57"), ("Memelero MX\nno disponible", "#555B66"),
           ("Colectivo Colibrí\n307", "#2E6B57"), ("Jade Colibrí\n552", "#2E6B57")]
    for i, (nombre, color) in enumerate(sat):
        col, fila = i % 3, i // 3
        caja(80 + col * 500, 640 + fila * 96, 460, 80, nombre, color, f)
    linea(700, 196, 700, 640, "#2E6B57", 2)

    # difusión
    caja(80, 880, 700, 80, "GRUPO NOTICIAS VALLES CENTRALES\n100,800 miembros", "#8B6B2E", f)
    caja(820, 880, 780, 80, "ENTÉRATE OAXACA NL 24,016 · RED DE DENUNCIA 4,511", "#8B6B2E", fs)
    linea(300, 800, 300, 880, "#B08A3E", 2)
    linea(1000, 196, 1000, 880, "#B08A3E", 2)
    img.save(path)


diag(DIAG)

p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.2, "Figura 1. Núcleo, operadores, administradores, satélites y nodos de difusión. "
                    "Los roles provienen del informe de administración; las métricas, de Apify.", align="L", new_x="LMARGIN", new_y="NEXT")

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

doc = docx_base("MEMELERO — RED Y ADMINISTRACIÓN", "Red completa con administración (corte 18-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — RED Y ADMINISTRACIÓN", size=17)
d_p(doc, f"Sujeto: página FB ID 100087551287379 — Corte: {FECHA}")
d_h(doc, "1. Estructura de administración")
d_tab(doc, ["Nombre", "Rol", "Perfiles"], ADMINS, [4.2, 3.4, 8.0], fs=7.4)
d_h(doc, "2. Operador principal")
d_kv(doc, OPERADOR)
d_h(doc, "3. Esposa (administradora)")
d_kv(doc, ESPOSA)
d_h(doc, "4. Páginas relacionadas")
d_tab(doc, ["Página", "Enlaces", "Estado", "Seguidores", "Creada"], PAGINAS, [4.0, 6.0, 2.2, 2.0, 2.0], fs=7.0)
d_h(doc, "5. Cruces")
d_tab(doc, ["Nodo", "Administración", "Evidencia", "Lectura"], CRUCES, [3.2, 4.6, 5.4, 3.2], fs=6.9)
d_h(doc, "6. Nota de uso")
d_p(doc, "Documento restringido: contiene datos personales del informe de administración. No difundir fuera del análisis.", bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("relacionadas:", len(PAGINAS), "| admins:", len(ADMINS))
