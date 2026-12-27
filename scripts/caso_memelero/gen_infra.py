#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe 2/2 — INFRAESTRUCTURA DIGITAL de Memelero Oaxaqueño.
Salida: reportes/MEMELERO_OAXAQUENO_INFRAESTRUCTURA.pdf + .docx"""
import json
import os

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_OAXAQUENO_INFRAESTRUCTURA"
FECHA = "17 de octubre de 2026 — corte 22:10 CST"

a3 = json.load(open(os.path.join(AQUI, "a3_live.json")))
fb = a3["runs"]["fb_page"]["items"][0]
rec = a3["runs"]["fb_posts"]["items"]

ACTIVOS = [
    ("Página de Facebook", "ID 100087551287379", "Activa", "facebook.com/memelero.oaxaqueno · 36,000 seguidores · 367 seguidos · categorías «Profile / Digital creator»"),
    ("Instagram", "@memelero_oaxaqueno", "Activa", "114 seguidores · 271 seguidos · 1,430 posts (dato público)"),
    ("Dominio principal", "memelerooaxaqueno.org", "Activo", "Registrado 17-sep-2026 · expira 17-sep-2027 · Cloudflare Registrar"),
    ("Dominio citado en el sitio", "memelero-oaxaqueno.com", "No registrado", "RDAP (Verisign) responde 404: el dominio no existe; el canonical del sitio apunta ahí"),
    ("Sitio / archivo", "pages.dev + .org", "Activo", "Proyecto memelero-oaxaqueno · 500 posts · 404 imágenes · 24 videos · 26 MB"),
    ("Medios originales", "scontent-*.fbcdn.net", "Activo", "Miniaturas y fotos servidas por la CDN de Facebook; el archivo conserva copias locales"),
]

DESPLIEGUE = [
    ("Proyecto Cloudflare Pages", "memelero-oaxaqueno (sin proveedor Git: carga manual)"),
    ("Dominios del proyecto", "memelero-oaxaqueno.pages.dev · memelerooaxaqueno.org"),
    ("Deployment producción más reciente", "8dfa98ee-3744-42d0-a543-280bc58bb1a6 — hace ~3 semanas (18-sep-2026 aprox.)"),
    ("Deployments producción anteriores", "363ca718-b408-42f6-8414-98a6c6673deb · 2c9a6011-d877-4b4e-91d5-3fd70df644eb — hace ~4 semanas"),
    ("Cuenta Cloudflare", "misma cuenta con la que opera la red de sitios Oaxaca del proyecto (referencia interna, no se publica el identificador completo)"),
    ("Certificado .pages.dev", "Let's Encrypt YE1 — 18-sep-2026 06:25 → 17-dic-2026 06:25"),
    ("Certificado .org", "Google Trust Services WE1 — 18-sep-2026 06:30 → 17-dic-2026 07:29"),
]

DNS = [
    ("Nameservers", "bryce.ns.cloudflare.com · martha.ns.cloudflare.com (Cloudflare)"),
    ("Registros A", "104.21.25.32 · 172.67.222.73 (IP de proxy Cloudflare, no del origen)"),
    ("MX (correo)", "NINGUNO — el dominio no tiene correo configurado"),
    ("TXT / CAA", "NINGUNO — sin verificaciones ni restricción de emisoras de certificados"),
    ("Registro RDAP (.org)", "Registro 2026-09-17 18:56:34Z · expira 2027-09-17 · última modificación 2026-09-22 · registrador Cloudflare, Inc. · datos del registrante no públicos (privacidad)"),
    ("Historial web", "Primera captura Wayback Machine: 19-sep-2026 07:46 (redirección 301). No hay capturas anteriores: el sitio nació ese fin de semana."),
    ("Dominio .com", "No registrado (404 de Verisign). El sitio, sin embargo, declara en su canonical «https://memelero-oaxaqueno.com/»."),
]

CABECERAS = [
    ("server", "cloudflare"),
    ("cache-control", "public, max-age=0, must-revalidate"),
    ("x-content-type-options", "nosniff"),
    ("referrer-policy", "strict-origin-when-cross-origin"),
    ("access-control-allow-origin", "*"),
    ("alt-svc", "h3=\":443\"; ma=86400"),
    ("strict-transport-security", "AUSENTE (sin HSTS)"),
    ("cf-ray", "a4c4b21048a2765b-DFW (borde Dallas)"),
]

CONTENIDO = [
    ("Posts archivados", "500 (25-mar → 17-sep-2026) + 60 recientes con métricas (20-sep → 16-oct-2026)"),
    ("Imágenes", "404 archivos JPEG · 26 MB · EXIF: 0 imágenes con metadatos (limpios)"),
    ("Formatos dominantes", "512×640 (111) · 526×526 (74) · 720×540 (61) · 514×640 (47) · 526×935 (20) · 526×789 (8)"),
    ("Videos", "24 de 500 posts (4.8%)"),
    ("Analítica / píxeles", "NINGUNO — sin GA, sin Meta Pixel, sin scripts externos; sólo HTML/CSS/JS propios"),
    ("robots.txt / sitemap.xml", "AUSENTES — el servidor devuelve HTML con estado 200 (soft-404); sin control de indexación"),
    ("Espejo .org ↔ pages.dev", "Idéntico (misma huella SHA-256: a5734ae3b8a2…)"),
    ("Canonical declarado", "https://memelero-oaxaqueno.com/ (dominio no registrado) — incoherencia SEO"),
]

HUELLA = [
    ("Cadencia del corpus", "mar 33 · abr 102 · may 73 · jun 66 · jul 75 · ago 103 · sep 48 (hasta el 17)"),
    ("Horario dominante", "15:00–22:00 CST (pico 19:00–20:00); actividad secundaria de madrugada"),
    ("Firmas", "224 de 500 posts (45%) — René Reyes JR 115 · Abigail Torres 67 · Romeo Zúñiga 42"),
    ("Engagement (60 posts)", "9,209 likes · 4,907 shares · media 153 likes / 82 shares · mediana 47.5 · máximo 2,044"),
    ("Reacciones", "like 7,256 · haha 1,440 · wow 174"),
    ("Medios", "Miniaturas alojadas en scontent-lga3-3.xx.fbcdn.net (CDN de Facebook); el archivo las replica en local"),
]

RIESGOS = [
    ("Dominio .com no registrado", "El canonical apunta a un dominio inexistente: cualquiera puede registrarlo (typosquatting) y romper/redirigir la identidad del sitio.", "Registrar memelero-oaxaqueno.com o corregir el canonical a .org"),
    ("Dominio .org a 1 año", "Expira 17-sep-2027; si falla la renovación se pierde el dominio y el historial.", "Renovación automática y alerta de vencimiento"),
    ("Sin correo ni CAA", "No hay MX (canal de contacto institucional) ni restricción de emisoras de certificados.", "Añadir MX si se requiere correo; publicar CAA"),
    ("Sin HSTS", "La primera visita puede degradarse a HTTP.", "Añadir cabecera Strict-Transport-Security"),
    ("Sin robots/sitemap y soft-404", "Motores de búsqueda indexan mal; cualquier ruta inexistente responde 200.", "Publicar robots.txt/sitemap.xml y un 404 real"),
    ("Archivo en una sola cuenta", "El sitio depende de un solo proyecto Cloudflare; no hay réplica externa.", "Respaldo periódico del sitio y del JSON de posts"),
    ("Sin analítica propia", "No hay medición del tráfico del archivo (sólo métricas de plataforma).", "Analítica mínima si se requiere medición"),
    ("IG bloquea extracción", "No se pudo verificar la actividad de Instagram por API (sí sus datos públicos).", "Verificación manual o capturas del perfil"),
]

p = Informe("INFRAESTRUCTURA — Memelero Oaxaqueño", "Infraestructura digital · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Infraestructura digital — documento de trabajo",
          "INFRAESTRUCTURA — MEMELERO OAXAQUENO",
          "Cuentas, dominios, hosting, TLS y huella operativa de la página y su archivo",
          [("Sujeto", "Memelero Oaxaqueño — página FB ID 100087551287379"),
           ("Corte", FECHA),
           ("Fuentes", "Consulta en vivo: DNS, RDAP, TLS, cabeceras HTTP, Wayback Machine + proyecto Cloudflare Pages + API de scraping")])

p.h1("1. Superficie digital (inventario)")
p.tabla(["Activo", "Identificador", "Estado", "Detalle"], ACTIVOS, [2.0, 2.5, 1.35, 4.35], fs=7.6)

p.h1("2. Hosting y despliegue del sitio")
p.kv(DESPLIEGUE)

p.h1("3. Dominios y DNS")
p.kv(DNS)
p.para("Lectura: la infraestructura del sitio es la de un proyecto Cloudflare Pages de carga manual, publicado el 17-18 de septiembre de 2026 "
       "con dominio propio registrado el mismo día en Cloudflare Registrar (a un año, con privacidad de registrante). El sitio sólo existe como web: no hay correo, "
       "no hay subdominios, no hay restricción de emisoras (CAA). El detalle más relevante es la incoherencia entre el dominio real (.org) y el canonical declarado (.com), "
       "que además no está registrado.")

p.h1("4. TLS y cabeceras HTTP")
p.tabla(["Cabecera / atributo", "Valor observado"], CABECERAS, [2.6, 7.7], fs=8.0)
p.para("Ambos certificados (Let's Encrypt para .pages.dev y Google Trust Services para .org) se emitieron el 18-sep-2026, el mismo día en que el proyecto quedó publicado. "
       "Las cabeceras son las estándar de Cloudflare Pages; no hay HSTS ni cabeceras adicionales de seguridad.")

p.h1("5. Contenido del archivo")
p.kv(CONTENIDO)
p.para("El archivo es un espejo estático de la página: 500 publicaciones con imágenes y videos, servido desde Cloudflare Pages, sin analítica ni dependencias externas. "
       "La limpieza de metadatos de las imágenes es total (0 con EXIF), lo que impide atribuciones por cámara/software, pero también confirma un pipeline de publicación controlado.")

p.h1("6. Huella operativa de la página")
p.kv(HUELLA)
p.para("El patrón de publicación (2-3 diarios, tarde-noche, con firma individual y formato de «revista») corresponde a un equipo humano pequeño y regular, "
       "no a una operación automatizada: no hay ráfagas de cientos de posts ni horarios de robot distribuidos 24/7.")

p.h1("7. Observaciones, riesgos y recomendaciones")
p.tabla(["Hallazgo", "Riesgo / lectura", "Acción sugerida"], RIESGOS, [1.9, 4.4, 4.0], fs=7.4)

p.h1("8. Metodología y límites")
for t in [
    "Consultas en vivo el 17-oct-2026: dig (1.1.1.1 y 8.8.8.8), RDAP (Verisign para .com; PIR para .org), openssl s_client, cabeceras HTTP de .org y .pages.dev, Wayback CDX API.",
    "Proyecto y deployments consultados con la herramienta de Cloudflare Pages desde el host; las fechas de deployment se expresan como las reporta el panel (semanas relativas) y por los certificados (18-sep-2026).",
    "El sitio está servido por Cloudflare: las IP observadas son del proxy (no revelan el origen). Sin acceso al panel de transparencia de la página ni a la lista de administradores; no se infieren identidades.",
    "El dominio .com se reporta como no registrado con base en la respuesta 404 del RDAP autoritativo de Verisign el 17-oct-2026.",
]:
    p.para("• " + t)

pdf_path = f"{OUT}/{BASE}.pdf"
p.output(pdf_path)

# ---------- DOCX ----------
doc = docx_base("INFRAESTRUCTURA — Memelero Oaxaqueño", "Infraestructura digital — Memelero Oaxaqueño (corte 17-oct-2026)", FECHA)
d_h(doc, "INFRAESTRUCTURA — MEMELERO OAXAQUENO", size=20)
d_h(doc, "Cuentas, dominios, hosting, TLS y huella operativa de la página y su archivo", size=12, color=(0x3C, 0x3C, 0x3C), space=0)
d_p(doc, f"Sujeto: Memelero Oaxaqueño — página FB ID 100087551287379 — Corte: {FECHA}")
d_p(doc, "Fuentes: DNS, RDAP, TLS, cabeceras HTTP, Wayback + proyecto Cloudflare Pages + API de scraping")

d_h(doc, "1. Superficie digital (inventario)")
d_tab(doc, ["Activo", "Identificador", "Estado", "Detalle"], ACTIVOS, [3.0, 3.8, 2.0, 7.8], fs=7.6)
d_h(doc, "2. Hosting y despliegue del sitio")
d_kv(doc, DESPLIEGUE)
d_h(doc, "3. Dominios y DNS")
d_kv(doc, DNS)
d_h(doc, "4. TLS y cabeceras HTTP")
d_tab(doc, ["Cabecera / atributo", "Valor observado"], CABECERAS, [5.0, 10.6], fs=8.0)
d_h(doc, "5. Contenido del archivo")
d_kv(doc, CONTENIDO)
d_h(doc, "6. Huella operativa de la página")
d_kv(doc, HUELLA)
d_h(doc, "7. Observaciones, riesgos y recomendaciones")
d_tab(doc, ["Hallazgo", "Riesgo / lectura", "Acción sugerida"], RIESGOS, [3.4, 7.2, 5.0], fs=7.4)
d_h(doc, "8. Metodología y límites")
for t in [
    "Consultas en vivo del 17-oct-2026 (dig, RDAP, TLS, cabeceras, Wayback CDX).",
    "Proyecto y deployments de Cloudflare Pages consultados desde el host; fechas relativas del panel y certificados del 18-sep-2026.",
    "IP del proxy (no origen); sin acceso a transparencia ni administradores; .com no registrado según RDAP.",
]:
    d_p(doc, "• " + t, bullet=True)

docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf_path, os.path.getsize(pdf_path))
print("DOCX:", docx_path, os.path.getsize(docx_path))
