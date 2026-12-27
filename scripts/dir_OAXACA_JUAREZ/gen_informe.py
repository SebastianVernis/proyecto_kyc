#!/usr/bin/env python3
"""
gen_informe.py — Informe "Domicilio: Oaxaca de Juárez (17.0606, -96.7254)"
Genera PDF (fpdf2) + DOCX editable (python-docx) en ../../reportes/
Ambos desde las mismas estructuras de datos.
"""
import json, os
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
REP  = os.path.abspath(os.path.join(HERE, "..", "..", "reportes"))
os.makedirs(REP, exist_ok=True)
BASE = "OAXACA_DE_JUAREZ_17.0606_-96.7254_mapeo"
PDF  = os.path.join(REP, BASE + ".pdf")
DOCX = os.path.join(REP, BASE + ".docx")

f3 = json.load(open(os.path.join(HERE, "f3_resumen.json")))
f4 = json.load(open(os.path.join(HERE, "f4_resumen.json")))
f2 = json.load(open(os.path.join(HERE, "f2_resumen.json")))

NOMBRE_FUENTE = {"padron":"Padrón INE (voto)","telco":"Telefonía","banco":"Banca",
                 "covid":"COVID / clínico","covid_personas":"COVID / teléfonos",
                 "cfe_titular":"CFE (titular del medidor)"}

# ---------------- datos ----------------
por_base   = [(r["base"], r["filas"], r["curp"], r["sin_curp"]) for r in f3["por_base"]]
por_tipo   = [(NOMBRE_FUENTE.get(r[0], r[0]), r[1]) for r in f3["por_tipo"]]
top_col    = [(r["colonia"], r["n"]) for r in f4["top_colonias"][:22]]
top_cp     = [(r["cp"], r["n"]) for r in f4["top_cp"][:22]]
cp3        = [(r["cp"], r["filas"], r["curp"], r["nombres"]) for r in f4["por_cp3"]]
cp3det     = [(r["cp"], r["base"], r["filas"]) for r in f4["cp3_detalle"]]
multi      = [(r["bases"], r["personas"]) for r in f4["multi_fuente_curp"]]

TOT      = f3["registros_totales"]
CURP_D   = f3["curp_distintos"]
PADRON   = f4["padron_curp"]
COVID_N  = f4["covid_curp_nuevos_vs_padron"]
SIN_ID   = f4["sin_curp_identidades_aprox"]
SIN_TEL  = f4["sin_curp_nombres_distintos_telco_banco_cfe"]
NCP      = f4["cp_distintos"]
MULTI2   = dict(multi).get(2, 0)
CP3_SUM  = sum(x[1] for x in cp3)

# geocodificación inversa verificada (Nominatim/OSM, 10/10/2026)
GEO_DIR  = "Zócalo / Portal de Palacio, Centro Histórico de Oaxaca, CP 68000, Oaxaca de Juárez, Oaxaca, México"
GEO_TAB  = [("Plaza de la Constitución (Zócalo)", "6.0 m", "17.06060, -96.72534"),
            ("Portal de Palacio", "49.4 m", "17.06016, -96.72543"),
            ("Palacio de Gobierno", "91.3 m", "17.05992, -96.72587"),
            ("Catedral de Oaxaca", "105.1 m", "17.06150, -96.72508")]

def f(n): return f"{n:,}"

# =========================================================
#  PDF
# =========================================================
class Doc(FPDF):
    def header(self):
        if self.page_no() == 1: return
        self.set_font("D", "", 7); self.set_text_color(120)
        self.set_xy(14, 8); self.cell(0, 4, "Domicilio: Oaxaca de Juárez (17.0606, -96.7254) — mapeo de registros", 0)
        self.set_xy(14, 8); self.cell(self.epw, 4, f"pág. {self.page_no()}", 0, align="R")
        self.set_text_color(0); self.set_y(16)
    def footer(self):
        self.set_y(-12); self.set_font("D", "", 7); self.set_text_color(130)
        self.cell(0, 5, "Proyecto KYC/OSINT — documento de trabajo interno", align="C")

p = Doc(orientation="P", unit="mm", format="A4")
p.set_margins(14, 16, 14); p.set_auto_page_break(True, margin=16)
p.add_font("D", "",  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
p.add_font("D", "B", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
EPW = p.epw; BOT = lambda: p.h - 18

def H1(t):
    p.ln(3); p.set_font("D","B",14); p.set_text_color(30,60,120)
    p.multi_cell(EPW, 7, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.set_text_color(0); p.ln(1)
def H2(t):
    p.ln(2); p.set_font("D","B",10); p.set_text_color(45,45,45)
    p.multi_cell(EPW, 5.5, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.set_text_color(0); p.ln(0.5)
def PARA(t, sz=9):
    p.set_font("D","",sz); p.multi_cell(EPW, 4.6, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.ln(1)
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
        hh = lh*hl + pad
        y0 = p.get_y()
        p.set_fill_color(30,60,120); p.rect(p.l_margin, y0, EPW, hh, "F")
        x = p.l_margin
        for h, w in zip(headers, widths):
            p.set_xy(x, y0+pad/2); p.set_text_color(255)
            p.multi_cell(w-2, lh, str(h), new_x=XPos.RIGHT, new_y=YPos.TOP)
            x += w
        p.set_text_color(0); p.set_xy(p.l_margin, y0+hh); return hh
    if p.get_y()+12 > BOT(): p.add_page()
    head()
    p.set_font("D","",sz); p.set_font("D","",sz)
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

# ---- portada
p.add_page()
p.set_font("D","B",19); p.set_text_color(30,60,120)
p.multi_cell(EPW, 9, "MAPEO DE DOMICILIO\nOaxaca de Juárez, Oaxaca", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
p.set_text_color(0); p.ln(2)
p.set_font("D","",10)
p.multi_cell(EPW, 5, "Coordenada de referencia:  17.0606, -96.7254   (centroide municipal)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
p.multi_cell(EPW, 5, f"Universo: 63 códigos postales · 296 pares CP-colonia · {f(TOT)} registros barridos", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
p.ln(3)
H1("1. Qué es exactamente este “domicilio”")
PARA("La coordenada 17.0606, -96.7254 no identifica una finca ni una calle: es el centroide con el que la "
     "herramienta OSINT etiqueta como “Predicted Location” a todos los registros de Oaxaca de Juárez. "
     "El catálogo postal del corpus resuelve esa coordenada a un municipio completo —63 códigos postales y 296 pares "
     "CP-colonia—, de modo que “todos los registros con ese domicilio” equivale a censar el municipio, no a localizar "
     "un inmueble. Todo el informe se construye sobre ese universo y así debe citarse.")
KV("Municipio", "Oaxaca de Juárez, Oaxaca, México")
KV("Coordenada", "17.0606, -96.7254 (centroide municipal, precisión de ciudad)")
KV("CP dentro del universo", f"{NCP} códigos postales distintos")
KV("Registros barridos", f(TOT) + " filas en 21 conjuntos de datos")
KV("Personas distintas con CURP", f(CURP_D) + f"  ({100*CURP_D/TOT:.1f}% de los registros)")
KV("Identidades sin CURP (aprox.)", f(SIN_ID) + " por nombre+colonia; " + f(SIN_TEL) + " nombres distintos en telco/banca/CFE")

H2("1.1 Resolución de la coordenada — geocodificación inversa")
PARA("Consultada contra OpenStreetMap (Nominatim), la coordenada resuelve a: " + GEO_DIR + ". "
     "Las distancias a los puntos de referencia del centro confirman que el punto ES el centro geográfico "
     "de la ciudad —el Zócalo—, no una finca:")
TABLA(["Punto de referencia", "Distancia", "Coordenada"],
      [[a,b,c] for a,b,c in GEO_TAB], [2.6, 1.0, 1.6])
PARA("Consecuencia para el expediente: la “Predicted Location” que la herramienta muestra junto a una ficha "
     "no aporta precisión de domicilio —sólo afirma “Oaxaca de Juárez”. Y el CP que aparece al lado de esa "
     "coordenada (68050 en la ficha de persona, 68043 en la página) NO coincide con el CP del punto (68000): "
     "ese CP proviene del dato declarado en la cuenta, no de la coordenada. Tratar la coordenada como dirección "
     "sería un error de atribución.")

H1("2. Universo consultado: registros por fuente")
TABLA(["#", "Fuente (base)", "Registros", "Con CURP", "Sin CURP"],
      [[i+1, b, f(n), f(c), f(s)] for i,(b,n,c,s) in enumerate(por_base)],
      [0.5, 3.4, 1.3, 1.2, 1.2])
H2("Agrupado por tipo de fuente")
TABLA(["Tipo de fuente", "Registros"], [[t, f(n)] for t,n in por_tipo], [3.0, 1.2])

H1("3. Personas identificadas")
PARA("El padrón electoral (INE) es la única fuente del corpus que trae CURP de forma masiva: aporta "
     f"{f(PADRON)} personas distintas, que es el censo electoral del municipio. La base clínica COVID añade "
     f"{f(COVID_N)} CURP que NO aparecen en el padrón (personas atendidas con domicilio en el municipio pero sin "
     "registro electoral ahí — menores de edad, residentes recientes o domicilios mal capturados). El total "
     f"consolidado es de {f(CURP_D)} personas distintas con CURP.")
PARA("Las fuentes de telefonía, banca, CFE y ATT no traen CURP en este corpus, por lo que sus "
     f"{f(TOT-CURP_D-CURP_D*0)} registros no son deduplicables por identificador. "
     f"Contando pares únicos nombre+colonia se obtienen {f(SIN_ID)} identidades aproximadas (cota superior: incluye "
     "variantes de captura del mismo nombre).")
KV("Personas con CURP (total)", f(CURP_D))
KV("· de ellas, en el padrón INE", f(PADRON))
KV("· añadidas por COVID (no en padrón)", f(COVID_N))
KV("Personas en 2 fuentes distintas", f(MULTI2))
KV("Identidades sin CURP (aprox.)", f(SIN_ID))
KV("Registros sin CURP", f(f3['curp_vacios'] + f3['curp_malformados']))

H1("4. Distribución territorial")
H2("Por colonia (normalizada) — top 22")
TABLA(["Colonia", "Registros"], [[c, f(n)] for c,n in top_col], [3.2, 1.2])
H2("Por código postal — top 22")
TABLA(["CP", "Registros"], [[c, f(n)] for c,n in top_cp], [1.4, 1.3])

H1("5. Los tres CP que aparecen en el dossier OSINT")
PARA("Las capturas del expediente registran CP 68050 (ficha de persona) y 68043 (página/perfil responsable). "
     "El corte sobre el corpus queda así:")
TABLA(["CP", "Registros", "Personas con CURP", "Nombres distintos"],
      [[c, f(n), f(k), f(x)] for c,n,k,x in cp3], [1.0, 1.2, 1.4, 1.5])
PARA(f"Los tres CP suman {f(CP3_SUM)} registros. Nótese la asimetría: 68043 —el CP de la página— es una zona "
     "estrecha, mientras que 68050 concentra el grueso del municipio.")
H2("Detalle por fuente en esos tres CP")
TABLA(["CP", "Base", "Registros"], [[c,b,f(n)] for c,b,n in cp3det], [1.0, 2.4, 1.2])

H1("6. Notas metodológicas y límites")
for t in [
  "Precisión geográfica. La coordenada resuelve al municipio; NO hay geocodificación a nivel de manzana en el corpus "
  "(geo.db.manzanas usa coordenadas proyectadas UTM y no cubre Oaxaca). Por tanto este informe no puede afirmar "
  "“habita esa dirección”, sólo “su registro declara domicilio en el municipio”.",
  "Fuentes y legalidad. Todos los conjuntos son bases materializadas del corpus interno del proyecto. No se ha "
  "escrito en ninguna: todas se abrieron en modo read_only.",
  "CURP. Se valida el formato completo (18 posiciones, letra/vocal, fecha, entidad y homoclave). "
  f"{f(f3['curp_malformados'])} valores no superan la validación y {f(f3['curp_vacios'])} registros no traen CURP.",
  "Telcos y banca. Traen columna curp pero vacía en la práctica; su deduplicación es por nombre+colonia y por tanto "
  "aproximada. Los gemelos _master/_v1 fueron deduplicados por stem; los santander v1..v7 son shards distintos y se "
  "suman como tales.",
  "Colonia es texto libre: la normalización reduce prefijos (COL, FRACC, BARRIO…) pero deja "
  f"{f(f4['colonias_distintas'])} variantes. Los cortes por colonia son orientativos; los cortes por CP son fiables.",
  "Cifra indirecta excluida. imss_asegurados devuelve 254,299 filas para esos CP, pero su columna codigo_postal es el "
  "DOMICILIO DEL PATRÓN, no del asegurado: contarla como domicilio de personas sería un error. No se incluye.",
]:
    p.set_font("D","",9); p.multi_cell(EPW, 4.6, "•  " + t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.ln(0.8)

H1("7. Anexo — Geolocalización de las direcciones IP del dossier")
f5 = json.load(open(os.path.join(HERE, "f5_ip.json")))
PARA("Las 7 entradas del historial del dossier corresponden a 5 direcciones IP únicas. "
     "Resultado de las dos fuentes de geolocalización, el registro RDAP del bloque y el DNS inverso:")
def _isp(r):
    return {"AS8151": "AS8151 Uninet (Telmex)", "AS28509": "AS28509 Cablemas (Izzi)"}.get(r["asn"], r["asn"])
def _rdns(r):
    if "infinitum" in r["rdns"]:
        return r["rdns"].replace(".prod-infinitum.com.mx", "\n· prod-infinitum.com.mx")
    return "—"
TABLA(["IP", "ASN / ISP", "ip-api.com\n(ciudad / CP)", "ipwho.is\n(ciudad / CP)", "DNS inverso"],
      [[r["ip"], _isp(r), r["ciudad_api"] + " / " + r["cp_api"],
        r["ciudad_whois"] + " / " + r["cp_whois"], _rdns(r)] for r in f5],
      [1.55, 1.55, 1.7, 1.7, 2.9], sz=7)
PARA("Verificación de los dígitos: el OCR de estas capturas corrompe los octetos finales (lee \".109\" por "
     "\".119\" y \".258\" por \".253\"). Los cinco valores de la tabla se comprobaron a resolución completa "
     "sobre el panel ampliado, no sobre el texto del OCR. El panel aparece en dos capturas —un recorte "
     "independiente y el dossier de la página— con valores idénticos, y se revisaron las 28 capturas del lote: "
     "ninguna otra contiene direcciones IP. Los paneles de la ficha de Uzeir Rustamoff no incluyen historial de IP.")
H2("Hallazgos")
for t in [
 "Las cinco son líneas RESIDENCIALES mexicanas y ninguna aparece marcada como proxy, VPN, hosting o móvil en "
 "ninguno de los dos proveedores.",
 "Tres (189.150.222.122, 189.150.221.79, 189.129.69.52) son DSL DINÁMICO de Telmex/Infinitum: el DNS inverso lo "
 "prueba (dsl-…-dynamic.prod-infinitum.com.mx). Una IP dinámica rota dentro del pool de su central y NO puede "
 "fijarse a un domicilio — sólo al área de conmutación.",
 "Dos (177.238.21.119, 177.238.18.253) pertenecen a Cablemas/Izzi, bloque 177.238.0.0/19, titular registrado "
 "Cablemas Telecomunicaciones SA de CV ante LACNIC.",
 "DISCREPANCIA entre geolocalizadores: para 189.129.69.52, ip-api.com dice Oaxaca de Juárez (CP 68000) y "
 "ipwho.is dice Miahuatlán de Porfirio Díaz (CP 70805, 16.3288 -96.5961) — unos 100 km al sur. Se reportan "
 "AMBAS; elegir una sería inventar precisión.",
 "Precisión real: ambas fuentes devuelven centroides de ciudad. ipwho.is repite el mismo punto del Zócalo "
 "(17.0602, -96.7254) que el propio dossier, lo que confirma que la herramienta OSINT también usa un centroide "
 "municipal y no la ubicación de cada IP.",
 "Consecuencia: este historial de IPs acredita que las sesiones salieron desde redes domésticas del estado de "
 "Oaxaca —alternando dos operadores en la misma ventana de fechas—, pero NO permite atribuir un domicilio a "
 "ninguna de ellas.",
]:
    p.set_font("D","",9); p.multi_cell(EPW, 4.6, "•  " + t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.ln(0.8)

H1("8. Entidades del caso en el corpus")
f6b = json.load(open(os.path.join(HERE, "f6b_entidades_oaxaca.json")))
f6c = json.load(open(os.path.join(HERE, "f6c_huella.json")))
_pad = f6b["padron_iliana_herrera_oaxaca"]["filas"]
_c1  = next((r for r in _pad if str(r.get("cp")) == "68120"), None)
_cfe = [r for r in f6c.get("cfe_oaxaca", []) if "JANETH" in (r.get("nombre") or "").upper()]
_tel = {}
for b in f6c.get("telcel", []):
    for r in b["filas"]:
        nm = ((r.get("nombre1") or "") + " " + (r.get("nombre2") or "")).strip()
        if "JANETH" in nm.upper():
            _tel.setdefault((r.get("telefono") or "").strip() or "s/tel", r)
_contacto = None
for b in f6c.get("telefonos", []):
    for r in b["filas"]:
        nm = ((r.get("nombre1") or "") + " " + (r.get("nombre2") or "")).strip().upper()
        if "ALEJANDRINA" in nm: _contacto = r
_liliana = None
for b in f6c.get("telcel", []):
    for r in b["filas"]:
        if "LILIANA" in ((r.get("nombre1") or "")).upper(): _liliana = r

PARA("Se buscaron en todo el corpus las entidades del dossier. Las búsquedas por nombre se hicieron "
     "tokenizadas (nunca LIKE '%APELLIDO%' suelto) y toda coincidencia se filtró a Oaxaca. "
     "No se cruzó nada con el expediente HECN020726KU3: son casos distintos.")
H2("8.1 Candidata principal — JANETH ILIANA HERRERA FLORES")
PARA("Es la única persona que aparece con el mismo nombre y el mismo domicilio en DOS fuentes independientes, "
     "y con RFC propio en una tercera:")
TABLA(["Fuente", "Dato"],
      [["Padrón INE", (f'{_c1["nombre"]} {_c1["paterno"]} {_c1["materno"]} · {_c1["fecnac"]} · CURP {_c1["curp"]}'
                        if _c1 else "—")],
       ["Domicilio (padrón)", (f'{_c1["calle"]} {(_c1["ext"] or "").replace(".0","")}, {_c1["colonia"]}, CP {_c1["cp"]}'
                               if _c1 else "—")],
       ["Telefonía", f"{len(_tel)} línea(s) a su nombre, RFC HEFJ670314, mismo domicilio"],
       ["CFE", f"{len(_cfe)} medidor(es) a su nombre, zona OAXACA"]],
      [1.5, 5.0])
if _cfe:
    H2("Medidores CFE a su nombre (patrimonio)")
    TABLA(["Dirección", "Colonia", "Nº de servicio", "Zona"],
          [[r["direccion"], r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe],
          [2.6, 1.8, 1.5, 0.9], sz=8)
if _tel:
    H2("Líneas telefónicas a su nombre")
    TABLA(["Teléfono", "RFC", "Domicilio declarado", "Colonia / CP"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(),
            ((r.get("colonia") or "—").strip() + " / " + (r.get("cp") or "—").strip())] for t, r in _tel.items()],
          [1.3, 1.2, 2.2, 2.2], sz=8)
if _contacto:
    PARA("Hilo hacia un segundo hogar: una de sus líneas aparece como contacto en otra cuenta — "
         + (((_contacto.get("nombre1") or "") + " " + (_contacto.get("nombre2") or "")).strip().replace("\u00a5","\u00d1")
            + " [grafía del dump: ¥ = Ñ]")
         + ", RFC " + (_contacto.get("rfc") or "—").strip() + ", domicilio "
         + (_contacto.get("domicilio") or "—").strip() + ", "
         + (_contacto.get("colonia") or "").strip()
         + ". Es decir: la misma unidad habitacional (FOVISSSTE) donde la candidata tiene otro medidor. "
         "Se reporta como contacto telefónico, no como familiar.")
H2("8.2 Candidata alterna — LILIANA HERRERA MARTINEZ")
if _liliana:
    PARA("En la misma ciudad, con domicilio en la colonia del CP que el dossier asigna a la ficha de persona: "
         + "RFC " + (_liliana.get("rfc") or "—").strip() + ", "
         + (_liliana.get("domicilio") or "—").strip() + ", "
         + (_liliana.get("colonia") or "—").strip() + ", "
         + (_liliana.get("ciudad") or "").strip() + ". Se reporta como candidata alterna: "
         "'Herrera' + 'Reforma' no son identificadores únicos.")
H2("8.3 Otras coincidencias y resultados negativos")
for t in [
 "ILIANA IRAIS HERRERA MENDEZ (1996) — CP 68345, Oaxaca: fuera del municipio (región de Tuxtepec).",
 "ILIANA DE JESUS HERRERA SANCHEZ (1971) — nacida en Oaxaca pero con domicilio en CP 24050 (Campeche).",
 "ILIANA HERRERA ARELLANO (1973) — base clínica COVID, CP 69900 (Acatlán, Mixteca), teléfono 9531100167. "
 "Fuera del municipio.",
 "Banca: el RFC de la candidata principal NO aparece en ninguna de las 7 bases bancarias consultadas.",
 "ATT y COVID: sin coincidencia para la candidata principal.",
 "Uzeir Rustamoff NO aparece en el corpus. Los 6 registros del padrón que contienen 'RUSTAM' son personas con "
 "ese nombre de pila (RUSTAM HERNANDEZ, RUSTAM ANVAROV…), no el apellido del reclamante. Su expediente es del "
 "mercado CEI y queda fuera del material mexicano.",
]:
    p.set_font("D","",9); p.multi_cell(EPW, 4.6, "•  " + t, new_x=XPos.LMARGIN, new_y=YPos.NEXT); p.ln(0.8)
PARA("Aviso de identidad: la cuenta de Facebook que administra la página tiene 45 días de antigüedad, mientras "
     "que la candidata del padrón nació en 1967. Que el nombre coincida no acredita que sea la misma persona ni "
     "que opere la cuenta: se reporta como coincidencia de nombre + domicilio verificada en dos fuentes, "
     "no como identificación.")

H1("9. Entregables")
TABLA(["Archivo", "Contenido"], [
  ["PERSONAS_OAXACA_JUAREZ.csv", f"{f(CURP_D)} personas únicas con CURP + nº de registros y fuentes"],
  ["SIN_CURP_OAXACA_JUAREZ.csv", f"{f(f3['curp_vacios']+f3['curp_malformados'])} registros sin CURP válido"],
  ["PERSONAS_OAXACA_JUAREZ_norm.csv", "Todo el universo con CP y colonia normalizados"],
  ["IP_GEOLOCALIZACION.csv", "Las 5 IP del dossier con ASN, RDAP, dos geolocalizadores y DNS inverso"],
 ["MAPA_UBICACIONES.csv", "Dataset del mapa (colonia, CP, registros, coordenada, precision)"],
  ["MAPA_UBICACIONES.csv", "Dataset del mapa (colonia, CP, registros, coordenada, precision)"],
  ["out/*.csv (21 archivos)", "Extracción cruda por base, con columnas homologadas"],
], [2.2, 3.6])

p.output(PDF)
print("PDF ->", PDF)

# =========================================================
#  DOCX
# =========================================================
d = Document()
st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
sec = d.sections[0]; sec.left_margin = sec.right_margin = Cm(2); sec.top_margin = Cm(1.8); sec.bottom_margin = Cm(1.8)
sec.header.paragraphs[0].text = "Domicilio: Oaxaca de Juárez (17.0606, -96.7254) — mapeo de registros"

def h1(t):
    h = d.add_heading(t, level=1)
    for r in h.runs: r.font.color.rgb = RGBColor(0x1E,0x3C,0x78)
def h2(t): d.add_heading(t, level=2)
def para(t):
    q = d.add_paragraph(t); q.paragraph_format.space_after = Pt(6); return q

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
    return t

d.add_heading("Mapeo de domicilio — Oaxaca de Juárez, Oaxaca", level=0)
para("Coordenada de referencia: 17.0606, -96.7254 (centroide municipal).  "
     f"Universo: 63 códigos postales · 296 pares CP-colonia · {f(TOT)} registros barridos.")

h1("1. Qué es exactamente este “domicilio”")
para("La coordenada no identifica una finca ni una calle: es el centroide con el que la herramienta OSINT etiqueta "
     "como “Predicted Location” a todos los registros de Oaxaca de Juárez. El catálogo postal del corpus la resuelve "
     "a un municipio completo —63 CPs y 296 pares CP-colonia—, de modo que “todos los registros con ese domicilio” "
     "equivale a censar el municipio. Todo el informe se construye sobre ese universo y así debe citarse.")
for k, v in [("Municipio","Oaxaca de Juárez, Oaxaca, México"),
             ("Coordenada","17.0606, -96.7254 (centroide municipal; precisión de ciudad)"),
             ("CP en el universo", f"{NCP} códigos postales distintos"),
             ("Registros barridos", f(TOT)+" filas en 21 conjuntos"),
             ("Personas distintas con CURP", f(CURP_D)),
             ("Identidades sin CURP (aprox.)", f(SIN_ID))]:
    q = d.add_paragraph(); q.paragraph_format.space_after = Pt(1)
    r1 = q.add_run(k + ": "); r1.bold = True; q.add_run(str(v))

h1("1.1 Resolución de la coordenada — geocodificación inversa")
para("Consultada contra OpenStreetMap (Nominatim), la coordenada resuelve a: " + GEO_DIR + ". "
     "Las distancias a los puntos de referencia del centro confirman que el punto ES el centro geográfico de "
     "la ciudad —el Zócalo—, no una finca:")
tabla(["Punto de referencia","Distancia","Coordenada"], [[a,b,c] for a,b,c in GEO_TAB], [5.5,2.5,4.5])
para("Consecuencia para el expediente: la “Predicted Location” que la herramienta muestra junto a una ficha no "
     "aporta precisión de domicilio —sólo afirma “Oaxaca de Juárez”. Y el CP que aparece al lado de esa coordenada "
     "(68050 en la ficha de persona, 68043 en la página) NO coincide con el CP del punto (68000): ese CP proviene "
     "del dato declarado en la cuenta, no de la coordenada. Tratar la coordenada como dirección sería un error "
     "de atribución.")

h1("2. Universo consultado: registros por fuente")
tabla(["#","Fuente (base)","Registros","Con CURP","Sin CURP"],
      [[i+1,b,f(n),f(c),f(s)] for i,(b,n,c,s) in enumerate(por_base)], [0.9,4.6,2.2,2.0,2.0])
h2("Agrupado por tipo de fuente")
tabla(["Tipo de fuente","Registros"], [[t,f(n)] for t,n in por_tipo], [5.0,2.5])

h1("3. Personas identificadas")
para(f"El padrón electoral (INE) aporta {f(PADRON)} personas distintas —el censo electoral del municipio—. "
     f"La base clínica COVID añade {f(COVID_N)} CURP que NO aparecen en el padrón. "
     f"El total consolidado es de {f(CURP_D)} personas distintas con CURP.")
para("Las fuentes de telefonía, banca, CFE y ATT no traen CURP en este corpus, por lo que no son deduplicables por "
     f"identificador: contando pares únicos nombre+colonia resultan {f(SIN_ID)} identidades aproximadas "
     "(cota superior, incluye variantes de captura).")
tabla(["Concepto","Valor"], [
  ["Personas con CURP (total)", f(CURP_D)],
  ["· en el padrón INE", f(PADRON)],
  ["· añadidas por COVID", f(COVID_N)],
  ["Personas en 2 fuentes distintas", f(MULTI2)],
  ["Identidades sin CURP (aprox.)", f(SIN_ID)],
  ["Registros sin CURP", f(f3['curp_vacios']+f3['curp_malformados'])],
], [7.0,3.0])

h1("4. Distribución territorial")
h2("Por colonia (normalizada) — top 22")
tabla(["Colonia","Registros"], [[c,f(n)] for c,n in top_col], [6.5,3.0])
h2("Por código postal — top 22")
tabla(["CP","Registros"], [[c,f(n)] for c,n in top_cp], [3.0,3.0])

h1("5. Los tres CP que aparecen en el dossier OSINT")
para("Las capturas registran CP 68050 (ficha de persona) y 68043 (página/perfil responsable). Corte sobre el corpus:")
tabla(["CP","Registros","Personas con CURP","Nombres distintos"],
      [[c,f(n),f(k),f(x)] for c,n,k,x in cp3], [2.2,2.6,3.2,3.2])
para(f"Los tres CP suman {f(CP3_SUM)} registros. 68043 —el CP de la página— es una zona estrecha; 68050 concentra "
     "el grueso del municipio.")

h1("6. Notas metodológicas y límites")
for t in [
 "Precisión geográfica: la coordenada resuelve al municipio; el corpus no permite geocodificar a manzana "
 "(geo.db.manzanas usa UTM y no cubre Oaxaca). El informe afirma “domicilio declarado en el municipio”, no una finca.",
 "Todas las bases se abrieron en modo read_only; no se escribió en ninguna.",
 f"CURP: se valida el formato completo. {f(f3['curp_malformados'])} valores no pasan la validación y "
 f"{f(f3['curp_vacios'])} registros no traen CURP.",
 "Telcos y banca traen la columna curp vacía en la práctica; su deduplicación es por nombre+colonia y por tanto "
 "aproximada. Los gemelos _master/_v1 se deduplicaron por stem; los santander v1..v7 son shards distintos y se suman.",
 f"Colonia es texto libre: la normalización deja {f(f4['colonias_distintas'])} variantes. "
 "Los cortes por CP son fiables; los de colonia, orientativos.",
 "imss_asegurados (254,299 filas en esos CP) queda FUERA: su codigo_postal es el domicilio del PATRÓN, no del "
 "asegurado; contarlo como domicilio de personas sería un error.",
]:
    d.add_paragraph("•  " + t, style="List Bullet")

h1("7. Anexo — Geolocalización de las direcciones IP del dossier")
f5 = json.load(open(os.path.join(HERE, "f5_ip.json")))
para("Las 7 entradas del historial del dossier corresponden a 5 direcciones IP únicas. Resultado de las dos "
     "fuentes de geolocalización, el registro RDAP del bloque y el DNS inverso:")
def _isp(r):
    return {"AS8151": "AS8151 Uninet (Telmex)", "AS28509": "AS28509 Cablemas (Izzi)"}.get(r["asn"], r["asn"])
def _rdns(r):
    if "infinitum" in r["rdns"]:
        return r["rdns"].replace(".prod-infinitum.com.mx", "\n· prod-infinitum.com.mx")
    return "—"
tabla(["IP","ASN / ISP","ip-api.com (ciudad / CP)","ipwho.is (ciudad / CP)","DNS inverso"],
      [[r["ip"], _isp(r), r["ciudad_api"]+" / "+r["cp_api"], r["ciudad_whois"]+" / "+r["cp_whois"], _rdns(r)]
       for r in f5], [3.2,3.6,4.0,4.0,5.4])
para("Verificación de los dígitos: el OCR de estas capturas corrompe los octetos finales (lee \".109\" por "
     "\".119\" y \".258\" por \".253\"). Los cinco valores de la tabla se comprobaron a resolución completa "
     "sobre el panel ampliado, no sobre el texto del OCR. El panel aparece en dos capturas —un recorte "
     "independiente y el dossier de la página— con valores idénticos, y se revisaron las 28 capturas del lote: "
     "ninguna otra contiene direcciones IP. Los paneles de la ficha de Uzeir Rustamoff no incluyen historial de IP.")
h2("Hallazgos")
for t in [
 "Las cinco son líneas RESIDENCIALES mexicanas y ninguna aparece marcada como proxy, VPN, hosting o móvil.",
 "Tres (189.150.222.122, 189.150.221.79, 189.129.69.52) son DSL DINÁMICO de Telmex/Infinitum: el DNS inverso lo "
 "prueba (dsl-…-dynamic.prod-infinitum.com.mx). Una IP dinámica rota dentro del pool de su central y NO puede "
 "fijarse a un domicilio — sólo al área de conmutación.",
 "Dos (177.238.21.119, 177.238.18.253) pertenecen a Cablemas/Izzi, bloque 177.238.0.0/19, titular registrado "
 "Cablemas Telecomunicaciones SA de CV ante LACNIC.",
 "DISCREPANCIA entre geolocalizadores: para 189.129.69.52, ip-api.com dice Oaxaca de Juárez (CP 68000) y "
 "ipwho.is dice Miahuatlán de Porfirio Díaz (CP 70805) — unos 100 km al sur. Se reportan AMBAS.",
 "Precisión real: ambas fuentes devuelven centroides de ciudad. ipwho.is repite el mismo punto del Zócalo "
 "(17.0602, -96.7254) que el propio dossier, confirmando que la herramienta OSINT también usa un centroide.",
 "Consecuencia: el historial acredita sesiones desde redes domésticas del estado de Oaxaca —alternando dos "
 "operadores en la misma ventana de fechas—, pero NO permite atribuir un domicilio a ninguna IP.",
]:
    d.add_paragraph("•  " + t, style="List Bullet")

h1("8. Entidades del caso en el corpus")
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

para("Se buscaron en todo el corpus las entidades del dossier. Búsquedas por nombre tokenizadas (nunca "
     "LIKE '%APELLIDO%' suelto) y toda coincidencia filtrada a Oaxaca. No se cruzó nada con el expediente "
     "HECN020726KU3: son casos distintos.")
h2("8.1 Candidata principal — JANETH ILIANA HERRERA FLORES")
para("Es la única persona que aparece con el mismo nombre y el mismo domicilio en DOS fuentes independientes, "
     "y con RFC propio en una tercera:")
tabla(["Fuente","Dato"], [
 ["Padrón INE", (f'{_c1["nombre"]} {_c1["paterno"]} {_c1["materno"]} · {_c1["fecnac"]} · CURP {_c1["curp"]}' if _c1 else "—")],
 ["Domicilio (padrón)", (f'{_c1["calle"]} {(_c1["ext"] or "").replace(".0","")}, {_c1["colonia"]}, CP {_c1["cp"]}' if _c1 else "—")],
 ["Telefonía", f"{len(_tel)} línea(s) a su nombre, RFC HEFJ670314, mismo domicilio"],
 ["CFE", f"{len(_cfe)} medidor(es) a su nombre, zona OAXACA"],
], [4.5,9.5])
if _cfe:
    h2("Medidores CFE a su nombre (patrimonio)")
    tabla(["Dirección","Colonia","Nº de servicio","Zona"],
          [[r["direccion"], r["colonia"] or "—", r["numero_servicio"], r["zona_nombre"]] for r in _cfe],
          [5.0,3.5,3.0,2.0])
if _tel:
    h2("Líneas telefónicas a su nombre")
    tabla(["Teléfono","RFC","Domicilio declarado","Colonia / CP"],
          [[t, (r.get("rfc") or "—").strip(), (r.get("domicilio") or "—").strip(),
            ((r.get("colonia") or "—").strip()+" / "+(r.get("cp") or "—").strip())] for t,r in _tel.items()],
          [2.6,2.6,4.4,4.4])
if _contacto:
    para("Hilo hacia un segundo hogar: una de sus líneas aparece como contacto en otra cuenta — "
         + (((_contacto.get("nombre1") or "")+" "+(_contacto.get("nombre2") or "")).strip().replace("\u00a5","\u00d1")
            + " [grafía del dump: ¥ = Ñ]")
         + ", RFC " + (_contacto.get("rfc") or "—").strip() + ", domicilio "
         + (_contacto.get("domicilio") or "—").strip() + ", " + (_contacto.get("colonia") or "").strip()
         + ". La misma unidad habitacional (FOVISSSTE) donde la candidata tiene otro medidor. "
         "Se reporta como contacto telefónico, no como familiar.")
h2("8.2 Candidata alterna — LILIANA HERRERA MARTINEZ")
if _liliana:
    para("En la misma ciudad, con domicilio en la colonia del CP que el dossier asigna a la ficha de persona: "
         "RFC " + (_liliana.get("rfc") or "—").strip() + ", " + (_liliana.get("domicilio") or "—").strip() + ", "
         + (_liliana.get("colonia") or "—").strip() + ", " + (_liliana.get("ciudad") or "").strip()
         + ". Candidata alterna: 'Herrera' + 'Reforma' no son identificadores únicos.")
h2("8.3 Otras coincidencias y resultados negativos")
for t in [
 "ILIANA IRAIS HERRERA MENDEZ (1996) — CP 68345, Oaxaca: fuera del municipio (región de Tuxtepec).",
 "ILIANA DE JESUS HERRERA SANCHEZ (1971) — nacida en Oaxaca pero con domicilio en CP 24050 (Campeche).",
 "ILIANA HERRERA ARELLANO (1973) — COVID, CP 69900 (Acatlán, Mixteca), tel. 9531100167. Fuera del municipio.",
 "Banca: el RFC de la candidata principal NO aparece en ninguna de las 7 bases bancarias consultadas.",
 "ATT y COVID: sin coincidencia para la candidata principal.",
 "Uzeir Rustamoff NO aparece en el corpus. Los 6 registros del padrón con 'RUSTAM' son personas con ese nombre "
 "de pila, no el apellido del reclamante.",
]:
    d.add_paragraph("•  " + t, style="List Bullet")
para("Aviso de identidad: la cuenta de Facebook que administra la página tiene 45 días de antigüedad, mientras la "
     "candidata del padrón nació en 1967. Que el nombre coincida no acredita que sea la misma persona ni que "
     "opere la cuenta: se reporta como coincidencia de nombre + domicilio verificada en dos fuentes, no como "
     "identificación.")

h1("9. Entregables")
tabla(["Archivo","Contenido"], [
 ["PERSONAS_OAXACA_JUAREZ.csv", f"{f(CURP_D)} personas únicas con CURP + nº de registros y fuentes"],
 ["SIN_CURP_OAXACA_JUAREZ.csv", f"{f(f3['curp_vacios']+f3['curp_malformados'])} registros sin CURP válido"],
 ["PERSONAS_OAXACA_JUAREZ_norm.csv", "Universo completo con CP y colonia normalizados"],
 ["IP_GEOLOCALIZACION.csv", "Las 5 IP del dossier con ASN, RDAP, dos geolocalizadores y DNS inverso"],
 ["MAPA_UBICACIONES.csv", "Dataset del mapa (colonia, CP, registros, coordenada, precision)"],
 ["out/*.csv (21 archivos)", "Extracción cruda por base, columnas homologadas"],
], [5.0,8.0])

d.save(DOCX)
print("DOCX ->", DOCX)
