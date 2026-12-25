#!/usr/bin/env python3
"""Informe: Mapeo de menciones negativas de Juan Manuel Delgado González.
Salida: reportes/DELGADO_JUAN_MANUEL_mapeo.docx (+ .raw en borradores/)
Datos: datos/delgado/analisis.json y piezas ya descargadas.
"""
import json, re, unicodedata, os, shutil, datetime
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = "/mnt/disco2/projects/kyc/proyecto_kyc/datos/delgado/"
PROY = "/mnt/disco2/projects/kyc/proyecto_kyc/"
OUT_DOCX = PROY + "reportes/DELGADO_JUAN_MANUEL_mapeo.docx"
RAW_DOCX = PROY + "borradores/DELGADO_JUAN_MANUEL_mapeo.raw.docx"
FIG = BASE + "grafo_contagio.png"

A = json.load(open(BASE + "analisis.json"))
items = A["items"]
CL = A["clusters"]

# ---------------------------------------------------------------- utilidades
EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002190-\U000021FF\U00002B00-\U00002BFF️⃣🛑🏴⚡🔥👀🙄✅❌⚠️✉️▶️⏸️⛏️]",
    re.U)

def limpio(t, n=0):
    t = t or ""
    t = EMOJI.sub("", t)
    t = t.replace("“", "«").replace("”", "»").replace("‘", "'").replace("’", "'")
    t = re.sub(r"\s+", " ", t).strip()
    if n and len(t) > n:
        t = t[: n - 1].rstrip() + "…"
    return t

def eng(i):
    return sum(v for v in i["engagement"].values() if isinstance(v, int))

def eng_txt(i):
    partes = [f"{k} {v:,}".replace(",", ".") for k, v in i["engagement"].items() if v]
    a = i.get("alcance") or 0
    if a:
        partes.append(f"alcance {a:,}".replace(",", "."))
    return ", ".join(partes) if partes else "s/d"

def fecha_larga(iso):
    if not iso or not re.match(r"\d{4}-\d{2}-\d{2}$", iso):
        return iso or "s/f"
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
             "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    y, m, d = iso.split("-")
    return f"{int(d)} de {meses[int(m) - 1]} de {y}"

# ---------------------------------------------------------------- helpers docx
def set_cell_bg(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)

def add_hyperlink(paragraph, url, text, size=8.5):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                          is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), "1155CC"); rPr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rPr.append(sz)
    rf = OxmlElement("w:rFonts"); rf.set(qn("w:ascii"), "Calibri"); rf.set(qn("w:hAnsi"), "Calibri"); rPr.append(rf)
    r.append(rPr)
    t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    paragraph._p.append(h)
    return h

def add_page_field(paragraph):
    r = paragraph.add_run()
    fld = OxmlElement("w:fldChar"); fld.set(qn("w:fldCharType"), "begin"); r._r.append(fld)
    r2 = paragraph.add_run()
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = " PAGE "
    r2._r.append(it)
    r3 = paragraph.add_run()
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end"); r3._r.append(fld2)

doc = Document()

# estilos base
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(10.5)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15

for sec in doc.sections:
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)
    # pie con folio
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Escucha digital · Mapeo de reputación · J. M. Delgado González · corte 11/12/2026 · ")
    run.font.size = Pt(8); run.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    add_page_field(p)
    for rr in p.runs:
        rr.font.size = Pt(8); rr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

def kicker(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(txt.upper())
    r.font.size = Pt(8); r.font.bold = True
    r.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    return p

def h1(txt, page_break=False):
    p = doc.add_paragraph()
    if page_break:
        p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(txt)
    r.font.size = Pt(14); r.font.bold = True
    r.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2"); bottom.set(qn("w:color"), "BFDBFE")
    bdr.append(bottom); pPr.append(bdr)
    return p

def h2(txt):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(txt)
    r.font.size = Pt(11.5); r.font.bold = True
    r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    return p

def parrafo(txt, size=10.5, italic=False, color=None, space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(txt)
    r.font.size = Pt(size); r.italic = italic
    if color:
        r.font.color.rgb = color
    return p

def vineta(txt, size=10.5):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(txt)
    r.font.size = Pt(size)
    return p

def tabla(headers, rows, widths, font=8.5, header_bg="DBEAFE"):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for i, htxt in enumerate(headers):
        c = hdr.cells[i]
        c.text = ""
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(htxt)
        r.font.bold = True; r.font.size = Pt(font)
        set_cell_bg(c, header_bg)
    for row in rows:
        cells = t.add_row().cells
        trPr = t.rows[-1]._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for i, val in enumerate(row):
            c = cells[i]
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            if isinstance(val, tuple) and val and val[0] == "link":
                add_hyperlink(p, val[1], val[2], size=font)
            else:
                r = p.add_run(str(val))
                r.font.size = Pt(font)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    return t

# ================================================================ PORTADA
kicker("Escucha digital · Mapeo de reputación · Informe de campo")
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Menciones negativas de\nJuan Manuel Delgado González")
r.font.size = Pt(23); r.font.bold = True
r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

p = doc.add_paragraph()
r = p.add_run("Abogado penalista, asesor legal de Ismael «El Mayo» Zambada y defensor de "
              "Miguel Ángel Treviño «El Z-40»")
r.font.size = Pt(11.5); r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

tabla(
    ["Dato", "Valor"],
    [
        ["Fecha de corte", "11 de diciembre de 2026"],
        ["Ventana del campo", "3 de diciembre de 2024 – 11 de diciembre de 2026 (histórico, sin filtro de fechas)"],
        ["Piezas analizadas", f"{A['totales']['piezas']} en total; {A['totales']['negativas']} identificadas como menciones negativas"],
        ["Canales", "Prensa (39), Facebook (75), X (22), YouTube (15)"],
        ["Herramientas", "Apify (Google Search, Facebook Post Search, X, YouTube Search, Website Content Crawler), "
                         "RSS de Google News, búsqueda web"],
        ["Gasto en Apify", "US$2.29 de US$5 del plan gratuito"],
        ["Datos de respaldo", "datos/delgado/analisis.json y datasets por fuente en el mismo directorio"],
    ],
    widths=[4.2, 12.4], font=9.5)

parrafo("Los enlaces de este documento son hipervínculos activos. Las 41 menciones negativas con su "
         "enlace, difusión y fecha están en el anexo A; la tabla completa de las 151 piezas quedó "
         "guardada en analisis.json.", size=9.5, italic=True,
         color=RGBColor(0x47, 0x55, 0x69), space_after=2)

# ================================================================ 1. RESUMEN
h1("1. Resumen ejecutivo", page_break=True)

parrafo("La reputación negativa de Juan Manuel Delgado González en internet se concentra en una sola "
         "oleada: del 21 al 27 de febrero de 2025, cuando el relato de «abogados ligados a Morena y a "
         "Sheinbaum» pasó de un podcast a catorce medios y a más de treinta cuentas en Facebook y X. "
         "Antes de esa semana apenas había menciones, y después el tema se apagó hasta el 1 de "
         "diciembre de 2026, cuando Infobae publicó la nota del «secuestro de El Mayo» y su abogado "
         "acusó a México de haber dejado salir a 92 narcos.")

vineta("Menciones negativas mapeadas: 41 piezas con enlace — 23 de prensa, 14 de Facebook y 4 de X.")
vineta("Oleada principal (21–27 feb 2025): 48 piezas en total, 14 medios distintos y 34 publicaciones "
       "en redes, con 4,773 interacciones acumuladas (reacciones + comentarios + compartidos).")
vineta("Dos piezas de Facebook concentran la difusión: «Abogado de #narco, cercano a Morena» de La Fábrica "
       "(425 reacciones, 388 compartidos) y «Amplios vínculos con Morena» de Relevante MX (391 compartidos).")
vineta("El contagiador más efectivo fue la columna de Héctor de Mauleón «Los abogados del narco, metidos "
       "hasta el cuello en Morena» (El Universal, 26 feb 2025): se sindicó a por lo menos dos medios "
       "impresos, un agregador, Reddit y seis cuentas de Facebook, más dos tuits.")
vineta("Hilo reciente: Infobae, 1 de diciembre de 2026, con réplica el mismo día en el medio turco "
       "Dosya Haber y dos publicaciones en Facebook (sinaloahoy y Mundo info).")
vineta("Alcance contrario: 15 videos con más de 1.35 millones de vistas son neutrales o favorables "
       "(entrevistas de Adela Micha, Azucena Uresti, Milenio, MVS y tres episodios de Esquina Balderas). "
       "Ningún video del sujeto resultó hostil.")

parrafo("Lo que daña la imagen no es la descripción del caso — ahí él sale hablando — sino dos marcos "
         "que se le pegaron: «brazo jurídico del narco» (defiende a El Mayo, al Z-40 y, según se publicó, "
         "a más capos) y «abogado cercano a Morena» (fotos y premios con funcionarios del gobierno). "
         "Ambos nacieron en la misma semana de febrero de 2025 y siguen siendo lo primero que aparece "
         "cuando se busca su nombre.")

# ================================================================ 2. METODOLOGÍA
h1("2. Cómo se hizo el campo")

h2("Fuentes y recorrido")
parrafo(
    "Se corrieron seis consultas en el buscador de Google vía Apify (nombre completo más Zambada, "
    "asesor, acusación, narco, fraude y difamación), cuatro corridas de búsqueda de publicaciones en "
    "Facebook, dos de búsqueda en X, dos de YouTube y cinco corridas del rastreador de contenido para "
    "descargar y fechar cada nota. En paralelo, el RSS de Google News respondió 52 titulares únicos "
    "en cinco consultas, y la búsqueda web resolvió las 33 direcciones reales de las notas del sujeto. "
    "El gasto total del ciclo fue de US$2.29 del crédito mensual de US$5.")

h2("Filtros: homónimos fuera del mapa")
parrafo("El nombre es común y el barrido arrastró a otras personas. Se excluyeron antes de contar:")
tabla(
    ["Homónimo descartado", "Por qué no es el sujeto"],
    [
        ["Juan Manuel Delgado, fiscal de Córdoba (Argentina)", "11 notas sobre el caso Dalmasso y la Fiscalía provincial"],
        ["Juan Manuel Delgado, estudiante de química de la UABC (asesinado en 2021)", "3 notas y un video de Imagen Noticias"],
        ["Juan Manuel Delgado, directivo de la CCSS de Costa Rica", "2 notas de La Nación y Semanario Universidad"],
        ["Juan Manuel Delgado Falera, político peruano de Pachitea/Panao", "31 publicaciones de campaña de 2026 en Facebook"],
        ["Mario Delgado, presidente nacional de Morena", "La columna «Delgado, a su suerte» de Riva Palacio y la nota de "
         "Semanario ZETA sobre el homónimo de EU tratan de él, no del abogado"],
        ["Otros: obituario de «Manny Delgado», historiador taíno, productor musical", "Coincidencias de nombre sin relación"],
    ],
    widths=[7.4, 9.2], font=9)

h2("Cómo se clasificó cada pieza")
vineta("Mención negativa (41): el titular o el encuadre propio de la publicación lo vincula con el narco, "
       "con Morena o con acusaciones — «brazo jurídico», «nexos», «filtran fotos», «abogados del narco», "
       "#narco, #EMBARRADOS.")
vineta("Contexto (41): notas sobre la repatriación y extradición de El Mayo donde él aparece como "
       "portavoz; daña por asociación, pero no lo acusa.")
vineta("Neutral (46): entrevistas, perfil y compartidos de notas sin encuadre negativo.")
parrafo("Los números salen de analisis.json; el clasificador está en datos/delgado/scripts/build_analisis.py, "
         "que se puede reejecutar sobre los mismos datasets.", size=9.5, italic=True,
         color=RGBColor(0x47, 0x55, 0x69))

# ================================================================ 3. MAPA
h1("3. Mapa de las menciones negativas", page_break=True)

resumen_filas = []
for c in ["C1_morena", "C2_narcoabogados", "C4_92traslados", "C3_repatriacion", "C5_perfil", "C6_otro"]:
    m = CL[c]
    neg_n = sum(1 for i in items if i["cluster"] == c and i["negativo"])
    resumen_filas.append([
        m["label"], str(m["n_piezas"]), str(m["n_prensa"]), str(m["n_redes"]), str(m["n_video"]),
        str(neg_n),
        f"{m['engagement_total']:,}".replace(",", "."),
        f"{fecha_larga(m['fecha_origen'])} → {fecha_larga(m['fecha_fin'])}",
    ])
tabla(["Cluster", "Piezas", "Prensa", "Redes", "Vid.", "Neg.", "Interacc.", "Ventana"],
      resumen_filas, widths=[4.6, 1.3, 1.3, 1.3, 1.0, 1.2, 1.9, 4.0], font=8.5)
parrafo("Interacc. = reacciones + comentarios + compartidos en Facebook y likes + retuits en X, "
         "suma del cluster. El alcance de video se reporta aparte porque no es comparable.",
        size=8.5, italic=True, color=RGBColor(0x47, 0x55, 0x69))

def filas_neg(cluster, tipos=None, top=None):
    sub = [i for i in items if i["cluster"] == cluster and i["negativo"]
           and (tipos is None or i["tipo"] in tipos)]
    sub.sort(key=lambda i: (i["fecha"], -eng(i)))
    if top:
        sub = sub[:top]
    rows = []
    for i in sub:
        rows.append([fecha_larga(i["fecha"]) if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f"),
                     i["fuente"], limpio(i["titulo"], 130),
                     ("link", i["url"], "abrir"),
                     eng_txt(i)])
    return rows

h2("3.1 C1 · «Vínculos con Morena y Sheinbaum» — la oleada de febrero de 2025")
parrafo("Nace el 21 de febrero de 2025, cuando Anabel Hernández declara en su podcast Narcosistema que "
         "los abogados de El Mayo son cercanos a Sheinbaum. Al día siguiente ya hay nota en El Demócrata "
         "y derechadiario, el 22 el El Universal publica el perfil «De galardonado a señalado por nexos "
         "con Morena», y del 23 al 26 entran Récord, W Radio, Infobae, EL PAÍS, Grupo Animal y Proceso. "
         "El 26 de febrero la columna de Héctor de Mauleón en El Universal le pone el marco definitivo: "
         "«los abogados del narco, metidos hasta el cuello en Morena».")
tabla(["Fecha", "Medio / cuenta", "Titular o publicación", "Enlace", "Difusión"],
      filas_neg("C1_morena", tipos=("prensa",)), widths=[2.3, 2.7, 6.4, 1.5, 3.7], font=8.5)
parrafo("Publicaciones de redes con encuadre negativo en el mismo cluster:", space_after=3)
tabla(["Fecha", "Cuenta", "Publicación (sin emojis)", "Enlace", "Difusión"],
      filas_neg("C1_morena", tipos=("facebook", "x")), widths=[2.3, 3.0, 6.1, 1.5, 3.7], font=8.5)

h2("3.2 C2 · «Brazo jurídico del narco» y defensa del Z-40")
parrafo("El Infobae del 23 de febrero de 2025 abre el hilo con «Juan Pablo Penilla, presunto asesor "
         "del Mayo, también es abogado del Z-40». Dos días después El Universal publica tres piezas que "
         "sostienen el marco: el perfil en pareja («Ellos son el brazo jurídico de El Mayo»), la cita "
         "«Somos abogados del crimen organizado» y «Él es Juan Manuel Delgado, el otro abogado; es "
         "defensor del Z-40». De ahí salen El Imparcial, El Financiero y sdpnoticias, y los compartidos "
         "en redes que se listan abajo.")
tabla(["Fecha", "Medio", "Titular", "Enlace", "Difusión"],
      filas_neg("C2_narcoabogados", tipos=("prensa",)), widths=[2.3, 2.7, 6.4, 1.5, 3.7], font=8.5)
tabla(["Fecha", "Cuenta", "Publicación (sin emojis)", "Enlace", "Difusión"],
      filas_neg("C2_narcoabogados", tipos=("facebook", "x")), widths=[2.3, 3.0, 6.1, 1.5, 3.7], font=8.5)

h2("3.3 C4 · «El secuestro de El Mayo abrió la puerta a 92 narcos» — diciembre de 2026")
parrafo("El 1 de diciembre de 2026 Infobae recoge la acusación de Delgado: la detención de su cliente "
         "fue un secuestro y por eso México mandó a 92 narcos a Estados Unidos. El mismo día Dosya "
         "Haber, un medio turco, replica la nota, y las páginas sinaloahoy.com.mx y Mundo info la "
         "publican en Facebook. Es la única mencionada negativa con fecha posterior a 2025.")
tabla(["Fecha", "Medio / cuenta", "Titular o publicación", "Enlace", "Difusión"],
      filas_neg("C4_92traslados"), widths=[2.3, 3.0, 6.1, 1.5, 3.7], font=8.5)

# ================================================================ 4. MEDIOS Y PÁGINAS
h1("4. Medios y páginas que realizan las publicaciones", page_break=True)

parrafo("Las 41 menciones negativas salen de 32 publicadores distintos: 14 medios, 14 páginas de "
         "Facebook y 4 cuentas de X. La tabla los engloba con el número de piezas de cada uno, su "
         "ventana de actividad y un enlace directo a cada publicación. El nombre de las páginas de "
         "Facebook enlaza a su perfil.")

PERFILES = json.load(open(BASE + "perfiles_fb.json"))
CANAL = {"prensa": "prensa", "facebook": "Facebook", "x": "X", "video": "video"}
neg_list = [i for i in items if i["negativo"]]
grupos = {}
for i in neg_list:
    grupos.setdefault((i["tipo"], i["fuente"]), []).append(i)

def fecha_corta(iso):
    if re.match(r"\d{4}-\d{2}-\d{2}$", iso or ""):
        y, m, d = iso.split("-")
        return f"{d}/{m}/{y[2:]}"
    return iso or "s/f"

filas_mp = []
for (tipo, fuente), piezas in grupos.items():
    piezas.sort(key=lambda i: i["fecha"] or "9999")
    fechas = [i["fecha"] for i in piezas if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "")]
    ventana = f"{fecha_corta(fechas[0])} – {fecha_corta(fechas[-1])}" if fechas else "s/f"
    filas_mp.append((0 if tipo == "prensa" else 1, -len(piezas), -sum(eng(i) for i in piezas),
                     tipo, fuente, piezas, ventana))
filas_mp.sort()

filas_tabla = []
for _, _, _, tipo, fuente, piezas, ventana in filas_mp:
    filas_tabla.append([
        fuente,
        CANAL[tipo],
        str(len(piezas)),
        ventana,
        piezas,
    ])

t = doc.add_table(rows=1, cols=5)
t.style = "Table Grid"
t.autofit = False
hdr = t.rows[0]
trPr = hdr._tr.get_or_add_trPr()
th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
for i, htxt in enumerate(["Medio o página", "Canal", "Piezas", "Ventana", "Publicaciones (enlace a cada una)"]):
    c = hdr.cells[i]; c.text = ""
    r = c.paragraphs[0].add_run(htxt)
    r.font.bold = True; r.font.size = Pt(8.5)
    set_cell_bg(c, "DBEAFE")
for nombre, canal, n, ventana, piezas in filas_tabla:
    cells = t.add_row().cells
    trPr = t.rows[-1]._tr.get_or_add_trPr()
    cs = OxmlElement("w:cantSplit"); trPr.append(cs)
    # nombre (enlace a perfil en Facebook)
    c0 = cells[0]; c0.text = ""
    p0 = c0.paragraphs[0]; p0.paragraph_format.space_after = Pt(1)
    perfil = PERFILES.get(nombre) if canal == "Facebook" else None
    if perfil:
        add_hyperlink(p0, perfil, nombre, size=8.5)
    else:
        rr = p0.add_run(nombre); rr.font.size = Pt(8.5)
    for idx, val in [(1, canal), (2, n), (3, ventana)]:
        c = cells[idx]; c.text = ""
        rr = c.paragraphs[0].add_run(val); rr.font.size = Pt(8.5)
    c4 = cells[4]; c4.text = ""
    p4 = c4.paragraphs[0]; p4.paragraph_format.space_after = Pt(1)
    for k, i in enumerate(piezas):
        if k:
            sep = p4.add_run(" · "); sep.font.size = Pt(8.5)
        add_hyperlink(p4, i["url"], fecha_corta(i["fecha"]), size=8.5)
for row in t.rows:
    for i, w in enumerate([4.6, 1.6, 1.3, 3.0, 6.1]):
        row.cells[i].width = Cm(w)

parrafo("Infobae y El Universal son los dos medios que más publican en contra (5 piezas cada uno) y "
         "son además los dos que más replican en redes. En Facebook no hay una sola página grande "
         "sosteniendo el relato: son 14 páginas de una publicación cada una, con La Fábrica y "
         "Relevante MX como las de mayor alcance. Las cuatro cuentas de X que retomaron el encuadre "
         "negativo son individuales, no medios.", space_after=4)

# ================================================================ 5. DIFUSIÓN
h1("5. Difusión: qué tanto se movió cada hilo", page_break=True)

tabla(["Hilo", "Piezas negativas", "Medios distintos", "Cuentas", "Interacciones", "Alcance"],
      [
          ["C1 Vínculos con Morena (feb 2025)",
           str(sum(1 for i in items if i["cluster"] == "C1_morena" and i["negativo"])),
           str(len(set(i["fuente"] for i in items if i["cluster"] == "C1_morena" and i["negativo"] and i["tipo"] == "prensa"))),
           str(sum(1 for i in items if i["cluster"] == "C1_morena" and i["negativo"] and i["tipo"] in ("facebook", "x"))),
           f"{sum(eng(i) for i in items if i['cluster'] == 'C1_morena' and i['negativo']):,}".replace(",", "."),
           "—"],
          ["C2 Narcoabogados / Z-40 (feb 2025)",
           str(sum(1 for i in items if i["cluster"] == "C2_narcoabogados" and i["negativo"])),
           str(len(set(i["fuente"] for i in items if i["cluster"] == "C2_narcoabogados" and i["negativo"] and i["tipo"] == "prensa"))),
           str(sum(1 for i in items if i["cluster"] == "C2_narcoabogados" and i["negativo"] and i["tipo"] in ("facebook", "x"))),
           f"{sum(eng(i) for i in items if i['cluster'] == 'C2_narcoabogados' and i['negativo']):,}".replace(",", "."),
           f"{sum(i['alcance'] for i in items if i['cluster'] == 'C2_narcoabogados' and i['negativo']):,}".replace(",", ".")],
          ["C4 92 traslados (dic 2026)",
           str(sum(1 for i in items if i["cluster"] == "C4_92traslados" and i["negativo"])),
           "2", "2",
           f"{sum(eng(i) for i in items if i['cluster'] == 'C4_92traslados' and i['negativo']):,}".replace(",", "."),
           "—"],
      ],
      widths=[5.4, 2.4, 2.4, 1.7, 2.4, 2.3], font=8.5)

h2("Piezas negativas con más movimiento")
top_neg = sorted([i for i in items if i["negativo"]], key=lambda i: -(eng(i) + (i.get("alcance") or 0) / 100))[:10]
tabla(["Fecha", "Canal", "Fuente", "Publicación", "Enlace", "Difusión"],
      [[fecha_larga(i["fecha"]) if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f"),
        {"prensa": "prensa", "facebook": "FB", "x": "X", "video": "video"}[i["tipo"]],
        i["fuente"], limpio(i["titulo"], 110), ("link", i["url"], "abrir"), eng_txt(i)]
       for i in top_neg],
      widths=[2.2, 1.2, 2.8, 5.6, 1.4, 3.4], font=8.5)

parrafo("Los compartidos mandan más que las reacciones en esta oleada: las tres publicaciones con más "
         "movimiento pasan de 300 compartidos cada una, y una sola de ellas (Portal DEL PERRO, sobre "
         "Sergio Mayer) llegó a 499. En X el tuit con más alcance es el de Jorge Triana Peña sobre la "
         "carta de El Mayo, con 15,941 vistas y 673 likes, pero es comentario político, no un ataque "
         "directo al abogado.")

# ================================================================ 5. GRAFO
h1("6. Grafo de contagio y replicación", page_break=True)

parrafo("La figura traza, para cada hilo negativo, el origen del relato, los medios que lo publicaron "
         "y las cuentas que lo replicaron. El tamaño del nodo crece con la interacción; el eje horizontal "
         "es la fecha. Se leen tres cosas de un vistazo: que el contagio arranca en un solo punto, que "
         "los medios entran en los primeros días y que las redes llegan tarde pero con más volumen.")

doc.add_picture(FIG, width=Cm(16.4))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
cap = doc.add_paragraph()
cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
cap.paragraph_format.keep_with_next = True
r = cap.add_run("Figura 1. Grafo de contagio de las menciones negativas. Panel A: vínculos con Morena "
                "(origen Anabel Hernández → 14 medios → 34 cuentas). Panel B: brazo jurídico del narco. "
                "Panel C: los 92 traslados. Panel D: línea de tiempo de las 41 piezas negativas. "
                "Los rezagos posteriores a cada ventana aparecen en el panel D.")
r.font.size = Pt(8.5); r.italic = True
r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

# ================================================================ 6. REPLICACIÓN
h1("7. Cadenas de replicación verificadas", page_break=True)

parrafo("Cada cadena se armó con piezas descargadas y fechadas. El rol dice si la pieza es el origen "
         "del relato o una réplica confirmada por contenido (mismo texto o mismo titular).")

def buscar(sub, cluster=None, tipo=None):
    for i in items:
        if sub in i["url"] and (cluster is None or i["cluster"] == cluster) \
           and (tipo is None or i["tipo"] == tipo):
            return i
    return None

def fila_pieza(i, rol, fecha=None):
    if not i:
        return None
    f = fecha or (i["fecha"] if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f"))
    return [rol, ("link", i["url"], limpio(i["fuente"] or i["titulo"], 40)),
            limpio(i["titulo"], 95), fecha_larga(f) if re.match(r"\d{4}-\d{2}-\d{2}$", f or "") else (f or "s/f"),
            eng_txt(i)]

cadena1 = [
    fila_pieza({"url": "https://www.eluniversal.com.mx/opinion/hector-de-mauleon/los-abogados-del-narco-metidos-hasta-el-cuello-en-morena/",
                "fuente": "El Universal (columna)", "titulo": "Los abogados del narco, metidos hasta el cuello en Morena",
                "fecha": "2025-02-26", "engagement": {}, "alcance": 0}, "origen"),
    fila_pieza(buscar("diariocambio22.mx"), "réplica impresa"),
    fila_pieza(buscar("sonorapresente.com"), "réplica impresa"),
    ["agregador", ("link", "https://intelimedios.com/columnas/2-26-2025/673d35b8-1683-462b-bdbe-5a567024b2c9",
                   "InteliMedios"), "Los abogados del narco, metidos hasta el cuello en Morena",
     "26 de febrero de 2025", "s/d"],
    ["foro", ("link", "https://www.reddit.com/r/POLACA/comments/1iytirl/los_abogados_del_narco_metidos_hasta_el_cuello_en/",
              "Reddit r/POLACA"), "Los abogados del narco, metidos hasta el cuello en Morena",
     "26 de febrero de 2025", "s/d"],
]
# réplicas de Facebook de la columna (las cuatro confirmadas por encuadre negativo)
for sub_fuente in ["Octavio Bravo Bravo", "Interdiario De Cuautla", "Javier Dagnino II",
                   "Jorge Alberto Novoa Velazquez"]:
    hit = next((i for i in items if i["fuente"] == sub_fuente and i["negativo"]), None)
    if hit:
        cadena1.append(fila_pieza(hit, "réplica FB"))
hit = next((i for i in items if i["fuente"] == "@Mex_Liber1" and i["negativo"]), None)
if hit:
    cadena1.append(fila_pieza(hit, "réplica X"))

cadena2 = []
orig2 = buscar("2025/02/23/juan-pablo-penilla-presunto-asesor")
if orig2:
    cadena2.append(fila_pieza(orig2, "origen"))
for i in sorted([x for x in items if x["cluster"] == "C2_narcoabogados" and x["tipo"] == "prensa"],
                key=lambda x: x["fecha"]):
    if orig2 and i["url"] == orig2["url"]:
        continue
    cadena2.append(fila_pieza(i, "réplica prensa"))
for i in sorted([x for x in items if x["cluster"] == "C2_narcoabogados" and x["negativo"]
                 and x["tipo"] in ("facebook", "x")], key=lambda x: x["fecha"]):
    cadena2.append(fila_pieza(i, "réplica red"))

cadena3 = []
orig3 = buscar("secuestro-del-mayo-zambada-abrio-puerta")
if orig3:
    cadena3.append(fila_pieza(orig3, "origen"))
for i in sorted([x for x in items if x["cluster"] == "C4_92traslados" and not (orig3 and x["url"] == orig3["url"])],
                key=lambda x: x["fecha"]):
    cadena3.append(fila_pieza(i, "réplica"))

h2("Cadena 1 · «Los abogados del narco, metidos hasta el cuello en Morena» (26 feb 2025)")
tabla(["Rol", "Fuente", "Pieza", "Fecha", "Difusión"],
      [r for r in cadena1 if r], widths=[2.4, 3.0, 6.4, 2.3, 2.5], font=8.5)
parrafo("La columna se sindicó a dos medios impresos, un agregador y Reddit, y la retomaron al menos "
         "cuatro cuentas de Facebook más el tuit de @Mex_Liber1 con los hashtags #NarcoPresidentaClaudia "
         "y #NarcoGobiernoDeMorena. Es el contagio más largo del período: del 26 de febrero al 1 de marzo "
         "de 2025, con rezagos en marzo.", size=9.5)

h2("Cadena 2 · «Brazo jurídico del narco / defensor del Z-40» (23–27 feb 2025)")
tabla(["Rol", "Fuente", "Pieza", "Fecha", "Difusión"],
      [r for r in cadena2 if r], widths=[2.4, 3.0, 6.4, 2.3, 2.5], font=8.5)

h2("Cadena 3 · «El secuestro abrió la puerta a 92 narcos» (1 dic 2026)")
tabla(["Rol", "Fuente", "Pieza", "Fecha", "Difusión"],
      [r for r in cadena3 if r], widths=[2.4, 3.0, 6.4, 2.3, 2.5], font=8.5)
parrafo("La réplica turca de Dosya Haber salió el mismo día que Infobae; las dos publicaciones de "
         "Facebook llegaron en las horas siguientes. Sin medios tradicionales de por medio: el contagio "
         "fue directo de nota a redes.", size=9.5)

# ================================================================ 7. LO QUE NO ES NEGATIVO
h1("8. Lo que no es negativo: alcance neutral", page_break=True)

parrafo("Decir solo lo negativo daría una imagen incompleta. Hay 15 videos sobre el sujeto con más de "
         "1.35 millones de vistas en total, y ninguno es hostil: son entrevistas donde él explica su "
         "posición y tres episodios de Esquina Balderas que lo presentan como abogado penalista. "
         "También quedaron 41 piezas de contexto (repatriación y extradición de El Mayo) y 23 "
         "compartidos de notas sin encuadre negativo. Los tres bloques de arriba conviven en la misma "
         "búsqueda de Google: quien lo busque hoy ve primero las entrevistas y después las notas de "
         "febrero de 2025.")

vids = sorted([i for i in items if i["tipo"] == "video"], key=lambda i: -(i.get("alcance") or 0))
tabla(["Fecha", "Canal", "Video", "Vistas", "Enlace"],
      [[fecha_larga(i["fecha"]) if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f"),
        i["fuente"], limpio(i["titulo"], 88),
        f"{i.get('alcance') or 0:,}".replace(",", "."), ("link", i["url"], "abrir")]
       for i in vids],
      widths=[2.2, 3.0, 7.4, 1.7, 2.3], font=8.5)

# ================================================================ 8. VIGILANCIA
h1("9. Qué vigilar y qué falta")

h2("Señales de alerta")
vineta("Reactivación del hilo Morena: si vuelven a circular las fotos de2025 con funcionarios, el "
       "marco ya está instalado y tarda poco en volver a los medios.")
vineta("El hilo de los 92 traslados sigue abierto: Infobae lo publicó el 1 de diciembre de 2026 y "
       "puede tener segunda vuelta con la sentencia de El Mayo.")
vineta("Las búsquedas por nombre recuperan el perfil de Esquina Balderas (nov–dic 2026, 470 mil "
       "vistas en dos episodios): contenido neutral que conviene seguir alimentando.")
vineta("Difusión que conviene vigilar: las cuentas con más compartidos en febrero de 2025 "
       "(La Fábrica, Relevante MX, Visión Política, Portal DEL PERRO) siguen activas.")

h2("Limitaciones del campo")
vineta("Plan gratuito de Apify: las búsquedas de Facebook y X devuelven entre 20 y 100 resultados por "
       "consulta; puede haber menciones que no entraron al muestreo.")
vineta("X rindió 22 tuits del sujeto; Instagram y TikTok no se rasparon en esta corrida.")
vineta("La nota de Proceso del 24 de febrero de 2025 bloqueó el rastreador (devolvió 112 caracteres); "
       "se cita con su titular y fecha del RSS, sin cuerpo.")
vineta("Los emojis de las publicaciones de red se quitaron de las citas para que el documento imprima "
       "limpio; el texto original está en analisis.json.")
vineta("Fecha de corte: 11 de diciembre de 2026. Después de esa fecha el mapa no se actualizó.")

# ================================================================ ANEXO A
h1("Anexo A · Las 41 menciones negativas con enlace", page_break=True)

negs = sorted([i for i in items if i["negativo"]],
              key=lambda i: (i["fecha"] or "9999", i["tipo"]))
rows_a = []
for n, i in enumerate(negs, 1):
    canal = {"prensa": "prensa", "facebook": "FB", "x": "X", "video": "video"}[i["tipo"]]
    f = i["fecha"] if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f")
    rows_a.append([str(n), fecha_larga(f) if f != "s/f" else "s/f", canal, limpio(i["fuente"], 26),
                   limpio(i["titulo"], 120), ("link", i["url"], "abrir"), eng_txt(i)])
tabla(["#", "Fecha", "Canal", "Fuente", "Titular o publicación", "Enlace", "Difusión"],
      rows_a, widths=[0.7, 2.0, 1.0, 2.5, 6.4, 1.3, 2.7], font=8)

# ================================================================ ANEXO B
h1("Anexo B · Piezas de contexto y neutralidad", page_break=True)

parrafo("Estas piezas acompañan a las negativas en los resultados de búsqueda. No acusan al sujeto, "
         "pero lo enmarcan en el caso o dan alcance a su versión.", size=9.5)

ctx_prensa = sorted([i for i in items if i["tipo"] == "prensa" and not i["negativo"]],
                    key=lambda i: i["fecha"] or "9999")
tabla(["Fecha", "Medio", "Titular", "Enlace"],
      [[fecha_larga(i["fecha"]) if re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"] or "") else (i["fecha"] or "s/f"),
        limpio(i["fuente"], 24), limpio(i["titulo"], 120), ("link", i["url"], "abrir")]
       for i in ctx_prensa],
      widths=[2.2, 3.0, 8.1, 3.3], font=8.5)

parrafo("Quedan fuera de esta tabla 56 publicaciones de Facebook y X sin encuadre negativo y los "
         "15 videos del apartado 8; el listado completo de las 151 piezas, con fecha, fuente, enlace, "
         "cluster e interacción, está en datos/delgado/analisis.json.",
        size=9.5, italic=True, color=RGBColor(0x47, 0x55, 0x69))

# ---------------------------------------------------------------- guardar
os.makedirs(os.path.dirname(RAW_DOCX), exist_ok=True)
doc.save(RAW_DOCX)
shutil.copy(RAW_DOCX, OUT_DOCX)
print("raw:", RAW_DOCX)
print("docx:", OUT_DOCX)
