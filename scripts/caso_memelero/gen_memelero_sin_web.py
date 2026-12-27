#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe validado de Memelero Oaxaqueño y su red — SIN web ni dominio.
Salida: reportes/MEMELERO_RED_SIN_WEB.pdf + .docx
"""
import collections
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_RED_SIN_WEB"
FECHA = "18 de octubre de 2026 — corte 01:10 CST"
DIAG = os.path.join(AQUI, "red_memelero_sin_web.png")


def lim(t, n=220):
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

com, spam = [], []
for u, items in (a5.get("runs") or {}).items():
    for it in items:
        au = it.get("author") or {}
        if au.get("name"):
            t = re.sub(r"\s+", " ", it.get("text") or "")
            com.append({"name": au["name"], "txt": t[:220]})
for x in com:
    if re.search(r"inbox|whatsapp|telegram|\bdm\b|bitcoin|crypto|inversi|pr[eé]stamo|ganar dinero|\+1\s?\d", x["txt"], re.I):
        spam.append(x)
uniq_com = {x["name"] for x in com}

reac = []
for r in a10b.get("runs", []):
    for it in r.get("items", []):
        if isinstance(it, dict) and it.get("name"):
            reac.append({"name": it["name"], "reaction": (it.get("reaction") or "like").lower()})
uniq_reac = {x["name"] for x in reac}
tipos = collections.Counter(x["reaction"] for x in reac)
freq_nombre = collections.Counter(x["name"] for x in reac)
cruce = uniq_com & uniq_reac

firmas = collections.Counter()
for p in posts:
    t = p.get("text") or ""
    for f, pat in (("René Reyes JR", r"Ren[eé]\s+Reyes\b"), ("Abigail Torres", r"Abigail\s+Torres"),
                   ("Romeo Zúñiga", r"Romeo\s+Z[uú][ñn]iga")):
        if re.search(pat, t, re.I):
            firmas[f] += 1

idx = sorted(range(len(rec)), key=lambda i: L[i], reverse=True)[:5]
TOP = [(lim(rec[i].get("time", "")[:10], 10), lim(rec[i].get("text") or "", 58), f"{L[i]:,}", f"{S[i]:,}") for i in idx]

SEG_INTENTOS = [
    ("apify~facebook-followers-following-scraper", "1 item: error «Empty or private data»"),
    ("easyapi~facebook-followers-scraper", "0 items"),
    ("harpoon~fb-followers-scraper", "0 items en Memelero (funciona en páginas grandes: 5/5 en Meta)"),
    ("reapx~facebook-follower-scraper", "0 items"),
    ("alpha-scraper~…followers-details-extractor", "0 items"),
    ("scrapingmonkey~…page-followers-scraper", "falló"),
    ("parseforge~facebook-followers-following-scraper", "error: «Memelero Oaxaqueño has no followers to show»"),
]

ACTIVOS = [
    ("Página Facebook", "ID 100087551287379", "36,000 seguidores · 367 seguidos · Profile / Digital creator", "Apify pages-scraper"),
    ("Instagram", "@memelero_oaxaqueno", "114 seguidores · 271 seguidos · 1,430 posts", "Perfil público"),
    ("Revista", "El Memelero Oaxaqueño", "Portadas numeradas (edición ≥247)", "Corpus 500 posts"),
    ("Comunidad", "#clubmemeleros", "174 posts con la marca", "Corpus 500 posts"),
    ("Autoría", "René Reyes JR · Abigail Torres · Romeo Zúñiga", f"{sum(firmas.values())} posts con mención (de 500)", "Corpus 500 posts"),
    ("Audiencia", "36,000 seguidores · comentarios y reacciones", f"{len(uniq_reac)} cuentas en reacciones · {len(uniq_com)} en comentarios", "Apify comments/likes-scraper"),
]

AFIRMACIONES = [
    ("Seguidores de la página", "36,000", "Apify pages-scraper + perfil público", "CONFIRMADO"),
    ("Lista nominal de seguidores", "no accesible", "7 actores; «no followers to show»", "NO VERIFICABLE"),
    ("Seguidores de Instagram", "114", "Perfil público", "CONFIRMADO"),
    ("Lista nominal de IG", "no accesible", "Actores IG: bloqueo/empty", "NO VERIFICABLE"),
    ("Posts del corpus", "500", "Archivo local + posts-scraper", "CONFIRMADO"),
    ("Métricas de 60 posts", "9,209 likes · 4,907 shares", "Apify posts-scraper (16-oct)", "CONFIRMADO"),
    ("Comentarios muestreados", "184", "Apify comments-scraper (5 posts top)", "CONFIRMADO"),
    ("Reacciones muestreadas", "231 (226 cuentas)", "Apify likes-scraper (3 posts top)", "CONFIRMADO"),
    ("Autores", "3 firmas", "Corpus (mención del nombre)", "CONFIRMADO (conteo variable ±4)"),
]


def diag(path):
    W, H = 1680, 860
    img = Image.new("RGB", (W, H), "#0F1B33")
    d = ImageDraw.Draw(img)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except Exception:
        fb = f = fs = ImageFont.load_default()

    def caja(x, y, w, h, texto, color, fuente=f):
        d.rounded_rectangle([x, y, x + w, y + h], 18, fill=color, outline="#0B1226", width=3)
        bb = d.multiline_textbbox((0, 0), texto, font=fuente, spacing=6, align="center")
        d.multiline_text((x + (w - (bb[2] - bb[0])) / 2, y + (h - (bb[3] - bb[1])) / 2), texto,
                         font=fuente, fill="#FFFFFF", spacing=6, align="center")

    def flecha(x1, y1, x2, y2, color="#5B7BB5", w=3):
        import math
        d.line([x1, y1, x2, y2], fill=color, width=w)
        ang = math.atan2(y2 - y1, x2 - x1)
        for s in (0.45, -0.45):
            d.line([x2, y2, x2 - 16 * math.cos(ang + s), y2 - 16 * math.sin(ang + s)], fill=color, width=w)

    d.text((40, 30), "RED DE MEMELERO OAXAQUENO — nodos verificados", font=fb, fill="#FFFFFF")
    d.text((40, 80), "Fuentes: Apify (página, posts, comentarios, reacciones) · corpus de 500 posts", font=fs, fill="#A9BEE0")

    caja(560, 150, 560, 130, "PÁGINA FACEBOOK\nID 100087551287379\n36,000 seg · 367 sig", "#1F4FA8", fb)
    y2 = 350
    caja(120, y2, 330, 120, "INSTAGRAM\n@memelero_oaxaqueno\n114 seg · 1,430 posts", "#2E6B57")
    caja(520, y2, 340, 120, "REVISTA\nEl Memelero\nportadas ≥247", "#2E6B57")
    caja(940, y2, 350, 120, "#CLUBMEMELEROS\n174 posts\ncomunidad de marca", "#2E6B57")
    for x in (285, 690, 1115):
        flecha(x, 280, x, y2 - 6)
    y3 = 560
    caja(360, y3, 300, 110, "RENÉ REYES JR\n" + str(firmas.get("René Reyes JR", 0)) + " posts", "#6B4E9B")
    caja(690, y3, 300, 110, "ABIGAIL TORRES\n" + str(firmas.get("Abigail Torres", 0)) + " posts", "#6B4E9B")
    caja(1020, y3, 300, 110, "ROMEO ZÚÑIGA\n" + str(firmas.get("Romeo Zúñiga", 0)) + " posts", "#6B4E9B")
    for x in (510, 840, 1170):
        flecha(840, 476, x, y3 - 6, "#7E67B0")
    caja(540, 730, 600, 100, f"AUDIENCIA\n{len(uniq_reac)} cuentas en reacciones · {len(uniq_com)} en comentarios", "#8B6B2E")
    for x in (510, 840, 1170):
        flecha(x, 672, 840, 724, "#B08A3E", 2)
    img.save(path)


diag(DIAG)

p = Informe("MEMELERO — RED VALIDADA", "Red validada · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Informe de verificación — documento de trabajo",
          "MEMELERO OAXAQUENO\nRED COMPLETA — DATOS VALIDADOS",
          "Ficha, contenido, autoría y audiencia con la fuente de cada dato; sin dominio ni sitio web",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuentes", "Apify (page, posts, comments, reactions) · corpus de 500 posts"),
           ("Criterio", "Cada fila indica su fuente y estado; lo no verificable se declara, no se infiere")])

p.h1("1. Resumen")
for t in [
    "La página está activa y verificada: ID 100087551287379, 36,000 seguidores, 367 seguidos, categorías Profile / Digital creator, con 2-3 publicaciones diarias.",
    "La red propia tiene cuatro piezas: página FB, Instagram @memelero_oaxaqueno, la marca editorial (Revista El Memelero) y #clubmemeleros. No se documentó ningún otro nodo activo.",
    "El contenido se sostiene en tres firmas: René Reyes JR, Abigail Torres y Romeo Zúñiga; 228 de 500 posts del corpus mencionan a alguno (45.6%).",
    "El engagement medido en 60 posts recientes es de 9,209 likes y 4,907 shares; mediana 50 likes, máximo 2,044. Distribución compatible con audiencia orgánica.",
    "La lista nominal de seguidores no es pública: siete actores devuelven vacío o el error «Memelero Oaxaqueño has no followers to show». Se verificó el conteo (36,000), no la lista.",
    "La audiencia pública sí se midió: 231 reacciones (226 cuentas) y 184 comentarios (174 cuentas), con 9 cuentas presentes en ambas capas.",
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

p.h1("3. La red")
p.tabla(["Nodo", "Identificador", "Datos", "Fuente"], ACTIVOS, [1.8, 3.0, 4.3, 2.5], fs=7.4)
p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.2, "Figura 1. Nodos verificados de la red propia y su relación con la página.", align="L", new_x="LMARGIN", new_y="NEXT")

p.h1("4. Contenido y métricas (Apify posts-scraper)")
p.kv([("Muestra", f"{len(rec)} posts (20-sep → 16-oct-2026)"),
      ("Likes / reacciones", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]} · máx {max(L):,}"),
      ("Compartidos", f"{sum(S):,} · media {round(sum(S)/len(S),1)}"),
      ("Cadencia", "2-3 diarios · pico 15:00–22:00 · 45.6% con firma")])
p.h2("4.1 Top 5 por likes")
p.tabla(["Fecha", "Arranque del texto", "Likes", "Shares"], TOP, [1.2, 6.1, 1.0, 1.1], fs=7.4)

p.h1("5. Audiencia")
p.h2("5.1 Seguidores: conteo verificado, lista no pública")
p.tabla(["Actor probado", "Resultado"], SEG_INTENTOS, [4.6, 5.7], fs=7.4)
p.para("El conteo de 36,000 seguidores está confirmado por la ficha. La lista nominal requiere una sesión autenticada de Facebook: "
       "la plataforma la oculta al raspado público. Con la tarifa del actor oficial ($0.0082 por resultado) los 36,000 costarían ≈ $295, "
       "pero el bloqueo es de visibilidad, no de presupuesto.")
p.h2("5.2 Reacciones: muestra de audiencia")
p.kv([("Reacciones extraídas", f"{len(reac)} en 3 posts top ({len(uniq_reac)} cuentas distintas)"),
      ("Tipos", " · ".join(f"{k}: {v}" for k, v in tipos.most_common())),
      ("Cuentas coincidentes con comentaristas", str(len(cruce))),
      ("Más repetidas", "; ".join(f"{k} ({v})" for k, v in freq_nombre.most_common(5)) if freq_nombre else "—")])
p.h2("5.3 Comentarios (184 muestreados)")
p.kv([("Comentarios / cuentas", f"{len(com)} / {len(uniq_com)}"),
      ("Spam detectado", f"{len(spam)} con gancho de «inbox», inversión o cripto"),
      ("Lectura", "Comentarios conversacionales y críticas al contenido; sin patrón de granja.")])

p.h1("6. Autoría y ejes")
p.tabla(["Firma", "Posts con mención", "Temas dominantes"],
        [("René Reyes JR", str(firmas.get("René Reyes JR", 0)), "Jara · Morena · INE · Sheinbaum"),
         ("Abigail Torres", str(firmas.get("Abigail Torres", 0)), "Jara · Morena · INE"),
         ("Romeo Zúñiga", str(firmas.get("Romeo Zúñiga", 0)), "INE · Sheinbaum · Jara")],
        [2.4, 2.2, 5.7], fs=8.0)
p.para("Conteo por mención del nombre en el texto de los 500 posts del corpus; el conteo por firma editorial puede variar en ±4 posts.")

p.need(120)
p.h1("7. Qué está confirmado y qué no")
p.tabla(["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [3.3, 3.0, 2.9, 1.9], fs=7.2)

p.h1("8. Metodología y límites")
for t in [
    "Datos de plataforma: actores de Apify (facebook-pages-scraper, facebook-posts-scraper, facebook-comments-scraper, facebook-likes-scraper) ejecutados el 17-18-oct-2026.",
    "Contenido: corpus local de 500 posts (25-mar→17-sep-2026) y 404 imágenes; OCR solo cuando aporta texto.",
    "Límites declarados: lista nominal de seguidores y de Instagram no accesible sin sesión autenticada; los conteos sí están verificados.",
    "Este informe se limita a la red propia de Memelero Oaxaqueño: no incluye terceros ni vínculos sin fuente primaria.",
]:
    p.para("• " + t)

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

doc = docx_base("MEMELERO — RED VALIDADA", "Red completa con datos verificados, sin dominio ni web (corte 18-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — RED VALIDADA", size=18)
d_p(doc, f"Sujeto: página FB ID 100087551287379 — Corte: {FECHA}")
d_h(doc, "1. Resumen")
for t in [
    "Página activa: 36,000 seguidores, 367 seguidos, Profile / Digital creator, 2-3 posts diarios.",
    "Red propia: FB + IG + Revista/#clubmemeleros. Sin otros nodos documentados.",
    "Tres firmas; 228/500 posts las mencionan.",
    "60 posts: 9,209 likes / 4,907 shares; mediana 50; máx 2,044.",
    "Lista nominal de seguidores NO pública («no followers to show»); conteo verificado.",
]:
    d_p(doc, "• " + t)
d_h(doc, "2. Ficha")
d_kv(doc, [("pageId", str(pg.get("pageId"))), ("Seguidores / seguidos", f"{pg.get('followers'):,} / {pg.get('followings'):,}"),
           ("Categorías", " · ".join(pg.get("categories") or [])), ("Intro", lim(pg.get("intro"), 130))])
d_h(doc, "3. Red")
d_tab(doc, ["Nodo", "Identificador", "Datos", "Fuente"], ACTIVOS, [3.0, 4.4, 5.6, 2.6], fs=7.4)
doc.add_picture(DIAG, width=__import__("docx.shared", fromlist=["Cm"]).Cm(17.2))
d_h(doc, "4. Métricas de 60 posts")
d_kv(doc, [("Likes", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]} · máx {max(L):,}"),
           ("Shares", f"{sum(S):,} · media {round(sum(S)/len(S),1)}")])
d_tab(doc, ["Fecha", "Arranque", "Likes", "Shares"], TOP, [2.0, 9.4, 1.6, 1.8], fs=7.6)
d_h(doc, "5. Seguidores: intentos")
d_tab(doc, ["Actor", "Resultado"], SEG_INTENTOS, [5.6, 10.0], fs=7.4)
d_p(doc, "Conteo 36,000 confirmado; lista nominal no pública. Tarifa oficial: $0.0082/resultado → 36k ≈ $295, pero el límite es de visibilidad.")
d_h(doc, "6. Reacciones")
d_kv(doc, [("Reacciones", f"{len(reac)} · cuentas {len(uniq_reac)}"), ("Tipos", " · ".join(f"{k}: {v}" for k, v in tipos.most_common()))])
d_h(doc, "7. Comentarios")
d_kv(doc, [("Comentarios / cuentas", f"{len(com)} / {len(uniq_com)}"), ("Spam", str(len(spam)))])
d_h(doc, "8. Autoría")
d_tab(doc, ["Firma", "Posts con mención"], [(k, str(v)) for k, v in firmas.items()], [6.0, 3.0], fs=8.5)
d_h(doc, "9. Confirmado / no verificable")
d_tab(doc, ["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [4.4, 3.8, 5.4, 2.0], fs=7.2)
d_h(doc, "10. Límites")
d_p(doc, "Lista nominal de seguidores e IG no accesible sin sesión autenticada; conteos verificados. Sin terceros sin fuente primaria.", bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("reacciones:", len(reac), "uniq:", len(uniq_reac), "comentarios:", len(com), "cruce:", len(cruce))
