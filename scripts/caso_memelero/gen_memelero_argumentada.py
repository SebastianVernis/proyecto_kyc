#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memelero — red argumentada: nodos, conexiones y generadores de comentarios.
Sin web ni dominio. Salida: reportes/MEMELERO_RED_ARGUMENTADA.pdf + .docx
"""
import collections
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_RED_ARGUMENTADA"
FECHA = "18 de octubre de 2026 — corte 01:30 CST"
DIAG = os.path.join(AQUI, "red_memelero_argumentada.png")


def lim(t, n=230):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:n]


def plano(v):
    if isinstance(v, list):
        return "; ".join(x for x in (plano(i) for i in v) if x)
    if isinstance(v, dict):
        return str(v.get("text") or v.get("name") or v.get("title") or "")
    return str(v or "")


def jload(n, d):
    try:
        return json.load(open(os.path.join(AQUI, n)))
    except Exception:
        return d


a3 = jload("a3_live.json", {})
a5 = jload("a5_comments.json", {})
a10b = jload("a10b_fans.json", {"runs": []})
posts = json.load(open('/mnt/disco2/projects/memelero-gallery/posts.json'))
pg = a3["runs"]["fb_page"]["items"][0]
rec = [x for x in a3["runs"]["fb_posts"]["items"] if isinstance(x, dict)]


def C(p, k):
    v = p.get(k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            if "count" in kk.lower():
                return int(vv or 0)
    try:
        return int(v or 0)
    except Exception:
        return 0


L = [C(p, "likes") for p in rec]
S = [C(p, "shares") for p in rec]

# --- comentarios por post + cuentas
com, por_post = [], []
for url, items in (a5.get("runs") or {}).items():
    post = next((p for p in rec if p.get("url") == url), {})
    lk = sum(int(i.get("likesCount") or 0) for i in items)
    top = max(items, key=lambda i: int(i.get("likesCount") or 0)) if items else {}
    por_post.append((lim((post.get("time") or "")[:10], 10), lim(re.sub(r"\s+", " ", post.get("text") or ""), 62),
                     str(len(items)), f"{lk:,}", lim((top.get("author") or {}).get("name") or "—", 22),
                     str(int(top.get("likesCount") or 0))))
    for it in items:
        au = it.get("author") or {}
        if au.get("name"):
            com.append({"name": au["name"], "likes": int(it.get("likesCount") or 0),
                        "text": re.sub(r"\s+", " ", it.get("text") or "").strip()})
uniq_com = {x["name"] for x in com}
freq = collections.Counter(x["name"] for x in com)
likes_by = collections.Counter()
for x in com:
    likes_by[x["name"]] += x["likes"]
top_freq = [(k, str(v)) for k, v in freq.most_common(8)]
top_likes_c = [(lim(k, 26), str(v)) for k, v in likes_by.most_common(6)]
top_textos = [(str(x["likes"]), lim(x["name"], 24), lim(x["text"], 90) or "— (sticker/emoji)") for x in
              sorted(com, key=lambda z: z["likes"], reverse=True)[:6]]
vacios = sum(1 for x in com if not x["text"])
enlaces = sum(1 for x in com if "http" in x["text"])
top10 = sum(v for _, v in freq.most_common(10))
concentracion = round(100 * top10 / len(com), 1)

reac = []
for r in a10b.get("runs", []):
    for it in r.get("items", []):
        if isinstance(it, dict) and it.get("name"):
            reac.append((it["name"], (it.get("reaction") or "like").lower()))
uniq_reac = {x[0] for x in reac}
tipos = collections.Counter(x[1] for x in reac)
cruce = uniq_com & uniq_reac

firmas = collections.Counter()
for p in posts:
    t = p.get("text") or ""
    for f, pat in (("René Reyes JR", r"Ren[eé]\s+Reyes\b"), ("Abigail Torres", r"Abigail\s+Torres"),
                   ("Romeo Zúñiga", r"Romeo\s+Z[uú][ñn]iga")):
        if re.search(pat, t, re.I):
            firmas[f] += 1


def n_post(pat):
    return sum(1 for p in posts if re.search(pat, p.get("text") or "", re.I))


CLUB = n_post(r"#clubmemeleros")
REVISTA = n_post(r"Revista|El Memelero")
PORTADAS = n_post(r"[Pp]ortada|Edici[oó]n")

idx = sorted(range(len(rec)), key=lambda i: L[i], reverse=True)[:5]
TOP = [(lim(rec[i].get("time", "")[:10], 10), lim(rec[i].get("text") or "", 55), f"{L[i]:,}", f"{S[i]:,}") for i in idx]

NODOS = [
    ("Página Facebook", "Nodo núcleo", "ID 100087551287379 · 36,000 seguidores · 367 seguidos · 2-3 posts/día", "Apify pages-scraper"),
    ("Instagram", "Nodo espejo", "@memelero_oaxaqueno · 114 seg · 1,430 posts · declarado como website de la página", "Perfil público + campo websites"),
    ("Revista El Memelero", "Marca editorial", f"Portadas numeradas (≥247) · {REVISTA} posts la mencionan", "OCR de imágenes + corpus"),
    ("#clubmemeleros", "Comunidad de marca", f"{CLUB} posts con el hashtag", "Corpus 500 posts"),
    ("Firmas", "Autoría", f"René {firmas.get('René Reyes JR',0)} · Abigail {firmas.get('Abigail Torres',0)} · Romeo {firmas.get('Romeo Zúñiga',0)} posts", "Corpus 500 posts"),
    ("Audiencia", "Capa de respuesta", f"{len(uniq_reac)} cuentas en reacciones · {len(uniq_com)} en comentarios", "Apify likes/comments-scraper"),
]

CONEX = [
    ("Página FB", "Instagram", "Enlace declarado por la propia página", "El campo «websites» del perfil devuelve instagram.com/memelero_oaxaqueno; mismo handle", "DIRECTA (fuente primaria)"),
    ("Página FB", "Revista El Memelero", "Marca editorial propia", f"{PORTADAS} piezas con portada/edición numerada y {REVISTA} menciones a «Revista/El Memelero» en 500 posts", "DIRECTA (corpus)"),
    ("Página FB", "#clubmemeleros", "Comunidad de marca", f"{CLUB} de 500 posts usan el hashtag; no existe cuenta aparte del club", "DIRECTA (corpus)"),
    ("Página FB", "René / Abigail / Romeo", "Autoría firmada", f"228 de 500 posts mencionan a alguno; firmas dentro del texto, no en campo aparte", "DIRECTA (contenido)"),
    ("Página FB", "Audiencia", "Amplificación", "36,000 seguidores; 231 reacciones y 184 comentarios medidos en posts top", "DIRECTA (métricas)"),
    ("Instagram", "Página FB", "Retorno del enlace", "No verificable: el actor de IG está bloqueado y el perfil no expone bio en la extracción", "NO VERIFICADA"),
    ("Revista", "#clubmemeleros", "Co-marca", "Ambas viven en el mismo corpus y público, pero no hay cuenta/URL independiente que las una", "INDIRECTA (co-branding)"),
    ("Firmas", "Personas", "Identidad civil", "Los candidatos por nombre no se validaron (homónimos); la firma es editorial", "NO VERIFICADA (identidad)"),
]

AFIRMACIONES = [
    ("Seguidores de la página", "36,000", "Apify pages-scraper + perfil público", "CONFIRMADO"),
    ("Lista nominal de seguidores", "no accesible", "7 actores; «no followers to show»", "NO VERIFICABLE"),
    ("Seguidores de Instagram", "114", "Perfil público", "CONFIRMADO"),
    ("Posts del corpus", "500", "Archivo local + posts-scraper", "CONFIRMADO"),
    ("Métricas de 60 posts", "9,209 likes · 4,907 shares", "Apify posts-scraper (16-oct)", "CONFIRMADO"),
    ("Comentarios muestreados", "184 (174 cuentas)", "Apify comments-scraper (5 posts top)", "CONFIRMADO"),
    ("Reacciones muestreadas", "231 (226 cuentas)", "Apify likes-scraper (3 posts top)", "CONFIRMADO"),
    ("Generadores de comentarios", "distribuidos (top 10 = 10.9%)", "Apify comments-scraper", "CONFIRMADO (muestra)"),
    ("Autores", "3 firmas", "Corpus (mención del nombre)", "CONFIRMADO (conteo variable ±4)"),
]


def diag(path):
    W, H = 1680, 900
    img = Image.new("RGB", (W, H), "#0F1B33")
    d = ImageDraw.Draw(img)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 25)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 21)
    except Exception:
        fb = f = fs = ImageFont.load_default()

    def caja(x, y, w, h, texto, color, fuente=f):
        d.rounded_rectangle([x, y, x + w, y + h], 18, fill=color, outline="#0B1226", width=3)
        bb = d.multiline_textbbox((0, 0), texto, font=fuente, spacing=6, align="center")
        d.multiline_text((x + (w - (bb[2] - bb[0])) / 2, y + (h - (bb[3] - bb[1])) / 2), texto,
                         font=fuente, fill="#FFFFFF", spacing=6, align="center")

    def flecha(x1, y1, x2, y2, color="#5B7BB5", w=3, etiqueta=None):
        import math
        d.line([x1, y1, x2, y2], fill=color, width=w)
        ang = math.atan2(y2 - y1, x2 - x1)
        for s in (0.45, -0.45):
            d.line([x2, y2, x2 - 16 * math.cos(ang + s), y2 - 16 * math.sin(ang + s)], fill=color, width=w)
        if etiqueta:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            d.text((mx - 48, my - 30), etiqueta, font=fs, fill="#C7D6EE")

    d.text((40, 28), "RED DE MEMELERO OAXAQUENO — nodos y conexiones argumentadas", font=fb, fill="#FFFFFF")
    d.text((40, 78), "Cada arista se sostiene en una fuente primaria; lo no documentado se marca como tal", font=fs, fill="#A9BEE0")

    caja(560, 160, 560, 130, "PÁGINA FACEBOOK\nID 100087551287379\n36,000 seg · 367 sig", "#1F4FA8", fb)
    y2 = 380
    caja(120, y2, 330, 120, "INSTAGRAM\n@memelero_oaxaqueno\n114 seg · 1,430 posts", "#2E6B57")
    caja(520, y2, 340, 120, "REVISTA\nEl Memelero\nportadas ≥247", "#2E6B57")
    caja(940, y2, 350, 120, "#CLUBMEMELEROS\n" + str(CLUB) + " posts\ncomunidad de marca", "#2E6B57")
    flecha(285, 292, 285, y2 - 6, etiqueta="website")
    flecha(690, 292, 690, y2 - 6, etiqueta="portadas")
    flecha(1115, 292, 1115, y2 - 6, etiqueta="hashtag")
    y3 = 600
    caja(360, y3, 300, 110, "RENÉ REYES JR\n" + str(firmas.get("René Reyes JR", 0)) + " posts", "#6B4E9B")
    caja(690, y3, 300, 110, "ABIGAIL TORRES\n" + str(firmas.get("Abigail Torres", 0)) + " posts", "#6B4E9B")
    caja(1020, y3, 300, 110, "ROMEO ZÚÑIGA\n" + str(firmas.get("Romeo Zúñiga", 0)) + " posts", "#6B4E9B")
    for x in (510, 840, 1170):
        flecha(840, 506, x, y3 - 6, "#7E67B0", etiqueta="firmas" if x == 510 else None)
    caja(540, 770, 600, 100, f"AUDIENCIA\n{len(uniq_reac)} cuentas en reacciones · {len(uniq_com)} en comentarios", "#8B6B2E")
    for x in (510, 840, 1170):
        flecha(x, 712, 840, 764, "#B08A3E", 2)
    img.save(path)


diag(DIAG)

p = Informe("MEMELERO — RED ARGUMENTADA", "Red argumentada · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Informe de verificación — documento de trabajo",
          "MEMELERO OAXAQUENO\nNODOS, CONEXIONES Y COMENTARIOS",
          "Cada vínculo con su evidencia; quién genera la conversación y con qué concentración",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuentes", "Apify (page, posts, comments, reactions) · corpus de 500 posts · OCR de portadas"),
           ("Criterio", "Fuerza del vínculo: directa (fuente primaria), indirecta (co-marca) o no verificada")])

p.h1("1. Resumen")
for t in [
    f"La red tiene seis nodos: página (36,000 seguidores), Instagram (114), Revista El Memelero, {CLUB} posts con #clubmemeleros, tres firmas y la audiencia que responde.",
    "Conexión más fuerte: la propia página declara su Instagram en el campo «websites»; no es una inferencia, es un dato del perfil.",
    f"La Revista y el club se sostienen en el corpus: {PORTADAS} piezas con portada/edición numerada y {CLUB} posts con el hashtag. No existe cuenta aparte de la revista ni del club.",
    f"Comentarios: 184 en 5 posts top, de 174 cuentas distintas. El top 10 de cuentas genera 20 comentarios ({concentracion}%): no hay un generador dominante; la conversación está distribuida.",
    "Los posts que más comentarios atraen son los de confrontación directa (Fuera Salomón, N4rc0-Pastor, SEP/educación); el de menor tracción fue el de Noé Jara (6).",
    "Límite: lista nominal de seguidores no pública; los conteos y la conversación pública sí están verificados.",
]:
    p.para("• " + t)

p.h1("2. Ficha verificada")
p.kv([("Título devuelto", lim(pg.get("title"), 90)),
      ("pageId", str(pg.get("pageId"))),
      ("Seguidores / seguidos", f"{pg.get('followers'):,} / {pg.get('followings'):,}"),
      ("Categorías", " · ".join(pg.get("categories") or [])),
      ("Intro", lim(pg.get("intro"), 130)),
      ("Ciudad / origen", f"{plano(pg.get('current_city')) or '—'} · {plano(pg.get('hometown')) or '—'}"),
      ("Estudios", plano(pg.get("education")) or "—"),
      ("Relación", plano(pg.get("relationship")) or "—")])

p.h1("3. Nodos y su evidencia")
p.tabla(["Nodo", "Tipo", "Evidencia", "Fuente"], NODOS, [2.0, 1.8, 5.2, 2.6], fs=7.4)

p.h1("4. Conexiones argumentadas")
p.tabla(["Origen", "Destino", "Vínculo", "Evidencia", "Fuerza"], CONEX, [1.7, 1.9, 1.8, 4.4, 1.8], fs=7.0)
p.para("Lectura: la red es un sistema de marca (página → IG/Revista/club) con autoría interna y una audiencia que responde. "
       "No hay conexiones con terceros: cualquier vínculo externo requeriría una fuente primaria que aquí no existe.")
p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.2, "Figura 1. Nodos y aristas. Etiquetas: website (enlace declarado), portadas (marca editorial), hashtag (comunidad), firmas (autoría).",
             align="L", new_x="LMARGIN", new_y="NEXT")

p.need(130)
p.h1("5. Generadores de comentarios")
p.h2("5.1 Por publicación")
p.tabla(["Fecha", "Pieza", "Comentarios", "Likes en comentarios", "Comentario top", "Likes"], por_post,
        [1.5, 3.55, 1.5, 1.5, 2.25, 0.8], fs=6.9)
p.para("Nota: 50 es el tope de muestreo por post; en las tres primeras piezas el volumen real puede ser mayor.")
p.h2("5.2 Por cuenta")
p.tabla(["Cuenta", "Comentarios"], top_freq, [5.4, 1.4], fs=7.6)
p.para(f"{len(uniq_com)} cuentas para {len(com)} comentarios: 94.6% comenta una sola vez. El top 10 concentra {top10} comentarios ({concentracion}%); "
       "ninguna cuenta actúa como «comentarista profesional» de la página.")
p.h2("5.3 Comentarios más votados")
p.tabla(["Likes", "Cuenta", "Texto"], top_textos, [0.8, 2.5, 5.0], fs=7.4)
p.para(f"{vacios} de {len(com)} comentarios no tienen texto (stickers/emoji) y {enlaces} contienen enlaces: no hay patrón de spam con URL.")
p.h2("5.4 Qué significa")
for t in [
    "La conversación no está fabricada por un grupo de cuentas: 174 cuentas distintas en 184 comentarios y un máximo de 3 comentarios por cuenta.",
    "El volumen se concentra en los posts de ataque directo (Salomón/Morena/SEP), no en un horario o plantilla fija.",
    "Los comentarios más votados son consignas contra el gobernador («Que caiga Salomón Jara Cruz», «tiene que caer el gobernador», «Que se lo lleven al penal»), no mensajes coordinados de apoyo a la página.",
    "Conclusión: el «generador» es la línea editorial de la página; la audiencia responde, no milita.",
]:
    p.para("• " + t)

p.h1("6. Contenido y métricas (Apify posts-scraper)")
p.kv([("Muestra", f"{len(rec)} posts (20-sep → 16-oct-2026)"),
      ("Likes / reacciones", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]} · máx {max(L):,}"),
      ("Compartidos", f"{sum(S):,} · media {round(sum(S)/len(S),1)}"),
      ("Cadencia", "2-3 diarios · pico 15:00–22:00 · 45.6% con firma")])
p.h2("6.1 Top 5 por likes")
p.tabla(["Fecha", "Arranque del texto", "Likes", "Shares"], TOP, [1.2, 6.1, 1.0, 1.1], fs=7.4)

p.h1("7. Autoría y ejes")
p.tabla(["Firma", "Posts con mención", "Temas dominantes"],
        [("René Reyes JR", str(firmas.get("René Reyes JR", 0)), "Jara · Morena · INE · Sheinbaum"),
         ("Abigail Torres", str(firmas.get("Abigail Torres", 0)), "Jara · Morena · INE"),
         ("Romeo Zúñiga", str(firmas.get("Romeo Zúñiga", 0)), "INE · Sheinbaum · Jara")],
        [2.4, 2.2, 5.7], fs=8.0)

p.h1("8. Qué está confirmado y qué no")
p.tabla(["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [3.4, 3.1, 2.8, 1.8], fs=7.2)

p.h1("9. Metodología y límites")
for t in [
    "Datos de plataforma: facebook-pages-scraper, facebook-posts-scraper, facebook-comments-scraper y facebook-likes-scraper (Apify), ejecutados el 17-18-oct-2026.",
    "Comentarios: 5 posts top con tope de 50 por post; 184 comentarios, 174 cuentas, 231 reacciones en 3 posts.",
    "Contenido: corpus local de 500 posts y OCR de portadas. Los conteos de firmas son por mención del nombre (±4 por firma).",
    "Límites: lista nominal de seguidores e Instagram no accesibles sin sesión autenticada; los candidatos por nombre no se validaron como identidades.",
    "Este informe se limita a la red propia: no incluye terceros ni vínculos sin fuente primaria.",
]:
    p.para("• " + t)

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

doc = docx_base("MEMELERO — RED ARGUMENTADA", "Nodos, conexiones y generadores de comentarios (corte 18-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — NODOS, CONEXIONES Y COMENTARIOS", size=17)
d_p(doc, f"Sujeto: página FB ID 100087551287379 — Corte: {FECHA}")
d_h(doc, "1. Nodos")
d_tab(doc, ["Nodo", "Tipo", "Evidencia", "Fuente"], NODOS, [3.2, 3.0, 6.6, 3.0], fs=7.4)
d_h(doc, "2. Conexiones argumentadas")
d_tab(doc, ["Origen", "Destino", "Vínculo", "Evidencia", "Fuerza"], CONEX, [2.6, 3.0, 2.8, 5.4, 2.2], fs=7.0)
doc.add_picture(DIAG, width=__import__("docx.shared", fromlist=["Cm"]).Cm(17.2))
d_h(doc, "3. Generadores de comentarios")
d_h(doc, "Por publicación", size=12)
d_tab(doc, ["Fecha", "Pieza", "Comentarios", "Likes", "Top", "Likes"], por_post, [2.4, 5.6, 2.2, 2.0, 2.8, 1.2], fs=7.0)
d_h(doc, "Por cuenta", size=12)
d_tab(doc, ["Cuenta", "Comentarios"], top_freq, [6.0, 2.4], fs=8.0)
d_p(doc, f"{len(uniq_com)} cuentas para {len(com)} comentarios; el top 10 concentra {top10} ({concentracion}%).")
d_h(doc, "Más votados", size=12)
d_tab(doc, ["Likes", "Cuenta", "Texto"], top_textos, [1.4, 4.0, 10.0], fs=7.6)
d_p(doc, f"{vacios} comentarios sin texto (stickers/emoji); {enlaces} con enlaces.")
d_h(doc, "4. Métricas de 60 posts")
d_kv(doc, [("Likes", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]}"),
           ("Shares", f"{sum(S):,} · media {round(sum(S)/len(S),1)}")])
d_h(doc, "5. Autoría")
d_tab(doc, ["Firma", "Posts con mención"], [(k, str(v)) for k, v in firmas.items()], [6.0, 3.0], fs=8.5)
d_h(doc, "6. Confirmado / no verificable")
d_tab(doc, ["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [4.4, 3.8, 5.2, 2.2], fs=7.2)
d_h(doc, "7. Límites")
d_p(doc, "Lista nominal de seguidores e IG no accesible sin sesión autenticada. Sin terceros ni vínculos sin fuente primaria.", bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("comentarios:", len(com), "únicos:", len(uniq_com), "top10:", top10, f"({concentracion}%)", "vacíos:", vacios)

