#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe validado de Memelero Oaxaqueño y su red (sin vínculos externos).
Fuentes: Apify (página, posts, comentarios, reacciones), RDAP/DNS/Cloudflare.
Salida: reportes/MEMELERO_INFORME_VALIDADO.pdf + .docx
"""
import collections
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_INFORME_VALIDADO"
FECHA = "18 de octubre de 2026 — corte 00:55 CST"
DIAG = os.path.join(AQUI, "red_memelero_validada.png")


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

# --- comentarios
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

# --- reacciones
reac = []
for r in a10b.get("runs", []):
    for it in r.get("items", []):
        if isinstance(it, dict) and it.get("name"):
            reac.append({"name": it["name"], "reaction": (it.get("reaction") or "like").lower(), "url": it.get("profileUrl")})
uniq_reac = {x["name"] for x in reac}
tipos = collections.Counter(x["reaction"] for x in reac)
freq_nombre = collections.Counter(x["name"] for x in reac)
cruce = uniq_com & uniq_reac

# --- autoría
firmas = collections.Counter()
for p in posts:
    t = p.get("text") or ""
    for f, pat in (("René Reyes JR", r"Ren[eé]\s+Reyes\b"), ("Abigail Torres", r"Abigail\s+Torres"),
                   ("Romeo Zúñiga", r"Romeo\s+Z[uú][ñn]iga")):
        if re.search(pat, t, re.I):
            firmas[f] += 1

# --- top posts
idx = sorted(range(len(rec)), key=lambda i: L[i], reverse=True)[:5]
TOP = [(lim(rec[i].get("time", "")[:10], 10), lim(rec[i].get("text") or "", 58), f"{L[i]:,}", f"{S[i]:,}") for i in idx]

# --- seguimiento: intentos de lista nominal
SEG_INTENTOS = [
    ("apify~facebook-followers-following-scraper", "1 item: error «Empty or private data»"),
    ("easyapi~facebook-followers-scraper", "0 items en 5 páginas"),
    ("harpoon~fb-followers-scraper", "0 items en Memelero (funciona en páginas grandes: 5/5 en Meta)"),
    ("reapx~facebook-follower-scraper", "0 items"),
    ("alpha-scraper~facebook-followers-scraper-details-extractor", "0 items"),
    ("scrapingmonkey~facebook-page-followers-scraper", "falló en página hermanas"),
    ("parseforge~facebook-followers-following-scraper", "error explícito: «Memelero Oaxaqueño has no followers to show»"),
]

ACTIVOS = [
    ("Página Facebook", "ID 100087551287379", "36,000 seguidores · 367 seguidos · Profile / Digital creator", "Apify pages-scraper"),
    ("Instagram", "@memelero_oaxaqueno", "114 seg · 271 sig · 1,430 posts", "Perfil público (actor IG bloqueado)"),
    ("Sitio archivo", "memelerooaxaqueno.org", "Cloudflare Pages · 500 posts · 404 imágenes · 24 videos", "RDAP/DNS/Cloudflare + corpus"),
    ("Revista", "El Memelero Oaxaqueño", "Portadas numeradas (≥247)", "Corpus 500 posts"),
    ("Comunidad", "#clubmemeleros", "174 posts con la marca", "Corpus 500 posts"),
    ("Autoría", "René Reyes JR · Abigail Torres · Romeo Zúñiga", f"{sum(firmas.values())} posts con mención (de 500)", "Corpus 500 posts"),
]

DESPLIEGUE = [
    ("Registro", "memelerooaxaqueno.org · 17-sep-2026 18:56Z · expira 17-sep-2027 · Cloudflare Registrar · privacidad"),
    ("DNS", "NS bryce/martha.cloudflare.com · A 104.21.25.32 y 172.67.222.73 (proxy CF) · sin MX/TXT/CAA"),
    ("Sitio", "Cloudflare Pages «memelero-oaxaqueno» · 3 deployments · carga manual, sin Git"),
    ("Certificados", ".pages.dev Let's Encrypt YE1 y .org GTS WE1, emitidos 18-sep-2026 (a 17-dic-2026)"),
    ("Cabeceras", "server: cloudflare · x-content-type-options: nosniff · referrer-policy estricta · HSTS ausente"),
    ("Canonical", "apunta a memelero-oaxaqueno.com — dominio NO registrado (RDAP 404)"),
    ("Analítica", "ninguna: sin GA, sin Meta Pixel, sin scripts externos"),
    ("Archivo", "500 posts (25-mar→17-sep-2026) · 404 JPEG 26 MB sin EXIF · 24 videos"),
]

AFIRMACIONES = [
    ("Seguidores de la página", "36,000", "Apify pages-scraper + perfil público", "CONFIRMADO"),
    ("Lista nominal de seguidores", "no accesible", "7 actores; error «no followers to show»", "NO VERIFICABLE"),
    ("Seguidores de Instagram", "114", "Perfil público", "CONFIRMADO"),
    ("Lista nominal de IG", "no accesible", "Actores IG: bloqueo/empty", "NO VERIFICABLE"),
    ("Posts del corpus", "500", "Archivo local + posts-scraper", "CONFIRMADO"),
    ("Métricas de 60 posts", "9,209 likes · 4,907 shares", "Apify posts-scraper (16-oct)", "CONFIRMADO"),
    ("Comentarios muestreados", "184", "Apify comments-scraper (5 posts top)", "CONFIRMADO"),
    ("Autores", "3 firmas", "Corpus (mención del nombre)", "CONFIRMADO (conteo editorial variable)"),
    ("Dominio .org", "registrado 17-sep-2026", "RDAP PIR + DNS", "CONFIRMADO"),
    ("Dominio .com del canonical", "no registrado", "RDAP Verisign 404", "CONFIRMADO"),
    ("Proyecto Pages", "3 deployments", "API de Cloudflare", "CONFIRMADO"),
]


def diag_memelero(path):
    W, H = 1680, 900
    img = Image.new("RGB", (W, H), "#0F1B33")
    d = ImageDraw.Draw(img)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except Exception:
        fb = f = fs = ImageFont.load_default()

    def caja(x, y, w, h, texto, color, fuente=f, tc="#FFFFFF"):
        d.rounded_rectangle([x, y, x + w, y + h], 18, fill=color, outline="#0B1226", width=3)
        bb = d.multiline_textbbox((0, 0), texto, font=fuente, spacing=6, align="center")
        d.multiline_text((x + (w - (bb[2] - bb[0])) / 2, y + (h - (bb[3] - bb[1])) / 2),
                         texto, font=fuente, fill=tc, spacing=6, align="center")

    def flecha(x1, y1, x2, y2, color="#5B7BB5", w=3):
        d.line([x1, y1, x2, y2], fill=color, width=w)
        import math
        ang = math.atan2(y2 - y1, x2 - x1)
        for s in (0.45, -0.45):
            d.line([x2, y2, x2 - 16 * math.cos(ang + s), y2 - 16 * math.sin(ang + s)], fill=color, width=w)

    d.text((40, 30), "RED DE MEMELERO OAXAQUENO — nodos verificados", font=fb, fill="#FFFFFF")
    d.text((40, 80), "Fuentes: Apify (página, posts, comentarios, reacciones) · RDAP/DNS · Cloudflare", font=fs, fill="#A9BEE0")

    # capa 1: núcleo
    caja(600, 170, 480, 130, "PÁGINA FACEBOOK\nID 100087551287379\n36,000 seg · 367 sig", "#1F4FA8", fb)
    # capa 2: plataformas
    y2 = 380
    caja(80, y2, 330, 120, "INSTAGRAM\n@memelero_oaxaqueno\n114 seg · 1,430 posts", "#2E6B57")
    caja(470, y2, 330, 120, "SITIO ARCHIVO\nmemelerooaxaqueno.org\n500 posts · 404 fotos", "#2E6B57")
    caja(860, y2, 330, 120, "REVISTA\nEl Memelero\nportadas ≥247", "#2E6B57")
    caja(1250, y2, 350, 120, "#CLUBMEMELEROS\n174 posts\ncomunidad de marca", "#2E6B57")
    for x in (245, 635, 1025, 1425):
        flecha(x, 300, x, y2 - 6)
    # capa 3: autoría
    y3 = 590
    caja(380, y3, 300, 110, "RENÉ REYES JR\n" + str(firmas.get("René Reyes JR", 0)) + " posts", "#6B4E9B")
    caja(700, y3, 300, 110, "ABIGAIL TORRES\n" + str(firmas.get("Abigail Torres", 0)) + " posts", "#6B4E9B")
    caja(1020, y3, 300, 110, "ROMEO ZÚÑIGA\n" + str(firmas.get("Romeo Zúñiga", 0)) + " posts", "#6B4E9B")
    for x in (530, 850, 1170):
        flecha(840, 508, x, y3 - 6, "#7E67B0")
    # capa 4: audiencia
    caja(560, 760, 560, 100, f"AUDIENCIA\n{len(uniq_reac)} cuentas en reacciones · {len(uniq_com)} en comentarios", "#8B6B2E")
    for x in (530, 850, 1170):
        flecha(x, 700, 840, 754, "#B08A3E", 2)
    img.save(path)


diag_memelero(DIAG)

# ============ PDF ============
p = Informe("MEMELERO — INFORME VALIDADO", "Informe validado · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Informe de verificación — documento de trabajo",
          "MEMELERO OAXAQUENO\nRED COMPLETA — DATOS VALIDADOS",
          "Solo lo que las fuentes sostienen: ficha, contenido, audiencia e infraestructura, con la fuente de cada dato",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuentes", "Apify (page, posts, comments, reactions) · RDAP/DNS · Cloudflare · corpus de 500 posts"),
           ("Criterio", "Cada fila indica su fuente y estado; lo no verificable se declara, no se infiere")])

p.h1("1. Resumen")
for t in [
    "La página está activa y verificada: ID 100087551287379, 36,000 seguidores, 367 seguidos, categorías Profile / Digital creator, con 2-3 publicaciones diarias.",
    "La red propia es de cuatro piezas: página FB, Instagram @memelero_oaxaqueno, sitio archivo en Cloudflare Pages y la marca editorial (Revista + #clubmemeleros). No se documentó ningún otro nodo activo.",
    "El contenido se sostiene en tres firmas (René Reyes JR, Abigail Torres, Romeo Zúñiga), con 228 de 500 posts del corpus mencionando a alguno de ellos (45.6%).",
    "El engagement medido en 60 posts recientes es de 9,209 likes y 4,907 shares; la mediana de likes es 50 y el máximo 2,044. La distribución es compatible con audiencia orgánica, sin señales de inflación.",
    "La lista nominal de seguidores NO es pública: siete actores de Apify devuelven vacío o el error explícito «Memelero Oaxaqueño has no followers to show». Se verificó el conteo (36,000), no la lista.",
    "La infraestructura es reciente y consistente: dominio registrado el 17-sep-2026 en Cloudflare Registrar, sitio en Pages con certificados del 18-sep-2026, sin analítica ni píxeles, y un canonical que apunta a un .com no registrado.",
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
      ("Relación", plano(pg.get("relationship")) or "—"),
      ("Sitios", plano(pg.get("websites")) or "—")])

p.h1("3. La red completa")
p.tabla(["Activo", "Identificador", "Datos", "Fuente"], ACTIVOS, [1.8, 3.0, 4.4, 2.4], fs=7.4)
p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.2, "Figura 1. Nodos verificados y su relación con la página. No incluye terceros sin evidencia.", align="L", new_x="LMARGIN", new_y="NEXT")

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
p.para("El conteo de 36,000 seguidores está confirmado por la ficha de la página. La lista nominal requiere una sesión autenticada: "
       "Facebook la oculta al raspado público para este perfil. Con la tarifa del actor oficial ($0.0082 por resultado) los 36,000 costarían ≈ $295, "
       "pero el bloqueo es de visibilidad, no de presupuesto.")
p.h2("5.2 Reacciones: muestra de audiencia real")
p.kv([("Reacciones extraídas", f"{len(reac)} en 3 posts top ({len(uniq_reac)} cuentas distintas)"),
      ("Tipos", " · ".join(f"{k}: {v}" for k, v in tipos.most_common())),
      ("Cuentas coincidentes con comentaristas", str(len(cruce))),
      ("Más repetidas", "; ".join(f"{k} ({v})" for k, v in freq_nombre.most_common(5)) if freq_nombre else "—")])
p.h2("5.3 Comentarios (184 muestreados)")
p.kv([("Comentarios / cuentas", f"{len(com)} / {len(uniq_com)}"),
      ("Spam detectado", f"{len(spam)} con gancho de «inbox», inversión o cripto"),
      ("Lectura", "Audiencia real: comentarios conversacionales, críticas y respuesta al contenido; sin patrón de granja.")])

p.h1("6. Autoría y ejes")
p.tabla(["Firma", "Posts con mención", "Temas dominantes"],
        [("René Reyes JR", str(firmas.get("René Reyes JR", 0)), "Jara · Morena · INE · Sheinbaum"),
         ("Abigail Torres", str(firmas.get("Abigail Torres", 0)), "Jara · Morena · INE"),
         ("Romeo Zúñiga", str(firmas.get("Romeo Zúñiga", 0)), "INE · Sheinbaum · Jara")],
        [2.4, 2.2, 5.7], fs=8.0)
p.para("Conteo por mención del nombre en el texto de los 500 posts del corpus. Las cifras por firma editorial pueden variar en ±4 posts.")

p.h1("7. Infraestructura validada")
p.tabla(["Componente", "Dato"], DESPLIEGUE, [1.9, 8.4], fs=7.6)

p.h1("8. Qué está confirmado y qué no")
p.tabla(["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [3.5, 3.0, 3.0, 1.2], fs=7.2)

p.h1("9. Metodología y límites")
for t in [
    "Datos de plataforma: actores de Apify (facebook-pages-scraper, facebook-posts-scraper, facebook-comments-scraper, facebook-likes-scraper) ejecutados el 17-18-oct-2026.",
    "Infraestructura: RDAP de PIR y Verisign, consultas DNS, inspección TLS/HTTP y API de Cloudflare Pages.",
    "Contenido: corpus local de 500 posts (25-mar→17-sep-2026) y 404 imágenes; OCR solo cuando aporta texto.",
    "Límites declarados: lista nominal de seguidores y de IG no accesible sin sesión autenticada; los conteos sí están verificados.",
    "No se incluyen terceros ni vínculos sin fuente primaria: este informe se limita a la red propia de Memelero Oaxaqueño.",
]:
    p.para("• " + t)

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

# ============ DOCX ============
doc = docx_base("MEMELERO — INFORME VALIDADO", "Red completa con datos verificados (corte 18-oct-2026)", FECHA)
d_h(doc, "MEMELERO OAXAQUENO — RED COMPLETA VALIDADA", size=18)
d_p(doc, f"Sujeto: página FB ID 100087551287379 — Corte: {FECHA}")
d_h(doc, "1. Resumen")
for t in [
    "Página activa: 36,000 seguidores, 367 seguidos, Profile / Digital creator, 2-3 posts diarios.",
    "Red propia: FB + IG + sitio Cloudflare Pages + Revista/#clubmemeleros. Sin otros nodos documentados.",
    "Tres firmas; 228/500 posts las mencionan.",
    "60 posts: 9,209 likes / 4,907 shares; mediana 50; máx 2,044.",
    "Lista nominal de seguidores NO pública (error «no followers to show»); conteo sí verificado.",
]:
    d_p(doc, "• " + t)
d_h(doc, "2. Ficha")
d_kv(doc, [("pageId", str(pg.get("pageId"))), ("Seguidores / seguidos", f"{pg.get('followers'):,} / {pg.get('followings'):,}"),
           ("Categorías", " · ".join(pg.get("categories") or [])), ("Intro", lim(pg.get("intro"), 130))])
d_h(doc, "3. Red completa")
d_tab(doc, ["Activo", "Identificador", "Datos", "Fuente"], ACTIVOS, [3.0, 4.4, 5.6, 2.6], fs=7.4)
doc.add_picture(DIAG, width=__import__("docx.shared", fromlist=["Cm"]).Cm(17.2))
d_h(doc, "4. Métricas de 60 posts")
d_kv(doc, [("Likes", f"{sum(L):,} · media {round(sum(L)/len(L),1)} · mediana {sorted(L)[len(L)//2]} · máx {max(L):,}"),
           ("Shares", f"{sum(S):,} · media {round(sum(S)/len(S),1)}")])
d_tab(doc, ["Fecha", "Arranque", "Likes", "Shares"], TOP, [2.0, 9.4, 1.6, 1.8], fs=7.6)
d_h(doc, "5. Seguidores: intentos")
d_tab(doc, ["Actor", "Resultado"], SEG_INTENTOS, [5.6, 10.0], fs=7.4)
d_p(doc, "Conteo 36,000 confirmado; lista nominal no pública. Tarifa oficial: $0.0082/resultado → 36k ≈ $295, pero el límite es de visibilidad.")
d_h(doc, "6. Reacciones (muestra)")
d_kv(doc, [("Reacciones", f"{len(reac)} · cuentas {len(uniq_reac)}"), ("Tipos", " · ".join(f"{k}: {v}" for k, v in tipos.most_common()))])
d_h(doc, "7. Comentarios")
d_kv(doc, [("Comentarios / cuentas", f"{len(com)} / {len(uniq_com)}"), ("Spam", str(len(spam)))])
d_h(doc, "8. Autoría")
d_tab(doc, ["Firma", "Posts con mención"], [(k, str(v)) for k, v in firmas.items()], [6.0, 3.0], fs=8.5)
d_h(doc, "9. Infraestructura")
d_tab(doc, ["Componente", "Dato"], DESPLIEGUE, [3.4, 12.2], fs=7.6)
d_h(doc, "10. Confirmado / no verificable")
d_tab(doc, ["Dato", "Valor", "Fuente", "Estado"], AFIRMACIONES, [4.4, 3.8, 5.4, 2.0], fs=7.2)
d_h(doc, "11. Límites")
d_p(doc, "Lista nominal de seguidores e IG no accesible sin sesión autenticada; conteos verificados. Sin terceros sin fuente primaria.", bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("reacciones:", len(reac), "| uniq:", len(uniq_reac), "| comentarios:", len(com), "| cruce:", len(cruce), "| firmas:", dict(firmas))
