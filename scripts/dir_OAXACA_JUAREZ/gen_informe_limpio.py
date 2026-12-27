#!/usr/bin/env python3
"""
gen_informe_limpio.py — Informe REDUCIDO a lo relevante del caso.
Quita: censo del municipio (21 fuentes, 228,801 personas, colonias, CP), minucias de OCR.
Conserva: el objeto (coordenada), las IPs, las entidades del caso, notas y entregables.
Genera PDF + DOCX con el mismo nombre base del informe.
"""
import json, os
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
REP  = os.path.abspath(os.path.join(HERE, "..", "..", "reportes"))
BASE = "OAXACA_DE_JUAREZ_17.0606_-96.7254_mapeo"
PDF, DOCX = os.path.join(REP, BASE + ".pdf"), os.path.join(REP, BASE + ".docx")

f4  = json.load(open(os.path.join(HERE, "f4_resumen.json")))
f5  = json.load(open(os.path.join(HERE, "f5_ip.json")))
f6b = json.load(open(os.path.join(HERE, "f6b_entidades_oaxaca.json")))
f6c = json.load(open(os.path.join(HERE, "f6c_huella.json")))

def f(n): return f"{n:,}"

# ---- datos relevantes ----
GEO_DIR = "Zócalo / Portal de Palacio, Centro Histórico de Oaxaca, CP 68000, Oaxaca de Juárez, Oaxaca, México"
GEO_TAB = [("Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"),
           ("Portal de Palacio", "49.4 m", "17.06016, -96.72543"),
           ("Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"),
           ("Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508")]
def isp(r):
    return {"AS8151": "AS8151 Uninet (Telmex)", "AS28509": "AS28509 Cablemas (Izzi)"}.get(r["asn"], r["asn"])
def rdns(r):
    return r["rdns"].replace(".prod-infinitum.com.mx", "\n· prod-infinitum.com.mx") if "infinitum" in r["rdns"] else "—"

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

# =========================== PDF ===========================
class Doc(FPDF):
    def header(self):
        if self.page_no() == 1: return
        self.set_font("D", "", 7); self.set_text_color(120)
        self.set_xy(14, 8); self.cell(0, 4, "Oaxaca de Juárez (17.0606, -96.7254) — informe del caso", 0)
        self.set_xy(14, 8); self.cell(self.epw, 4, f"pág. {self.page_no()}", 0, align="R")
        self.set_text_color(0); self.set_y(16)
    def footer(self):
        self.set_y(-12); self.set_font("D", "", 7); self.set_text_color(130)
        self.cell(0, 5, "Proyecto KYC/OSINT — documento de trabajo interno", align="C")

p = Doc(orientation="P", unit="mm", format="A4")
p.set_margins(14, 16, 14); p.set_auto_page_break(True, margin=16)
p.add_font("D", "", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
p.add_font("D", "B", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
EPW = p.epw; BOT = lambda: p.h - 18

def H1(t):
    p.ln(3); p.set_font("D","B",14); p.set_text_color(30,60,120)
    p.multi_cell(EPW, 7, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.set_text_color(0); p.ln(1)
def H2(t):
    p.ln(2); p.set_font("D","B",10); p.set_text_color(45,45,45)
    p.multi_cell(EPW, 5.5, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.set_text_color(0); p.ln(0.5)
def PARA(t, sz=9):
    p.set_font("D","",sz); p.multi_cell(EPW, 4.6, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L"); p.ln(1)
def BUL(t, sz=9):
    p.set_font("D","",sz); p.multi_cell(EPW, 4.6, "•  " + t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L"); p.ln(0.8)
def KV(k, v, sz=9):
    lw, vw, lh = 46.0, EPW-46.0, 4.6
    p.set_font("D","B",sz); h1 = len(p.multi_cell(lw-2, lh, str(k), dry_run=True, output="LINES"))
    p.set_font("D","",sz);   h2 = len(p.multi_cell(vw-2, lh, str(v), dry_run=True, output="LINES"))
    h = lh*max(h1,h2) + 1.6
    if p.get_y()+h > BOT(): p.add_page()
    y0 = p.get_y(); x0 = p.l_margin
    p.set_xy(x0, y0); p.set_font("D","B",sz); p.multi_cell(lw-2, lh, str(k), new_x=XPos.RIGHT, new_y=YPos.TOP)
    p.set_xy(x0+lw, y0); p.set_font("D","",sz); p.multi_cell(vw-2, lh, str(v), new_x=XPos.RIGHT, new_y=YPos.TOP)
    p.set_xy(x0, y0+h)
def TABLA(headers, rows, widths, sz=8):
    s = EPW/sum(widths); widths = [w*s for w in widths]
    lh, pad = 3.9, 1.5
    def head():
        p.set_font("D","B",sz)
        hl = max(len(p.multi_cell(w-2, lh, str(h), dry_run=True, output="LINES")) for h,w in zip(headers,widths))
        hh = lh*hl + pad; y0 = p.get_y()
        p.set_fill_color(30,60,120); p.rect(p.l_margin, y0, EPW, hh, "F")
        x = p.l_margin
        for h, w in zip(headers, widths):
            p.set_xy(x, y0+pad/2); p.set_text_color(255)
            p.multi_cell(w-2, lh, str(h), new_x=XPos.RIGHT, new_y=YPos.TOP); x += w
        p.set_text_color(0); p.set_xy(p.l_margin, y0+hh)
    if p.get_y()+12 > BOT(): p.add_page()
    head(); p.set_font("D","",sz)
    for i, r in enumerate(rows):
        lines = [len(p.multi_cell(w-2, lh, str(c), dry_run=True, output="LINES")) for c, w in zip(r, widths)]
        rh = lh*max(lines) + pad
        if p.get_y()+rh > BOT(): p.add_page(); head(); p.set_font("D","",sz)
        y0 = p.get_y(); x = p.l_margin
        if i % 2: p.set_fill_color(238,242,250); p.rect(p.l_margin, y0, EPW, rh, "F")
        for c, w in zip(r, widths):
            p.set_xy(x, y0+pad/2); p.multi_cell(w-2, lh, str(c), new_x=XPos.RIGHT, new_y=YPos.TOP); x += w
        p.set_xy(p.l_margin, y0+rh)
    p.ln(2)

p.add_page()
p.set_font("D","B",19); p.set_text_color(30,60,120)
p.multi_cell(EPW, 9, "Oaxaca de Juárez\nCoordenada 17.0606, -96.7254", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
p.set_text_color(0); p.ln(2); p.set_font("D","",10)
p.multi_cell(EPW, 5, "Informe del caso: la coordenada del dossier, las direcciones IP asociadas y las entidades "
                     "identificadas en el corpus. Documento independiente del expediente HECN020726KU3.",
           new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="L")

H1("1. El objeto: qué es esa coordenada")
PARA("La coordenada 17.0606, -96.7254 no identifica una finca ni una calle: es el centro geográfico de "
     "Oaxaca de Juárez. La geocodificación inversa la sitúa en " + GEO_DIR + ", y las distancias a los puntos "
     "de referencia lo confirman:")
TABLA(["Punto de referencia", "Distancia", "Coordenada"], [[a,b,c] for a,b,c in GEO_TAB], [2.6, 1.0, 1.6])
KV("Domicilio del punto", "Zócalo, Centro Histórico, CP 68000")
KV("Precisión de dirección", "Ninguna: es un centroide de ciudad")
PARA("Consecuencia: la “Predicted Location” del dossier acredita “Oaxaca de Juárez”, nada más. El CP que la "
     "herramienta muestra junto a esa coordenada (68050 en la ficha de persona, 68043 en la página) proviene del "
     "dato declarado en la cuenta, no del punto: tratarla como dirección sería un error de atribución.")

H1("2. Las direcciones IP del dossier")
PARA("El historial del dossier son 7 entradas que corresponden a 5 direcciones IP únicas, todas con residencia "
     "en Oaxaca de Juárez. Se resolvieron con dos proveedores de geolocalización, el registro RDAP del bloque y "
     "el DNS inverso:")
TABLA(["IP", "ASN / ISP", "Ciudad / CP", "DNS inverso", "Última conexión"],
      [[r["ip"], isp(r), r["ciudad_api"] + " / " + r["cp_api"], rdns(r), r["fechas"].split(";")[0].strip()]
       for r in f5], [1.55, 1.7, 1.6, 2.6, 1.6])
H2("Hallazgos")
for t in [
 "Las cinco son líneas RESIDENCIALES mexicanas; ninguna aparece marcada como proxy, VPN, hosting o móvil.",
 "Tres son DSL DINÁMICA de Telmex/Infinitum — lo prueba su DNS inverso "
 "(dsl-…-dynamic.prod-infinitum.com.mx). Una IP dinámica rota dentro del pool de su central: no puede fijarse "
 "a un domicilio, sólo al área de conmutación.",
 "Las otras dos pertenecen a Cablemas/Izzi, bloque 177.238.0.0/19 (titular registrado ante LACNIC).",
 "Para 189.129.69.52 los dos proveedores discrepan: ip-api dice Oaxaca de Juárez (CP 68000) y ipwho.is dice "
 "Miahuatlán de Porfirio Díaz (CP 70805), a unos 100 km. Se reportan ambas; elegir una sería inventar precisión.",
 "Dos líneas se repiten en noches consecutivas (189.150.222.122) y dos veces en septiembre (189.150.221.79).",
 "Conclusión: el historial acredita sesiones desde redes domésticas del estado de Oaxaca, alternando dos "
 "operadores en la misma ventana de fechas, pero NO permite atribuir un domicilio a ninguna IP.",
]:
    BUL(t)

H1("3. Entidades del caso en el corpus")
H2("3.1 Candidata principal — JANETH ILIANA HERRERA FLORES")
PARA("Única persona con el mismo nombre y el mismo domicilio en dos fuentes independientes, y con RFC propio "
     "en una tercera:")
TABLA(["Fuente", "Dato"], [
 ["Padrón INE", (f'{_c1["nombre"]} {_c1["paterno"]} {_c1["materno"]} · {_c1["fecnac"]} · CURP {_c1["curp"]}' if _c1 else "—")],
 ["Domicilio", (f'{_c1["calle"]} {(_c1["ext"] or "").replace(".0","")}, {_c1["colonia"]}, CP {_c1["cp"]}' if _c1 else "—")],
 ["Telefonía", f"{len(_tel)} línea(s) a su nombre · RFC HEFJ670314 · mismo domicilio"],
 ["CFE", f"{len(_cfe)} medidores a su nombre, zona OAXACA"],
], [1.5, 5.0])
if _cfe:
    H2("Medidores CFE a su nombre")
    TABLA(["Dirección", "Colonia", "Nº de servicio"],
          [[r["direccion"], r["colonia"] or "—", r["numero_servicio"]] for r in _cfe], [3.4, 2.4, 1.6])
if _tel:
    H2("Líneas telefónicas a su nombre")
    TABLA(["Teléfono", "RFC", "Domicilio declarado"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip()] for t, r in _tel.items()],
          [1.5, 1.4, 3.4])
if _contacto:
    BUL("Segundo hogar por contacto telefónico: una de sus líneas figura como contacto de "
        + (((_contacto.get("nombre1") or "") + " " + (_contacto.get("nombre2") or "")).strip().replace("\u00a5", "\u00d1"))
        + ", RFC " + (_contacto.get("rfc") or "—").strip() + ", domicilio "
        + (_contacto.get("domicilio") or "—").strip() + " (unidad FOVISSSTE/ISSSTE donde la candidata tiene "
        "otro medidor). Se reporta como contacto, no como familiar.")
H2("3.2 Candidata alterna")
if _liliana:
    BUL("LILIANA HERRERA MARTINEZ — RFC " + (_liliana.get("rfc") or "—").strip() + ", "
        + (_liliana.get("domicilio") or "—").strip() + ", " + (_liliana.get("colonia") or "—").strip()
        + ": vive en la colonia del CP que el dossier asigna a la ficha de persona. Alterna, porque "
        "'Herrera' + 'Reforma' no son identificadores únicos.")
H2("3.3 Coincidencias descartadas")
for t in [
 "ILIANA IRAIS HERRERA MENDEZ (1996) — CP 68345: fuera del municipio (región de Tuxtepec).",
 "ILIANA DE JESUS HERRERA SANCHEZ (1971) — nacida en Oaxaca, con domicilio en CP 24050 (Campeche).",
 "ILIANA HERRERA ARELLANO (1973) — base clínica COVID, CP 69900 (Acatlán, Mixteca). Fuera del municipio.",
 "Uzeir Rustamoff NO aparece en el corpus. Los registros con 'RUSTAM' son personas con ese nombre de pila, "
 "no el apellido del reclamante.",
]:
    BUL(t)
PARA("Aviso de identidad: la cuenta de Facebook que administra la página tiene 45 días de antigüedad, mientras "
     "que la candidata del padrón nació en 1967. La coincidencia de nombre y domicilio está verificada en dos "
     "fuentes, pero no acredita que sea la misma persona ni que opere la cuenta.")

H1("4. Notas")
for t in [
 "Los valores de las IP se verificaron leyendo el panel ampliado a resolución completa, no el texto del OCR "
 "(el OCR corrompe los octetos finales: lee .109 por .119 y .258 por .253). Ninguna otra captura del lote "
 "contiene direcciones IP.",
 "Todas las bases del corpus se abrieron en modo read_only; no se escribió en ninguna.",
 "La coincidencia geográfica no es identificación: las líneas son dinámicas y los proveedores devuelven "
 "centroides de ciudad.",
 "El RFC de la candidata principal no aparece en ninguna base bancaria consultada.",
]:
    BUL(t)

H1("5. Entregables")
TABLA(["Archivo", "Contenido"], [
 ["OAXACA_DE_JUAREZ_..._mapeo.pdf / .docx", "este informe"],
 ["..._mapeo_completo.pdf / .docx", "versión extensa: censo del municipio (612,055 registros en 21 fuentes), "
  "distribución por colonia y CP, e inventario de bases"],
 ["IP_GEOLOCALIZACION.csv", "las 5 IP con ASN, RDAP, dos geolocalizadores, DNS inverso y fechas"],
 ["OAXACA_JUAREZ_MAPA_DEL_CASO.html", "mapa interactivo del caso: 7 entidades + 3 CP + 5 IP (autocontenido, offline)"],
 ["PERSONAS_OAXACA_JUAREZ.csv · SIN_CURP_*.csv", "datos de respaldo del censo"],
], [2.4, 3.6])
p.output(PDF); print("PDF ->", PDF)

# =========================== DOCX ===========================
d = Document(); st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
sec = d.sections[0]; sec.left_margin = sec.right_margin = Cm(2); sec.top_margin = Cm(1.8); sec.bottom_margin = Cm(1.8)
sec.header.paragraphs[0].text = "Oaxaca de Juárez (17.0606, -96.7254) — informe del caso"
def h1(t):
    h = d.add_heading(t, level=1)
    for r in h.runs: r.font.color.rgb = RGBColor(0x1E,0x3C,0x78)
def h2(t): d.add_heading(t, level=2)
def para(t):
    q = d.add_paragraph(t); q.paragraph_format.space_after = Pt(6); return q
def bul(t): d.add_paragraph("•  " + t, style="List Bullet")
def tabla(headers, rows, widths_cm):
    t = d.add_table(rows=1, cols=len(headers)); t.style = "Table Grid"; t.autofit = False
    for i, htxt in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = str(htxt)
        for run in c.paragraphs[0].runs:
            run.font.bold = True; run.font.size = Pt(9); run.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        sh = OxmlElement("w:shd"); sh.set(qn("w:val"),"clear"); sh.set(qn("w:fill"),"1E3C78")
        c._tc.get_or_add_tcPr().append(sh); c.width = Cm(widths_cm[i])
    for j, r in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = str(v); cells[i].width = Cm(widths_cm[i])
            for run in cells[i].paragraphs[0].runs: run.font.size = Pt(8.5)
            if j % 2:
                sh = OxmlElement("w:shd"); sh.set(qn("w:val"),"clear"); sh.set(qn("w:fill"),"EEF2FA")
                cells[i]._tc.get_or_add_tcPr().append(sh)
    d.add_paragraph()

d.add_heading("Oaxaca de Juárez — coordenada 17.0606, -96.7254", level=0)
para("Informe del caso: la coordenada del dossier, las direcciones IP asociadas y las entidades identificadas en "
     "el corpus. Documento independiente del expediente HECN020726KU3.")

h1("1. El objeto: qué es esa coordenada")
para("La coordenada no identifica una finca ni una calle: es el centro geográfico de Oaxaca de Juárez. La "
     "geocodificación inversa la sitúa en " + GEO_DIR + ", y las distancias a los puntos de referencia lo confirman:")
tabla(["Punto de referencia","Distancia","Coordenada"], [[a,b,c] for a,b,c in GEO_TAB], [5.5,2.5,4.5])
q = d.add_paragraph(); q.paragraph_format.space_after = Pt(1)
r1 = q.add_run("Precisión de dirección: "); r1.bold = True; q.add_run("ninguna — es un centroide de ciudad.")
para("Consecuencia: la “Predicted Location” del dossier acredita “Oaxaca de Juárez”, nada más. El CP que la "
     "herramienta muestra junto a esa coordenada proviene del dato declarado en la cuenta, no del punto: "
     "tratarla como dirección sería un error de atribución.")

h1("2. Las direcciones IP del dossier")
para("El historial son 7 entradas que corresponden a 5 direcciones IP únicas, todas con residencia en Oaxaca de "
     "Juárez. Resueltas con dos proveedores de geolocalización, el RDAP del bloque y el DNS inverso:")
tabla(["IP","ASN / ISP","Ciudad / CP","DNS inverso","Última conexión"],
      [[r["ip"], isp(r), r["ciudad_api"]+" / "+r["cp_api"], rdns(r), r["fechas"].split(";")[0].strip()] for r in f5],
      [2.8,3.0,2.8,4.6,2.8])
h2("Hallazgos")
for t in ["Las cinco son líneas RESIDENCIALES mexicanas; ninguna marcada como proxy, VPN, hosting o móvil.",
 "Tres son DSL DINÁMICA de Telmex/Infinitum (lo prueba su DNS inverso): una IP dinámica no puede fijarse a un "
 "domicilio, sólo al área de conmutación.",
 "Las otras dos son Cablemas/Izzi, bloque 177.238.0.0/19 (titular registrado ante LACNIC).",
 "Para 189.129.69.52 los proveedores discrepan: Oaxaca de Juárez vs Miahuatlán de Porfirio Díaz (~100 km). "
 "Se reportan ambas.",
 "Dos líneas se repiten en noches consecutivas y dos veces en septiembre.",
 "El historial acredita sesiones desde redes domésticas del estado de Oaxaca, pero NO atribuye domicilio."]:
    bul(t)

h1("3. Entidades del caso en el corpus")
h2("3.1 Candidata principal — JANETH ILIANA HERRERA FLORES")
para("Única persona con el mismo nombre y domicilio en dos fuentes independientes, y con RFC propio en una tercera:")
tabla(["Fuente","Dato"], [
 ["Padrón INE", (f'{_c1["nombre"]} {_c1["paterno"]} {_c1["materno"]} · {_c1["fecnac"]} · CURP {_c1["curp"]}' if _c1 else "—")],
 ["Domicilio", (f'{_c1["calle"]} {(_c1["ext"] or "").replace(".0","")}, {_c1["colonia"]}, CP {_c1["cp"]}' if _c1 else "—")],
 ["Telefonía", f"{len(_tel)} línea(s) · RFC HEFJ670314 · mismo domicilio"],
 ["CFE", f"{len(_cfe)} medidores a su nombre, zona OAXACA"],
], [4.5,9.5])
if _cfe:
    h2("Medidores CFE a su nombre")
    tabla(["Dirección","Colonia","Nº de servicio"], [[r["direccion"], r["colonia"] or "—", r["numero_servicio"]] for r in _cfe], [7.0,4.5,3.0])
if _tel:
    h2("Líneas telefónicas a su nombre")
    tabla(["Teléfono","RFC","Domicilio declarado"], [[t,(r.get("rfc") or "—").strip(),(r.get("domicilio") or "—").strip()] for t,r in _tel.items()], [3.0,3.0,7.0])
if _contacto:
    bul("Segundo hogar por contacto telefónico: una de sus líneas figura como contacto de "
        + (((_contacto.get("nombre1") or "")+" "+(_contacto.get("nombre2") or "")).strip().replace("\u00a5","\u00d1"))
        + ", RFC " + (_contacto.get("rfc") or "—").strip() + ", domicilio " + (_contacto.get("domicilio") or "—").strip()
        + ". Se reporta como contacto, no como familiar.")
h2("3.2 Candidata alterna")
if _liliana:
    bul("LILIANA HERRERA MARTINEZ — RFC "+(_liliana.get("rfc") or "—").strip()+", "+(_liliana.get("domicilio") or "—").strip()
        +", "+(_liliana.get("colonia") or "—").strip()+": vive en la colonia del CP que el dossier asigna a la ficha "
        "de persona. Alterna, porque 'Herrera' + 'Reforma' no son identificadores únicos.")
h2("3.3 Coincidencias descartadas")
for t in ["ILIANA IRAIS HERRERA MENDEZ (1996) — CP 68345: fuera del municipio.",
 "ILIANA DE JESUS HERRERA SANCHEZ (1971) — domicilio en CP 24050 (Campeche).",
 "ILIANA HERRERA ARELLANO (1973) — COVID, CP 69900 (Acatlán, Mixteca). Fuera del municipio.",
 "Uzeir Rustamoff NO aparece en el corpus."]:
    bul(t)
para("Aviso de identidad: la cuenta de Facebook que administra la página tiene 45 días, y la candidata del "
     "padrón nació en 1967. La coincidencia está verificada en dos fuentes, pero no acredita que sea la misma "
     "persona ni que opere la cuenta.")

h1("4. Notas")
for t in ["Los valores de las IP se verificaron leyendo el panel ampliado a resolución completa, no el texto del "
 "OCR (que corrompe los octetos finales: lee .109 por .119 y .258 por .253). Ninguna otra captura del lote "
 "contiene direcciones IP.",
 "Las bases del corpus se abrieron en modo read_only; no se escribió en ninguna.",
 "La coincidencia geográfica no es identificación: las líneas son dinámicas y los proveedores devuelven "
 "centroides de ciudad.",
 "El RFC de la candidata principal no aparece en ninguna base bancaria consultada."]:
    bul(t)

h1("5. Entregables")
tabla(["Archivo","Contenido"], [
 ["..._mapeo.pdf / .docx", "este informe"],
 ["..._mapeo_completo.pdf / .docx", "versión extensa: censo del municipio (612,055 registros en 21 fuentes), "
  "distribución territorial e inventario de bases"],
 ["IP_GEOLOCALIZACION.csv", "las 5 IP con ASN, RDAP, dos geolocalizadores, DNS inverso y fechas"],
 ["OAXACA_JUAREZ_MAPA_DEL_CASO.html", "mapa interactivo del caso (7 entidades + 3 CP + 5 IP), autocontenido y offline"],
 ["PERSONAS_OAXACA_JUAREZ.csv · SIN_CURP_*.csv", "datos de respaldo del censo"],
], [5.0,8.0])
d.save(DOCX); print("DOCX ->", DOCX)
