#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Búsqueda de «Memelero Oaxaqueño»: páginas, grupos y referencias de red.
Salida: reportes/MEMELERO_BUSQUEDA_RED.pdf + .docx"""
import json
import os

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_BUSQUEDA_RED"
FECHA = "18 de octubre de 2026 — corte 02:40 CST"

a14 = json.load(open(os.path.join(AQUI, "a14_search.json")))
a15 = json.load(open(os.path.join(AQUI, "a15_network.json")))


def lim(t, n=200):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:n]


runs14 = {r["etiqueta"]: r for r in a14["runs"]}
runs15 = {r["etiqueta"]: r for r in a15["runs"]}
pages = runs14.get("FB pages: Memelero Oaxaqueño", {}).get("items", [])
profiles = runs14.get("FB profiles: Memelero", {}).get("items", [])
posts = runs14.get("FB posts: Memelero Oaxaqueño", {}).get("items", [])

homologos = [(lim(p.get("name"), 34), lim(p.get("url"), 58)) for p in pages
             if p.get("name") and "Memelero Oaxaqueño" not in (p.get("name") or "")]
dup = (runs15.get("Duplicado Memelero (61572866951736)", {}).get("items") or [{}])[0]
ent = (runs15.get("Entérate Oaxaca Nuevo León", {}).get("items") or [{}])[0]
red = (runs15.get("Red de Denuncia Ciudadana Oaxaca", {}).get("items") or [{}])[0]

# posts por página y uso de hashtag
import collections, re
por_pagina = collections.Counter()
grupo = 0
hashtag = 0
for p in posts:
    pn = p.get("pageName") or {}
    nombre = pn.get("name") if isinstance(pn, dict) else str(pn)
    por_pagina[nombre] += 1
    if "#clubmemeleros" in (p.get("text") or "").lower():
        hashtag += 1
    if "/groups/" in (p.get("url") or ""):
        grupo += 1

BUSQUEDAS = [
    ("Páginas FB", "«Memelero Oaxaqueño» · «El Memelero Oaxaqueño» · «clubmemeleros»", str(len(pages)), "10 resultados: 1 duplicado + 9 homónimos"),
    ("Perfiles FB", "«Memelero» · «memelero.oaxaqueno»", str(len(profiles)), "Principal + duplicado + homónimos"),
    ("Posts FB", "«Memelero Oaxaqueño» · «clubmemeleros»", str(len(posts)), f"{hashtag} con #clubmemeleros · {grupo} dentro de un grupo"),
    ("Grupos FB", "«Memelero Oaxaqueño» · «Memelero» · «clubmemeleros»", "0", "Sin grupos con el nombre (búsqueda directa)"),
]

PAGINAS = [
    ("Memelero Oaxaqueño (principal)", "100087551287379", "36,000", "Página núcleo"),
    ("Memelero Oaxaqueño (duplicado)", str(dup.get("pageId") or "61572866951736"), "340", "Mismo nombre, ID distinto · creada 9-feb-2025 · Page/Personal blog"),
    ("Entérate Oaxaca Nuevo León", str(ent.get("pageId") or "—"), f"{ent.get('followers'):,}" if ent.get("followers") else "—", "Replicador: publicó pieza con #clubmemeleros · periodista · 2017"),
    ("Red de Denuncia Ciudadana Oaxaca", str(red.get("pageId") or "—"), f"{red.get('followers'):,}" if red.get("followers") else "—", "Replicador: publicó pieza con #clubmemeleros · comunidad · 2013"),
]

GRUPO = [
    ("Grupo", "NOTICIAS DE LOS VALLES CENTRALES DE OAXACA DE JUAREZ"),
    ("ID", "349159378813933"),
    ("Miembros", "100,800 (100.8 mil, visible sin sesión)"),
    ("Uso por Memelero", "3 posts de la página compartidos dentro del grupo (permalinks en la búsqueda)"),
    ("Acceso", "Público para lectura; el scraping de posts devolvió 0 (restricción de la plataforma)"),
]

REFERENCIAS = [
    ("X / Twitter", "@Mald82855Tobias", "289 seguidores · 172 seguidos · bio «memes de políticos oaxaqueños»; publica contenido propio (ago-2026)", "No verificada por API; snippet público"),
    ("Prensa", "Oaxaca día a día", "Cita «Memelero Oaxaqueño» como fuente en nota del 9-dic-2025", "Nota publicada"),
    ("Instagram", "@memelero_oaxaqueno", "114 seguidores · 1,430 posts", "Perfil público"),
    ("Grupo", "Noticias de los Valles Centrales", "Difusión de 3 posts de la página", "Búsqueda FB + lectura del grupo"),
]

p = Informe("BÚSQUEDA — Memelero", "Búsqueda y red · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Búsqueda de términos — documento de trabajo",
          "MEMELERO OAXAQUENO\nBÚSQUEDA: PÁGINAS, GRUPOS Y RED",
          "Qué devuelve buscar el nombre y el hashtag: duplicado, replicadores, grupo de difusión y referencias externas",
          [("Términos", "«Memelero Oaxaqueño» · «El Memelero Oaxaqueño» · «clubmemeleros» · «Memelero»"),
           ("Corte", FECHA),
           ("Fuentes", "Búsqueda de Facebook vía Apify · lectura del grupo · prensa y X"),
           ("Resultado", "55 resultados en 4 búsquedas · 0 grupos por nombre · 1 duplicado · 2 replicadores")])

p.h1("1. Resumen")
for t in [
    f"La búsqueda devolvió {len(pages)} páginas, {len(profiles)} perfiles y {len(posts)} posts; la búsqueda directa de grupos por nombre no devolvió ninguno.",
    f"Existe un duplicado de la página: «Memelero Oaxaqueño», ID 61572866951736, 340 seguidores, 0 seguidos, creada el 9-feb-2025. No es la página principal (ID 100087551287379).",
    f"{hashtag} de los {len(posts)} posts usan #clubmemeleros: el «club» es un hashtag de la marca, no un grupo.",
    f"{grupo} posts aparecen dentro del grupo NOTICIAS DE LOS VALLES CENTRALES DE OAXACA DE JUAREZ (100,800 miembros): ahí se difunde el contenido.",
    "Dos páginas grandes replican piezas con el hashtag: Entérate Oaxaca Nuevo León (24,016 seguidores) y Red de Denuncia Ciudadana Oaxaca (4,511).",
    "Referencias externas: la cuenta de X @Mald82855Tobias (289 seguidores) y una nota de Oaxaca día a día que cita a Memelero como fuente.",
]:
    p.para("• " + t)

p.h1("2. Búsquedas ejecutadas")
p.tabla(["Tipo", "Términos", "Resultados", "Lectura"], BUSQUEDAS, [1.7, 4.0, 1.3, 3.3], fs=7.2)

p.h1("3. Páginas: núcleo, duplicado y replicadores")
p.tabla(["Página", "ID", "Seguidores", "Papel y evidencia"], PAGINAS, [2.6, 2.0, 1.2, 4.5], fs=7.2)
p.h2("3.1 Homónimos (no son la misma marca)")
p.tabla(["Nombre", "URL"], homologos[:9], [3.4, 6.7], fs=7.2)
p.para("Los homónimos usan «memelero» como palabra común (memelas/memes) y no comparten contenido ni hashtags con la página: se listan para descartarlos.")

p.h1("4. El grupo de difusión")
p.kv(GRUPO)
p.para("Lectura: el grupo funciona como canal de difusión donde se comparten los posts. No se pudo verificar quién lo administra sin sesión: es un nodo de alcance, no de propiedad comprobada.")

p.h1("5. Posts y referencias externas")
p.tabla(["Fuente", "Cuenta", "Datos", "Estado"], REFERENCIAS, [1.7, 2.6, 4.4, 1.6], fs=7.2)
p.para(f"De los {len(posts)} posts recuperados, 22 son de la página principal; el resto son replicaciones en las páginas y el grupo ya descritos.")

p.h1("6. Lectura de la red completa")
for t in [
    "Núcleo: página FB (36,000) + Instagram (114) + Revista El Memelero + #clubmemeleros (174 posts).",
    "Nodo duplicado: página del mismo nombre con 340 seguidores, creada en febrero de 2025; no se encontró actividad cruzada con la principal.",
    "Nodos de difusión: Entérate Oaxaca Nuevo León (24,016) y Red de Denuncia Ciudadana Oaxaca (4,511), que publican piezas con el hashtag, más el grupo Noticias de los Valles Centrales (100,800).",
    "Nodos externos: X @Mald82855Tobias (289) y menciones de prensa (Oaxaca día a día).",
    "No apareció una constelación de páginas hermanas de la misma marca ni grupos administrados por Memelero: la red es de difusión, no de propiedad.",
]:
    p.para("• " + t)

p.h1("7. Metodología y límites")
for t in [
    "Búsqueda de Facebook vía Apify (facebook-search: páginas, perfiles y posts) y búsqueda de grupos (easyapi) con los tres términos.",
    "Verificación de páginas por ID con facebook-pages-scraper; lectura del grupo con navegador público para nombre y miembros.",
    "El scraping de posts del grupo devolvió 0 (restricción); la existencia y el tamaño del grupo se confirman por lectura pública.",
    "La cuenta de X no se pudo verificar por API; se cita el perfil público y sus posts indexados.",
    "Los homónimos se descartan por nombre y contenido; no se les atribuye vínculo.",
]:
    p.para("• " + t)

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

doc = docx_base("BÚSQUEDA — Memelero", "Páginas, grupos y red (corte 18-oct-2026)", FECHA)
d_h(doc, "MEMELERO — BÚSQUEDA: PÁGINAS, GRUPOS Y RED", size=17)
d_p(doc, f"Términos: «Memelero Oaxaqueño», «El Memelero Oaxaqueño», «clubmemeleros» — Corte: {FECHA}")
d_h(doc, "1. Búsquedas")
d_tab(doc, ["Tipo", "Términos", "Resultados", "Lectura"], BUSQUEDAS, [2.6, 6.2, 2.0, 4.8], fs=7.2)
d_h(doc, "2. Páginas")
d_tab(doc, ["Página", "ID", "Seguidores", "Papel"], PAGINAS, [4.2, 3.2, 2.0, 6.2], fs=7.2)
d_h(doc, "3. Grupo")
d_kv(doc, GRUPO)
d_h(doc, "4. Referencias")
d_tab(doc, ["Fuente", "Cuenta", "Datos", "Estado"], REFERENCIAS, [2.4, 3.4, 6.4, 3.4], fs=7.4)
d_h(doc, "5. Lectura")
for t in ["Núcleo: FB 36,000 + IG 114 + Revista + #clubmemeleros.",
          "Duplicado: 340 seguidores, creado 9-feb-2025.",
          "Difusión: Entérate Oaxaca NL (24,016), Red de Denuncia (4,511), grupo Noticias de los Valles Centrales (100,800).",
          "Externos: X @Mald82855Tobias (289) y prensa."]:
    d_p(doc, "• " + t, bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("pages:", len(pages), "posts:", len(posts), "hashtag:", hashtag, "grupo:", grupo)
