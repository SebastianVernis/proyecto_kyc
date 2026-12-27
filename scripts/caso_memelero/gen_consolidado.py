#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""REPORTE CONSOLIDADO — Memelero Oaxaqueño: red + infraestructura + verificación.
Salida: reportes/MEMELERO_OAXAQUENO_CONSOLIDADO.pdf + .docx"""
import collections
import json
import os
import re

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab
from diagrama_red import dibuja_red

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_OAXAQUENO_CONSOLIDADO"
FECHA = "17 de octubre de 2026 — corte 22:10 CST"
DIAG = os.path.join(AQUI, "red_memelero.png")


def lim(t):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:220]


# ---------- datos ----------
posts = json.load(open('/mnt/disco2/projects/memelero-gallery/posts.json'))
a3 = json.load(open(os.path.join(AQUI, 'a3_live.json')))
a5 = json.load(open(os.path.join(AQUI, 'a5_comments.json')))
fb = a3['runs']['fb_page']['items'][0]
rec = a3['runs']['fb_posts']['items']
try:
    a7 = json.load(open(os.path.join(AQUI, 'a7_verify.json')))
except Exception:
    a7 = {"runs": []}
try:
    a7b = json.load(open(os.path.join(AQUI, 'a7b_retry.json')))
except Exception:
    a7b = {"runs": []}
try:
    a7c = json.load(open(os.path.join(AQUI, 'a7c_entities.json')))
except Exception:
    a7c = {"runs": []}


def c(p, k):
    v = p.get(k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            if 'count' in kk.lower():
                return int(vv or 0)
    return int(v or 0) if isinstance(v, (int, float)) else 0


L = [c(p, 'likes') for p in rec]
S = [c(p, 'shares') for p in rec]
likes_tot, shares_tot = sum(L), sum(S)
media_l = round(likes_tot / len(L), 1)
media_s = round(shares_tot / len(S), 1)
mediana_l = sorted(L)[len(L) // 2]
max_l = max(L)

com = []
for u, items in a5.get('runs', {}).items():
    for it in items:
        au = it.get('author') or {}
        if au.get('name'):
            com.append({'name': au['name'], 'txt': re.sub(r'\s+', ' ', it.get('text') or '')[:200]})
uniq = {}
for x in com:
    uniq.setdefault(x['name'], x)
spam = [x for x in com if re.search(r'inbox|whatsapp|telegram|\bdm\b|bitcoin|crypto|inversi|pr[eé]stamo|ganar dinero|\+1\s?\d', x['txt'], re.I)]
freq = collections.Counter(x['name'] for x in com)

# autores (corpus) + candidatos (verificación)
AUTORES = [
    ("René Reyes JR", "115", "30-mar → 17-sep-2026", "Jara 78 · Morena 49 · INE 47 · Sheinbaum 23"),
    ("Abigail Torres", "67", "25-mar → 7-sep-2026", "Jara 25 · Morena 24 · INE 17"),
    ("Romeo Zúñiga", "42", "25-mar → 16-sep-2026", "INE 17 · Sheinbaum 10 · Jara 10"),
    ("«Equipo del Memelero»", "1", "30-ago-2026", "Voz institucional"),
]
CAND = []
for r in (a7.get("runs", []) + a7b.get("runs", [])):
    if r.get("etiqueta", "").startswith("13 redes"):
        for it in (r.get("items") or []):
            u = it.get("socialProfileUrl")
            if u and not any(x in u for x in ('github.com/topics', 'discord.com/invite', 'instagram.com/popular',
                                              'steamcommunity.com/profiles', 'youtube.com/results', 'twitch.tv/directory',
                                              '/music', '/directory')):
                CAND.append((r["etiqueta"].replace("13 redes: ", ""), it.get("social", ""), lim(u)[:70]))
    if r.get("etiqueta", "").startswith("FB perfil (reintento)"):
        autor = r["etiqueta"].replace("FB perfil (reintento): ", "")
        for it in (r.get("items") or []):
            if it.get("name"):
                CAND.append((autor, "facebook", lim(it.get("name") + (" · ID " + str(it.get("userId")) if it.get("userId") else ""))[:70]))

# nodos del caso por ID
CASO = []
for r in a7c.get("runs", []):
    items = r.get("items") or []
    it = items[0] if items and isinstance(items[0], dict) else {}
    est = "NO DISPONIBLE" if it.get("error") == "not_available" else ("EXISTE" if (it.get("title") or it.get("name")) else "SIN DATO")
    nom = it.get("title") or it.get("name") or ("no_available" if it.get("error") else "—")
    fol = it.get("followers")
    CASO.append((str(r.get("id")), lim(r.get("etiqueta", ""))[:38], est, lim(nom)[:64],
                 (f"{fol:,}" if isinstance(fol, int) else "—")))

# ---------- tablas del informe ----------
ACTIVOS = [
    ("Página de Facebook", "ID 100087551287379", "Activa", "36,000 seguidores · 367 seguidos · Profile / Digital creator"),
    ("Instagram", "@memelero_oaxaqueno", "Activa", "114 seg · 271 sig · 1,430 posts (dato público)"),
    ("Dominio principal", "memelerooaxaqueno.org", "Activo", "Registrado 17-sep-2026 · expira 17-sep-2027 · Cloudflare Registrar"),
    ("Dominio citado en el sitio", "memelero-oaxaqueno.com", "No registrado", "El canonical del sitio apunta a un dominio inexistente (RDAP 404)"),
    ("Sitio / archivo", "pages.dev + .org", "Activo", "Proyecto memelero-oaxaqueno · 500 posts · 404 imágenes · 24 videos · 26 MB"),
    ("Medios originales", "scontent-*.fbcdn.net", "Activo", "CDN de Facebook; el archivo conserva copias locales"),
]

NODOS = [
    ("Memelero Oaxaqueño — página FB", "ID 100087551287379 · 36,000 seg / 367 sig", "ACTIVO CENTRAL: 2-3 posts diarios; perfil UABJO/Oaxaca City/Tomatlán"),
    ("@memelero_oaxaqueno — Instagram", "114 seg · 271 sig · 1,430 posts", "Espejo declarado (website del perfil FB)"),
    ("memelerooaxaqueno.org — archivo", "CF Pages · 500 posts · 404 fotos", "Archivo público del contenido; espejo de .pages.dev"),
    ("Revista El Memelero", "Portadas numeradas (≥247)", "Sub-marca editorial propia"),
    ("#clubmemeleros", "174 posts", "Comunidad de marca"),
    ("René Reyes JR", "115 posts", "Primera firma; Jara/Morena/INE; autor de las columnas sobre Tuxtepec"),
    ("Abigail Torres", "67 posts", "Segunda firma; Jara/Morena; columna LadyNarcos/Aréchiga"),
    ("Romeo Zúñiga", "42 posts", "Tercera firma; INE/Sheinbaum"),
    ("Comunidad", "36,000 seguidores · 184 comentarios muestreados", "Amplificación orgánica; media 153 likes / 82 shares"),
    ("Objetivos editoriales", "Jara 142 · Morena 120 · INE 91 · Sheinbaum 62", "Eje de ataque sostenido (Romero 23, Pineda 9, Leyva 19, Guelaguetza 25, Istmo 38)"),
    ("Fernando Huerta (Tuxtepec)", "2 columnas (27-abr y 02-sep)", "Objetivo directo: zapatos (200%) y 900 mil a Karely"),
    ("Red Tuxtepec (Blog del Capo et al.)", "Páginas ago-sep-2026 · 0 seguidos", "ADVERSARIO: sirve a Huerta/Gaby; sin infraestructura compartida"),
]

ARISTAS = [
    ("Memelero FB", "@memelero_oaxaqueno (IG)", "Enlace declarado", "DIRECTA — website del perfil"),
    ("Memelero FB", "memelerooaxaqueno.org", "Archivo espejo", "DIRECTA — 500/500 posts"),
    ("Memelero FB", "Revista / #clubmemeleros", "Marca y comunidad", "DIRECTA — portadas + 174 posts"),
    ("Memelero FB", "René / Abigail / Romeo", "Autoría firmada", "DIRECTA — 224/500 posts (45%)"),
    ("Memelero FB", "Comunidad 36k", "Amplificación", "DIRECTA — métricas + comentarios"),
    ("Memelero FB", "Jara / Morena / INE / Sheinbaum", "Ataque editorial", "DIRECTA — menciones del corpus"),
    ("Memelero FB", "Fernando Huerta", "Ataque focalizado", "DIRECTA — 2 columnas"),
    ("Red Tuxtepec", "Fernando Huerta", "Servicio político", "EXTERNA — expediente 11-oct"),
    ("Memelero FB", "Red Tuxtepec", "ADVERSARIA", "NEGATIVA — 0 nodos/marcas compartidos"),
]

DESPLIEGUE = [
    ("Proyecto Cloudflare Pages", "memelero-oaxaqueno (sin Git; carga manual)"),
    ("Dominios del proyecto", "memelero-oaxaqueno.pages.dev · memelerooaxaqueno.org"),
    ("Deployment más reciente", "8dfa98ee-3744-42d0-a543-280bc58bb1a6 (~18-sep-2026)"),
    ("Certificados", ".pages.dev LE YE1 y .org GTS WE1 — emitidos 18-sep-2026 (vigencia a 17-dic-2026)"),
    ("Cuenta Cloudflare", "la misma con la que opera la red de sitios Oaxaca (ID no publicado)"),
]

DNS = [
    ("Nameservers", "bryce.ns.cloudflare.com · martha.ns.cloudflare.com"),
    ("Registros A", "104.21.25.32 · 172.67.222.73 (proxy Cloudflare)"),
    ("MX / TXT / CAA", "ninguno — sin correo ni restricción de CAs"),
    ("Registro .org", "17-sep-2026 18:56Z · expira 17-sep-2027 · Cloudflare Registrar · registrante privado"),
    ("Historial", "Primera captura Wayback: 19-sep-2026 (301)"),
    ("Dominio .com", "NO registrado (RDAP Verisign 404) — el canonical apunta ahí"),
]

CABECERAS = [
    ("server", "cloudflare"), ("cache-control", "public, max-age=0, must-revalidate"),
    ("x-content-type-options", "nosniff"), ("referrer-policy", "strict-origin-when-cross-origin"),
    ("access-control-allow-origin", "*"), ("alt-svc", 'h3=":443"; ma=86400'),
    ("strict-transport-security", "AUSENTE"), ("cf-ray", "a4c4b21048a2765b-DFW (borde Dallas)"),
]

CONTENIDO = [
    ("Archivo", "500 posts (25-mar → 17-sep-2026) + 60 recientes con métricas"),
    ("Imágenes", "404 JPEG · 26 MB · EXIF: 0 (sin metadatos)"),
    ("Videos", "24 de 500 posts (4.8%)"),
    ("Analítica", "NINGUNA — sin GA, sin Meta Pixel, sin scripts externos"),
    ("robots/sitemap", "AUSENTES — soft-404 (HTML 200 en cualquier ruta)"),
    ("Espejo .org ↔ .pages.dev", "idéntico (SHA-256 a5734ae3b8a2…)"),
]

RIESGOS = [
    (".com no registrado", "El canonical apunta a un dominio inexistente → typosquatting / identidad rota", "Registrar el .com o corregir canonical a .org"),
    (".org a 1 año", "Expira 17-sep-2027", "Renovación automática + alerta"),
    ("Sin MX/CAA/HSTS", "Sin correo, sin restricción de CAs, HTTP degradable", "Añadir MX si se requiere; publicar CAA y HSTS"),
    ("robots/sitemap/404", "Indexación deficiente; cualquier ruta responde 200", "Publicar robots.txt/sitemap y un 404 real"),
    ("Archivo en una cuenta", "Dependencia de un solo proyecto Cloudflare", "Respaldo periódico del sitio y del JSON"),
]

VERIF_RES = [
    ("Página FB", "Verificada idéntica (ID, 36,000/367, categorías)"),
    ("Sitio / dominio", "Sin emails ni teléfonos en la web; .org registrado y .com libre (RDAP/DNS)"),
    ("Nodos Tuxtepec", "3 de 7 siguen públicos; 4 «no disponible» (incluidas las páginas atacantes)"),
    ("Autores", "Búsquedas por nombre devuelven candidatos; sin validación de identidad"),
    ("Instagram", "Bloqueado para extracción; cifras públicas marcadas parciales"),
    ("FB keyword-search", "Actor devuelve «empty/private» para todas las entidades"),
    ("Google actor", "HTTP 400 — sin resultados"),
]

# ---------- PDF ----------
dibuja_red(DIAG)
p = Informe("CONSOLIDADO — Memelero Oaxaqueño", "Reporte consolidado · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Reporte consolidado — documento de trabajo",
          "MEMELERO OAXAQUENO\nRED · INFRAESTRUCTURA · VERIFICACIÓN",
          "Un solo expediente: quién publica, cómo se sostiene técnicamente y qué resistió la verificación",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Contenido", "RED (nodos, autoría, comunidad, ejes) · INFRAESTRUCTURA (dominios, hosting, TLS) · VERIFICACIÓN con actores de Apify")])

p.h1("1. Resumen ejecutivo")
for t in [
    "Memelero Oaxaqueño es una página de sátira y noticias políticas de Oaxaca: 36,000 seguidores, 367 seguidos, 2-3 publicaciones diarias y tres firmas que sostienen el 45% del corpus (René Reyes JR, Abigail Torres, Romeo Zúñiga).",
    "Su red propia es pequeña y ordenada: página FB ↔ Instagram ↔ sitio archivo (Cloudflare Pages) ↔ «Revista El Memelero Oaxaqueño» ↔ #clubmemeleros. El engagement (media 153 likes / 82 shares por post) es compatible con audiencia orgánica, no con inflación artificial.",
    "El eje editorial es el gobierno de Oaxaca: Salomón Jara (142 posts), Morena (120), INE (91), Sheinbaum (62), con señalamientos a funcionarios (Jesús Romero, Saymi Pineda, Bogar Soto, Noé Jara) y al periodista asesinado Alejandro Leyva «El Moscardón».",
    "Vínculo Tuxtepec: Memelero ATACA a Fernando Huerta (dos columnas: sobreprecio de zapatos y 900 mil pesos a Karely Ruiz), mientras el expediente del ataque digital documenta que la red de El Blog del Capo lo SIRVE. Relación adversarial, sin un solo nodo compartido.",
    "Infraestructura: dominio memelerooaxaqueno.org registrado el 17-sep-2026 en Cloudflare Registrar; sitio en Cloudflare Pages (carga manual, certificados del 18-sep-2026); sin analítica, sin píxeles, sin correo. El .com citado en el canonical no está registrado.",
    "Verificación con Apify: la ficha de la página se reprodujo idéntica; 3 de 7 nodos del caso Tuxtepec siguen públicos (La Molienda 6 seguidores, Rustamoff @RustamoV, «Зеленый чай» 543) y 4 ya no están disponibles, incluidas las páginas atacantes.",
    "Lo que no pudo verificarse: administradores/operador de la página (sin dato público), lista de seguidores/seguidos y actividad de Instagram (bloqueada); los candidatos por nombre para los autores no se validaron como identidades.",
]:
    p.para("• " + t)

p.h1("2. Identidad y activos")
p.tabla(["Activo", "Identificador", "Estado", "Detalle"], ACTIVOS, [2.0, 2.5, 1.35, 4.35], fs=7.6)

p.h1("3. RED — nodos, autoría, comunidad y ejes")
p.h2("3.1 Nodos verificados")
p.tabla(["Nodo", "Identificador / volumen", "Papel y evidencia"], NODOS, [2.3, 2.6, 5.3], fs=7.6)
p.h2("3.2 Autoría")
p.tabla(["Firma", "Posts", "Ventana", "Temas dominantes"], AUTORES, [2.0, 0.9, 2.4, 4.9], fs=8.0)
p.h2("3.3 Comunidad y amplificación")
p.kv([("Seguidores / seguidos", "36,000 / 367 (FB); IG 114 / 271"),
      ("Muestra", f"{len(rec)} posts (20-sep → 16-oct) · {len(com)} comentarios / {len(uniq)} cuentas"),
      ("Interacción", f"likes {likes_tot:,} (media {media_l}, mediana {mediana_l}, máx {max_l:,}) · shares {shares_tot:,} (media {media_s})"),
      ("Spam detectado", f"{len(spam)} comentarios con gancho de «inbox»/inversión")])
p.h2("3.4 Ejes editoriales")
p.tabla(["Objetivo", "Menciones", "Tratamiento"],
        [("Salomón Jara", "142", "Corrupción, seguridad, nepotismo"), ("Morena", "120", "Partido/gobierno"),
         ("INE", "91", "Línea electoral"), ("Claudia Sheinbaum", "62", "Presidencia"),
         ("Jesús «el Vocho» Romero", "23", "Secretario de Gobierno"), ("Alejandro Leyva «El Moscardón»", "19", "Periodista asesinado"),
         ("Saymi «La Tía Pet» Pineda", "9", "Funcionaria"), ("Bogar Soto / Noé «el Miado» Jara", "4 / 7", "Crimen organizado / familia"),
         ("Guelaguetza · Istmo · Tehuantepec · Juchitán", "25 · 38 · 32 · 25", "Territorio y conflicto")],
        [3.2, 1.3, 5.7], fs=7.8)
p.h2("3.5 Tabla de aristas")
p.tabla(["Origen", "Destino", "Relación", "Sustento"], ARISTAS, [1.7, 2.3, 2.3, 3.9], fs=7.4)

p.need(120)
p.h1("4. Diagrama de la red")
p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.4, "Figura 1. Nodos verificados y vínculos documentados. Línea punteada = relación adversarial (no orgánica). "
                    "Operador/administradores no incluidos: sin dato público que los sustente.", align="L", new_x="LMARGIN", new_y="NEXT")

p.h1("5. INFRAESTRUCTURA — hosting, dominios y superficie")
p.h2("5.1 Hosting y despliegue")
p.kv(DESPLIEGUE)
p.h2("5.2 Dominios y DNS")
p.kv(DNS)
p.h2("5.3 TLS y cabeceras")
p.tabla(["Cabecera / atributo", "Valor observado"], CABECERAS, [2.6, 7.7], fs=8.0)
p.h2("5.4 Contenido del archivo")
p.kv(CONTENIDO)
p.h2("5.5 Huella operativa")
p.kv([("Cadencia", "mar 33 · abr 102 · may 73 · jun 66 · jul 75 · ago 103 · sep 48"),
      ("Horario", "15:00–22:00 CST (pico 19:00–20:00)"),
      ("Firmas", "224/500 (45%)"), ("Videos", "24/500 (4.8%)"),
      ("Medios", "Miniaturas desde scontent-*.fbcdn.net")])
p.h2("5.6 Riesgos y recomendaciones")
p.tabla(["Hallazgo", "Riesgo / lectura", "Acción"], RIESGOS, [1.9, 4.4, 4.0], fs=7.4)

p.h1("6. VERIFICACIÓN con actores de Apify")
p.tabla(["Consulta", "Resultado"], VERIF_RES, [2.6, 7.7], fs=8.0)
if CASO:
    p.h2("6.1 Nodos del caso Tuxtepec verificados por ID")
    p.tabla(["ID", "Nodo", "Estado", "Nombre devuelto", "Seguidores"], CASO,
            [2.05, 2.35, 1.30, 3.15, 1.40], fs=7.4)
    n_ok = sum(1 for x in CASO if x[2] == "EXISTE")
    n_na = sum(1 for x in CASO if x[2] == "NO DISPONIBLE")
    p.para(f"De {len(CASO)} nodos verificados por identificador, {n_ok} siguen públicos y {n_na} responden «no disponible»: "
           "las páginas atacantes del expediente Tuxtepec ya no son accesibles públicamente, mientras la página hermana y los perfiles identificados conservan métricas.")
if CAND:
    p.h2("6.2 Candidatos por nombre para los autores (NO validados)")
    p.tabla(["Autor (firma)", "Plataforma", "Perfil / nombre devuelto"], CAND[:26], [2.2, 1.5, 6.6], fs=7.2)
    p.para("Estos resultados provienen de búsqueda por nombre: pueden ser homónimos. No se usan como identificación de los columnistas; "
           "solo documentan la existencia de coincidencias y su plataforma.")

p.h1("7. Conclusiones")
for t in [
    "La red de Memelero es una operación editorial pequeña, orgánica y verificable: página, sitio, revista, comunidad y tres firmas. No hay indicios de granja de bots ni de inflación de seguidores.",
    "Su infraestructura es la de un proyecto Cloudflare Pages reciente (17-18 sep 2026), sin analítica ni correo, con un descuido claro: el canonical apunta a un .com no registrado.",
    "El vínculo con Tuxtepec es de confrontación, no de pertenencia: ataca a Huerta, a quien la red del Blog del Capo sirve; no comparte autores, marcas ni infraestructura.",
    "La verificación independiente confirmó la ficha de la página y el estado actual de los nodos del caso: las páginas atacantes fueron retiradas; La Molienda y los perfiles vinculados siguen en línea.",
    "Pendiente para cerrar el nivel «operador/administradores»: capturas de transparencia de la página o del panel de administración. Sin ese dato, el expediente se detiene en la capa pública.",
]:
    p.para("• " + t)

p.h1("8. Metodología y fuentes")
for t in [
    "Corpus: 500 posts de la página (25-mar → 17-sep-2026) y 404 imágenes con OCR; 60 posts recientes con métricas y 184 comentarios de los cinco posts top, vía API de scraping de terceros (17-oct-2026).",
    "Red: perfil y ficha de página (ID, seguidores, seguidos, categorías) + análisis de autoría, hashtags, menciones y aristas; diagrama propio.",
    "Infraestructura: dig/DNS, RDAP (Verisign y PIR), TLS (openssl), cabeceras HTTP, Wayback CDX API, proyecto y deployments de Cloudflare Pages.",
    "Verificación: 25 consultas a 10 actores de Apify + 7 nodos por ID + reintentos con timeout ampliado; vacíos y errores se registran como límites, no como refutaciones.",
    "No se afirma identidad civil de administradores ni columnistas; no se publican credenciales ni identificadores de cuenta de Cloudflare.",
]:
    p.para("• " + t)

pdf_path = f"{OUT}/{BASE}.pdf"
p.output(pdf_path)

# ---------- DOCX ----------
doc = docx_base("CONSOLIDADO — Memelero Oaxaqueño", "Reporte consolidado — red, infraestructura y verificación (corte 17-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — RED · INFRAESTRUCTURA · VERIFICACIÓN", size=18)
d_h(doc, "Un solo expediente: quién publica, cómo se sostiene técnicamente y qué resistió la verificación", size=11, color=(0x3C, 0x3C, 0x3C), space=0)
d_p(doc, f"Sujeto: Memelero Oaxaqueño — página FB ID 100087551287379 — Corte: {FECHA}")

d_h(doc, "1. Resumen ejecutivo")
for t in [
    "Página de sátira/noticias de Oaxaca: 36,000 seguidores, 367 seguidos, 2-3 posts diarios, tres firmas (René Reyes JR, Abigail Torres, Romeo Zúñiga).",
    "Red propia: FB ↔ Instagram ↔ sitio archivo ↔ Revista ↔ #clubmemeleros; engagement orgánico (media 153 likes / 82 shares).",
    "Eje: Jara 142 · Morena 120 · INE 91 · Sheinbaum 62; señalamientos a Romero, Pineda, Bogar Soto, Noé Jara y el caso Leyva «El Moscardón».",
    "Tuxtepec: ataca a Fernando Huerta; la red del Blog del Capo lo sirve. Relación adversarial, sin nodos compartidos.",
    "Infra: .org registrado 17-sep-2026 (Cloudflare), Pages con carga manual, sin analítica ni correo; el .com del canonical no existe.",
    "Verificación: ficha de página idéntica; 3 de 7 nodos Tuxtepec siguen públicos y 4 fueron retirados/ocultos.",
]:
    d_p(doc, "• " + t)

d_h(doc, "2. Identidad y activos")
d_tab(doc, ["Activo", "Identificador", "Estado", "Detalle"], ACTIVOS, [3.0, 3.8, 2.0, 7.8], fs=7.6)

d_h(doc, "3. RED — nodos, autoría, comunidad y ejes")
d_tab(doc, ["Nodo", "Identificador / volumen", "Papel y evidencia"], NODOS, [4.0, 4.6, 8.0], fs=7.6)
d_h(doc, "Autoría", size=12)
d_tab(doc, ["Firma", "Posts", "Ventana", "Temas"], AUTORES, [3.2, 1.2, 3.6, 8.6], fs=8.0)
d_h(doc, "Comunidad", size=12)
d_kv(doc, [("Seguidores / seguidos", "36,000 / 367 (FB); IG 114 / 271"),
           ("Muestra", f"{len(rec)} posts · {len(com)} comentarios / {len(uniq)} cuentas · spam {len(spam)}"),
           ("Interacción", f"likes {likes_tot:,} · shares {shares_tot:,} · media {media_l}/{media_s} · mediana {mediana_l}")])
d_h(doc, "Ejes editoriales", size=12)
d_tab(doc, ["Objetivo", "Menciones", "Tratamiento"],
      [("Salomón Jara", "142", "Corrupción/seguridad"), ("Morena", "120", "Partido/gobierno"), ("INE", "91", "Línea electoral"),
       ("Sheinbaum", "62", "Presidencia"), ("Jesús Romero", "23", "Secretario de Gobierno"), ("A. Leyva «El Moscardón»", "19", "Periodista asesinado"),
       ("Saymi Pineda", "9", "Funcionaria"), ("Bogar Soto / Noé Jara", "4 / 7", "Crimen organizado/familia"), ("Guelaguetza · Istmo · T. · Juchitán", "25·38·32·25", "Territorio")],
      [5.0, 2.0, 9.2], fs=8.0)
d_h(doc, "Tabla de aristas", size=12)
d_tab(doc, ["Origen", "Destino", "Relación", "Sustento"], ARISTAS, [2.6, 3.4, 3.6, 7.0], fs=7.4)

d_h(doc, "4. Diagrama de la red")
from docx.shared import Cm
doc.add_picture(DIAG, width=Cm(17.2))
d_p(doc, "Línea punteada = relación adversarial. Operador/administradores no incluidos: sin dato público.", bullet=False)

d_h(doc, "5. INFRAESTRUCTURA")
d_h(doc, "Hosting y despliegue", size=12)
d_kv(doc, DESPLIEGUE)
d_h(doc, "Dominios y DNS", size=12)
d_kv(doc, DNS)
d_h(doc, "TLS y cabeceras", size=12)
d_tab(doc, ["Cabecera / atributo", "Valor"], CABECERAS, [5.0, 10.6], fs=8.0)
d_h(doc, "Contenido del archivo", size=12)
d_kv(doc, CONTENIDO)
d_h(doc, "Riesgos y recomendaciones", size=12)
d_tab(doc, ["Hallazgo", "Riesgo / lectura", "Acción"], RIESGOS, [3.4, 7.2, 5.0], fs=7.4)

d_h(doc, "6. VERIFICACIÓN con actores de Apify")
d_tab(doc, ["Consulta", "Resultado"], VERIF_RES, [4.4, 11.2], fs=8.0)
if CASO:
    d_h(doc, "Nodos del caso Tuxtepec verificados por ID", size=12)
    d_tab(doc, ["ID", "Nodo", "Estado", "Nombre devuelto", "Seguidores"], CASO, [3.4, 4.2, 2.4, 4.2, 1.4], fs=7.4)
if CAND:
    d_h(doc, "Candidatos por nombre para los autores (NO validados)", size=12)
    d_tab(doc, ["Autor", "Plataforma", "Perfil / nombre devuelto"], CAND[:26], [3.6, 2.6, 9.4], fs=7.2)

d_h(doc, "7. Conclusiones")
for t in [
    "Operación editorial pequeña, orgánica y verificable; sin indicios de granja de bots.",
    "Infra Cloudflare Pages reciente, sin analítica ni correo; canonical apunta a un .com no registrado.",
    "Tuxtepec: confrontación, no pertenencia; sin infraestructura compartida.",
    "Verificación: ficha confirmada; páginas atacantes retiradas; La Molienda y perfiles siguen en línea.",
    "Pendiente: transparencia/administradores para cerrar el nivel «operador».",
]:
    d_p(doc, "• " + t, bullet=True)

d_h(doc, "8. Metodología y fuentes")
d_p(doc, "Corpus 500 posts + 404 imágenes OCR; 60 posts con métricas y 184 comentarios vía API de scraping (17-oct-2026). "
         "Red, infraestructura (DNS/RDAP/TLS/cabeceras/Wayback/Cloudflare) y verificación (25 consultas a 10 actores de Apify + 7 nodos por ID). "
         "Vacíos y errores se registran como límites, no como refutaciones.", bullet=True)

docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf_path, os.path.getsize(pdf_path))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("CASO:", len(CASO), "| CAND:", len(CAND), "| consultas:", len(a7.get('runs', [])) + len(a7b.get('runs', [])))
