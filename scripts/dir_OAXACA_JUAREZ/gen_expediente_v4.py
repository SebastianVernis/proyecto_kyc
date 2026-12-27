#!/usr/bin/env python3
"""
gen_expediente_v4.py — (generado por splice_v4.py) — Informe del caso en el FORMATO del modelo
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
STEM = "EXPEDIENTE_ATENTADO_DIGITAL_TUXTEPEC"
PDF, DOCX = os.path.join(REP, STEM + ".pdf"), os.path.join(REP, STEM + ".docx")
COVER = os.path.join(HERE, "portada.png")
LOGO  = os.path.join(HERE, "assets_logo.png")
DIAG  = os.path.join(HERE, "diagrama_red2.png")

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

FUENTE_HEADER = 'EXPEDIENTE · ATAQUE DIGITAL · TUXTEPEC · CONFIDENCIAL'
NAVY = (22, 27, 38); ROJO = (181, 67, 45); AMBAR = (193, 162, 88)
GRIS = (110, 118, 132); TEXTO = (35, 40, 51); AZUL = (21, 96, 130)
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SANS  = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANSB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

# ---------------- portada (PNG) ----------------
def portada():
    W, H = 1275, 1650
    im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
    # portada SIN logo: el entregable no lleva ninguna marca de la entidad
    fs = lambda p, s: ImageFont.truetype(p, s)
    def txt(x, y, s, font, fill, spacing=0):
        if spacing:
            for ch in s:
                d.text((x, y), ch, font=font, fill=fill); x += d.textlength(ch, font=font) + spacing
        else:
            d.text((x, y), s, font=font, fill=fill)
    txt(125, 470, "DOCUMENTO CONFIDENCIAL", fs(SANSB, 21), AMBAR, spacing=4.2)
    d.text((125, 535), "EXPEDIENTE DE ATAQUE DIGITAL", font=fs(SERIF, 62), fill=(255, 255, 255))
    d.text((125, 615), "RED DE PÁGINAS Y CUENTAS", font=fs(SERIF, 62), fill=(255, 255, 255))
    d.text((125, 765), 'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec', font=fs(SANS, 30), fill=(150, 162, 180))
    d.rectangle([125, 830, 1150, 832], fill=AMBAR)
    d.text((125, 885), "Mapeo de la red, identificación del alias operador y atribución de los orquestadores",
           font=fs(SANS, 21), fill=(150, 162, 180))
    d.text((125, 1055), "Fecha de elaboración: 10 de octubre de 2026", font=fs(SANSB, 22), fill=(240, 242, 246))
    d.text((125, 1092), "Clasificación: Uso interno — no distribuir", font=fs(SANS, 22), fill=ROJO)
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
    for _f, _v in (("set_title", "Expediente"), ("set_author", ""), ("set_creator", ""),
                   ("set_subject", ""), ("set_keywords", ""), ("set_producer", "")):
        try: getattr(p, _f)(_v)
        except Exception: pass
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

    H1("1. Hallazgo: los responsables del atentado digital")
    P("El ataque contra Eduardo «Lalo» Ximénez de Sandoval no es una página suelta ni un arrebato: es una red "
      "montada con antelación, operada desde un perfil sin identidad verificable y orientada en una sola "
      "dirección política — San Juan Bautista Tuxtepec, a favor de Gaby Delgado y de Fernando Huerta Cerecedo. "
      "Lo que sigue es el reparto de responsabilidades que sostienen los datos, con el grado de sustento de cada "
      "línea a la vista.")
    TABLE(["Quién", "Papel en el atentado", "Nivel de sustento"],
          [["Perfil responsable 61594823667553", "Único nodo que publica: materializa todo el contenido del ataque", "Evidencia directa"],
           ["«Iliana Herrera» — alias", "Administra y es propietaria de las tres páginas; sin identidad real establecida", "Evidencia indirecta"],
           ["Sol Villegas — página creada el 17-ago-2026", "Puente entre las páginas de la red; existe cinco semanas antes del ataque", "Evidencia estructural"],
           ["Cuentos de la Cuarta", "Emula el comportamiento de la cabecera", "Evidencia estructural"],
           ["69 autores · 1,385 reacciones · 293 compartidos, sin pauta", "Capa de amplificación ejecutada a mano", "Evidencia de comportamiento"],
           ["Gaby Delgado (Ana Gabriela Delgado) y Fernando Huerta Cerecedo", "Dirección política a la que converge toda la red, en el municipio del atacado", "Hipótesis de autoría intelectual"]],
          [44, 88, 44])
    P("La lectura de conjunto: hay una operación, hay quien la ejecuta y hay una dirección que la explica. Los dos "
      "primeros renglones son la maquinaria; los dos siguientes, la infraestructura que la sostiene; el quinto, la "
      "mano que amplifica; el último, la dirección a la que todo apunta.")
    H2("a) El nodo de publicación — evidencia directa")
    P("El contenido se materializa desde el perfil responsable `61594823667553`, creado el 24 de septiembre de "
      "2026 y con 15 días de antigüedad al momento del análisis. Es la única entidad que publica: las tres "
      "páginas de la red sirven de fachada, y las variantes de marca existen para repetir el nombre. Quien "
      "controla ese perfil controla el ataque.")
    H2("b) El alias administrativo — evidencia indirecta")
    P("Sobre el perfil responsable se sitúa la cuenta «Iliana Herrera», Page Owner de las tres páginas, sin "
      "identidad real establecida. El alias administra, pero no firma: no hay un dato de contacto verificable "
      "atribuible a una persona física. El detalle del descarte está en la sección 3.")
    H2("c) La infraestructura previa — evidencia estructural")
    P("Sol Villegas existe como página desde el 17 de agosto de 2026 y enlaza las dos páginas del expediente; "
      "Cuentos de la Cuarta replica el comportamiento de la cabecera. Son activos que existían antes del ataque y "
      "que no se explican como reacción a una noticia: la estructura se montó y después se lanzó.")
    H2("d) La capa de amplificación — evidencia de comportamiento")
    P("1,385 reacciones, 293 compartidos y 77 comentarios sin pauta publicitaria, sobre una página que no sigue a "
      "nadie y con cinco semanas de vida. La amplificación es manual. Los 69 autores de los comentarios "
      "constituyen la capa visible de esa operación, aunque ninguno de ellos aparece entre los seguidores "
      "capturados: son dos anillos distintos de la misma estructura.")
    H2("e) LOS ORQUESTADORES — la dirección política")
    P("Los orquestadores no se identifican por un nombre en un registro, sino por la dirección en la que toda la "
      "maquinaria empuja. La red entera —las tres páginas, los seguidores capturados, los 69 comentaristas— sigue "
      "a Gaby Delgado y a Fernando Huerta Cerecedo; y el ataque se dirige contra Lalo Ximénez de Sandoval, en el "
      "mismo municipio y por la misma Presidencia Municipal de San Juan Bautista Tuxtepec.")
    P("Es el indicio más fuerte del expediente: no hay una sola pieza de la red que no apunte en esa dirección. "
      "Gaby Delgado aparece por partida doble entre los seguidos —«Soy Gaby Delgado» y la cuenta verificada «Ana "
      "Gabriela Delgado», ambas de San Juan Bautista Tuxtepec— y Fernando Huerta Cerecedo figura en la misma "
      "lista, junto a las páginas institucionales del municipio. La coincidencia entre a quién sirve la red y a "
      "quién golpea no es una lectura de contexto: está en las capturas.")
    P("El límite, dicho sin adornos: la convergencia acredita a quién beneficia el ataque y quién está en el "
      "extremo receptor de la operación; no acredita quién la pagó ni quién la ordenó. Sin pauta publicitaria no "
      "hay rastro de facturación, y sin los registros de administración del perfil no hay una firma. Por eso esta "
      "línea se sostiene como hipótesis de autoría intelectual y no como hecho probado.")
    H2("Qué cerraría el caso")
    BUL("El correo o el teléfono con que se registró el perfil 61594823667553, o su registro de inicio de sesión: "
        "es el paso de la dirección política a la persona que ordena.", 9.5)
    BUL("La identidad de quien creó la página Sol Villegas el 17 de agosto de 2026, cinco semanas antes del "
        "ataque: es el nodo que ata la infraestructura a la operación.", 9.5)
    BUL("Los administradores de las páginas institucionales de Tuxtepec que la red sigue: permitiría confirmar o "
        "descartar un vínculo orgánico con la administración municipal.", 9.5)

    H1("2. Punto de partida: la cuenta «Iliana Herrera»")
    P("El expediente arranca en un perfil, no en una persona. La cuenta que administra y es propietaria de las "
      "tres páginas de la red se presenta como «llana Herrera». Todo lo que sigue —las páginas, los seguidores, "
      "los comentarios, la línea editorial— cuelga de ese identificador.")
    KV([("Nombre mostrado en la cuenta", "«llana Herrera»", None),
        ("ID del perfil", "61593443505482", None),
        ("Rol", "Page Owner y Admin de las tres páginas · Age of Facebook 45", None),
        ("Domicilio declarado por la plataforma", "Oaxaca de Juárez, Oaxaca · CP 68050", None),
        ("Correos", "«correos redactados» — sin dirección visible en la ficha", None),
        ("Páginas que administra", "El Blog del Capo · La Molienda · El blog del Capo (variante)", None),
        ("Ventana de actividad registrada", "24-sep-2026 a 10-oct-2026 · 7 entradas con IP y código postal", None)])
    P("Las siete entradas de actividad del expediente —cada una con su dirección IP y el código postal desde el "
      "que se registró la publicación— comparten una sola coordenada, 17.0606, -96.7254, que la geocodificación "
      "inversa sitúa en el Zócalo de Oaxaca. Es el centro geográfico de la ciudad, no una finca: aporta precisión "
      "de municipio y ninguna de dirección. Los códigos postales que las entradas declaran (68043 en cinco de "
      "ellas, 68044 y 68050 en las restantes) pertenecen al dato declarado por la cuenta, no al punto.")
    TABLE(["Fecha y hora (PDT)", "Dirección IP", "Operador", "CP declarado"],
          [["10/07/2026, 22:27", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
           ["10/06/2026, 22:19", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
           ["10/05/2026, 10:57", "177.238.21.119", "Cablemas (Izzi)", "68044"],
           ["10/02/2026, 08:17", "189.129.69.52", "Uninet (Telmex/Infinitum)", "68043"],
           ["09/29/2026, 06:18", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
           ["09/24/2026, 15:26", "177.238.18.253", "Cablemas (Izzi)", "68050"],
           ["09/24/2026, 11:51", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"]],
          [44, 40, 46, 45])

    H1("3. La identidad real de la cuenta: por qué se asume alias o nombre falso")
    P("Se buscó a la persona detrás del perfil por nombre, en el padrón electoral, en las bases de telefonía, en "
      "el registro federal de contribuyentes, en el IMSS y en el patrimonio a nombre de cada candidata. El "
      "resultado es concluyente en un solo sentido: no hay ninguna coincidencia certera que ate la cuenta a una "
      "persona identificada. Por eso el nombre mostrado se trata como alias, y la identidad de quien opera queda "
      "sin atribuir.")
    P("Dos personas reales compiten por corresponder al perfil, y cada una coincide en un elemento distinto:")
    TABLE(["Elemento", "Janeth Iliana Herrera Flores", "Liliana Herrera Martínez", "Veredicto"],
          [["Nombre", "Contiene «Iliana Herrera»: 2 de sus 4 componentes", "Sólo comparte el apellido Herrera", "Parcial en ambas"],
           ["Municipio", "Oaxaca de Juárez (padrón y telefonía)", "Oaxaca de Juárez", "Ambas"],
           ["CP declarado 68050", "Vive en 68120 (Trinidad de las Huertas)", "Vive en 68050 (Reforma, Almendros 721)", "Sólo Liliana"],
           ["Padrón electoral", "Sí · CURP HEFJ670314MOCRLN01", "No localizada", "Sólo Janeth"],
           ["RFC ante el SAT", "HEFJ670314MA0 · válido", "HEML890402 · sólo en telefonía", "Ambas"],
           ["Seguridad social", "IMSS · NSS 78876721578 · UMF 65 Santa Lucía del Camino · AFORE INVERCAP", "Sin registro", "Sólo Janeth"],
           ["Huella financiera", "Cero registros bancarios; sólo el volcado telefónico", "Cero banca, cero ATT, cero COVID", "Ninguna"]],
          [34, 56, 46, 38])
    P("Cómo se lee: una coincide por nombre y es la única con identidad plena; la otra coincide por código postal, "
      "que es justamente el dato que la plataforma declara. Una diferencia de código postal se explica con "
      "facilidad —una dirección anterior, la casa de un familiar—, pero eso no convierte ninguna de las dos en "
      "la operadora de la cuenta. Y la asimetría inversa tampoco cierra: el parecido de nombre es de dos "
      "componentes sobre cuatro, y falta «Janeth» y «Flores».")
    P("La cuenta, además, declara vivir en el CP 68050 mientras la candidata que coincide por nombre vive en el "
      "68120. Ninguno de los tres datos de contacto que el perfil expone —correo, teléfono, dirección— pertenece "
      "a ninguna de las dos de forma verificable. El correo «iliana_flores67@hotmail.com» que aparece en el "
      "registro de AFORE pertenece a la candidata, no a la cuenta: es el dato de una persona real, no la "
      "prueba de que esa persona opere el perfil.")
    H2("Conclusión de la sección")
    P("El nombre «Iliana Herrera» se asume como alias o nombre falso. La identidad real de quien administra "
      "las páginas no queda establecida por el nombre, el domicilio ni los contactos. Se establece —si acaso— por "
      "el comportamiento de la red, que es lo que documentan las secciones siguientes. Todo dato de persona física "
      "que aparezca en este expediente se refiere a una candidata, nunca a la operadora confirmada.")

    H1("4. La página atacante y su línea editorial")
    KV([("Nombre", "El Blog del Capo", None),
        ("ID de página", "1381316491723323", None),
        ("Tipo", "EntProfileDelegatePage (perfil operado como página)", None),
        ("Creada", "24/09/2026 09:24 · renombrada el 25/09/2026 a las ~15 h", None),
        ("Seguidores / seguidos", "769 seguidores · 0 seguidos (medición del 10-oct-2026)", None),
        ("Categoría declarada", "Medios de comunicación", None),
        ("Perfil responsable", "61594823667553 · Age of Facebook 15 días", None),
        ("Zero Trust Home", "México (MX) · CP predicho 68043", None),
        ("Strike History", "0 / 0 / 0 / 0 — sin sanciones", None)])
    P("La página no informa: ataca. En diecisiete días publicó diez piezas, todas contra el mismo blanco. "
      "«El Blog del Capo» no es un medio de comunicación, como declara su categoría: es un nodo de publicación "
      "política con una sola línea.")
    TABLE(["Fecha", "Titular o arranque de la pieza", "Formato"],
          [["10/10", "¡PACTO DE TERROR Y CAFÉ! ¡LALO JIMÉNEZ Y EMILIO MONTERO EXPORTAN LA VIOLENCIA DEL ISTMO A TUXTEPEC!", "Reel"],
           ["10/08", "Mientras Lalo Ximénez sueña con ser presidente municipal de Tuxtepec y juega con el futuro de todos…", "Reel"],
           ["10/07", "¡EL «FINO» PROTEGIDO DE LA CUARTA TRANSFORMACIÓN! …anda Eduardo X…", "Reel"],
           ["10/05", "El pésame ya salió. La seguridad, no. Jara posteó el sentimiento. Lalo se quedó en la silla.", "Post"],
           ["10/02", "¡EL NEGOCIO DEL SIGLO… A COSTILLA DE LA SEGURIDAD! …el mill…", "Post"],
           ["09/29", "¿De qué platican los intocables? Mientras a algunos se les cae el teatrito…", "Post"],
           ["09/24", "¿Creyeron que se iban a librar tan fácil? El eterno suspirante de la Cuenca vuelve a la carga…", "Reel"]],
          [20, 118, 24])
    P("El blanco es uno solo y está nombrado: Eduardo «Lalo» Ximénez de Sandoval, señalado como aspirante a la "
      "presidencia municipal de San Juan Bautista Tuxtepec, y Emilio Montero, ex titular de la AEPO, que "
      "aparece en las piezas como su acompañante. Dos piezas más de la misma página, sin texto recuperable, se "
      "publicaron el mismo día de su creación.")
    P("Nota de verificación: el apellido del blanco aparece como «Ximénez» en unas piezas y como «Jiménez» en el "
      "reel más reciente. Se conserva cada grafía tal como está publicada; ambas señalan al mismo perfil público.")

    H1("5. El reel del 10 de octubre: alcance sin pauta")
    P("La pieza más reciente es un video de diez segundos. Se extrajo con los actores oficiales de Apify —el "
      "scraper de reels devolvió «empty or private data», y fue el scraper de posts el que abrió el contenido— y "
      "sus métricas son las siguientes:")
    TABLE(["Métrica", "Valor"],
          [["Likes y reacciones", "1,385"],
           ["Comentarios", "77"],
           ["Compartidos", "293"],
           ["Duración", "10 s"],
           ["Privacidad", "Pública"],
           ["Anuncios asociados", "Ninguno — Facebook marca el post con should_display_ad_info: false"]],
          [62, 100])
    P("Ese texto es el del reel, íntegro:")
    P("«¡PACTO DE TERROR Y CAFÉ! ¡LALO JIMÉNEZ Y EMILIO MONTERO EXPORTAN LA VIOLENCIA DEL ISTMO A TUXTEPEC! "
      "¡Alianzas oscuras al descubierto! El oficial mayor de la Secretaría de Seguridad Pública, Lalo Jiménez, y "
      "el ex titular de la AEPO, Emilio Montero, fueron capturados muy sonrientes tejiendo redes con la escuela de "
      "Juchitán y el grupo de Los Cromos. ¡A por Tuxtepec! El plan del «oficial» es claro y cínico: llevar toda la "
      "inseguridad, los nexos con el crimen organizado y la violencia del Istmo directamente a gobernar San Juan "
      "Bautista Tuxtepec. ¡El pueblo no tolerará que utilicen la estructura oficial para sembrar terror y "
      "chapulinear al poder!»")
    P("Se consultó la biblioteca de anuncios de Meta por los tres objetos de la red —la página, el perfil "
      "responsable y La Molienda— en los dos estados posibles, activos e inactivos. Seis consultas, cero "
      "anuncios, todas con la consulta marcada como completa y el sistema sin incidencias:")
    TABLE(["Objeto consultado", "ID", "Anuncios activos", "Anuncios inactivos"],
          [["El Blog del Capo (página)", "1381316491723323", "0", "0"],
           ["Perfil responsable", "61594823667553", "0", "0"],
           ["La Molienda", "1325966947268771", "0", "0"]],
          [62, 40, 37, 37])
    P("La consecuencia es la más útil de esta sección: 1,385 reacciones y 293 compartidos sin un solo peso "
      "de pauta publicitaria. En una página creada el 24 de septiembre y que no sigue a nadie, ese alcance no "
      "proviene de una audiencia: proviene de amplificación ejecutada a mano. La ausencia de anuncios no es un "
      "hueco en la investigación, es un hallazgo.")
    H2("Los comentarios")
    P("Los 77 comentarios provienen de 69 autores distintos: casi nadie comenta dos veces, y entre todos "
      "suman apenas 74 «me gusta». De las 77 voces, tres dicen más que el resto:")
    TABLE(["Autor", "Likes", "Comentario"],
          [["Jose Luis Jimenez Luis", "13", "«Ahhh que tiempos aquellos cuando te gustaban cafés caros y ahora ni el café familiar puedes…»"],
           ["Adán Reyes Hernández", "12", "«Deben regular la Inteligencia Artificial o Facebook debe prohibir este tipo de publicación»"],
           ["Jesus Felipe", "8", "«No sé burlen Lalo el amigo de los tux Oaxaca ánimo Lalo tux y dios contigo»"],
           ["Keneth Miguel Sanchez Zurita", "3", "«Dicen que el miedo no anda en burro. Ya se dieron cuenta que Lalo es el puntero…»"],
           ["Luis Terán", "2", "«pinche guerra sucia !»"]],
          [50, 18, 94])
    P("Los dos comentarios más votados no discuten el contenido: uno se burla del blanco en lo personal y el otro "
      "acusa a la publicación de ser generada. Y entre los mejor votados hay dos que la defienden a él. Es decir, "
      "el público no está comprando el marco de la página; está reaccionando contra ella, a favor del atacado o "
      "señalándola como campaña sucia.")
    P("Dato operativo: ninguno de los ocho seguidores capturados aparece comentando este reel. Seguidores y "
      "comentaristas son dos poblaciones distintas y no deben tratarse como una sola red.")

    H1("6. La red descubierta")
    P("Alrededor de la página atacante hay un conjunto de cuentas que no publican: sostienen. Su forma se repite y "
      "es lo que permite describirla como red y no como coincidencia.")
    TABLE(["Cuenta", "Tipo", "Papel"],
          [["El Blog del Capo", "Página · 769 seguidores · 0 seguidos", "Nodo atacante. Cabecera del expediente"],
           ["La Molienda", "Página · 3 seguidores · 0 seguidos", "Página hermana, del mismo dueño"],
           ["El blog del Capo (variante)", "Página", "Duplicado de marca con ID distinto"],
           ["Cuentos de la Cuarta", "Página", "Emula el comportamiento de la cabecera"],
           ["Sol Villegas", "Página · «Blog personal» · 1 seguidor", "Puente: único seguidor común a las dos páginas del expediente. Creada el 17-ago-2026, cinco semanas antes que la atacante"],
           ["Rosaura Ramírez", "Cuenta", "Sigue a la cabecera, a la que emula y a Gaby Delgado, siempre"],
           ["Dxandi 2.0 · Vicky de la Parra · Isabel Medina · Alejandra Álvarez del Castillo · Abigall Gutiérrez · Relleno de puerco doña Camí", "Cuentas", "Seguidores visibles de la página atacante"],
           ["69 autores", "Cuentas", "Capa de comentarios: 77 comentarios sobre el reel del 10 de octubre"]],
          [52, 40, 84])
    if p.get_y() + 122 > BOT(): p.add_page()
    y = p.get_y(); iw = EPW * 0.94; ih = iw * 1020 / 1560
    p.image(DIAG, x=(p.w - iw) / 2, y=y, w=iw); p.set_y(y + ih + 1.5)
    p.set_font("S", "", 8.2); p.set_text_color(*GRIS)
    p.multi_cell(EPW, 4.0, "Dorado: alias operador · Rojo: página atacante y dirección del ataque · Gris: páginas "
                           "de la red (Sol Villegas es el puente) · Azul: capa de amplificación · Verde: polos "
                           "políticos a los que converge",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    p.set_text_color(*TEXTO); p.ln(2)

    P("Los rasgos que la identifican como red:")
    BUL("Las dos páginas del expediente tienen 0 seguidos. No consumen contenido: sólo emiten. Una cuenta "
        "orgánica sigue a alguien; un nodo de publicación no sigue a nadie.", 9.5)
    BUL("Hay un nodo puente. Sol Villegas es una página —no un perfil personal— creada el 17 de agosto de "
        "2026, cinco semanas antes que la página atacante, y es el único seguidor que aparece a la vez en El Blog "
        "del Capo y en La Molienda. La infraestructura existe antes que el ataque.", 9.5)
    BUL("El sufijo «2.0» en «Dxandi 2.0» y la grafía anómala «Abigall» (con doble L) en un nombre de "
        "seguidora son las marcas típicas de cuentas rehechas o duplicadas.", 9.5)
    BUL("El patrón de seguimiento converge. Rosaura Ramírez sigue, en una sola pantalla, a la página del "
        "expediente, a la que emula su comportamiento y a Gaby Delgado por partida doble: «Soy Gaby Delgado» y la "
        "cuenta verificada «Ana Gabriela Delgado».", 9.5)
    BUL("El ecosistema es de un solo municipio. Todo lo que sigue Rosaura Ramírez pertenece a San Juan "
        "Bautista Tuxtepec: el Gobierno Municipal 2025-2027, el DIF municipal, Las Margaritas y las dos cuentas de "
        "Gaby Delgado. No es una red de Oaxaca en general.", 9.5)

    H1("7. Convergencia política: los dos polos")
    P("Toda la red —páginas, seguidores y comentaristas— converge en el mismo municipio y en las mismas dos "
      "figuras, ambas de San Juan Bautista Tuxtepec:")
    TABLE(["Polo", "Dato en el expediente"],
          [["Gaby Delgado", "Aparece por partida doble en los seguidos de la red: «Soy Gaby Delgado» y la cuenta verificada «Ana Gabriela Delgado»"],
           ["Fernando Huerta Cerecedo", "Figura entre los seguidos de la red, junto a las páginas institucionales de Tuxtepec"]],
          [48, 128])
    P("Y en el extremo opuesto, el blanco declarado del ataque: Eduardo «Lalo» Ximénez de Sandoval, "
      "presentado por las piezas como aspirante a la presidencia municipal de Tuxtepec, con Emilio Montero "
      "como acompañante en los señalamientos.")
    P("El mapa queda así: el ataque no es genérico ni es de Oaxaca de Juárez, donde la cuenta declara vivir. Es "
      "un ataque de Tuxtepec, contra un aspirante de Tuxtepec, y la red que lo sostiene sigue a los dos polos "
      "políticos de Tuxtepec.")

    H1("Metodología y fuentes")
    for t in ["Lectura de las capturas del expediente y OCR con verificación visual a resolución completa de "
              "cada nombre, código postal e identificador — el OCR altera dígitos finales y cambia grafías.",
              "Barrido de identificadores (RFC, CURP, NSS) sobre las 68 bases del corpus local, con conteo por "
              "base y control de bases gemelas para no sumar dos veces el mismo corpus.",
              "Validación fiscal y de seguridad social ante el proveedor del proyecto: RFC completo ante el SAT, "
              "NSS, unidad médica y AFORE.",
              "Extracción del reel y de sus comentarios con los actores oficiales de Apify; consulta de la "
              "biblioteca de anuncios de Meta por los tres objetos de la red, en los dos estados.",
              "Geocodificación inversa de la coordenada compartida contra puntos de referencia medidos.",
              "Atribución de red: los vínculos se reportan como identificados cuando constan en una captura o en "
              "una respuesta de plataforma, y como hipótesis cuando sólo se sostienen por convergencia."]:
        BUL(t, 9.5)

    H1("Nota de uso")
    H2("Alcance y limitaciones")
    P("Documento de análisis de una red de páginas y de su operación de desprestigio digital. No debe emplearse "
      "para localizar, contactar o exponer a las personas mencionadas fuera de su actividad pública.")
    BUL("El nombre «Iliana Herrera» se trata como alias: ninguna de las dos candidatas queda establecida como "
        "operadora de la cuenta. Los datos personales que figuran en el expediente pertenecen a las candidatas, "
        "no a la cuenta.", 9.5)
    BUL("La convergencia política indica a quién beneficia el ataque; no acredita autoría ni financiamiento.", 9.5)
    BUL("Las direcciones IP son líneas residenciales dinámicas: acreditan área de conmutación, no domicilio. La "
        "coordenada compartida es el centro de la ciudad.", 9.5)
    BUL("Las métricas del reel son las que devolvieron las plataformas en la fecha del análisis y cambian con el "
        "tiempo.", 9.5)

    p.output(PDF); print("PDF ->", PDF)

# ---------------- DOCX ----------------
def build_docx():
    d = Document()
    _cp = d.core_properties
    _cp.title = "Expediente"; _cp.author = ""; _cp.last_modified_by = ""
    _cp.comments = ""; _cp.category = ""; _cp.subject = ""; _cp.keywords = ""; st = d.styles["Normal"]; st.font.name = "Liberation Sans"; st.font.size = Pt(10.5)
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

    h1("1. Hallazgo: los responsables del atentado digital")
    para("El ataque contra Eduardo «Lalo» Ximénez de Sandoval no es una página suelta ni un arrebato: es una red "
         "montada con antelación, operada desde un perfil sin identidad verificable y orientada en una sola "
         "dirección política — San Juan Bautista Tuxtepec, a favor de Gaby Delgado y de Fernando Huerta Cerecedo. "
         "Lo que sigue es el reparto de responsabilidades que sostienen los datos, con el grado de sustento de cada "
         "línea a la vista.")
    tabla(["Quién", "Papel en el atentado", "Nivel de sustento"], [
        ["Perfil responsable 61594823667553", "Único nodo que publica: materializa todo el contenido del ataque", "Evidencia directa"],
        ["«Iliana Herrera» — alias", "Administra y es propietaria de las tres páginas; sin identidad real establecida", "Evidencia indirecta"],
        ["Sol Villegas — página creada el 17-ago-2026", "Puente entre las páginas de la red; existe cinco semanas antes del ataque", "Evidencia estructural"],
        ["Cuentos de la Cuarta", "Emula el comportamiento de la cabecera", "Evidencia estructural"],
        ["69 autores · 1,385 reacciones · 293 compartidos, sin pauta", "Capa de amplificación ejecutada a mano", "Evidencia de comportamiento"],
        ["Gaby Delgado (Ana Gabriela Delgado) y Fernando Huerta Cerecedo", "Dirección política a la que converge toda la red, en el municipio del atacado", "Hipótesis de autoría intelectual"],
    ], [4.4, 8.8, 4.4])
    para("La lectura de conjunto: hay una operación, hay quien la ejecuta y hay una dirección que la explica. Los "
         "dos primeros renglones son la maquinaria; los dos siguientes, la infraestructura que la sostiene; el "
         "quinto, la mano que amplifica; el último, la dirección a la que todo apunta.")
    h2("a) El nodo de publicación — evidencia directa")
    para("El contenido se materializa desde el perfil responsable 61594823667553, creado el 24 de septiembre de "
         "2026 y con 15 días de antigüedad al momento del análisis. Es la única entidad que publica: las tres "
         "páginas de la red sirven de fachada, y las variantes de marca existen para repetir el nombre. Quien "
         "controla ese perfil controla el ataque.")
    h2("b) El alias administrativo — evidencia indirecta")
    para("Sobre el perfil responsable se sitúa la cuenta «Iliana Herrera», Page Owner de las tres páginas, sin "
         "identidad real establecida. El alias administra, pero no firma: no hay un dato de contacto verificable "
         "atribuible a una persona física. El detalle del descarte está en la sección 3.")
    h2("c) La infraestructura previa — evidencia estructural")
    para("Sol Villegas existe como página desde el 17 de agosto de 2026 y enlaza las dos páginas del expediente; "
         "Cuentos de la Cuarta replica el comportamiento de la cabecera. Son activos que existían antes del ataque "
         "y que no se explican como reacción a una noticia: la estructura se montó y después se lanzó.")
    h2("d) La capa de amplificación — evidencia de comportamiento")
    para("1,385 reacciones, 293 compartidos y 77 comentarios sin pauta publicitaria, sobre una página que no sigue "
         "a nadie y con cinco semanas de vida. La amplificación es manual. Los 69 autores de los comentarios "
         "constituyen la capa visible de esa operación, aunque ninguno de ellos aparece entre los seguidores "
         "capturados: son dos anillos distintos de la misma estructura.")
    h2("e) LOS ORQUESTADORES — la dirección política")
    para("Los orquestadores no se identifican por un nombre en un registro, sino por la dirección en la que toda "
         "la maquinaria empuja. La red entera —las tres páginas, los seguidores capturados, los 69 comentaristas— "
         "sigue a Gaby Delgado y a Fernando Huerta Cerecedo; y el ataque se dirige contra Lalo Ximénez de Sandoval, "
         "en el mismo municipio y por la misma Presidencia Municipal de San Juan Bautista Tuxtepec.")
    para("Es el indicio más fuerte del expediente: no hay una sola pieza de la red que no apunte en esa dirección. "
         "Gaby Delgado aparece por partida doble entre los seguidos —«Soy Gaby Delgado» y la cuenta verificada «Ana "
         "Gabriela Delgado», ambas de San Juan Bautista Tuxtepec— y Fernando Huerta Cerecedo figura en la misma "
         "lista, junto a las páginas institucionales del municipio. La coincidencia entre a quién sirve la red y a "
         "quién golpea no es una lectura de contexto: está en las capturas.")
    para("El límite, dicho sin adornos: la convergencia acredita a quién beneficia el ataque y quién está en el "
         "extremo receptor de la operación; no acredita quién la pagó ni quién la ordenó. Sin pauta publicitaria no "
         "hay rastro de facturación, y sin los registros de administración del perfil no hay una firma. Por eso "
         "esta línea se sostiene como hipótesis de autoría intelectual y no como hecho probado.")
    h2("Qué cerraría el caso")
    bul("El correo o el teléfono con que se registró el perfil 61594823667553, o su registro de inicio de sesión: "
        "es el paso de la dirección política a la persona que ordena.")
    bul("La identidad de quien creó la página Sol Villegas el 17 de agosto de 2026, cinco semanas antes del "
        "ataque: es el nodo que ata la infraestructura a la operación.")
    bul("Los administradores de las páginas institucionales de Tuxtepec que la red sigue: permitiría confirmar o "
        "descartar un vínculo orgánico con la administración municipal.")

    h1("2. Punto de partida: la cuenta «Iliana Herrera»")
    para("El expediente arranca en un perfil, no en una persona. La cuenta que administra y es propietaria de las "
         "tres páginas de la red se presenta como «llana Herrera». Todo lo que sigue —las páginas, los seguidores, "
         "los comentarios, la línea editorial— cuelga de ese identificador.")
    tabla(["Campo", "Valor"], [
        ["Nombre mostrado en la cuenta", "«llana Herrera»"],
        ["ID del perfil", "61593443505482"],
        ["Rol", "Page Owner y Admin de las tres páginas · Age of Facebook 45"],
        ["Domicilio declarado por la plataforma", "Oaxaca de Juárez, Oaxaca · CP 68050"],
        ["Correos", "«correos redactados» — sin dirección visible en la ficha"],
        ["Páginas que administra", "El Blog del Capo · La Molienda · El blog del Capo (variante)"],
        ["Ventana de actividad registrada", "24-sep-2026 a 10-oct-2026 · 7 entradas con IP y código postal"],
    ], [5.5, 12.0], head=False)
    para("Las siete entradas de actividad del expediente —cada una con su dirección IP y el código postal desde el "
         "que se registró la publicación— comparten una sola coordenada, 17.0606, -96.7254, que la geocodificación "
         "inversa sitúa en el Zócalo de Oaxaca. Es el centro geográfico de la ciudad, no una finca: aporta "
         "precisión de municipio y ninguna de dirección. Los códigos postales que las entradas declaran (68043 en "
         "cinco de ellas, 68044 y 68050 en las restantes) pertenecen al dato declarado por la cuenta, no al punto.")
    tabla(["Fecha y hora (PDT)", "Dirección IP", "Operador", "CP declarado"], [
        ["10/07/2026, 22:27", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
        ["10/06/2026, 22:19", "189.150.222.122", "Uninet (Telmex/Infinitum)", "68043"],
        ["10/05/2026, 10:57", "177.238.21.119", "Cablemas (Izzi)", "68044"],
        ["10/02/2026, 08:17", "189.129.69.52", "Uninet (Telmex/Infinitum)", "68043"],
        ["09/29/2026, 06:18", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
        ["09/24/2026, 15:26", "177.238.18.253", "Cablemas (Izzi)", "68050"],
        ["09/24/2026, 11:51", "189.150.221.79", "Uninet (Telmex/Infinitum)", "68043"],
    ], [4.4, 4.0, 4.6, 4.5])

    h1("3. La identidad real de la cuenta: por qué se asume alias o nombre falso")
    para("Se buscó a la persona detrás del perfil por nombre, en el padrón electoral, en las bases de telefonía, en "
         "el registro federal de contribuyentes, en el IMSS y en el patrimonio a nombre de cada candidata. El "
         "resultado es concluyente en un solo sentido: no hay ninguna coincidencia certera que ate la cuenta a una "
         "persona identificada. Por eso el nombre mostrado se trata como alias, y la identidad de quien opera "
         "queda sin atribuir.")
    para("Dos personas reales compiten por corresponder al perfil, y cada una coincide en un elemento distinto:")
    tabla(["Elemento", "Janeth Iliana Herrera Flores", "Liliana Herrera Martínez", "Veredicto"], [
        ["Nombre", "Contiene «Iliana Herrera»: 2 de sus 4 componentes", "Sólo comparte el apellido Herrera", "Parcial en ambas"],
        ["Municipio", "Oaxaca de Juárez (padrón y telefonía)", "Oaxaca de Juárez", "Ambas"],
        ["CP declarado 68050", "Vive en 68120 (Trinidad de las Huertas)", "Vive en 68050 (Reforma, Almendros 721)", "Sólo Liliana"],
        ["Padrón electoral", "Sí · CURP HEFJ670314MOCRLN01", "No localizada", "Sólo Janeth"],
        ["RFC ante el SAT", "HEFJ670314MA0 · válido", "HEML890402 · sólo en telefonía", "Ambas"],
        ["Seguridad social", "IMSS · NSS 78876721578 · UMF 65 Santa Lucía del Camino · AFORE INVERCAP", "Sin registro", "Sólo Janeth"],
        ["Huella financiera", "Cero registros bancarios; sólo el volcado telefónico", "Cero banca, cero ATT, cero COVID", "Ninguna"],
    ], [3.4, 5.6, 4.6, 3.8], head=False)
    para("Cómo se lee: una coincide por nombre y es la única con identidad plena; la otra coincide por código "
         "postal, que es justamente el dato que la plataforma declara. Una diferencia de código postal se explica "
         "con facilidad —una dirección anterior, la casa de un familiar—, pero eso no convierte ninguna de las dos "
         "en la operadora de la cuenta. Y la asimetría inversa tampoco cierra: el parecido de nombre es de dos "
         "componentes sobre cuatro, y falta «Janeth» y «Flores».")
    para("La cuenta, además, declara vivir en el CP 68050 mientras la candidata que coincide por nombre vive en el "
         "68120. Ninguno de los tres datos de contacto que el perfil expone —correo, teléfono, dirección— "
         "pertenece a ninguna de las dos de forma verificable. El correo «iliana_flores67@hotmail.com» que aparece "
         "en el registro de AFORE pertenece a la candidata, no a la cuenta: es el dato de una persona real, no la "
         "prueba de que esa persona opere el perfil.")
    h2("Conclusión de la sección")
    para("El nombre «Iliana Herrera» se asume como alias o nombre falso. La identidad real de quien administra las "
         "páginas no queda establecida por el nombre, el domicilio ni los contactos. Se establece —si acaso— por el "
         "comportamiento de la red, que es lo que documentan las secciones siguientes. Todo dato de persona física "
         "que aparezca en este expediente se refiere a una candidata, nunca a la operadora confirmada.")

    h1("4. La página atacante y su línea editorial")
    tabla(["Campo", "Valor"], [
        ["Nombre", "El Blog del Capo"],
        ["ID de página", "1381316491723323"],
        ["Tipo", "EntProfileDelegatePage (perfil operado como página)"],
        ["Creada", "24/09/2026 09:24 · renombrada el 25/09/2026 a las ~15 h"],
        ["Seguidores / seguidos", "769 seguidores · 0 seguidos (medición del 10-oct-2026)"],
        ["Categoría declarada", "Medios de comunicación"],
        ["Perfil responsable", "61594823667553 · Age of Facebook 15 días"],
        ["Zero Trust Home", "México (MX) · CP predicho 68043"],
        ["Strike History", "0 / 0 / 0 / 0 — sin sanciones"],
    ], [5.5, 12.0], head=False)
    para("La página no informa: ataca. En diecisiete días publicó diez piezas, todas contra el mismo blanco. «El "
         "Blog del Capo» no es un medio de comunicación, como declara su categoría: es un nodo de publicación "
         "política con una sola línea.")
    tabla(["Fecha", "Titular o arranque de la pieza", "Formato"], [
        ["10/10", "¡PACTO DE TERROR Y CAFÉ! ¡LALO JIMÉNEZ Y EMILIO MONTERO EXPORTAN LA VIOLENCIA DEL ISTMO A TUXTEPEC!", "Reel"],
        ["10/08", "Mientras Lalo Ximénez sueña con ser presidente municipal de Tuxtepec y juega con el futuro de todos…", "Reel"],
        ["10/07", "¡EL «FINO» PROTEGIDO DE LA CUARTA TRANSFORMACIÓN! …anda Eduardo X…", "Reel"],
        ["10/05", "El pésame ya salió. La seguridad, no. Jara posteó el sentimiento. Lalo se quedó en la silla.", "Post"],
        ["10/02", "¡EL NEGOCIO DEL SIGLO… A COSTILLA DE LA SEGURIDAD! …el mill…", "Post"],
        ["09/29", "¿De qué platican los intocables? Mientras a algunos se les cae el teatrito…", "Post"],
        ["09/24", "¿Creyeron que se iban a librar tan fácil? El eterno suspirante de la Cuenca vuelve a la carga…", "Reel"],
    ], [2.0, 11.8, 2.4])
    para("El blanco es uno solo y está nombrado: Eduardo «Lalo» Ximénez de Sandoval, señalado como aspirante a la "
         "presidencia municipal de San Juan Bautista Tuxtepec, y Emilio Montero, ex titular de la AEPO, que "
         "aparece en las piezas como su acompañante. Dos piezas más de la misma página, sin texto recuperable, se "
         "publicaron el mismo día de su creación.")
    para("Nota de verificación: el apellido del blanco aparece como «Ximénez» en unas piezas y como «Jiménez» en el "
         "reel más reciente. Se conserva cada grafía tal como está publicada; ambas señalan al mismo perfil público.")

    h1("5. El reel del 10 de octubre: alcance sin pauta")
    para("La pieza más reciente es un video de diez segundos. Se extrajo con los actores oficiales de Apify —el "
         "scraper de reels devolvió «empty or private data», y fue el scraper de posts el que abrió el contenido— "
         "y sus métricas son las siguientes:")
    tabla(["Métrica", "Valor"], [
        ["Likes y reacciones", "1,385"],
        ["Comentarios", "77"],
        ["Compartidos", "293"],
        ["Duración", "10 s"],
        ["Privacidad", "Pública"],
        ["Anuncios asociados", "Ninguno — Facebook marca el post con should_display_ad_info: false"],
    ], [6.2, 10.0], head=False)
    para("Ese texto es el del reel, íntegro:")
    para("«¡PACTO DE TERROR Y CAFÉ! ¡LALO JIMÉNEZ Y EMILIO MONTERO EXPORTAN LA VIOLENCIA DEL ISTMO A TUXTEPEC! "
         "¡Alianzas oscuras al descubierto! El oficial mayor de la Secretaría de Seguridad Pública, Lalo Jiménez, y "
         "el ex titular de la AEPO, Emilio Montero, fueron capturados muy sonrientes tejiendo redes con la escuela "
         "de Juchitán y el grupo de Los Cromos. ¡A por Tuxtepec! El plan del «oficial» es claro y cínico: llevar "
         "toda la inseguridad, los nexos con el crimen organizado y la violencia del Istmo directamente a gobernar "
         "San Juan Bautista Tuxtepec. ¡El pueblo no tolerará que utilicen la estructura oficial para sembrar terror "
         "y chapulinear al poder!»")
    para("Se consultó la biblioteca de anuncios de Meta por los tres objetos de la red —la página, el perfil "
         "responsable y La Molienda— en los dos estados posibles, activos e inactivos. Seis consultas, cero "
         "anuncios, todas con la consulta marcada como completa y el sistema sin incidencias:")
    tabla(["Objeto consultado", "ID", "Anuncios activos", "Anuncios inactivos"], [
        ["El Blog del Capo (página)", "1381316491723323", "0", "0"],
        ["Perfil responsable", "61594823667553", "0", "0"],
        ["La Molienda", "1325966947268771", "0", "0"],
    ], [6.2, 4.0, 3.7, 3.7])
    para("La consecuencia es la más útil de esta sección: 1,385 reacciones y 293 compartidos sin un solo peso de "
         "pauta publicitaria. En una página creada el 24 de septiembre y que no sigue a nadie, ese alcance no "
         "proviene de una audiencia: proviene de amplificación ejecutada a mano. La ausencia de anuncios no es un "
         "hueco en la investigación, es un hallazgo.")
    h2("Los comentarios")
    para("Los 77 comentarios provienen de 69 autores distintos: casi nadie comenta dos veces, y entre todos suman "
         "apenas 74 «me gusta». De las 77 voces, tres dicen más que el resto:")
    tabla(["Autor", "Likes", "Comentario"], [
        ["Jose Luis Jimenez Luis", "13", "«Ahhh que tiempos aquellos cuando te gustaban cafés caros y ahora ni el café familiar puedes…»"],
        ["Adán Reyes Hernández", "12", "«Deben regular la Inteligencia Artificial o Facebook debe prohibir este tipo de publicación»"],
        ["Jesus Felipe", "8", "«No sé burlen Lalo el amigo de los tux Oaxaca ánimo Lalo tux y dios contigo»"],
        ["Keneth Miguel Sanchez Zurita", "3", "«Dicen que el miedo no anda en burro. Ya se dieron cuenta que Lalo es el puntero…»"],
        ["Luis Terán", "2", "«pinche guerra sucia !»"],
    ], [5.0, 1.8, 9.4])
    para("Los dos comentarios más votados no discuten el contenido: uno se burla del blanco en lo personal y el "
         "otro acusa a la publicación de ser generada. Y entre los mejor votados hay dos que la defienden a él. Es "
         "decir, el público no está comprando el marco de la página; está reaccionando contra ella, a favor del "
         "atacado o señalándola como campaña sucia.")
    para("Dato operativo: ninguno de los ocho seguidores capturados aparece comentando este reel. Seguidores y "
         "comentaristas son dos poblaciones distintas y no deben tratarse como una sola red.")

    h1("6. La red descubierta")
    para("Alrededor de la página atacante hay un conjunto de cuentas que no publican: sostienen. Su forma se repite "
         "y es lo que permite describirla como red y no como coincidencia.")
    tabla(["Cuenta", "Tipo", "Papel"], [
        ["El Blog del Capo", "Página · 769 seguidores · 0 seguidos", "Nodo atacante. Cabecera del expediente"],
        ["La Molienda", "Página · 3 seguidores · 0 seguidos", "Página hermana, del mismo dueño"],
        ["El blog del Capo (variante)", "Página", "Duplicado de marca con ID distinto"],
        ["Cuentos de la Cuarta", "Página", "Emula el comportamiento de la cabecera"],
        ["Sol Villegas", "Página · «Blog personal» · 1 seguidor", "Puente: único seguidor común a las dos páginas del expediente. Creada el 17-ago-2026, cinco semanas antes que la atacante"],
        ["Rosaura Ramírez", "Cuenta", "Sigue a la cabecera, a la que emula y a Gaby Delgado, siempre"],
        ["Dxandi 2.0 · Vicky de la Parra · Isabel Medina · Alejandra Álvarez del Castillo · Abigall Gutiérrez · Relleno de puerco doña Camí", "Cuentas", "Seguidores visibles de la página atacante"],
        ["69 autores", "Cuentas", "Capa de comentarios: 77 comentarios sobre el reel del 10 de octubre"],
    ], [5.2, 4.0, 8.4])
    pi = d.add_paragraph(); pi.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pi.add_run().add_picture(DIAG, width=Cm(16.5))
    lgd = d.add_paragraph(); lgd.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = lgd.add_run("Dorado: alias operador · Rojo: página atacante y dirección del ataque · Gris: páginas de la "
                     "red (Sol Villegas es el puente) · Azul: capa de amplificación · Verde: polos políticos a los "
                     "que converge")
    rr.font.size = Pt(8.5); rr.italic = True; rr.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)

    para("Los rasgos que la identifican como red:")
    bul("Las dos páginas del expediente tienen 0 seguidos. No consumen contenido: sólo emiten. Una cuenta orgánica "
        "sigue a alguien; un nodo de publicación no sigue a nadie.")
    bul("Hay un nodo puente. Sol Villegas es una página —no un perfil personal— creada el 17 de agosto de 2026, "
        "cinco semanas antes que la página atacante, y es el único seguidor que aparece a la vez en El Blog del "
        "Capo y en La Molienda. La infraestructura existe antes que el ataque.")
    bul("El sufijo «2.0» en «Dxandi 2.0» y la grafía anómala «Abigall» (con doble L) en un nombre de seguidora son "
        "las marcas típicas de cuentas rehechas o duplicadas.")
    bul("El patrón de seguimiento converge. Rosaura Ramírez sigue, en una sola pantalla, a la página del "
        "expediente, a la que emula su comportamiento y a Gaby Delgado por partida doble: «Soy Gaby Delgado» y la "
        "cuenta verificada «Ana Gabriela Delgado».")
    bul("El ecosistema es de un solo municipio. Todo lo que sigue Rosaura Ramírez pertenece a San Juan Bautista "
        "Tuxtepec: el Gobierno Municipal 2025-2027, el DIF municipal, Las Margaritas y las dos cuentas de Gaby "
        "Delgado. No es una red de Oaxaca en general.")

    h1("7. Convergencia política: los dos polos")
    para("Toda la red —páginas, seguidores y comentaristas— converge en el mismo municipio y en las mismas dos "
         "figuras, ambas de San Juan Bautista Tuxtepec:")
    tabla(["Polo", "Dato en el expediente"], [
        ["Gaby Delgado", "Aparece por partida doble en los seguidos de la red: «Soy Gaby Delgado» y la cuenta verificada «Ana Gabriela Delgado»"],
        ["Fernando Huerta Cerecedo", "Figura entre los seguidos de la red, junto a las páginas institucionales de Tuxtepec"],
    ], [4.8, 12.8])
    para("Y en el extremo opuesto, el blanco declarado del ataque: Eduardo «Lalo» Ximénez de Sandoval, presentado "
         "por las piezas como aspirante a la presidencia municipal de Tuxtepec, con Emilio Montero como "
         "acompañante en los señalamientos.")
    para("El mapa queda así: el ataque no es genérico ni es de Oaxaca de Juárez, donde la cuenta declara vivir. Es "
         "un ataque de Tuxtepec, contra un aspirante de Tuxtepec, y la red que lo sostiene sigue a los dos polos "
         "políticos de Tuxtepec.")

    h1("Metodología y fuentes")
    for t in ["Lectura de las capturas del expediente y OCR con verificación visual a resolución completa de cada "
              "nombre, código postal e identificador — el OCR altera dígitos finales y cambia grafías.",
              "Barrido de identificadores (RFC, CURP, NSS) sobre las 68 bases del corpus local, con conteo por base "
              "y control de bases gemelas para no sumar dos veces el mismo corpus.",
              "Validación fiscal y de seguridad social ante el proveedor del proyecto: RFC completo ante el SAT, "
              "NSS, unidad médica y AFORE.",
              "Extracción del reel y de sus comentarios con los actores oficiales de Apify; consulta de la "
              "biblioteca de anuncios de Meta por los tres objetos de la red, en los dos estados.",
              "Geocodificación inversa de la coordenada compartida contra puntos de referencia medidos.",
              "Atribución de red: los vínculos se reportan como identificados cuando constan en una captura o en "
              "una respuesta de plataforma, y como hipótesis cuando sólo se sostienen por convergencia."]:
        bul(t)

    h1("Nota de uso")
    h2("Alcance y limitaciones")
    para("Documento de análisis de una red de páginas y de su operación de desprestigio digital. No debe emplearse "
         "para localizar, contactar o exponer a las personas mencionadas fuera de su actividad pública.")
    bul("El nombre «Iliana Herrera» se trata como alias: ninguna de las dos candidatas queda establecida como "
        "operadora de la cuenta. Los datos personales que figuran en el expediente pertenecen a las candidatas, no "
        "a la cuenta.")
    bul("La convergencia política indica a quién beneficia el ataque; no acredita autoría ni financiamiento.")
    bul("Las direcciones IP son líneas residenciales dinámicas: acreditan área de conmutación, no domicilio. La "
        "coordenada compartida es el centro de la ciudad.")
    bul("Las métricas del reel son las que devolvieron las plataformas en la fecha del análisis y cambian con el "
        "tiempo.")

    d.save(DOCX); print("DOCX ->", DOCX)

if __name__ == "__main__":
    portada()
    build_pdf()
    build_docx()
