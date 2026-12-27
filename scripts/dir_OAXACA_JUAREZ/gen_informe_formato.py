#!/usr/bin/env python3
"""
gen_informe_formato.py — Informe del caso en el FORMATO del modelo
("Informe_Memelero_Oaxaqueño.pdf"): portada oscura con logo, encabezado/pie de página,
secciones con barra roja, tablas con encabezado navy, diagrama de red, metodología y nota de uso.
Genera: reportes/INFORME_RED_EL_BLOG_DEL_CAPO.pdf  y  .docx
"""
import json, os
from PIL import Image, ImageDraw, ImageFont
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from docx import Document
from docx.shared import Cm, Pt, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
REP  = os.path.abspath(os.path.join(HERE, "..", "..", "reportes"))
STEM = "INFORME_RED_EL_BLOG_DEL_CAPO"
PDF, DOCX = os.path.join(REP, STEM + ".pdf"), os.path.join(REP, STEM + ".docx")
COVER = os.path.join(HERE, "portada.png")
LOGO  = os.path.join(HERE, "assets_logo.png")
DIAG  = os.path.join(HERE, "diagrama_red.png")

# ---------------- datos ----------------
f5  = json.load(open(os.path.join(HERE, "f5_ip.json")))
f6b = json.load(open(os.path.join(HERE, "f6b_entidades_oaxaca.json")))
f6c = json.load(open(os.path.join(HERE, "f6c_huella.json")))
_pad = f6b["padron_iliana_herrera_oaxaca"]["filas"]
_c1  = next((r for r in _pad if str(r.get("cp")) == "68120"), None)
_cfe = [r for r in f6c.get("cfe_oaxaca", []) if "JANETH" in (r.get("nombre") or "").upper()]
_tel = {}
for b in f6c.get("telcel", []):
    for r in b["filas"]:
        if "JANETH" in ((r.get("nombre1") or "") + " " + (r.get("nombre2") or "")).upper():
            _tel.setdefault((r.get("telefono") or "").strip() or "s/tel", r)
_contacto = None
for b in f6c.get("telefonos", []):
    for r in b["filas"]:
        if "ALEJANDRINA" in ((r.get("nombre1") or "") + " " + (r.get("nombre2") or "")).upper(): _contacto = r
_liliana = None
for b in f6c.get("telcel", []):
    for r in b["filas"]:
        if "LILIANA" in (r.get("nombre1") or "").upper(): _liliana = r

FUENTE_HEADER = 'INFORME · RED "EL BLOG DEL CAPO" · CONFIDENCIAL'
NAVY = (22, 27, 38); ROJO = (181, 67, 45); AMBAR = (193, 162, 88)
GRIS = (110, 118, 132); TEXTO = (35, 40, 51); AZUL = (21, 96, 130)
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SANS  = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANSB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

# ---------------- portada (PNG) ----------------
def portada():
    W, H = 1275, 1650
    im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
    lg = Image.open(LOGO).convert("RGB")
    lw = 210; lh = int(lg.size[1] * lw / lg.size[0])
    im.paste(lg.resize((lw, lh), Image.LANCZOS), (120, 330))
    fs = lambda p, s: ImageFont.truetype(p, s)
    def txt(x, y, s, font, fill, spacing=0):
        if spacing:
            for ch in s:
                d.text((x, y), ch, font=font, fill=fill); x += d.textlength(ch, font=font) + spacing
        else:
            d.text((x, y), s, font=font, fill=fill)
    txt(125, 640, "DOCUMENTO CONFIDENCIAL", fs(SANSB, 21), AMBAR, spacing=4.2)
    d.text((125, 705), "INFORME DE ANÁLISIS", font=fs(SERIF, 62), fill=(255, 255, 255))
    d.text((125, 785), "RED DE PÁGINAS DIGITALES", font=fs(SERIF, 62), fill=(255, 255, 255))
    d.text((125, 935), 'Caso: "El Blog del Capo"', font=fs(SANS, 30), fill=(150, 162, 180))
    d.rectangle([125, 1000, 1150, 1002], fill=AMBAR)
    d.text((125, 1055), "Mapeo de administradores, páginas asociadas, patrimonio y ubicación geográfica",
           font=fs(SANS, 21), fill=(150, 162, 180))
    d.text((125, 1225), "Fecha de elaboración: 10 de octubre de 2026", font=fs(SANSB, 22), fill=(240, 242, 246))
    d.text((125, 1262), "Clasificación: Uso interno — no distribuir", font=fs(SANS, 22), fill=ROJO)
    im.save(COVER); print("portada ->", COVER)

# ---------------- PDF ----------------
class Doc(FPDF):
    def header(self):
        if self.page_no() == 1: return
        self.set_font("S", "", 8); self.set_text_color(*GRIS)
        self.set_xy(self.l_margin, 9)
        self.cell(self.epw, 4, FUENTE_HEADER, 0, align="R")
        self.set_draw_color(215, 218, 224); self.line(self.l_margin, 15, self.w - self.r_margin, 15)
        self.set_text_color(*TEXTO); self.set_y(19)
    def footer(self):
        self.set_y(-13); self.set_font("S", "", 8); self.set_text_color(*GRIS)
        self.cell(0, 4, f"Página {self.page_no()} de {{nb}}", align="C")

def build_pdf():
    p = Doc(orientation="P", unit="mm", format="Letter")
    p.set_margins(20, 20, 20); p.set_auto_page_break(True, margin=22)
    p.add_font("S", "", SANS); p.add_font("S", "B", SANSB)
    p.add_font("R", "", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf")
    p.add_font("R", "B", SERIF)
    p.alias_nb_pages()
    EPW = p.epw; BOT = lambda: p.h - 24

    p.add_page(); p.image(COVER, x=0, y=0, w=p.w, h=p.h)
    p.add_page()   # la portada es pagina 1

    def H1(t):
        if p.get_y() + 16 > BOT(): p.add_page()
        p.ln(2); y = p.get_y()
        p.set_fill_color(*ROJO); p.rect(p.l_margin, y + 0.6, 1.8, 6.6, "F")
        p.set_xy(p.l_margin + 4.5, y); p.set_font("R", "B", 15); p.set_text_color(*NAVY)
        p.multi_cell(EPW - 4.5, 7.4, t.upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        p.set_text_color(*TEXTO); p.ln(1.5)
    def H2(t):
        p.ln(1); p.set_font("S", "B", 10); p.set_text_color(*NAVY)
        p.multi_cell(EPW, 5.2, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L"); p.set_text_color(*TEXTO); p.ln(0.8)
    def P(t, sz=9.5):
        p.set_font("S", "", sz); p.multi_cell(EPW, 4.9, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L"); p.ln(1.6)
    def BUL(t, sz=9.5, mark="●  "):
        p.set_font("S", "", sz); p.multi_cell(EPW, 4.9, mark + t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L"); p.ln(1.0)
    def LINK(x, y, w, txt):
        p.set_xy(x, y); p.set_font("S", "", 9.5); p.set_text_color(*AZUL)
        p.multi_cell(w, 4.9, txt, new_x=XPos.RIGHT, new_y=YPos.TOP, align="L", link=txt)
        p.set_text_color(*TEXTO)
    def ROW(cells, widths, sz=9.5, head=False, fill=None, links=None):
        lh, pad = 4.9, 1.7
        y0 = p.get_y()
        hs = []
        for c, w in zip(cells, widths):
            p.set_font("S", "B" if head else "", sz)
            hs.append(len(p.multi_cell(w - 4, lh, str(c), dry_run=True, output="LINES")))
        rh = lh * max(hs) + pad * (1.6 if head else 1)
        if y0 + rh > BOT():
            p.add_page(); y0 = p.get_y()
        if head:
            p.set_fill_color(*NAVY); p.rect(p.l_margin, y0, EPW, rh, "F")
        elif fill:
            p.set_fill_color(*fill); p.rect(p.l_margin, y0, EPW, rh, "F")
        p.set_draw_color(222, 225, 230); p.line(p.l_margin, y0, p.w - p.r_margin, y0)
        x = p.l_margin
        for i, (c, w) in enumerate(zip(cells, widths)):
            p.set_font("S", "B" if head else "", sz)
            p.set_text_color(*(255, 255, 255) if head else TEXTO)
            if head: p.set_xy(x, y0 + pad * .8)
            else: p.set_xy(x, y0 + pad * .5)
            if links and links.get(i) and not head:
                p.set_text_color(*AZUL)
                p.multi_cell(w - 4, lh, str(c), new_x=XPos.RIGHT, new_y=YPos.TOP, align="L", link=links[i])
                p.set_text_color(*TEXTO)
            else:
                p.multi_cell(w - 4, lh, str(c), new_x=XPos.RIGHT, new_y=YPos.TOP, align="L")
            x += w
        p.set_xy(p.l_margin, y0 + rh)
    def KV(rows):
        for k, v, lk in rows:
            p.ln(0.4); ROW([k, v], [52, EPW - 52], links=({1: lk} if lk else None), sz=9.5)
        p.ln(2)
    def TABLE(headers, rows, widths, links_col=None):
        p.ln(1); ROW(headers, widths, head=True)
        for r in rows: ROW(r, widths, links=({links_col: r[links_col]} if links_col is not None and r[links_col] else None))
        p.ln(3)

    # ===== contenido =====
    H1("Resumen ejecutivo")
    P('Este informe documenta la estructura de administración de la página "El Blog del Capo" en Facebook, '
      'las páginas que administra el mismo conjunto, la identidad y el patrimonio de su administradora, y la '
      'ubicación geográfica asociada al expediente: el domicilio declarado, los suministros a su nombre y el '
      'historial de direcciones IP del dossier.')
    P('El alcance se limita a información de carácter operativo — identidad de los perfiles, roles dentro de la '
      'administración, vínculos entre cuentas y ubicación declarada — con el fin de caracterizar la red como '
      'fenómeno digital.')
    H2("Objetivo del informe")
    P('Establecer quién administra la página principal, qué otras páginas comparte, qué domicilios y suministros '
      'aparecen a su nombre, y desde qué redes se operó el expediente — como insumo para análisis de comunicación '
      'digital y verificación documental.')

    H1("Página principal")
    KV([("Nombre", "MEMELERO… EL BLOG DEL CAPO", None),
        ("Facebook", "facebook.com/profile.php?id=61594823667553", "facebook.com/profile.php?id=61594823667553"),
        ("Instagram", "No identificado", None),
        ("ID de página", "1381316491723323", None),
        ("Tipo de página", "EntProfileDelegatePage (perfil delegado)", None),
        ("Antigüedad", "Creada el 24/09/2026 · renombrada el 25/09/2026 (a las ~15 h)", None),
        ("Seguidores / Amigos", "30 seguidores · 0 amigos", None),
        ("Zero Trust Home", "México (MX) · Predicted location CP 68043", None),
        ("Correos electrónicos", "Sin contenido en el expediente", None),
        ("Administradora principal", "JANETH ILIANA HERRERA FLORES", None)])

    H1("Información de la administradora principal")
    KV([("Nombre", (_c1["nombre"] + " " + _c1["paterno"] + " " + _c1["materno"]) if _c1 else "JANETH ILIANA HERRERA FLORES", None),
        ("Facebook (perfil)", "ID 61593443505482", None),
        ("Fecha de nacimiento", _c1["fecnac"] if _c1 else "1967-03-14", None),
        ("RFC", "HEFJ670314", None),
        ("CURP", _c1["curp"] if _c1 else "HEFJ670314MOCRLN01", None),
        ("Domicilio INE", (_c1["calle"] + " " + (_c1["ext"] or "").replace(".0", "") + ", " + (_c1["colonia"] or "") + ", CP " + _c1["cp"] + ", OAXACA DE JUÁREZ") if _c1 else "—", None),
        ("Coincidencia", "Nombre y domicilio idénticos en padrón INE y en la base de telefonía (RFC propio)", None)])

    H1("Patrimonio y suministros a su nombre")
    P("Suministros eléctricos (CFE) registrados a su nombre en el estado de Oaxaca:")
    TABLE(["Dirección", "Colonia", "Nº de servicio", "Zona"],
          [[(r["direccion"] or "").replace(" CP 00000","").replace("CP 00000","").strip(), r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe],
          [62, 42, 34, 24])
    P(f"Son {len(_cfe)} suministros. El primero corresponde a su domicilio del padrón; los otros tres se ubican en "
      "unidades habitacionales (INFONAVIT 1ro. de Mayo y FOVISSSTE), todas en Oaxaca de Juárez.")

    H1("Teléfonos y vínculos")
    TABLE(["Teléfono", "RFC", "Domicilio declarado", "Colonia"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(), (r.get("colonia") or "—").strip()]
           for t, r in _tel.items()], [30, 28, 58, 46])
    if _contacto:
        nom = (((_contacto.get("nombre1") or "") + " " + (_contacto.get("nombre2") or "")).strip().replace("\u00a5", "\u00d1"))
        BUL("Segundo hogar por contacto telefónico: una de sus líneas figura como contacto de " + nom +
            ", RFC " + (_contacto.get("rfc") or "—").strip() + ", domicilio " + (_contacto.get("domicilio") or "—").strip() +
            ", " + (_contacto.get("colonia") or "").strip() + " — la misma zona de unidades FOVISSSTE/ISSSTE donde la "
            "administradora tiene otro suministro. Se reporta como contacto, no como familiar.")

    H1("Páginas administradas y relacionadas")
    TABLE(["Página / cuenta", "ID", "Vínculo"],
          [["El Blog del Capo (principal)", "1381316491723323", "Página principal del caso"],
           ["La Molienda", "1325966947268771", "Administrada por el mismo conjunto"],
           ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto"],
           ["Perfil responsable", "61594823667553", "Entidad que opera la página"],
           ["Perfil de la administradora", "61593443505482", "Propietaria y administradora"]],
          [62, 40, 60])
    H2("Estructura de administración")
    P("Se identificó una sola administradora con control visible sobre la página principal, más el perfil "
      "responsable que la opera:")
    TABLE(["Nombre / alias", "Rol en la red", "Perfil(es) identificado(s)"],
          [["Janeth Iliana Herrera Flores", "Administradora y propietaria", "Facebook: perfil 61593443505482"],
           ["El Blog del Capo (perfil)", "Entidad responsable", "Facebook: facebook.com/profile.php?id=61594823667553"],
           ["Liliana Herrera Martínez", "Candidata alterna (no confirmada)", "Facebook: no identificado · RFC HEML890402"]],
          [52, 44, 66])

    H1("Coordenada analizada")
    P("El expediente asigna la coordenada 17.0606, -96.7254 como ubicación de sus fichas. La geocodificación "
      "inversa la sitúa en el Zócalo de Oaxaca; las distancias a los puntos de referencia lo confirman:")
    TABLE(["Punto de referencia", "Distancia", "Coordenada"],
          [["Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"],
           ["Portal de Palacio", "49.4 m", "17.06016, -96.72543"],
           ["Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"],
           ["Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508"]],
          [72, 34, 56])
    P("Conclusión: la coordenada es el centro geográfico de la ciudad, no una finca. Aporta precisión de "
      "municipio y ninguna de dirección. El CP que la herramienta muestra junto a ella (68050 en la ficha de "
      "persona, 68043 en la página) proviene del dato declarado en la cuenta, no del punto.")

    H1("Direcciones IP del dossier")
    P("El historial son 7 entradas que corresponden a 5 direcciones IP únicas, todas con residencia en Oaxaca "
      "de Juárez. Se resolvieron con dos proveedores de geolocalización, el registro RDAP del bloque y el DNS inverso:")
    TABLE(["IP", "ASN / ISP", "Ubicación", "DNS inverso", "Última conexión"],
          [[r["ip"], ("AS8151 Uninet (Telmex)" if r["asn"] == "AS8151" else "AS28509 Cablemas (Izzi)"),
            r["ciudad_api"] + " · " + r["cp_api"],
            ("dsl-…prod-infinitum.com.mx" if "infinitum" in r["rdns"] else "—"),
            r["fechas"].split(";")[0].strip()] for r in f5],
          [33, 34, 34, 42, 32])
    P("Tres son DSL dinámica de Telmex/Infinitum — el DNS inverso lo prueba: una IP dinámica rota dentro del pool "
      "de su central y no puede fijarse a un domicilio. Las otras dos son del bloque 177.238.0.0/19 de "
      "Cablemas/Izzi. Ninguna aparece marcada como proxy, VPN o hosting. Para 189.129.69.52 los proveedores "
      "discrepan (Oaxaca de Juárez vs Miahuatlán de Porfirio Díaz, ~100 km): se reportan ambas.")

    H1("Diagrama de red")
    P("El siguiente diagrama representa las relaciones identificadas entre la página principal, su administradora, "
      "las páginas y entidades relacionadas, y las redes desde las que se operó.")
    if p.get_y() + 110 > BOT(): p.add_page()
    y = p.get_y(); iw = EPW; ih = iw * 980 / 1500
    p.image(DIAG, x=p.l_margin, y=y, w=iw); p.set_y(y + ih + 2)
    p.set_font("S", "", 8.5); p.set_text_color(*GRIS)
    p.multi_cell(EPW, 4.2, "Rojo: página principal · Dorado: administradora y propietaria · Gris oscuro: páginas y "
                           "entidades relacionadas · Azul: direcciones IP del dossier (vínculo de red)",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    p.set_text_color(*TEXTO)

    H1("Metodología y fuentes")
    for t in ["Revisión de bases de datos internas de las páginas y perfiles en Facebook.",
              "Identificación de administradores y páginas coadministradas por coincidencia de operador.",
              "Verificación cruzada de identidad en padrón electoral y bases de telefonía (coincidencia de nombre, "
              "domicilio y RFC).",
              "Verificación de suministros a nombre de la administradora en el registro de CFE.",
              "Geolocalización de las direcciones IP con dos proveedores independientes, registro RDAP del bloque "
              "en LACNIC y DNS inverso; valores verificados sobre el panel ampliado, no sobre el texto del OCR.",
              "Geocodificación de domicilios contra OpenStreetMap, con la precisión derivada del tipo de objeto "
              "devuelto y declarada en cada punto."]:
        BUL(t, 9.5)

    H1("Nota de uso")
    H2("Alcance y limitaciones")
    P("Este documento tiene fines de análisis de comunicación digital y caracterización de una red de páginas. "
      "No debe emplearse para localizar, contactar o exponer a ninguna de las personas mencionadas fuera de su "
      "actividad pública en dichas plataformas.")
    BUL("La coincidencia de nombre y domicilio entre fuentes está verificada, pero no acredita por sí sola que se "
        "trate de la misma persona ni de quien opera las cuentas.", 9.5)
    BUL("Las direcciones IP son líneas residenciales dinámicas: acreditan el área de conmutación, no un domicilio.", 9.5)

    p.output(PDF); print("PDF ->", PDF)

# ---------------- DOCX ----------------
def build_docx():
    d = Document(); st = d.styles["Normal"]; st.font.name = "Liberation Sans"; st.font.size = Pt(10.5)
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21.59), Cm(27.94)   # Letter
    s.left_margin = s.right_margin = Cm(2.0); s.top_margin = Cm(1.9); s.bottom_margin = Cm(2.0)
    hp = s.header.paragraphs[0]; hp.text = FUENTE_HEADER; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for r in hp.runs: r.font.size = Pt(8); r.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)
    fp = s.footer.paragraphs[0]; fp.text = "Informe — uso interno"; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in fp.runs: r.font.size = Pt(8); r.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)

    pgh = d.add_paragraph(); pgh.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pgh.add_run().add_picture(COVER, width=Cm(17.0))
    d.add_page_break()

    def h1(t):
        h = d.add_heading(level=1)
        r = h.add_run(t.upper()); r.font.name = "Liberation Serif"; r.font.size = Pt(15); r.bold = True
        r.font.color.rgb = RGBColor(0x16, 0x1B, 0x26)
        pr = h._p.get_or_add_pPr(); pbdr = OxmlElement("w:pBdr"); left = OxmlElement("w:left")
        left.set(qn("w:val"), "single"); left.set(qn("w:sz"), "18"); left.set(qn("w:space"), "6")
        left.set(qn("w:color"), "B5432D"); pbdr.append(left); pr.append(pbdr)
    def h2(t):
        h = d.add_heading(level=2); r = h.add_run(t); r.font.name = "Liberation Sans"
        r.font.size = Pt(10.5); r.bold = True; r.font.color.rgb = RGBColor(0x16, 0x1B, 0x26)
    def para(t):
        q = d.add_paragraph(t); q.paragraph_format.space_after = Pt(6); return q
    def bul(t): d.add_paragraph("●  " + t, style="List Bullet")
    def shade(cell, hexc):
        sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), hexc)
        cell._tc.get_or_add_tcPr().append(sh)
    def tabla(headers, rows, cm, head=True):
        t = d.add_table(rows=0, cols=len(headers)); t.style = "Table Grid"; t.autofit = False
        if head:
            cells = t.add_row().cells
            for i, htxt in enumerate(headers):
                cells[i].text = str(htxt); cells[i].width = Cm(cm[i]); shade(cells[i], "161B26")
                for r in cells[i].paragraphs[0].runs:
                    r.font.size = Pt(9); r.bold = True; r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        for r_ in rows:
            cells = t.add_row().cells
            for i, v in enumerate(r_):
                cells[i].text = str(v); cells[i].width = Cm(cm[i])
                for run in cells[i].paragraphs[0].runs: run.font.size = Pt(9)
        d.add_paragraph(); return t

    h1("Resumen ejecutivo")
    para('Este informe documenta la estructura de administración de la página "El Blog del Capo" en Facebook, las '
         'páginas que administra el mismo conjunto, la identidad y el patrimonio de su administradora, y la '
         'ubicación geográfica asociada al expediente.')
    para("El alcance se limita a información de carácter operativo — identidad de los perfiles, roles dentro de la "
         "administración, vínculos entre cuentas y ubicación declarada — con el fin de caracterizar la red como "
         "fenómeno digital.")
    h2("Objetivo del informe")
    para("Establecer quién administra la página principal, qué otras páginas comparte, qué domicilios y suministros "
         "aparecen a su nombre, y desde qué redes se operó el expediente.")

    h1("Página principal")
    tabla(["Campo", "Valor"], [
        ["Nombre", "EL BLOG DEL CAPO"],
        ["Facebook", "facebook.com/profile.php?id=61594823667553"],
        ["Instagram", "No identificado"],
        ["ID de página", "1381316491723323"],
        ["Tipo de página", "EntProfileDelegatePage (perfil delegado)"],
        ["Antigüedad", "Creada 24/09/2026 · renombrada 25/09/2026 (~15 h)"],
        ["Seguidores / Amigos", "30 seguidores · 0 amigos"],
        ["Zero Trust Home", "México (MX) · Predicted location CP 68043"],
        ["Correos electrónicos", "Sin contenido en el expediente"],
        ["Administradora principal", "JANETH ILIANA HERRERA FLORES"],
    ], [5.5, 12.0], head=False)

    h1("Información de la administradora principal")
    tabla(["Campo", "Valor"], [
        ["Nombre", (_c1["nombre"] + " " + _c1["paterno"] + " " + _c1["materno"]) if _c1 else "JANETH ILIANA HERRERA FLORES"],
        ["Facebook (perfil)", "ID 61593443505482"],
        ["Fecha de nacimiento", _c1["fecnac"] if _c1 else "1967-03-14"],
        ["RFC", "HEFJ670314"],
        ["CURP", _c1["curp"] if _c1 else "HEFJ670314MOCRLN01"],
        ["Domicilio INE", (_c1["calle"] + " " + (_c1["ext"] or "").replace(".0", "") + ", " + (_c1["colonia"] or "") + ", CP " + _c1["cp"] + ", OAXACA DE JUÁREZ") if _c1 else "—"],
        ["Coincidencia", "Nombre y domicilio idénticos en padrón INE y telefonía (con RFC propio)"],
    ], [5.5, 12.0], head=False)

    h1("Patrimonio y suministros a su nombre")
    para("Suministros eléctricos (CFE) registrados a su nombre en el estado de Oaxaca:")
    tabla(["Dirección", "Colonia", "Nº de servicio", "Zona"],
          [[(r["direccion"] or "").replace(" CP 00000","").replace("CP 00000","").strip(), r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe], [6.2, 4.2, 3.4, 2.4])
    para(f"Son {len(_cfe)} suministros: el primero corresponde a su domicilio del padrón; los otros tres se ubican en "
         "unidades habitacionales (INFONAVIT 1ro. de Mayo y FOVISSSTE), todas en Oaxaca de Juárez.")

    h1("Teléfonos y vínculos")
    tabla(["Teléfono", "RFC", "Domicilio declarado", "Colonia"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(), (r.get("colonia") or "—").strip()]
           for t, r in _tel.items()], [3.0, 2.8, 5.8, 4.6])
    if _contacto:
        nom = (((_contacto.get("nombre1") or "") + " " + (_contacto.get("nombre2") or "")).strip().replace("\u00a5", "\u00d1"))
        bul("Segundo hogar por contacto telefónico: una de sus líneas figura como contacto de " + nom + ", RFC "
            + (_contacto.get("rfc") or "—").strip() + ", " + (_contacto.get("domicilio") or "—").strip()
            + " — la misma zona de unidades FOVISSSTE/ISSSTE donde tiene otro suministro. Se reporta como contacto, "
            "no como familiar.")

    h1("Páginas administradas y relacionadas")
    tabla(["Página / cuenta", "ID", "Vínculo"], [
        ["El Blog del Capo (principal)", "1381316491723323", "Página principal del caso"],
        ["La Molienda", "1325966947268771", "Administrada por el mismo conjunto"],
        ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto"],
        ["Perfil responsable", "61594823667553", "Entidad que opera la página"],
        ["Perfil de la administradora", "61593443505482", "Propietaria y administradora"],
    ], [6.2, 4.0, 6.0])
    h2("Estructura de administración")
    para("Se identificó una sola administradora con control visible sobre la página principal, más el perfil "
         "responsable que la opera:")
    tabla(["Nombre / alias", "Rol en la red", "Perfil(es) identificado(s)"], [
        ["Janeth Iliana Herrera Flores", "Administradora y propietaria", "Facebook: perfil 61593443505482"],
        ["El Blog del Capo (perfil)", "Entidad responsable", "facebook.com/profile.php?id=61594823667553"],
        ["Liliana Herrera Martínez", "Candidata alterna (no confirmada)", "No identificado · RFC HEML890402"],
    ], [5.2, 4.4, 6.6])

    h1("Coordenada analizada")
    para("El expediente asigna la coordenada 17.0606, -96.7254 como ubicación de sus fichas. La geocodificación "
         "inversa la sitúa en el Zócalo de Oaxaca:")
    tabla(["Punto de referencia", "Distancia", "Coordenada"], [
        ["Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"],
        ["Portal de Palacio", "49.4 m", "17.06016, -96.72543"],
        ["Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"],
        ["Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508"],
    ], [7.2, 3.4, 5.6])
    para("Conclusión: la coordenada es el centro geográfico de la ciudad, no una finca. Aporta precisión de "
         "municipio y ninguna de dirección. El CP que la herramienta muestra junto a ella proviene del dato "
         "declarado en la cuenta, no del punto.")

    h1("Direcciones IP del dossier")
    para("El historial son 7 entradas que corresponden a 5 direcciones IP únicas, todas con residencia en Oaxaca "
         "de Juárez:")
    tabla(["IP", "ASN / ISP", "Ubicación", "DNS inverso", "Última conexión"],
          [[r["ip"], ("AS8151 Uninet" if r["asn"] == "AS8151" else "AS28509 Cablemas"),
            r["ciudad_api"] + " · " + r["cp_api"],
            ("dsl-…-dynamic.prod-infinitum" if "infinitum" in r["rdns"] else "—"),
            r["fechas"].split(";")[0].strip()] for r in f5], [3.0, 3.4, 3.6, 4.4, 3.0])
    para("Tres son DSL dinámica de Telmex/Infinitum (el DNS inverso lo prueba): una IP dinámica no puede fijarse a "
         "un domicilio. Las otras dos son del bloque 177.238.0.0/19 de Cablemas/Izzi. Ninguna aparece marcada como "
         "proxy, VPN o hosting.")

    h1("Diagrama de red")
    para("Relaciones identificadas entre la página principal, su administradora, las páginas y entidades "
         "relacionadas, y las redes desde las que se operó.")
    pq = d.add_paragraph(); pq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pq.add_run().add_picture(DIAG, width=Cm(16.5))
    lg = d.add_paragraph(); lg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = lg.add_run("Rojo: página principal · Dorado: administradora y propietaria · Gris oscuro: páginas y "
                    "entidades relacionadas · Azul: direcciones IP del dossier")
    rr.font.size = Pt(8.5); rr.italic = True; rr.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)

    h1("Metodología y fuentes")
    for t in ["Revisión de bases de datos internas de las páginas y perfiles en Facebook.",
              "Identificación de administradores y páginas coadministradas por coincidencia de operador.",
              "Verificación cruzada de identidad en padrón electoral y bases de telefonía (nombre, domicilio y RFC).",
              "Verificación de suministros a nombre de la administradora en el registro de CFE.",
              "Geolocalización de las IP con dos proveedores, RDAP del bloque en LACNIC y DNS inverso; valores "
              "verificados sobre el panel ampliado, no sobre el texto del OCR.",
              "Geocodificación de domicilios contra OpenStreetMap, con la precisión derivada del tipo devuelto."]:
        bul(t)

    h1("Nota de uso")
    h2("Alcance y limitaciones")
    para("Este documento tiene fines de análisis de comunicación digital y caracterización de una red de páginas. "
         "No debe emplearse para localizar, contactar o exponer a ninguna de las personas mencionadas fuera de su "
         "actividad pública en dichas plataformas.")
    bul("La coincidencia de nombre y domicilio entre fuentes está verificada, pero no acredita por sí sola que se "
        "trate de la misma persona ni de quien opera las cuentas.")
    bul("Las direcciones IP son líneas residenciales dinámicas: acreditan el área de conmutación, no un domicilio.")

    d.save(DOCX); print("DOCX ->", DOCX)

if __name__ == "__main__":
    portada()
    build_pdf()
    build_docx()
