#!/usr/bin/env python3
"""
gen_informe_estructura.py — (generado por splice_v2.py) — Informe del caso en el FORMATO del modelo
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
MAPA_PUB = os.path.join(HERE, "mapa_publicaciones.png")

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

    # ===== contenido (estructura solicitada: 6 secciones) =====
    H1("1. Datos generales de la cuenta")
    KV([("Nombre", "El Blog del Capo", None),
        ("Facebook", "facebook.com/profile.php?id=61594823667553", "facebook.com/profile.php?id=61594823667553"),
        ("Instagram", "No identificado", None),
        ("ID de página", "1381316491723323", None),
        ("Tipo de página", "EntProfileDelegatePage (perfil personal operado como página)", None),
        ("Antigüedad", "Creada 24/09/2026 09:24 · renombrada 25/09/2026 00:24 (a las ~15 h)", None),
        ("Seguidores / Amigos", "30 seguidores · 0 amigos", None),
        ("Public Mode", "PUBLISHED · Is Feature Limited: false (sin restricción)", None),
        ("Zero Trust Home", "México (MX) · Predicted location CP 68043", None),
        ("Strike History", "0 / 0 / 0 / 0 — sin sanciones registradas", None),
        ("Correos electrónicos", "Sin contenido en el expediente", None)])
    H2("Línea editorial")
    P("La cuenta publica campaña política local con cinco frentes: nexos personales de funcionarios, una "
      "candidatura señalada por acoso sexual archivado y uso de oficinas públicas, aspiraciones municipales en "
      "Tuxtepec, gasto público en el C5 Oaxaca y la inseguridad en el estado. Textos largos en español, con "
      "gancho y emojis, cerrados siempre en hashtags, acompañados de la traducción automática al inglés de "
      "Facebook.")
    P("Hashtags recurrentes: #Tuxtepec · #LaFábricaDeChapulines · #Oaxaca · #FiscalizaciónCiudadana · "
      "#Corrupción · #XimenezDeSandoval · #AcosoEnLaSSP · #ElCostoDelC5 · #BastaDeImpunidad · #DineroPúblico.")

    H1("2. Administrador")
    P("Una sola administradora con control visible sobre las tres páginas — figura como Page Owner y Admin:")
    KV([("Nombre", "JANETH ILIANA HERRERA FLORES", None),
        ("Perfil en Facebook", "llana Herrera · ID 61593443505482 (Age of Facebook 45)", None),
        ("Fecha de nacimiento", _c1["fecnac"] if _c1 else "1967-03-14", None),
        ("RFC", "HEFJ670314", None),
        ("CURP", _c1["curp"] if _c1 else "HEFJ670314MOCRLN01", None),
        ("Domicilio (padrón)", (_c1["calle"] + " " + (_c1["ext"] or "").replace(".0", "") + ", " + (_c1["colonia"] or "") + ", CP " + _c1["cp"] + ", OAXACA DE JUÁREZ") if _c1 else "—", None),
        ("Domicilio declarado en la plataforma", "Oaxaca de Juárez, CP 68050", None),
        ("Coincidencia", "Nombre y domicilio idénticos en padrón electoral y en la base de telefonía, con RFC propio", None)])
    H2("Teléfonos registrados")
    TABLE(["Teléfono", "RFC", "Domicilio declarado", "Colonia"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(), (r.get("colonia") or "—").strip()]
           for t, r in _tel.items()], [30, 28, 58, 46])
    H2("Suministros eléctricos a su nombre")
    TABLE(["Dirección", "Colonia", "Nº de servicio", "Zona"],
          [[(r["direccion"] or "").replace(" CP 00000", "").replace("CP 00000", "").strip(),
            r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe],
          [62, 42, 34, 24])
    P(f"Son {len(_cfe)} suministros de CFE registrados a su nombre en Oaxaca: el primero corresponde a su "
      "domicilio del padrón; los otros tres se ubican en unidades habitacionales (INFONAVIT 1ro. de Mayo y "
      "FOVISSSTE), todas en Oaxaca de Juárez.")

    H1("3. Otras páginas que administra")
    P("La misma operadora administra tres páginas. Dos de ellas comparten marca con la principal:")
    TABLE(["Página", "ID", "Relación"],
          [["El Blog del Capo", "1381316491723323", "Página principal del caso"],
           ["La Molienda", "1325966947268771", "Administrada por la misma cuenta, sin relación de marca"],
           ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto"]],
          [56, 40, 66])
    H2("Entidad responsable")
    TABLE(["Perfil", "ID", "Datos"],
          [["El Blog del Capo (perfil)", "61594823667553", "EntMultiAdminAdditionalProfileWithBizTools · Age of Facebook 15 días · CP 68043"]],
          [46, 34, 96])

    H1("4. Ubicaciones que se registran en cada publicación")
    P("El expediente conserva siete entradas de actividad, cada una con la dirección IP y el código postal desde "
      "el que se registró la publicación. Las siete caen en Oaxaca de Juárez; varían tres códigos postales:")
    TABLE(["Fecha y hora (PDT)", "Dirección IP", "Operador", "CP registrado"],
          [["10/07/2026, 22:27", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
           ["10/06/2026, 22:19", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
           ["10/05/2026, 10:57", "177.238.21.119", "Cablemas (Izzi)", "68044"],
           ["10/02/2026, 08:17", "189.129.69.52", "Uninet (Telmex/Infinitum)", "68043"],
           ["09/29/2026, 06:18", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
           ["09/24/2026, 15:26", "177.238.18.253", "Cablemas (Izzi)", "68050"],
           ["09/24/2026, 11:51", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"]],
          [44, 40, 46, 45])
    P("La alternancia entre dos operadores (Telmex y Cablemas) dentro de la misma ventana de fechas indica "
      "conexiones desde redes domésticas distintas, no desde un centro de datos ni mediante VPN: ninguna de las "
      "cinco IP aparece marcada como móvil, proxy u hosting.")
    if p.get_y() + 118 > BOT(): p.add_page()
    y = p.get_y(); iw = EPW * 0.80; ih = iw * 602 / 720
    p.image(MAPA_PUB, x=(p.w - iw) / 2, y=y, w=iw); p.set_y(y + ih + 1.5)
    p.set_font("S", "", 8.2); p.set_text_color(*GRIS)
    p.multi_cell(EPW, 4.0, "Ubicaciones registradas al momento de cada publicación (CP 68043, 68044 y 68050). El "
                           "código postal delimita zona postal, no un domicilio.",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    p.set_text_color(*TEXTO); p.ln(2)
    H2("Coordenada declarada en el expediente")
    P("Las siete entradas comparten además la misma coordenada, 17.0606, -96.7254. La geocodificación inversa la "
      "sitúa en el Zócalo de Oaxaca; las distancias a los puntos de referencia lo confirman:")
    TABLE(["Punto de referencia", "Distancia", "Coordenada"],
          [["Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"],
           ["Portal de Palacio", "49.4 m", "17.06016, -96.72543"],
           ["Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"],
           ["Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508"]],
          [72, 34, 56])
    P("Es el centro geográfico de la ciudad, no una finca: aporta precisión de municipio y ninguna de dirección. "
      "Los códigos postales que la herramienta muestra junto a ella provienen del dato declarado en cada cuenta.")

    H1("5. Otros perfiles que se vinculan entre sí")
    TABLE(["Perfil / cuenta", "ID", "Vínculo identificado"],
          [["El Blog del Capo (página)", "1381316491723323", "Página principal; su Child Object y Admined Pages apuntan al perfil responsable"],
           ["El Blog del Capo (perfil responsable)", "61594823667553", "Entidad AP+/PP+ que opera la página; 0 amigos, 30 seguidores, 15 días de antigüedad"],
           ["llana Herrera (perfil personal)", "61593443505482", "Page Owner y Admin de las tres páginas; fichas de la página y del perfil comparten CP 68043/68050"],
           ["La Molienda", "1325966947268771", "Administrada por la misma cuenta"],
           ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto, misma red de administración"]],
          [56, 40, 78])
    P("Los tres perfiles se enlazan por coincidencia de administrador, de códigos postales (68043 y 68050) y de "
      "nodos de red. El expediente incluye además fichas ajenas a este caso — la cuenta Uzeir Rustamoff "
      "(ID 100000391389136), un perfil asociado (100066927231556) y una cuenta publicitaria (6002568122741) — "
      "que pertenecen a un caso distinto, de mercado CEI, y que no se vinculan con la red de Oaxaca: se listan "
      "sólo para constatar que compartían la misma instancia de la herramienta.")
    if p.get_y() + 110 > BOT(): p.add_page()
    y = p.get_y(); iw = EPW; ih = iw * 980 / 1500
    p.image(DIAG, x=p.l_margin, y=y, w=iw); p.set_y(y + ih + 2)
    p.set_font("S", "", 8.5); p.set_text_color(*GRIS)
    p.multi_cell(EPW, 4.2, "Rojo: página principal · Dorado: administradora y propietaria · Gris oscuro: páginas y "
                           "entidades relacionadas · Azul: direcciones IP del dossier",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    p.set_text_color(*TEXTO); p.ln(1)

    H1("6. Sospechosos de personas reales")
    P("Cruces entre los perfiles y registros públicos de personas físicas. Se indica el nivel de sustento de cada "
      "identificación:")
    TABLE(["Persona", "Datos que la sostienen", "Nivel"],
          [["Janeth Iliana Herrera Flores", "Aparece en el padrón electoral y en tres bases de telefonía con el mismo domicilio y RFC propio; 4 suministros de CFE a su nombre; el perfil administra las tres páginas", "Identificada"],
           ["Liliana Herrera Martínez", "RFC HEML890402; domicilio en la colonia Reforma (CP 68050), la misma colonia que la plataforma asigna a la ficha de persona. Sin registros en banca, telefonía ATT ni COVID", "No confirmada"],
           ["Alejandrina Montaño Sánchez", "RFC MOSA481201; figura como contacto de una de las líneas de la administradora, en la zona de unidades FOVISSSTE/ISSSTE donde ésta tiene otro suministro", "Vínculo de contacto"]],
          [46, 88, 42])
    P("Lo que acredita y lo que no: la coincidencia de nombre, domicilio y RFC entre fuentes independientes es "
      "sólida para la primera persona, pero no prueba por sí sola quién opera materialmente las cuentas. En la "
      "segunda, la coincidencia es de apellidos y colonia, no de identidad. En la tercera sólo hay un vínculo de "
      "contacto telefónico, que se reporta como tal y no como parentesco.")

    H2("Por qué pueden ser: coincidencias y contradicciones")
    P("El perfil se identifica sólo como «llana Herrera» y declara vivir en Oaxaca de Juárez, CP 68050. Dos "
      "personas reales compiten por corresponder a él, y cada una coincide en una parte distinta del mismo dato:")
    P("a) Janeth Iliana Herrera Flores — coincide por nombre:")
    TABLE(["Elemento del perfil", "Janeth Iliana Herrera Flores", "¿Coincide?"],
          [["Nombre", "Janeth Iliana Herrera Flores", "Parcial: «Iliana Herrera» son 2 de sus 4 componentes"],
           ["Municipio", "Oaxaca de Juárez (padrón y telefonía)", "Sí"],
           ["CP declarado (68050)", "68120 — Fracc. Trinidad de las Huertas, su domicilio del padrón", "No"],
           ["Identidad verificable", "CURP HEFJ670314MOCRLN01 en padrón; RFC HEFJ670314 en 3 bases de telefonía", "Sí: identidad plena"],
           ["Teléfonos", "9515579981 y 9512273474, cada uno con un contacto distinto", "Aportan rastro"],
           ["Patrimonio", "4 suministros de CFE a su nombre, en 3 zonas del municipio", "Aporta rastro"]],
          [44, 86, 44])
    if p.get_y() + 68 > BOT(): p.add_page()   # la tabla b) no se parte de su encabezado
    P("b) Liliana Herrera Martínez — coincide por domicilio:")
    TABLE(["Elemento del perfil", "Liliana Herrera Martínez", "¿Coincide?"],
          [["Nombre", "Liliana Herrera Martínez", "Parcial: sólo el apellido Herrera"],
           ["Municipio", "Oaxaca de Juárez", "Sí"],
           ["CP declarado (68050)", "68050 — Col. Reforma, calle Almendros 721", "Sí, exacto"],
           ["Identidad verificable", "RFC HEML890402 (nacida en 1989) en la base de telefonía", "Parcial: sólo telefonía"],
           ["Padrón electoral", "No localizada en el padrón del municipio", "No"],
           ["Otros registros", "Banca 0 · ATT 0 · COVID 0: sin rastro administrativo", "Rastro mínimo"]],
          [44, 86, 44])
    P("Cómo se lee: la primera coincide en el nombre y es la única de las dos con identidad plena —padrón, tres "
      "bases de telefonía con el mismo RFC y cuatro suministros a su nombre—; la segunda coincide en el código "
      "postal, que es justamente el dato que la plataforma declara. Una diferencia de código postal se explica "
      "con facilidad (una dirección anterior, la casa de un familiar); un segundo apellido distinto, no.")
    P("Por eso la primera se reporta como identificada y la segunda como no confirmada, y no al revés. Lo que "
      "resolvería el punto es el teléfono o el correo asociado a la cuenta, o el registro de inicio de sesión "
      "desde el que se administró: ninguno de los tres está en el expediente.")
    P("Alejandrina Montaño Sánchez no compite por el perfil: es el contacto telefónico de una de las líneas de la "
      "primera candidata. Su domicilio (Rufo Figueroa, unidades FOVISSSTE/ISSSTE, CP 68020) cae en la misma zona "
      "donde la administradora tiene un cuarto suministro. Se reporta como vínculo de contacto, no como identidad "
      "ni como parentesco.")

    H1("Metodología y fuentes")
    for t in ["Lectura de las capturas del expediente (páginas, perfiles, entidades responsables, historial de "
              "direcciones IP y fichas de persona).",
              "Extracción de texto por OCR y verificación carácter por carácter de los identificadores sobre el "
              "panel ampliado — el OCR altera dígitos finales de las IP y de los IDs.",
              "Cruce de identidad contra padrón electoral y bases de telefonía por nombre, domicilio y RFC.",
              "Comprobación de suministros eléctricos a nombre de la administradora en el registro de CFE.",
              "Geolocalización de las IP con dos proveedores independientes, el registro RDAP del bloque en LACNIC "
              "y el DNS inverso; las IP dinámicas se reportan como área de conmutación.",
              "Geocodificación de domicilios contra OpenStreetMap, con la precisión derivada del tipo de objeto "
              "devuelto y declarada en cada punto."]:
        BUL(t, 9.5)

    H1("Nota de uso")
    H2("Alcance y limitaciones")
    P("Documento de análisis de comunicación digital y caracterización de una red de páginas. No debe emplearse "
      "para localizar, contactar o exponer a las personas mencionadas fuera de su actividad pública en dichas "
      "plataformas.")
    BUL("Los códigos postales y coordenadas de las entradas de actividad describen zonas, no domicilios: la "
        "coordenada compartida es el centro de la ciudad.", 9.5)
    BUL("Las direcciones IP son líneas residenciales dinámicas: acreditan el área de conmutación del operador, no "
        "una casa.", 9.5)
    BUL("Las fichas de Uzeir Rustamoff y sus perfiles asociados pertenecen a otro expediente y no forman parte de "
        "esta red.", 9.5)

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

    h1("1. Datos generales de la cuenta")
    tabla(["Campo", "Valor"], [
        ["Nombre", "El Blog del Capo"],
        ["Facebook", "facebook.com/profile.php?id=61594823667553"],
        ["Instagram", "No identificado"],
        ["ID de página", "1381316491723323"],
        ["Tipo de página", "EntProfileDelegatePage (perfil personal operado como página)"],
        ["Antigüedad", "Creada 24/09/2026 09:24 · renombrada 25/09/2026 00:24 (a las ~15 h)"],
        ["Seguidores / Amigos", "30 seguidores · 0 amigos"],
        ["Public Mode", "PUBLISHED · Is Feature Limited: false (sin restricción)"],
        ["Zero Trust Home", "México (MX) · Predicted location CP 68043"],
        ["Strike History", "0 / 0 / 0 / 0 — sin sanciones registradas"],
        ["Correos electrónicos", "Sin contenido en el expediente"],
    ], [5.5, 12.0], head=False)
    h2("Línea editorial")
    para("La cuenta publica campaña política local con cinco frentes: nexos personales de funcionarios, una "
         "candidatura señalada por acoso sexual archivado y uso de oficinas públicas, aspiraciones municipales en "
         "Tuxtepec, gasto público en el C5 Oaxaca y la inseguridad en el estado. Textos largos en español, con "
         "gancho y emojis, cerrados siempre en hashtags, con la traducción automática al inglés de Facebook.")
    para("Hashtags recurrentes: #Tuxtepec · #LaFábricaDeChapulines · #Oaxaca · #FiscalizaciónCiudadana · "
         "#Corrupción · #XimenezDeSandoval · #AcosoEnLaSSP · #ElCostoDelC5 · #BastaDeImpunidad · #DineroPúblico.")

    h1("2. Administrador")
    para("Una sola administradora con control visible sobre las tres páginas — figura como Page Owner y Admin:")
    tabla(["Campo", "Valor"], [
        ["Nombre", "JANETH ILIANA HERRERA FLORES"],
        ["Perfil en Facebook", "llana Herrera · ID 61593443505482 (Age of Facebook 45)"],
        ["Fecha de nacimiento", _c1["fecnac"] if _c1 else "1967-03-14"],
        ["RFC", "HEFJ670314"],
        ["CURP", _c1["curp"] if _c1 else "HEFJ670314MOCRLN01"],
        ["Domicilio (padrón)", (_c1["calle"] + " " + (_c1["ext"] or "").replace(".0", "") + ", " + (_c1["colonia"] or "") + ", CP " + _c1["cp"] + ", OAXACA DE JUÁREZ") if _c1 else "—"],
        ["Domicilio declarado en la plataforma", "Oaxaca de Juárez, CP 68050"],
        ["Coincidencia", "Nombre y domicilio idénticos en padrón electoral y telefonía, con RFC propio"],
    ], [5.5, 12.0], head=False)
    h2("Teléfonos registrados")
    tabla(["Teléfono", "RFC", "Domicilio declarado", "Colonia"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(), (r.get("colonia") or "—").strip()]
           for t, r in _tel.items()], [3.0, 2.8, 5.8, 4.6])
    h2("Suministros eléctricos a su nombre")
    tabla(["Dirección", "Colonia", "Nº de servicio", "Zona"],
          [[(r["direccion"] or "").replace(" CP 00000", "").replace("CP 00000", "").strip(),
            r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe], [6.2, 4.2, 3.4, 2.4])
    para(f"Son {len(_cfe)} suministros de CFE registrados a su nombre en Oaxaca: el primero corresponde a su "
         "domicilio del padrón; los otros tres se ubican en unidades habitacionales (INFONAVIT 1ro. de Mayo y "
         "FOVISSSTE), todas en Oaxaca de Juárez.")

    h1("3. Otras páginas que administra")
    para("La misma operadora administra tres páginas. Dos de ellas comparten marca con la principal:")
    tabla(["Página", "ID", "Relación"], [
        ["El Blog del Capo", "1381316491723323", "Página principal del caso"],
        ["La Molienda", "1325966947268771", "Administrada por la misma cuenta, sin relación de marca"],
        ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto"],
    ], [5.6, 4.0, 6.6])
    h2("Entidad responsable")
    tabla(["Perfil", "ID", "Datos"],
          [["El Blog del Capo (perfil)", "61594823667553",
            "EntMultiAdminAdditionalProfileWithBizTools · Age of Facebook 15 días · CP 68043"]], [4.6, 3.4, 9.6])

    h1("4. Ubicaciones que se registran en cada publicación")
    para("El expediente conserva siete entradas de actividad, cada una con la dirección IP y el código postal desde "
         "el que se registró la publicación. Las siete caen en Oaxaca de Juárez; varían tres códigos postales:")
    tabla(["Fecha y hora (PDT)", "Dirección IP", "Operador", "CP registrado"], [
        ["10/07/2026, 22:27", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
        ["10/06/2026, 22:19", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
        ["10/05/2026, 10:57", "177.238.21.119", "Cablemas (Izzi)", "68044"],
        ["10/02/2026, 08:17", "189.129.69.52", "Uninet (Telmex/Infinitum)", "68043"],
        ["09/29/2026, 06:18", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
        ["09/24/2026, 15:26", "177.238.18.253", "Cablemas (Izzi)", "68050"],
        ["09/24/2026, 11:51", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
    ], [4.4, 4.0, 4.6, 4.5])
    para("La alternancia entre dos operadores (Telmex y Cablemas) dentro de la misma ventana de fechas indica "
         "conexiones desde redes domésticas distintas, no desde un centro de datos ni mediante VPN.")
    pm = d.add_paragraph(); pm.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pm.add_run().add_picture(MAPA_PUB, width=Cm(13.5))
    cm_ = d.add_paragraph(); cm_.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = cm_.add_run("Ubicaciones registradas al momento de cada publicación (CP 68043, 68044 y 68050). El código "
                     "postal delimita zona postal, no un domicilio.")
    rr.font.size = Pt(8.5); rr.italic = True; rr.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)
    h2("Coordenada declarada en el expediente")
    para("Las siete entradas comparten además la misma coordenada, 17.0606, -96.7254. La geocodificación inversa la "
         "sitúa en el Zócalo de Oaxaca:")
    tabla(["Punto de referencia", "Distancia", "Coordenada"], [
        ["Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"],
        ["Portal de Palacio", "49.4 m", "17.06016, -96.72543"],
        ["Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"],
        ["Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508"],
    ], [7.2, 3.4, 5.6])
    para("Es el centro geográfico de la ciudad, no una finca: aporta precisión de municipio y ninguna de dirección. "
         "Los códigos postales que la herramienta muestra junto a ella provienen del dato declarado en cada cuenta.")

    h1("5. Otros perfiles que se vinculan entre sí")
    tabla(["Perfil / cuenta", "ID", "Vínculo identificado"], [
        ["El Blog del Capo (página)", "1381316491723323", "Página principal; Child Object y Admined Pages apuntan al perfil responsable"],
        ["El Blog del Capo (perfil responsable)", "61594823667553", "Entidad AP+/PP+ que opera la página; 0 amigos, 30 seguidores, 15 días"],
        ["llana Herrera (perfil personal)", "61593443505482", "Page Owner y Admin de las tres páginas; fichas comparten CP 68043/68050"],
        ["La Molienda", "1325966947268771", "Administrada por la misma cuenta"],
        ["El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto, misma red de administración"],
    ], [5.6, 4.0, 7.8])
    para("Los tres perfiles se enlazan por coincidencia de administrador, de códigos postales (68043 y 68050) y de "
         "nodos de red. El expediente incluye además fichas ajenas a este caso — la cuenta Uzeir Rustamoff "
         "(ID 100000391389136), un perfil asociado (100066927231556) y una cuenta publicitaria (6002568122741) — "
         "que pertenecen a un caso distinto, de mercado CEI, y no se vinculan con la red de Oaxaca: se listan sólo "
         "para constatar que compartían la misma instancia de la herramienta.")
    pq = d.add_paragraph(); pq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pq.add_run().add_picture(DIAG, width=Cm(16.5))
    lg = d.add_paragraph(); lg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr2 = lg.add_run("Rojo: página principal · Dorado: administradora y propietaria · Gris oscuro: páginas y "
                     "entidades relacionadas · Azul: direcciones IP del dossier")
    rr2.font.size = Pt(8.5); rr2.italic = True; rr2.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)

    h1("6. Sospechosos de personas reales")
    para("Cruces entre los perfiles y registros públicos de personas físicas. Se indica el nivel de sustento de "
         "cada identificación:")
    tabla(["Persona", "Datos que la sostienen", "Nivel"], [
        ["Janeth Iliana Herrera Flores",
         "Aparece en el padrón electoral y en tres bases de telefonía con el mismo domicilio y RFC propio; 4 suministros de CFE a su nombre; administra las tres páginas",
         "Identificada"],
        ["Liliana Herrera Martínez",
         "RFC HEML890402; domicilio en la colonia Reforma (CP 68050). Sin registros en banca, telefonía ATT ni COVID",
         "No confirmada"],
        ["Alejandrina Montaño Sánchez",
         "RFC MOSA481201; contacto de una de las líneas de la administradora, en la zona de unidades FOVISSSTE/ISSSTE donde ésta tiene otro suministro",
         "Vínculo de contacto"],
    ], [4.6, 8.8, 4.2])
    para("Lo que acredita y lo que no: la coincidencia de nombre, domicilio y RFC entre fuentes independientes es "
         "sólida para la primera persona, pero no prueba por sí sola quién opera materialmente las cuentas. En la "
         "segunda, la coincidencia es de apellidos y colonia, no de identidad. En la tercera sólo hay un vínculo de "
         "contacto telefónico, que se reporta como tal y no como parentesco.")

    h2("Por qué pueden ser: coincidencias y contradicciones")
    para("El perfil se identifica sólo como «llana Herrera» y declara vivir en Oaxaca de Juárez, CP 68050. Dos "
         "personas reales compiten por corresponder a él, y cada una coincide en una parte distinta del mismo dato:")
    para("a) Janeth Iliana Herrera Flores — coincide por nombre:")
    tabla(["Elemento del perfil", "Janeth Iliana Herrera Flores", "¿Coincide?"], [
        ["Nombre", "Janeth Iliana Herrera Flores", "Parcial: «Iliana Herrera» son 2 de sus 4 componentes"],
        ["Municipio", "Oaxaca de Juárez (padrón y telefonía)", "Sí"],
        ["CP declarado (68050)", "68120 — Fracc. Trinidad de las Huertas, su domicilio del padrón", "No"],
        ["Identidad verificable", "CURP HEFJ670314MOCRLN01 en padrón; RFC HEFJ670314 en 3 bases de telefonía", "Sí: identidad plena"],
        ["Teléfonos", "9515579981 y 9512273474, cada uno con un contacto distinto", "Aportan rastro"],
        ["Patrimonio", "4 suministros de CFE a su nombre, en 3 zonas del municipio", "Aporta rastro"],
    ], [4.4, 8.6, 4.4])
    para("b) Liliana Herrera Martínez — coincide por domicilio:")
    tabla(["Elemento del perfil", "Liliana Herrera Martínez", "¿Coincide?"], [
        ["Nombre", "Liliana Herrera Martínez", "Parcial: sólo el apellido Herrera"],
        ["Municipio", "Oaxaca de Juárez", "Sí"],
        ["CP declarado (68050)", "68050 — Col. Reforma, calle Almendros 721", "Sí, exacto"],
        ["Identidad verificable", "RFC HEML890402 (nacida en 1989) en la base de telefonía", "Parcial: sólo telefonía"],
        ["Padrón electoral", "No localizada en el padrón del municipio", "No"],
        ["Otros registros", "Banca 0 · ATT 0 · COVID 0: sin rastro administrativo", "Rastro mínimo"],
    ], [4.4, 8.6, 4.4])
    para("Cómo se lee: la primera coincide en el nombre y es la única de las dos con identidad plena —padrón, tres "
         "bases de telefonía con el mismo RFC y cuatro suministros a su nombre—; la segunda coincide en el código "
         "postal, que es justamente el dato que la plataforma declara. Una diferencia de código postal se explica "
         "con facilidad (una dirección anterior, la casa de un familiar); un segundo apellido distinto, no.")
    para("Por eso la primera se reporta como identificada y la segunda como no confirmada, y no al revés. Lo que "
         "resolvería el punto es el teléfono o el correo asociado a la cuenta, o el registro de inicio de sesión "
         "desde el que se administró: ninguno de los tres está en el expediente.")
    para("Alejandrina Montaño Sánchez no compite por el perfil: es el contacto telefónico de una de las líneas de la "
         "primera candidata. Su domicilio (Rufo Figueroa, unidades FOVISSSTE/ISSSTE, CP 68020) cae en la misma zona "
         "donde la administradora tiene un cuarto suministro. Se reporta como vínculo de contacto, no como identidad "
         "ni como parentesco.")

    h1("Metodología y fuentes")
    for t in ["Lectura de las capturas del expediente (páginas, perfiles, entidades responsables, historial de "
              "direcciones IP y fichas de persona).",
              "Extracción por OCR y verificación carácter por carácter de los identificadores sobre el panel "
              "ampliado — el OCR altera dígitos finales de las IP y de los IDs.",
              "Cruce de identidad contra padrón electoral y bases de telefonía por nombre, domicilio y RFC.",
              "Comprobación de suministros eléctricos a nombre de la administradora en el registro de CFE.",
              "Geolocalización de las IP con dos proveedores independientes, RDAP del bloque en LACNIC y DNS inverso.",
              "Geocodificación de domicilios contra OpenStreetMap, con la precisión derivada del tipo devuelto."]:
        bul(t)

    h1("Nota de uso")
    h2("Alcance y limitaciones")
    para("Documento de análisis de comunicación digital y caracterización de una red de páginas. No debe emplearse "
         "para localizar, contactar o exponer a las personas mencionadas fuera de su actividad pública en dichas "
         "plataformas.")
    bul("Los códigos postales y coordenadas de las entradas de actividad describen zonas, no domicilios: la "
        "coordenada compartida es el centro de la ciudad.")
    bul("Las direcciones IP son líneas residenciales dinámicas: acreditan el área de conmutación del operador, no "
        "una casa.")
    bul("Las fichas de Uzeir Rustamoff y sus perfiles asociados pertenecen a otro expediente y no forman parte de "
        "esta red.")

    d.save(DOCX); print("DOCX ->", DOCX)

if __name__ == "__main__":
    portada()
    build_pdf()
    build_docx()
