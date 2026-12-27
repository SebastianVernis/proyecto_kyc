#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe 1/2 — RED de Memelero Oaxaqueño (nodos, aristas, comunidad, ejes).
Salida: reportes/MEMELERO_OAXAQUENO_RED.pdf + .docx (+ diagrama PNG)."""
import collections
import json
import os
import re

from reportlib import (Informe, docx_base, d_h, d_p, d_kv, d_tab)
from diagrama_red import dibuja_red

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_OAXAQUENO_RED"
FECHA = "17 de octubre de 2026 — corte 22:10 CST"
DIAG = os.path.join(AQUI, "red_memelero.png")

posts = json.load(open('/mnt/disco2/projects/memelero-gallery/posts.json'))
a3 = json.load(open(os.path.join(AQUI, 'a3_live.json')))
a5 = json.load(open(os.path.join(AQUI, 'a5_comments.json')))
fb = a3['runs']['fb_page']['items'][0]
rec = a3['runs']['fb_posts']['items']

# ---------- métricas de los 60 posts recientes ----------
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
react = {k: sum(int(p.get(k) or 0) for p in rec) for k in ('reactionLikeCount', 'reactionHahaCount', 'reactionWowCount')}

# ---------- comentaristas ----------
com = []
for u, items in a5.get('runs', {}).items():
    for it in items:
        au = it.get('author') or {}
        if au.get('name'):
            com.append({'name': au['name'], 'id': au.get('id'), 'txt': re.sub(r'\s+', ' ', it.get('text') or '')[:220]})
uniq = {}
for x in com:
    uniq.setdefault(x['name'], x)
spam = [x for x in com if re.search(r'inbox|whatsapp|telegram|\bdm\b|bitcoin|crypto|inversi|pr[eé]stamo|ganar dinero|\+1\s?\d', x['txt'], re.I)]
freq = collections.Counter(x['name'] for x in com)

# ---------- nodos y aristas ----------
NODOS = [
    ("Memelero Oaxaqueño — página FB", "ID 100087551287379 · Digital creator · 36,000 seguidores / 367 seguidos",
     "ACTIVO CENTRAL. Publica 2-3 veces/día; perfil con campos UABJO, Oaxaca City, «from Tomatlán»."),
    ("@memelero_oaxaqueno — Instagram", "114 seg · 271 sig · 1,430 posts",
     "Espejo declarado: el perfil FB enlaza este IG como sitio web. Bio satírica («aparatidistas…»)."),
    ("memelerooaxaqueno.org — sitio archivo", "Cloudflare Pages · 500 posts · 404 imágenes · 24 videos",
     "Archivo público del contenido (26 MB), espejo .pages.dev; dominio registrado 17-sep-2026."),
    ("Revista El Memelero Oaxaqueño", "Portadas numeradas (OCR: 35 imágenes; ediciones ≥247)",
     "Sub-marca editorial: portadas satíricas con la marca; producto propio, no de terceros."),
    ("#clubmemeleros", "174 de 500 posts",
     "Comunidad de marca: hashtag propio sostenido durante todo el corpus."),
    ("René Reyes JR — autoría", "115 posts · 30-mar → 17-sep-2026",
     "Columnista principal (Jara 78 · Morena 49 · INE 47). Firma las dos columnas sobre Tuxtepec."),
    ("Abigail Torres — autoría", "67 posts · 25-mar → 7-sep-2026",
     "Segunda firma (Jara 25 · Morena 24 · INE 17). Firma la columna LadyNarcos/Aréchiga (Tuxtepec)."),
    ("Romeo Zúñiga — autoría", "42 posts · 25-mar → 16-sep-2026",
     "Tercera firma (INE 17 · Sheinbaum 10 · Jara 10)."),
    ("Comunidad — seguidores y comentaristas", f"36,000 seguidores · muestra {len(com)} comentarios / {len(uniq)} cuentas únicas",
     f"Amplificación orgánica: media {media_l} likes y {media_s} shares por post; detección de spam en {len(spam)} comentarios."),
    ("Objetivos editoriales", "Salomón Jara 142 · Morena 120 · INE 91 · Sheinbaum 62 · J. Romero 23 · S. Pineda 9",
     "Eje de ataque sostenido; también Bogar Soto (4), Noé «el Miado» Jara (7), A. Leyva «El Moscardón» (19)."),
    ("Fernando Huerta — Tuxtepec (objetivo)", "2 columnas: 27-abr y 02-sep-2026",
     "Ataques directos: 900 mil a Karely Ruiz (carnaval) y sobreprecio de zapatos vía Zapatería Lisette."),
    ("Red Tuxtepec — El Blog del Capo et al. (adversario)", "Páginas creadas ago-sep-2026 · 769/3 seguidores · 0 seguidos",
     "Del expediente Tuxtepec: red que sirve a Fernando Huerta y Gaby Delgado. Sin infraestructura compartida con Memelero."),
]

ARISTAS = [
    ("Memelero FB", "@memelero_oaxaqueno (IG)", "Enlace declarado (website del perfil)", "DIRECTA — campo «websites» del perfil"),
    ("Memelero FB", "memelerooaxaqueno.org", "Archivo espejo de su contenido", "DIRECTA — 500/500 posts e imágenes replicadas"),
    ("Memelero FB", "Revista El Memelero", "Marca editorial en portadas", "DIRECTA — OCR de 35 portadas con la marca"),
    ("Memelero FB", "#clubmemeleros", "Hashtag propio", "DIRECTA — 174 posts"),
    ("Memelero FB", "René Reyes JR / Abigail Torres / Romeo Zúñiga", "Autoría firmada", "DIRECTA — 224/500 posts firmados (45%)"),
    ("Memelero FB", "Comunidad (36k)", "Audiencia y amplificación", "DIRECTA — métricas de 60 posts + 184 comentarios"),
    ("Memelero FB", "Salomón Jara / Morena / INE / Sheinbaum", "Ataque editorial", "DIRECTA — 142/120/91/62 menciones"),
    ("Memelero FB", "Fernando Huerta (Tuxtepec)", "Ataque editorial focalizado", "DIRECTA — 2 columnas con datos verificables"),
    ("Red Tuxtepec", "Fernando Huerta", "Servicio político (beneficiario)", "EXTERNA — expediente Tuxtepec 11-oct-2026"),
    ("Memelero FB", "Red Tuxtepec", "Relación ADVERSARIA (signos opuestos)", "NEGATIVA — 0 autores/hashtags/marcas de agua compartidos; 0 menciones cruzadas"),
]

# ---------- diagrama ----------
dibuja_red(DIAG)

# ---------- PDF ----------
p = Informe("RED — Memelero Oaxaqueño", "Análisis de red · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Análisis de red — documento de trabajo",
          "RED Y NODOS — MEMELERO OAXAQUENO",
          "Quién publica, quién firma, quién amplifica y con quién choca",
          [("Sujeto", "Memelero Oaxaqueño (página FB ID 100087551287379)"),
           ("Corte", FECHA),
           ("Fuentes", "Perfil y 60 posts vía API de terceros · corpus de 500 posts · 184 comentarios · OCR de 404 imágenes · expediente Tuxtepec")])

p.h1("1. Resumen ejecutivo")
for t in [
    "Memelero Oaxaqueño es una página de sátira y noticias políticas de Oaxaca con 36,000 seguidores y 367 seguidos, activa a razón de 2-3 publicaciones diarias y con una estructura editorial reconocible: tres firmas que sostienen el 45% del corpus.",
    "No es una cuenta improvisada ni una granja de bots: el engagement de los 60 posts recientes (media 153 likes y 82 shares, mediana 47.5) es compatible con una audiencia orgánica y comprometida, no con inflación artificial.",
    "La red propia es pequeña y ordenada: página FB ↔ Instagram ↔ sitio archivo ↔ «Revista El Memelero Oaxaqueño» ↔ #clubmemeleros. El nodo humano son tres columnistas con firma (René Reyes JR, Abigail Torres, Romeo Zúñiga).",
    "El hallazgo para el caso Tuxtepec: Memelero ataca a Fernando Huerta (alcalde de Tuxtepec) en dos columnas, mientras que la red de El Blog del Capo lo sirve. Son dos estructuras con signos opuestos y sin infraestructura compartida: Memelero no pertenece a la red del Blog del Capo.",
]:
    p.para("• " + t)

p.h1("2. Nodos de la red (ficha por nodo)")
p.tabla(["Nodo", "Identificador / volumen", "Papel y evidencia"], NODOS, [2.3, 2.6, 5.3], fs=7.6)

p.h1("3. Autoría: las tres firmas")
p.para("El 45% del corpus (224 de 500 posts) va firmado. Las firmas no son seudónimos genéricos: se repiten con continuidad temporal y ejes temáticos propios, "
       "lo que las vuelve nodos verificables de la red de producción. René Reyes JR concentra el eje Jara/Morena/INE; Abigail Torres cubre política y casos judiciales; "
       "Romeo Zúñiga se inclina a INE y Sheinbaum. No se localizó identidad civil de los columnistas en las fuentes consultadas: la atribución es editorial, no registral.")
p.tabla(["Firma", "Posts", "Ventana", "Temas dominantes"],
        [("René Reyes JR", "115", "30-mar → 17-sep-2026", "Jara 78 · Morena 49 · INE 47 · Sheinbaum 23 · Istmo 19"),
         ("Abigail Torres", "67", "25-mar → 7-sep-2026", "Jara 25 · Morena 24 · INE 17 · Sheinbaum 13"),
         ("Romeo Zúñiga", "42", "25-mar → 16-sep-2026", "INE 17 · Sheinbaum 10 · Jara 10 · Morena 9"),
         ("«Equipo del Memelero»", "1", "30-ago-2026", "Voz institucional ocasional")],
        [2.0, 0.9, 2.4, 4.9], fs=8.0)

p.h1("4. Comunidad y amplificación")
p.kv([("Seguidores / seguidos", "36,000 / 367 (página FB); IG 114 / 271"),
      ("Muestra de posts", f"{len(rec)} posts (20-sep → 16-oct-2026)"),
      ("Interacción", f"likes {likes_tot:,} (media {media_l}, mediana {mediana_l}, máx {max_l:,}) · shares {shares_tot:,} (media {media_s})"),
      ("Reacciones", f"like {react['reactionLikeCount']:,} · haha {react['reactionHahaCount']:,} · wow {react['reactionWowCount']:,}"),
      ("Comentarios muestreados", f"{len(com)} comentarios en 5 posts top · {len(uniq)} cuentas únicas"),
      ("Spam / engagement bait", f"{len(spam)} comentarios con gancho de «inbox»/inversión (cuentas ajenas a la comunidad)")])
p.h2("Comentaristas más frecuentes en la muestra")
top = [(n, str(v), next((x['txt'][:150] for x in com if x['name'] == n), "")) for n, v in freq.most_common(8)]
p.tabla(["Cuenta", "Comentarios", "Muestra de comentario"], top, [2.5, 0.9, 6.8], fs=7.6)
p.para("Limitación: Facebook sólo expone una fracción de los comentarios por post; la muestra no es el universo de la comunidad. "
       "Los comentaristas se listan como nodos de amplificación, sin inferir identidad civil.")

p.h1("5. Ejes editoriales y objetivos")
p.tabla(["Objetivo", "Menciones (500 posts)", "Tratamiento"],
        [("Salomón Jara (gobernador)", "142", "Eje principal: corrupción, seguridad, nepotismo"),
         ("Morena", "120", "Partido y gobierno federal/estatal"),
         ("INE", "91", "Línea electoral y de reforma"),
         ("Claudia Sheinbaum", "62", "Presidencia"),
         ("Jesús «el Vocho/Bocho» Romero", "23", "Secretario de Gobierno: represión, señalamientos"),
         ("Alejandro Leyva «El Moscardón»", "19", "Periodista asesinado: exigencia de justicia"),
         ("Saymi «La Tía Pet» Pineda", "9", "Funcionaria: Turismo/corrupción"),
         ("Bogar Soto / Noé «el Miado» Jara", "4 / 7", "Narrativa de crimen organizado y familia presidencial estatal"),
         ("Guelaguetza / Istmo / Tehuantepec / Juchitán", "25 / 38 / 32 / 25", "Territorio y conflicto regional")],
        [3.2, 1.3, 5.7], fs=7.8)

p.h1("6. El vínculo Tuxtepec: adversario, no socio")
for t in [
    "Memelero ataca a Fernando Huerta, alcalde de Tuxtepec, en dos columnas firmadas por René Reyes JR: el 27-abr-2026 (900 mil pesos del erario a la influencer Karely Ruiz para el carnaval) y el 02-sep-2026 (sobreprecio de zapatos vía Zapatería Lisette: 200% sobre costo, +12 MDP, entrega a medias).",
    "En el expediente del ataque digital de Tuxtepec (11-oct-2026), la red de El Blog del Capo converge en la dirección política opuesta: sirve a Gaby Delgado y a Fernando Huerta Cerecedo y golpea a Lalo Ximénez de Sandoval.",
    "Conclusión de red: no hay un solo nodo compartido entre Memelero y esa red —ni autores, ni hashtags, ni marcas de agua, ni menciones cruzadas—, y el signo político es inverso. Es una relación adversarial documentada, no una pertenencia.",
]:
    p.para("• " + t)
p.tabla(["Origen", "Destino", "Relación", "Sustento"], ARISTAS, [1.7, 2.3, 2.3, 3.9], fs=7.4)

p.h1("7. Diagrama de la red")
p.need(120)
p.image(DIAG, x=14, w=p.ancho)
p.ln(2)
p.set_font("D", "", 8)
p.multi_cell(0, 4.4, "Figura 1. Nodos verificados y vínculos documentados. La línea punteada representa relación adversarial (no orgánica). "
                    "El nodo «operador/administradores» del formato modelo no se incluye: no hay dato público que lo sustente.", new_x="LMARGIN", new_y="NEXT")

p.h1("8. Metodología y límites")
for t in [
    "Perfil y posts de la página obtenidos vía API de scraping de terceros (17-oct-2026); 60 posts con métricas completas y 184 comentarios de los cinco posts con mayor interacción.",
    "Corpus de 500 posts (25-mar → 17-sep-2026) y 404 imágenes analizadas con OCR; las frecuencias de menciones provienen de ese corpus.",
    "No se afirma identidad civil de administradores ni de columnistas. Facebook no expone la lista de seguidores/seguidos ni el panel de transparencia sin sesión; Instagram bloqueó la extracción (se usan sus datos públicos).",
    "La atribución de la red Tuxtepec proviene del expediente propio del 11-oct-2026 (El Blog del Capo / La Molienda / Cuentos de la Cuarta / Sol Villegas).",
]:
    p.para("• " + t)

pdf_path = f"{OUT}/{BASE}.pdf"
p.output(pdf_path)

# ---------- DOCX ----------
doc = docx_base("RED — Memelero Oaxaqueño", "Análisis de red — Memelero Oaxaqueño (corte 17-oct-2026)", FECHA)
d_h(doc, "RED Y NODOS — MEMELERO OAXAQUENO", size=20)
d_h(doc, "Quién publica, quién firma, quién amplifica y con quién choca", size=12, color=(0x3C, 0x3C, 0x3C), space=0)
d_p(doc, f"Sujeto: Memelero Oaxaqueño (página FB ID 100087551287379) — Corte: {FECHA}")
d_p(doc, "Fuentes: perfil y 60 posts vía API de terceros · corpus de 500 posts · 184 comentarios · OCR de 404 imágenes · expediente Tuxtepec")

d_h(doc, "1. Resumen ejecutivo")
for t in [
    "Página de sátira/noticias de Oaxaca con 36,000 seguidores y 367 seguidos; 2-3 posts diarios; tres firmas sostienen el 45% del corpus.",
    "Engagement compatible con audiencia orgánica (media 153 likes / 82 shares; mediana 47.5), no con inflación artificial.",
    "Red propia: FB ↔ Instagram ↔ sitio archivo ↔ Revista ↔ #clubmemeleros; nodo humano = tres columnistas.",
    "Relación adversarial con la red Tuxtepec: ataca a Fernando Huerta, a quien esa red sirve; sin infraestructura compartida.",
]:
    d_p(doc, "• " + t)

d_h(doc, "2. Nodos de la red")
d_tab(doc, ["Nodo", "Identificador / volumen", "Papel y evidencia"], NODOS, [4.0, 4.6, 8.0], fs=7.6)

d_h(doc, "3. Autoría: las tres firmas")
d_tab(doc, ["Firma", "Posts", "Ventana", "Temas dominantes"],
      [("René Reyes JR", "115", "30-mar → 17-sep-2026", "Jara 78 · Morena 49 · INE 47 · Sheinbaum 23 · Istmo 19"),
       ("Abigail Torres", "67", "25-mar → 7-sep-2026", "Jara 25 · Morena 24 · INE 17 · Sheinbaum 13"),
       ("Romeo Zúñiga", "42", "25-mar → 16-sep-2026", "INE 17 · Sheinbaum 10 · Jara 10 · Morena 9"),
       ("«Equipo del Memelero»", "1", "30-ago-2026", "Voz institucional")],
      [3.2, 1.2, 3.6, 8.6], fs=8.0)

d_h(doc, "4. Comunidad y amplificación")
d_kv(doc, [("Seguidores / seguidos", "36,000 / 367 (FB); IG 114 / 271"),
           ("Interacción (60 posts)", f"likes {likes_tot:,} · shares {shares_tot:,} · media {media_l}/{media_s} · máx {max_l:,}"),
           ("Comentarios muestreados", f"{len(com)} en 5 posts top · {len(uniq)} cuentas únicas · spam {len(spam)}")])
d_tab(doc, ["Cuenta", "Comentarios", "Muestra de comentario"], top, [4.0, 1.6, 11.0], fs=7.6)

d_h(doc, "5. Ejes editoriales y objetivos")
d_tab(doc, ["Objetivo", "Menciones", "Tratamiento"],
      [("Salomón Jara", "142", "Eje principal"), ("Morena", "120", "Partido/gobierno"), ("INE", "91", "Línea electoral"),
       ("Claudia Sheinbaum", "62", "Presidencia"), ("Jesús Romero", "23", "Secretario de Gobierno"),
       ("Alejandro Leyva «El Moscardón»", "19", "Periodista asesinado"), ("Saymi Pineda", "9", "Funcionaria"),
       ("Bogar Soto / Noé Jara", "4 / 7", "Crimen organizado / familia"), ("Guelaguetza · Istmo · Tehuantepec · Juchitán", "25 · 38 · 32 · 25", "Territorio")],
      [5.6, 1.8, 9.2], fs=8.0)

d_h(doc, "6. Vínculo Tuxtepec (adversario, no socio)")
for t in [
    "Memelero ataca a Fernando Huerta (27-abr y 02-sep-2026, firma René Reyes JR).",
    "El expediente Tuxtepec documenta que El Blog del Capo sirve a Huerta y Gaby Delgado.",
    "Sin nodos compartidos: relación adversarial documentada.",
]:
    d_p(doc, "• " + t)
d_tab(doc, ["Origen", "Destino", "Relación", "Sustento"], ARISTAS, [2.6, 3.4, 3.6, 7.0], fs=7.4)

d_h(doc, "7. Diagrama de la red")
from docx.shared import Cm
doc.add_picture(DIAG, width=Cm(17.0))

d_h(doc, "8. Metodología y límites")
for t in [
    "Datos vía API de terceros (17-oct-2026); 60 posts con métricas y 184 comentarios muestreados.",
    "Corpus de 500 posts + 404 imágenes OCR; frecuencias de menciones de ese corpus.",
    "No se afirma identidad civil de administradores/columnistas; FB e IG no exponen listas completas sin sesión.",
]:
    d_p(doc, "• " + t, bullet=True)

docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf_path, os.path.getsize(pdf_path))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("diagrama:", DIAG, os.path.getsize(DIAG))
