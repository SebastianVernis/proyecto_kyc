#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dos dosieres consolidados de actores de Apify:
   reportes/TUXTEPEC_RED_CONSOLIDADO_APIFY.pdf/.docx
   reportes/MEMELERO_OAXAQUENO_APIFY.pdf/.docx
"""
import collections
import json
import os
import re

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab
from diagrama_red import dibuja_red

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
FECHA = "17 de octubre de 2026 — corte 22:10 CST"
DIAG = os.path.join(AQUI, "red_memelero.png")


def lim(t, n=220):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:n]


def corta(t, n=60):
    """Recorta en límite de palabra con elipsis."""
    full = lim(t, 1000)
    if len(full) <= n:
        return full
    cut = full[:n]
    i = cut.rfind(" ")
    return (cut[:i] if i > n * 0.5 else cut) + "…"


def plano(v):
    """Texto legible de un campo que puede venir como dict/lista de dicts."""
    if isinstance(v, list):
        return "; ".join(x for x in (plano(i) for i in v) if x)
    if isinstance(v, dict):
        return str(v.get("text") or v.get("name") or v.get("title") or "")
    return str(v or "")


def jload(name, default):
    try:
        return json.load(open(os.path.join(AQUI, name)))
    except Exception:
        return default


def estado_nodo(r):
    """(ID, nodo, estado, nombre, seguidores) a partir de un run de pages-scraper."""
    items = r.get("items") or []
    it = items[0] if items and isinstance(items[0], dict) else {}
    if it.get("error") == "not_available":
        est = "NO DISPONIBLE"
    elif it.get("title") or it.get("name"):
        est = "EXISTE"
    else:
        est = "SIN DATO"
    nom = it.get("title") or it.get("name") or "—"
    fol = it.get("followers")
    return (str(r.get("id")), corta(r.get("etiqueta", ""), 36), est, corta(nom, 46),
            (f"{fol:,}" if isinstance(fol, int) else "—"))


posts = json.load(open('/mnt/disco2/projects/memelero-gallery/posts.json'))
a1 = jload('a1_apify.json', {})
a3 = jload('a3_live.json', {})
a4 = jload('a4_socialfinder.json', {})
a5 = jload('a5_comments.json', {})
a6 = jload('a6_ig.json', {})
a7 = jload('a7_verify.json', {"runs": []})
a7b = jload('a7b_retry.json', {"runs": []})
a7c = jload('a7c_entities.json', {"runs": []})
a9 = jload('a9_tuxtepec.json', {"runs": []})

pg = a3['runs']['fb_page']['items'][0]
rec = [x for x in a3['runs']['fb_posts']['items'] if isinstance(x, dict)]


def cnt(p, k):
    v = p.get(k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            if 'count' in kk.lower():
                return int(vv or 0)
    return int(v or 0) if isinstance(v, (int, float)) else 0


L = [cnt(p, 'likes') for p in rec]
S = [cnt(p, 'shares') for p in rec]

# comentarios
com, spam, freq = [], [], collections.Counter()
for u, items in (a5.get('runs') or {}).items():
    for it in items:
        au = it.get('author') or {}
        if au.get('name'):
            t = re.sub(r'\s+', ' ', it.get('text') or '')
            com.append({'name': au['name'], 'txt': t[:220]})
            freq[au['name']] += 1
for x in com:
    if re.search(r'inbox|whatsapp|telegram|\bdm\b|bitcoin|crypto|inversi|pr[eé]stamo|ganar dinero|\+1\s?\d', x['txt'], re.I):
        spam.append(x)
uniq = {}
for x in com:
    uniq.setdefault(x['name'], x)

SHORT = {
    "apify~facebook-pages-scraper": "pages", "lexis-solutions~facebook-user-search-scraper": "user-search",
    "apify~facebook-search-scraper": "search", "tri_angle~social-media-finder": "social-finder",
    "apify~instagram-profile-scraper": "IG profile", "maximedupre~instagram-user-search-scraper": "IG user-search",
    "apify~instagram-search-scraper": "IG search", "data-slayer~instagram-search-users": "IG search-users",
    "vdrmota~contact-info-scraper": "contact-info", "apify~google-search-scraper": "google",
    "apify~facebook-posts-scraper": "posts", "apify~facebook-comments-scraper": "comments",
}


def verdicto(r):
    if r.get("error"):
        return "ERROR"
    its = [x for x in (r.get("items") or []) if isinstance(x, dict) and not x.get("error")]
    return "OK" if its else "VACÍO"


def fila_run(r, label=None):
    its = [x for x in (r.get("items") or []) if isinstance(x, dict) and not x.get("error")]
    ej = ""
    if its:
        it = its[0]
        ej = it.get('name') or it.get('title') or it.get('username') or it.get('url') or ''
    return (corta(label or r.get("etiqueta", ""), 48), SHORT.get(r.get("actor"), r.get("actor", "").split("~")[-1])[:16],
            str(r.get("n", 0)), verdicto(r), corta(ej, 48))


RUNS_ALL = a7.get("runs", []) + a7b.get("runs", [])
TUX_KEYS = ("Blog del Capo", "La Molienda", "Sol Villegas", "Cuentos de la Cuarta", "Gaby Delgado", "Fernando Huerta", "Red Tuxtepec")
RUNS = [r for r in RUNS_ALL if not any(k in r.get("etiqueta", "") for k in TUX_KEYS)]
TAB_RUNS = [fila_run(r) for r in RUNS]
TAB_EST = [estado_nodo(r) for r in a7c.get("runs", [])]
TAB_TUX = [(lim(r["etiqueta"], 44), "pages", str(r["n"]),
            ("NO DISPONIBLE" if estado_nodo(r)[2] == "NO DISPONIBLE" else "EXISTE"),
            lim(estado_nodo(r)[3], 44)) for r in a7c.get("runs", [])]
TAB_TUX += [fila_run(r, "FB entidad: " + r["etiqueta"].split(": ", 1)[-1]) for r in a7.get("runs", [])
            if r.get("etiqueta", "").startswith("FB página/entidad")
            and any(k in r.get("etiqueta", "") for k in TUX_KEYS)]
# La Molienda hoy: 8 piezas recuperadas + comentarios no accesibles
A9P = [x for x in ((a9.get("runs") or [{}])[0].get("items") or []) if isinstance(x, dict) and x.get("url") and not x.get("error")]
A9TAB = [(lim(x.get("time", "")[:10], 10), ("Reel" if "/reel/" in x.get("url", "") else "Post"),
          str(x.get("likes") or 0), str(x.get("shares") or 0),
          str(x.get("viewsCount") or x.get("videoPostViewCount") or 0), corta(x.get("text") or "", 56))
         for x in A9P]
if A9P:
    TAB_TUX.append(("La Molienda — posts (hoy)", "posts", str(len(A9P)), "OK",
                    f"{len(A9P)} piezas 08→11-oct · {sum(int(s) for _, _, _, s, _, _ in A9TAB):,} shares"))
TAB_TUX.append(("La Molienda — comentarios", "comments", "0", "VACÍO", "No accesibles («empty/private»)") )

# ---------- autores del corpus ----------
firmas = collections.Counter()
for p in posts:
    t = p.get('text') or ''
    for f, pat in (("René Reyes JR", r'Ren[eé]\s+Reyes\b'), ("Abigail Torres", r'Abigail\s+Torres'),
                   ("Romeo Zúñiga", r'Romeo\s+Z[uú][ñn]iga'), ("Equipo del Memelero", r'Equipo del Memelero')):
        if re.search(pat, t, re.I):
            firmas[f] += 1

# candidatos por nombre (verificación)
CAND = []
for r in RUNS:
    et = r.get("etiqueta", "")
    if et.startswith("13 redes"):
        for it in (r.get("items") or []):
            u = it.get("socialProfileUrl")
            if u and not any(x in u for x in ('github.com/topics', 'discord.com/invite', 'instagram.com/popular',
                                              'steamcommunity.com/profiles', 'youtube.com/results', 'twitch.tv/directory')):
                CAND.append((et.replace("13 redes: ", ""), it.get("social", ""), lim(u, 66)))
    if et.startswith("FB perfil (reintento)"):
        for it in (r.get("items") or []):
            if it.get("name"):
                CAND.append((et.replace("FB perfil (reintento): ", ""), "facebook",
                             lim(it["name"] + (" · ID " + str(it.get("userId")) if it.get("userId") else ""), 66)))

# posts top y cruce tuxtepec
idx = sorted(range(len(rec)), key=lambda i: L[i], reverse=True)[:5]
TOP = [(lim(rec[i].get('time', '')[:10], 10), lim(rec[i].get('text') or '', 62), f"{L[i]:,}", f"{S[i]:,}") for i in idx]
TUXPOSTS = []
for p in posts:
    t = p.get('text') or ''
    fecha = (p.get('date') or p.get('time') or '')[:10]
    if fecha in ('2026-04-27', '2026-09-02', '2026-06-16') and re.search(r'Huerta|Karely|LadyN|900 mil|zapato|Lisette|Ar[eé]chiga', t, re.I):
        TUXPOSTS.append((lim(p.get('date') or p.get('time') or '', 10), lim(t, 96)))
TUXPOSTS = TUXPOSTS[:6]

# =====================================================================
# DOSIER 2 — MEMELERO (datos de actores)
# =====================================================================
dibuja_red(DIAG)
p = Informe("APIFY — Memelero Oaxaqueño", "Datos de actores · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Dosier de datos — documento de trabajo",
          "MEMELERO OAXAQUENO\nCONSOLIDADO DE ACTORES DE APIFY",
          "Todo lo que devolvieron los actores: ficha de página, 60 posts con métricas, 184 comentarios, búsquedas de autores e Instagram",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuente", f"{len(RUNS)} corridas de actores registradas en esta sesión")])

p.h1("1. Ficha de página (facebook-pages-scraper)")
p.kv([("Título devuelto", lim(pg.get('title'), 90)),
      ("pageId", str(pg.get('pageId'))),
      ("Seguidores / seguidos", f"{pg.get('followers'):,} / {pg.get('followings'):,}"),
      ("Categorías", " · ".join(pg.get('categories') or [])),
      ("Intro", lim(pg.get('intro'), 120)),
      ("Sitios declarados", plano(pg.get('websites')) or "—"),
      ("Ciudad / origen", f"{plano(pg.get('current_city')) or '—'} · {plano(pg.get('hometown')) or '—'}"),
      ("Estudios / trabajo", f"{plano(pg.get('education')) or '—'} · {plano(pg.get('work')) or '—'}"),
      ("Relación", plano(pg.get('relationship')) or "—"),
      ("Otras redes", plano(pg.get('alternativeSocialMedia')) or "—")])

p.h1("2. Los 60 posts con métricas")
p.kv([("Likes / reacciones", f"{sum(L):,} (media {round(sum(L)/len(L),1)}, mediana {sorted(L)[len(L)//2]}, máx {max(L):,})"),
      ("Compartidos", f"{sum(S):,} (media {round(sum(S)/len(S),1)})"),
      ("Publicación", "2-3 diarios · pico 15:00–22:00 · 45% firmados"),
      ("Piezas con más tracción", "; ".join(f"{d}: {t} ({l} likes)" for d, t, l, s in TOP[:3]))])
p.h2("2.1 Top 5 por likes")
p.tabla(["Fecha", "Arranque del texto", "Likes", "Shares"], TOP, [1.1, 6.2, 1.0, 1.1], fs=7.4)

p.h1("3. Comentarios muestreados (facebook-comments-scraper)")
p.kv([("Comentarios", f"{len(com)} en 5 posts top"),
      ("Cuentas distintas", f"{len(uniq)}"),
      ("Spam / gancho", f"{len(spam)} comentarios con «inbox», inversión o cripto"),
      ("Más frecuentes", "; ".join(f"{k} ({v})" for k, v in freq.most_common(4)))])
for x in sorted(spam, key=lambda z: len(z['txt']), reverse=True)[:3]:
    p.para(f"• {lim(x['name'], 26)}: «{lim(x['txt'], 150)}»")

p.h1("4. Autoría: firmas y candidatos")
p.tabla(["Firma", "Posts (mención)", "Ventana", "Temas dominantes"],
        [("René Reyes JR", str(firmas.get("René Reyes JR", 0)), "mar→sep 2026", "Jara · Morena · INE · Sheinbaum"),
         ("Abigail Torres", str(firmas.get("Abigail Torres", 0)), "mar→sep 2026", "Jara · Morena · INE"),
         ("Romeo Zúñiga", str(firmas.get("Romeo Zúñiga", 0)), "mar→sep 2026", "INE · Sheinbaum · Jara")],
        [2.2, 2.0, 2.0, 4.1], fs=8.0)
p.para("Conteo por mención del nombre en el texto del corpus (500 posts). El informe RED usa conteo por firma editorial: 115 / 67 / 42.")
if CAND:
    p.h2("4.1 Candidatos por nombre (NO validados)")
    p.tabla(["Firma buscada", "Plataforma", "Perfil / nombre devuelto"], CAND[:24], [2.2, 1.5, 6.6], fs=7.2)
    p.para("Búsqueda por nombre: pueden ser homónimos. No se afirman como identidades de los columnistas.")

p.h1("5. Instagram y otras redes")
p.kv([("IG del sujeto", "@memelero_oaxaqueno — 114 seg · 271 sig · 1,430 posts (dato público)"),
      ("IG vía actores", "BLOQUEADO: profile/user-search devuelven vacío o error; search-users devuelve cuentas oaxaqueñas afines, no la exacta"),
      ("13 redes por autor", "; ".join(f"{a.split(': ')[-1]}: {sum(1 for x in CAND if x[0].startswith(a.split(': ')[-1]))} coincidencias" for a in sorted({x[0] for x in CAND if 'redes' in x[0]}) ) or "—")])

p.h1("6. Todas las corridas de actores")
p.tabla(["Consulta", "Actor", "N", "Veredicto", "Primer resultado"], TAB_RUNS, [2.4, 2.05, 0.5, 1.15, 4.5], fs=6.8)

p.need(120)
p.h1("7. Cruce Tuxtepec dentro del corpus")
if TUXPOSTS:
    p.tabla(["Fecha", "Pieza"], TUXPOSTS, [1.4, 8.9], fs=7.6)
p.para("Tres piezas mencionan Tuxtepec/Huerta: 27-abr (900 mil a Karely Ruiz), 02-sep (zapatos 200%) y 16-jun (LadyNarcos/Aréchiga). "
       "Son ataques a Fernando Huerta, no adhesiones a su red.")

p.h1("8. Diagrama y cierre")
p.image(DIAG, x=14, w=p.ancho)
p.ln(1)
for t in ["Los datos de actores son consistentes con una operación editorial orgánica: 36,000 seguidores, engagement medio-bajo y comentarios de audiencia real, con spam puntual.",
          "La cobertura de actores tiene dos huecos declarados: Instagram (bloqueo) y administradores de la página (sin dato público)."]:
    p.para("• " + t)

pdf = f"{OUT}/MEMELERO_OAXAQUENO_APIFY.pdf"
p.output(pdf)

doc = docx_base("APIFY — Memelero Oaxaqueño", "Consolidado de datos de actores (corte 17-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — DATOS DE ACTORES", size=18)
d_p(doc, f"Sujeto: página FB ID 100087551287379 — Corte: {FECHA} — {len(RUNS)} corridas")
d_h(doc, "1. Ficha de página")
d_kv(doc, [("pageId", str(pg.get('pageId'))), ("Seguidores / seguidos", f"{pg.get('followers'):,} / {pg.get('followings'):,}"),
           ("Categorías", " · ".join(pg.get('categories') or [])), ("Intro", lim(pg.get('intro'), 120)),
           ("Sitios", "; ".join(pg.get('websites') or []) or "—"),
           ("Ciudad / origen", f"{pg.get('current_city') or '—'} · {pg.get('hometown') or '—'}")])
d_h(doc, "2. Métricas de 60 posts")
d_kv(doc, [("Likes", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]} · máx {max(L):,}"),
           ("Shares", f"{sum(S):,} · media {round(sum(S)/len(S),1)}")])
d_tab(doc, ["Fecha", "Arranque", "Likes", "Shares"], TOP, [2.0, 9.6, 1.6, 1.8], fs=7.6)
d_h(doc, "3. Comentarios")
d_kv(doc, [("Total / cuentas", f"{len(com)} / {len(uniq)}"), ("Spam", str(len(spam)))])
d_h(doc, "4. Autoría")
d_tab(doc, ["Firma", "Posts", "Temas"], [(k, str(v), "Jara/Morena/INE") for k, v in firmas.items()], [4.0, 2.0, 9.6], fs=8.0)
if CAND:
    d_tab(doc, ["Firma buscada", "Plataforma", "Perfil / nombre"], CAND[:24], [3.6, 2.6, 9.4], fs=7.2)
d_h(doc, "5. Corridas de actores")
d_tab(doc, ["Consulta", "Actor", "N", "Veredicto", "Primer resultado"], TAB_RUNS, [4.2, 3.0, 0.9, 2.0, 5.5], fs=7.0)
d_h(doc, "6. Cruce Tuxtepec")
if TUXPOSTS:
    d_tab(doc, ["Fecha", "Pieza"], TUXPOSTS, [2.2, 13.4], fs=7.4)
doc.add_picture(DIAG, width=__import__('docx.shared', fromlist=['Cm']).Cm(17.2))
docx_path = f"{OUT}/MEMELERO_OAXAQUENO_APIFY.docx"
doc.save(docx_path)
print("MEMELERO:", pdf, os.path.getsize(pdf), "|", docx_path, os.path.getsize(docx_path))

# =====================================================================
# DOSIER 1 — TUXTEPEC
# =====================================================================
p2 = Informe("APIFY — Red Tuxtepec", "Datos de actores · Red Tuxtepec · página {p}/{nb}")
p2.portada("Dosier de datos — documento de trabajo",
           "RED TUXTEPEC\nCONSOLIDADO DE ACTORES DE APIFY",
           "La red del ataque digital a Lalo Ximénez: páginas, perfil responsable, amplificación y estado actual verificado por ID",
           [("Objeto", "El Blog del Capo · La Molienda · variante · Cuentos de la Cuarta · Sol Villegas"),
            ("Corte", FECHA),
            ("Fuentes", "Expediente del 11-oct-2026 + 7 nodos verificados por ID + corridas de actores de hoy")])

p2.h1("1. Resumen ejecutivo")
for t in [
    "La red se montó con antelación: Sol Villegas existe desde el 17-ago-2026 (cinco semanas antes del ataque); la página atacante se creó el 24-sep-2026 a las 09:24 y se renombró el 25-sep.",
    "Un solo perfil materializa el contenido: 61594823667553, creado el 24-sep-2026 (15 días al 10-oct), sin identidad verificable. La cuenta que administra y es propietaria de las tres páginas se presenta como «Iliana Herrera» (61593443505482), tratada como alias.",
    "El Blog del Capo (1381316491723323): 769 seguidores, 0 seguidos, categoría «Medios de comunicación», 10 piezas en 17 días, todas contra el mismo blanco: Eduardo «Lalo» Ximénez de Sandoval, con Emilio Montero como acompañante.",
    "El reel del 10-oct logró 1,385 reacciones, 77 comentarios y 293 compartidos sin un solo anuncio (6 consultas a la biblioteca de Meta, 0 pauta). La amplificación fue manual.",
    "Verificación de hoy (17-oct): 4 de 7 nodos ya no están disponibles, incluida la página atacante, su variante y el perfil responsable. La Molienda sigue pública con 6 seguidores y publicando (8 piezas nuevas del 8 al 11-oct, hasta 117 compartidos cada una); los perfiles Rustamoff (@RustamoV) y «Зеленый чай» conservan métricas.",
]:
    p2.para("• " + lim(t, 420))

p2.h1("2. Reparto de la operación")
p2.tabla(["Quién / qué", "ID", "Papel", "Sustento"], [
    ("Perfil responsable", "61594823667553", "Único nodo que publica: materializa el ataque", "Evidencia directa"),
    ("«Iliana Herrera» (alias)", "61593443505482", "Page Owner/Admin de las tres páginas; CP 68050; 7 entradas 24-sep→10-oct", "Evidencia indirecta"),
    ("El Blog del Capo", "1381316491723323", "Página atacante; 769 seg / 0 sig; 10 piezas", "Evidencia directa"),
    ("La Molienda", "1325966947268771", "Página hermana del mismo dueño; 3 seg / 0 sig", "Evidencia estructural"),
    ("El blog del Capo (variante)", "1383423591510549", "Duplicado de marca con ID distinto", "Evidencia estructural"),
    ("Cuentos de la Cuarta", "—", "Emula el comportamiento de la cabecera", "Evidencia estructural"),
    ("Sol Villegas", "—", "Página-puente; 1 seguidor; creada 17-ago-2026", "Evidencia estructural"),
    ("Rosaura Ramírez", "—", "Sigue a cabecera, emulada y Gaby Delgado", "Evidencia de comportamiento"),
    ("69 autores / 77 comentarios", "—", "Capa de amplificación manual", "Evidencia de comportamiento"),
    ("Gaby Delgado / Fernando Huerta", "—", "Dirección política a la que converge la red", "Hipótesis de autoría intelectual"),
], [2.6, 2.0, 4.6, 1.9], fs=7.2)

p2.h1("3. Cronología")
p2.tabla(["Fecha", "Hecho"], [
    ("17-ago-2026", "Se crea la página Sol Villegas (puente), cinco semanas antes del ataque."),
    ("24-sep-2026 09:24", "Se crea El Blog del Capo; renombrada el 25-sep (~15 h). El perfil responsable nace el mismo día."),
    ("24-sep → 10-oct", "7 entradas de actividad del perfil responsable, IP Uninet/Cablemas, coordenada 17.0606,-96.7254 (Zócalo de Oaxaca)."),
    ("10-oct-2026", "Reel «PACTO DE TERROR Y CAFÉ»: 1,385 reacciones · 77 comentarios · 293 compartidos · 0 pauta."),
    ("11-oct-2026", "Expediente: reparto de responsabilidades y límites de atribución."),
    ("17-oct-2026", "Verificación por ID: 4 de 7 nodos ya no disponibles; La Molienda (6 seg) y perfiles vinculados siguen en línea."),
], [2.6, 8.6], fs=7.8)

p2.h1("4. Contenido y amplificación")
p2.kv([("Piezas de la página", "10 en 17 días (3 reels + 5 posts + 2 sin texto recuperable)"),
       ("Blanco", "Eduardo «Lalo» Ximénez de Sandoval + Emilio Montero (AEPO)"),
       ("Métricas del reel", "1,385 reacciones · 77 comentarios · 293 compartidos · 10 s · público"),
       ("Pauta", "0 anuncios en 6 consultas (página, perfil y La Molienda; activos e inactivos)"),
       ("Comentaristas", "69 autores distintos; 74 «me gusta» en total; ninguno entre los 8 seguidores capturados")])
p2.tabla(["Comentarista (top)", "Likes", "Comentario"], [
    ("Jose Luis Jimenez Luis", "13", "«Ahhh que tiempos aquellos cuando te gustaban cafés caros…»"),
    ("Adán Reyes Hernández", "12", "«Deben regular la IA o Facebook debe prohibir este tipo de publicación»"),
    ("Jesus Felipe", "8", "«No sé burlen Lalo el amigo de los tux…»"),
    ("Keneth Miguel Sanchez Zurita", "3", "«Dicen que el miedo no anda en burro…»"),
    ("Luis Terán", "2", "«pinche guerra sucia!»"),
], [3.2, 0.9, 7.0], fs=7.6)
p2.para("Lectura del expediente: el público no compra el marco de la página; los dos comentarios más votados se burlan del blanco o acusan a la publicación de ser campaña sucia.")

p2.h1("5. Red de nodos y convergencia")
p2.tabla(["Cuenta", "Tipo / métrica", "Papel"], [
    ("El Blog del Capo", "Página · 769 seg · 0 sig", "Cabecera atacante"),
    ("La Molienda", "Página · 3 seg · 0 sig", "Hermana, mismo dueño"),
    ("El blog del Capo (variante)", "Página", "Duplicado de marca"),
    ("Cuentos de la Cuarta", "Página", "Emula a la cabecera"),
    ("Sol Villegas", "Página · 1 seg", "Puente; única seguidora común"),
    ("Dxandi 2.0 · Vicky de la Parra · Isabel Medina · Alejandra Álvarez · Abigall Gutiérrez · Relleno de puerco doña Camí", "Cuentas", "Seguidores visibles"),
    ("Gaby Delgado (2 cuentas) · Fernando Huerta", "Polos", "Dirección política en Tuxtepec"),
], [4.0, 2.9, 4.3], fs=7.4)
p2.para("Rasgos de red: 0 seguidos (solo emiten), nodo puente previo al ataque, grafías anómalas («Abigall», «Dxandi 2.0») y un ecosistema de un solo municipio.")

p2.h1("6. Consolidado de actores de Apify")
p2.h2("6.1 Lo que devolvieron los actores (histórico y hoy)")
p2.tabla(["Consulta", "Actor", "N", "Veredicto", "Resultado"], TAB_TUX, [2.6, 1.75, 0.55, 1.5, 4.4], fs=6.9)
p2.h2("6.2 Estado actual de los 7 nodos verificados por ID")
p2.tabla(["ID", "Nodo", "Estado", "Nombre devuelto", "Seg."], TAB_EST, [2.1, 2.3, 1.4, 3.5, 0.9], fs=7.2)
if A9TAB:
    p2.h2("6.3 La Molienda hoy: el nodo que sigue publicando")
    p2.tabla(["Fecha", "Tipo", "Likes", "Shares", "Views", "Arranque del texto"], A9TAB, [1.1, 0.8, 0.8, 0.9, 0.9, 6.0], fs=7.0)
    p2.para(f"Ocho piezas entre el 8 y el 11-oct-2026 con {sum(int(s) for _, _, _, s, _, _ in A9TAB):,} compartidos acumulados sobre una página de 6 seguidores: "
            "otra vez amplificación manual, no audiencia. Los comentarios de los reels no son accesibles («empty/private»).")

p2.h1("7. Estado, conclusiones y límites")
for t in [
    "La página atacante y el perfil responsable ya no están disponibles públicamente: la plataforma retiró u ocultó los nodos centrales después del 10-oct. La Molienda sobrevive como página hermana y sigue publicando (8 piezas, 08→11-oct), con amplificación manual y comentarios no accesibles.",
    "La convergencia política acredita a quién beneficia el ataque (Gaby Delgado / Fernando Huerta), no quién lo pagó ni quién lo ordenó: sin pauta no hay facturación y sin registros de administración no hay firma.",
    "«Iliana Herrera» se mantiene como alias: ninguna de las dos candidatas (Janeth Iliana Herrera Flores, Liliana Herrera Martínez) queda establecida como operadora.",
    "Los actores de búsqueda por nombre no devuelven páginas para las entidades de la red (vacío/privado): la verificación se sostiene por identificador, no por nombre.",
]:
    p2.para("• " + lim(t, 420))

p2.h1("8. Metodología")
p2.para("Expediente del 11-oct-2026 (capturas + OCR verificado a resolución completa) y verificación propia del 17-oct-2026: "
        "7 nodos consultados con el actor de páginas por ID, búsquedas por nombre con actores de Facebook, y corridas de posts/comentarios sobre el nodo que sigue público. "
        "Vacíos y «no disponible» se registran como estado, no como inexistencia.")

pdf2 = f"{OUT}/TUXTEPEC_RED_CONSOLIDADO_APIFY.pdf"
p2.output(pdf2)

doc2 = docx_base("APIFY — Red Tuxtepec", "Consolidado de datos de actores (corte 17-oct-2026)", FECHA)
d_h(doc2, "RED TUXTEPEC — DATOS DE ACTORES", size=18)
d_p(doc2, f"El Blog del Capo · La Molienda · variante · Cuentos de la Cuarta · Sol Villegas — Corte: {FECHA}")
d_h(doc2, "1. Reparto de la operación")
d_tab(doc2, ["Quién / qué", "ID", "Papel", "Sustento"], [
    ("Perfil responsable", "61594823667553", "Único que publica", "Directa"),
    ("«Iliana Herrera» (alias)", "61593443505482", "Page Owner de las tres páginas", "Indirecta"),
    ("El Blog del Capo", "1381316491723323", "Página atacante (769/0)", "Directa"),
    ("La Molienda", "1325966947268771", "Hermana (3/0)", "Estructural"),
    ("Variante", "1383423591510549", "Duplicado de marca", "Estructural"),
    ("Cuentos de la Cuarta / Sol Villegas", "—", "Emulación / puente", "Estructural"),
], [4.6, 3.6, 6.0, 2.0], fs=7.4)
d_h(doc2, "2. Cronología")
d_tab(doc2, ["Fecha", "Hecho"], [
    ("17-ago-2026", "Sol Villegas (puente)"), ("24-sep 09:24", "Nace El Blog del Capo y el perfil responsable"),
    ("24-sep→10-oct", "7 entradas con IP y CP"), ("10-oct", "Reel: 1,385/77/293, 0 pauta"),
    ("17-oct", "4/7 nodos no disponibles; La Molienda sigue (6 seg)")], [3.4, 12.2], fs=7.6)
d_h(doc2, "3. Métricas del reel")
d_kv(doc2, [("Reacciones / comentarios / shares", "1,385 / 77 / 293"), ("Pauta", "0 anuncios (6 consultas)"),
            ("Comentaristas", "69 autores; 74 me gusta")])
d_h(doc2, "4. Consolidado de actores")
d_tab(doc2, ["Consulta", "Actor", "N", "Veredicto", "Resultado"], TAB_TUX, [4.2, 2.9, 0.9, 2.4, 5.2], fs=7.0)
d_h(doc2, "5. Estado por ID")
d_tab(doc2, ["ID", "Nodo", "Estado", "Nombre devuelto", "Seg."], TAB_EST, [3.0, 4.4, 2.4, 4.4, 1.4], fs=7.2)
if A9TAB:
    d_h(doc2, "6. La Molienda hoy (8 piezas 08→11-oct)")
    d_tab(doc2, ["Fecha", "Tipo", "Likes", "Shares", "Views", "Texto"], A9TAB, [2.0, 1.2, 1.2, 1.4, 1.4, 8.4], fs=7.0)
    d_p(doc2, f"{sum(int(s) for _, _, _, s, _, _ in A9TAB):,} compartidos acumulados en una página de 6 seguidores: amplificación manual.", bullet=True)
d_h(doc2, "7. Límites")
d_p(doc2, "La convergencia política no acredita autoría ni financiamiento; «Iliana Herrera» es alias; los actores por nombre no devuelven las páginas de la red.", bullet=True)
docx2_path = f"{OUT}/TUXTEPEC_RED_CONSOLIDADO_APIFY.docx"
doc2.save(docx2_path)
print("TUXTEPEC:", pdf2, os.path.getsize(pdf2), "|", docx2_path, os.path.getsize(docx2_path))
print("RUNS:", len(RUNS), "| TAB_TUX:", len(TAB_TUX), "| CAND:", len(CAND), "| firmas:", dict(firmas))
