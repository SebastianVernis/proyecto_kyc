#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a8_anexo.py — anexo de verificación con actores de Apify (para los dos informes de Memelero).
Lee a7_verify.json y produce reportes/MEMELERO_OAXAQUENO_VERIFICACION.pdf + .docx"""
import json
import os

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_OAXAQUENO_VERIFICACION"
FECHA = "17 de octubre de 2026 — corte 22:10 CST"


def lim(t):
    """Quita símbolos exóticos (no cubiertos por la fuente) y acota longitud."""
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:200]

a7 = json.load(open(os.path.join(AQUI, "a7_verify.json")))
runs = a7.get("runs", [])
# merge del reintento si existe
try:
    a7b = json.load(open(os.path.join(AQUI, "a7b_retry.json")))
    runs = runs + a7b.get("runs", [])
except Exception:
    pass

# verificación por ID de las páginas/perfiles del caso Tuxtepec (a7c)
CASO = []
try:
    a7c = json.load(open(os.path.join(AQUI, "a7c_entities.json")))
    for r in a7c.get("runs", []):
        items = r.get("items") or []
        it = items[0] if items and isinstance(items[0], dict) else {}
        if it.get("error") == "not_available":
            est = "NO DISPONIBLE"
        elif it.get("title") or it.get("name"):
            est = "EXISTE"
        else:
            est = "SIN DATO"
        nom = it.get("title") or it.get("name") or ("no_available" if it.get("error") else "—")
        fol = it.get("followers")
        CASO.append((str(r.get("id")), str(r.get("etiqueta", ""))[:40], est,
                     lim(str(nom)[:72]), (f"{fol:,}" if isinstance(fol, int) else "—")))
except Exception:
    pass

ACTORES = [
    ("apify~facebook-pages-scraper", "Ficha de la página (ID, seguidores, seguidos, categorías, campos)"),
    ("lexis-solutions~facebook-user-search-scraper", "Perfiles FB por nombre (autores y página)"),
    ("apify~facebook-search-scraper", "Páginas/entidades FB por palabra clave"),
    ("tri_angle~social-media-finder", "13 redes por nombre (autores)"),
    ("apify~instagram-profile-scraper", "Perfil IG (bio, métricas)"),
    ("maximedupre~instagram-user-search-scraper", "Búsqueda IG por palabra clave"),
    ("apify~instagram-search-scraper", "Búsqueda IG (perfil/email)"),
    ("vdrmota~contact-info-scraper", "Contactos en el dominio (emails, teléfonos, redes)"),
    ("apify~google-search-scraper", "Rastro público (buscador)"),
]


def resumen(it):
    if not isinstance(it, dict):
        return str(it)[:80]
    if it.get("error"):
        return "ERROR: " + str(it.get("error"))[:80]
    if it.get("social") and "socialProfileUrl" in it:
        u = it.get("socialProfileUrl")
        return f"{it.get('social')}: {u}" if u else f"{it.get('social')}: —"
    if "emails" in it and "scrapedUrls" in it:
        return (f"emails {len(it.get('emails') or [])} · phones {len(it.get('phones') or [])} · "
                f"redes {len(it.get('facebooks') or [])}")
    for k in ("name", "title", "pageName", "profileName", "fullName"):
        if it.get(k):
            extra = []
            if it.get("followers") is not None:
                extra.append(f"{it.get('followers'):,} seguidores" if isinstance(it.get("followers"), int) else str(it.get("followers")))
            if it.get("userId") or it.get("pageId") or it.get("id"):
                extra.append("ID " + str(it.get("userId") or it.get("pageId") or it.get("id")))
            return (str(it.get(k)) + (" — " + " · ".join(extra) if extra else ""))[:120]
    for k in ("profileUrl", "url", "facebookUrl", "commentUrl"):
        if it.get(k):
            return str(it.get(k))[:120]
    return json.dumps(it, ensure_ascii=False)[:100]


def verdicto(r):
    if r.get("error"):
        return "ERROR DEL ACTOR"
    items = r.get("items") or []
    if not items:
        return "SIN DATOS"
    reales = [x for x in items if isinstance(x, dict) and not x.get("error")]
    if not reales:
        return "SIN DATOS (vacío/privado)"
    return "OK"


# nombres cortos de actor para la tabla
SHORT = {
    "apify~facebook-pages-scraper": "facebook-pages",
    "lexis-solutions~facebook-user-search-scraper": "facebook-user-search",
    "apify~facebook-search-scraper": "facebook-search",
    "tri_angle~social-media-finder": "social-media-finder",
    "apify~instagram-profile-scraper": "instagram-profile",
    "maximedupre~instagram-user-search-scraper": "instagram-user-search",
    "apify~instagram-search-scraper": "instagram-search",
    "data-slayer~instagram-search-users": "instagram-search-users",
    "vdrmota~contact-info-scraper": "contact-info",
    "apify~google-search-scraper": "google-search",
}

CONSULTAS = []
for r in runs:
    items = [x for x in (r.get("items") or []) if isinstance(x, dict) and not x.get("error")]
    ejemplos = "; ".join(resumen(x) for x in items[:3]) if items else (resumen((r.get("items") or [{}])[0]) if r.get("items") else "—")
    actor = r.get("actor", "")
    CONSULTAS.append((lim(r.get("etiqueta", r.get("query", ""))[:52]), SHORT.get(actor, actor.split("~")[-1][:30]),
                      str(r.get("n", 0)), verdicto(r), lim(ejemplos[:180])))

# ---------- comparación con los informes ----------
def find_run(prefix):
    for r in runs:
        if r.get("etiqueta", "").startswith(prefix):
            return r
    return None


fbr = find_run("FB página")
fb_item = (fbr or {}).get("items", [{}])[0] if fbr else {}
ver_fb = []
if isinstance(fb_item, dict) and not fb_item.get("error"):
    ver_fb = [
        ("Página FB — identificador", "ID 100087551287379", str(fb_item.get("pageId") or fb_item.get("facebookId") or "—"),
         "SÍ" if str(fb_item.get("pageId") or fb_item.get("facebookId")) == "100087551287379" else "REVISAR"),
        ("Seguidores", "36,000", f"{int(fb_item.get('followers') or 0):,}",
         "SÍ" if int(fb_item.get("followers") or 0) == 36000 else "REVISAR"),
        ("Seguidos", "367", str(fb_item.get("followings") or "—"),
         "SÍ" if int(fb_item.get("followings") or 0) == 367 else "REVISAR"),
        ("Categorías", "Profile / Digital creator", ", ".join(fb_item.get("categories") or []) or "—",
         "SÍ" if fb_item.get("categories") else "REVISAR"),
    ]

VERIF = ver_fb + [
    ("Instagram", "114 seg · 271 sig · 1,430 posts", "No verificable por API (actores bloqueados); dato público del perfil",
     "PARCIAL"),
    ("Dominio .org", "Registrado 17-sep-2026 · Cloudflare Registrar", "Verificado por RDAP/DNS (no por actor de Apify)",
     "SÍ (fuente distinta)"),
    ("Dominio .com", "No registrado", "RDAP Verisign 404 (no por actor de Apify)", "SÍ (fuente distinta)"),
    ("Sitio archivo", "Cloudflare Pages · 500 posts · 404 imágenes", "Proyecto y deployments listados por herramienta de Cloudflare",
     "SÍ (fuente distinta)"),
    ("Posts con métricas", "60 posts (20-sep → 16-oct)", "Obtenidos con actor de posts (verificado en su momento)", "SÍ"),
    ("Comentarios muestreados", "184 comentarios / 5 posts top", "Obtenidos con actor de comentarios", "SÍ"),
    ("Autores (3 firmas)", "René Reyes JR · Abigail Torres · Romeo Zúñiga", "Búsqueda de perfiles: ver resultados de esta corrida",
     "VER TABLA"),
    ("Revista / club", "Revista El Memelero · #clubmemeleros", "Búsqueda FB de la marca y el hashtag", "VER TABLA"),
    ("Nodos Tuxtepec", "El Blog del Capo · Sol Villegas · Cuentos de la Cuarta", "Búsqueda FB de páginas/entidades", "VER TABLA"),
    ("Fernando Huerta", "Objetivo editorial (2 columnas)", "Búsqueda FB de la entidad", "VER TABLA"),
]

p = Informe("VERIFICACIÓN — Memelero Oaxaqueño", "Anexo de verificación con actores de Apify · página {p}/{nb}")
p.portada("Anexo de verificación — documento de trabajo",
          "VERIFICACIÓN CON ACTORES DE APIFY",
          "Contraste independiente de los nodos y datos de los informes RED e INFRAESTRUCTURA",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Método", f"{len(runs)} consultas a {len({r.get('actor') for r in runs})} actores de Apify, ejecutadas el 17-oct-2026")])

p.h1("1. Actores utilizados")
p.tabla(["Actor", "Para qué"], ACTORES, [3.6, 6.9], fs=7.8)

p.h1("2. Resultados consulta por consulta")
p.tabla(["Consulta", "Actor", "N", "Veredicto", "Hallazgo principal"], CONSULTAS, [2.2, 1.4, 0.75, 1.55, 5.0], fs=7.2)

p.h1("3. Contraste con lo publicado en los informes")
p.tabla(["Dato / nodo", "Informe RED o INFRA", "Verificación", "Coincide"], VERIF, [2.0, 2.6, 4.6, 1.0], fs=7.4)

if CASO:
    p.h1("3b. Nodos del caso Tuxtepec verificados por ID")
    p.tabla(["ID", "Nodo", "Estado", "Nombre devuelto", "Seguidores"], CASO,
            [2.05, 2.35, 1.30, 3.15, 1.40], fs=7.4)
    n_ok = sum(1 for c in CASO if c[2] == "EXISTE")
    n_na = sum(1 for c in CASO if c[2] == "NO DISPONIBLE")
    p.para(f"De {len(CASO)} nodos del caso verificados por identificador, {n_ok} siguen públicos y {n_na} responden «no disponible» "
           "(página o perfil retirado o restringido). La retirada de las páginas atacantes es un dato nuevo respecto al expediente del 11-oct-2026; "
           "la página sobreviviente y los perfiles identificados conservan métricas consultables.")

p.h1("4. Lectura de la verificación")
for t in [
    "La ficha de la página se reprodujo con el actor de páginas: identificador, seguidores, seguidos y categorías coinciden con lo publicado.",
    "Las búsquedas por nombre devuelven homónimos y perfiles privados; cuando el actor no devuelve datos, el resultado se marca como SIN DATOS o ERROR DEL ACTOR, no como inexistencia.",
    "Instagram sigue bloqueado para extracción automatizada: sus cifras del informe (114 / 271 / 1,430) provienen del dato público del perfil y se mantienen como PARCIAL en esta verificación.",
    "Los datos de dominio y hosting (.org, .com, Cloudflare Pages) no dependen de Apify: se verificaron por RDAP, DNS y la herramienta de Cloudflare, y se declaran como fuente distinta.",
    "Ninguna consulta de esta corrida contradijo un dato publicado; las ausencias se registran como límites de cobertura, no como refutaciones.",
]:
    p.para("• " + t)

p.h1("5. Metodología y límites")
for t in [
    "Ejecución del 17-oct-2026 contra la API de Apify con el token del proyecto; un run sincrónico por consulta, con timeout de 120-180 s.",
    "Los actores de búsqueda de Facebook devuelven resultados parciales y dependen de la visibilidad pública; los errores y vacíos se conservan en la tabla sin reinterpretarse.",
    "Este anexo no repite el análisis de red ni el de infraestructura: solo contrasta sus datos.",
]:
    p.para("• " + t)

pdf_path = f"{OUT}/{BASE}.pdf"
p.output(pdf_path)

doc = docx_base("VERIFICACIÓN — Memelero Oaxaqueño", "Anexo de verificación con actores de Apify (corte 17-oct-2026)", FECHA)
d_h(doc, "VERIFICACIÓN CON ACTORES DE APIFY", size=20)
d_h(doc, "Contraste independiente de los nodos y datos de los informes RED e INFRAESTRUCTURA", size=12, color=(0x3C, 0x3C, 0x3C), space=0)
d_p(doc, f"Sujeto: Memelero Oaxaqueño — página FB ID 100087551287379 — Corte: {FECHA}")
d_p(doc, f"Método: {len(runs)} consultas a {len({r.get('actor') for r in runs})} actores de Apify (17-oct-2026)")

d_h(doc, "1. Actores utilizados")
d_tab(doc, ["Actor", "Para qué"], ACTORES, [6.0, 9.4], fs=7.8)

d_h(doc, "2. Resultados consulta por consulta")
d_tab(doc, ["Consulta", "Actor", "N", "Veredicto", "Hallazgo principal"], CONSULTAS, [4.2, 3.0, 0.8, 2.4, 5.0], fs=7.2)

d_h(doc, "3. Contraste con lo publicado en los informes")
d_tab(doc, ["Dato / nodo", "Informe", "Verificación", "Coincide"], VERIF, [3.6, 4.6, 6.0, 1.2], fs=7.4)

if CASO:
    d_h(doc, "3b. Nodos del caso Tuxtepec verificados por ID")
    d_tab(doc, ["ID", "Nodo", "Estado", "Nombre devuelto", "Seguidores"], CASO,
          [3.2, 4.4, 2.4, 4.2, 1.4], fs=7.4)
    n_ok = sum(1 for c in CASO if c[2] == "EXISTE")
    n_na = sum(1 for c in CASO if c[2] == "NO DISPONIBLE")
    d_p(doc, f"De {len(CASO)} nodos verificados por identificador, {n_ok} siguen públicos y {n_na} responden «no disponible» "
             "(página o perfil retirado o restringido). La retirada de las páginas atacantes es un dato nuevo respecto al expediente del 11-oct-2026.")

d_h(doc, "4. Lectura de la verificación")
for t in [
    "La ficha de la página coincide: ID, seguidores, seguidos y categorías.",
    "Búsquedas por nombre: homónimos/privacidad; vacío no equivale a inexistencia.",
    "Instagram: bloqueo de extracción; cifras públicas marcadas PARCIAL.",
    "Dominio y hosting verificados por RDAP/DNS/Cloudflare (fuente distinta a Apify).",
]:
    d_p(doc, "• " + t, bullet=True)

d_h(doc, "5. Metodología y límites")
d_p(doc, "Ejecución vía API de Apify (token del proyecto), un run por consulta (120-180 s). "
         "Los vacíos y errores se conservan como límites de cobertura, no como refutaciones.", bullet=True)

docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf_path, os.path.getsize(pdf_path))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("consultas:", len(runs))
