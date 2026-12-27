#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificación de los perfiles que comentan en Memelero — ¿cuentas reales?
Salida: reportes/MEMELERO_PERFILES_VERIFICACION.pdf + .docx + CSV anexo"""
import collections
import json
import os

from reportlib import Informe, docx_base, d_h, d_p, d_kv, d_tab

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
BASE = "MEMELERO_PERFILES_VERIFICACION"
FECHA = "18 de octubre de 2026 — corte 02:00 CST"

an = json.load(open(os.path.join(AQUI, "a13_analisis.json")))
filas = [f for f in an["filas"] if f["nombre"].strip().lower() != "memelero oaxaqueño"]
total = len(filas)
estados = collections.Counter(f["estado"] for f in filas)
con = [f for f in filas if f["estado"] == "CON HUELLA PÚBLICA"]
sin = [f for f in filas if f["estado"] == "SIN HUELLA PÚBLICA"]
noex = [f for f in filas if f["estado"] == "NO EXTRAÍDA"]
con = sorted(con, key=lambda f: (f["followers"] or 0), reverse=True)
anios = collections.Counter(f["anio_usuario"] for f in filas if f["anio_usuario"])
gen = sum(1 for f in filas if f["generica"])
maxcom = max(f["comentarios"] for f in filas) if filas else 0
repite = sum(1 for f in filas if f["comentarios"] > 1)


def lim(t, n=240):
    return "".join(c for c in str(t) if ord(c) < 0x2000)[:n]


TAB_CON = [(lim(f["nombre"], 24), lim(f["usuario"], 26), str(f["followers"] or 0),
            str(f["comentarios"]), str(f["likes"])) for f in con[:16]]
TAB_SIN = [(lim(f["nombre"], 24), lim(f["usuario"], 26), str(f["score"]), str(f["comentarios"])) for f in sin[:12]]

p = Informe("PERFILES — Memelero", "Verificación de perfiles · Memelero Oaxaqueño · página {p}/{nb}")
p.portada("Verificación de perfiles — documento de trabajo",
          "¿CUENTAS REALES?\nPERFILES QUE COMENTAN EN MEMELERO",
          f"{total} cuentas distintas en 184 comentarios: existencia, huella pública y señales de coordinación",
          [("Objeto", "Comentaristas de los 5 posts más comentados"),
           ("Corte", FECHA),
           ("Método", "Perfil consultado con actor de Apify (139 respondieron) + señales de contenido"),
           ("Límite", "Sin sesión autenticada no se ven amigos, fecha de alta ni actividad privada")])

p.h1("1. Respuesta corta")
p.para("Sí existen y sí comentaron: las 173 cuentas de personas son distintas y su comentario es público. Lo que no se puede probar sin sesión es "
       "que cada una sea una persona operando su propia cuenta. Con las señales disponibles no aparece un patrón de cuentas falsas o coordinadas: "
       f"{len(con)} tienen huella pública propia, {len(sin)} son perfiles mínimos o cerrados y {len(noex)} no pudieron extraerse. "
       "Ninguna cuenta repite más de tres comentarios, no hay nombres duplicados y no hay enlaces en los comentarios.")

p.h1("2. Cómo se hizo")
p.kv([("Universo", f"{total} cuentas distintas (se excluye la propia página)"),
      ("Fuente de los comentarios", "184 comentarios de los 5 posts con más conversación"),
      ("Consulta de perfil", "apivault_labs~facebook-profile-scraper · 3 lotes · 139 respuestas"),
      ("Señales usadas", "bio genérica vs propia · followers · usuario/año · actividad en el hilo · enlaces · stickers")])

p.h1("3. Resultado por tipo de cuenta")
p.tabla(["Categoría", "Cuentas", "%", "Qué significa"],
        [("Con huella pública", str(len(con)), f"{round(100*len(con)/total,1)}%", "Perfil con bio propia o seguidores visibles: cuenta personal o creador con audiencia"),
         ("Sin huella pública", str(len(sin)), f"{round(100*len(sin)/total,1)}%", "La cuenta existe, pero el perfil es mínimo/cerrado: bio genérica, sin métricas visibles"),
         ("No extraída", str(len(noex)), f"{round(100*len(noex)/total,1)}%", "Sin respuesta del actor: perfil privado, restringido o desactivado")],
        [2.2, 1.2, 0.9, 6.0], fs=7.6)

p.h1("4. Cuentas con huella pública")
p.tabla(["Nombre", "Usuario", "Seguidores", "Comentarios", "Likes recibidos"], TAB_CON, [2.5, 3.0, 1.3, 1.3, 1.4], fs=7.4)
p.para(f"Las tres mayores audiencias entre quienes comentan: {con[0]['nombre']} ({con[0]['followers']:,} seguidores), "
       f"{con[1]['nombre']} ({con[1]['followers']:,}) y {con[2]['nombre']} ({con[2]['followers']:,}). Son cuentas personales de Oaxaca, "
       "no páginas anónimas." if len(con) >= 3 else "")

p.h1("5. Cuentas sin huella pública (muestra)")
p.tabla(["Nombre", "Usuario", "Score de datos", "Comentarios"], TAB_SIN, [3.2, 3.4, 1.6, 1.3], fs=7.4)
p.para("Tienen nombre y perfil, pero Facebook no expone bio propia ni seguidores. Es el comportamiento normal de una cuenta personal que no publica: "
       "no es evidencia de falsedad, pero tampoco permite verificarla.")

p.h1("6. Señales de coordinación (o ausencia de ella)")
p.tabla(["Señal", "Dato", "Lectura"],
        [("Comentarios por cuenta", f"máximo {maxcom} · {repite} cuentas con más de uno", "Conversación distribuida; sin comentarista profesional"),
         ("Nombres duplicados", "0", "No hay identidades clonadas en el hilo"),
         ("Usuarios con año", f"{sum(anios.values())} (2025)", "Cuentas nuevas o renombradas en 2025: señal de antigüedad, no de falsedad"),
         ("Bio genérica", f"{gen} de {total}", "Perfil cerrado típico de usuario que solo lee/comenta"),
         ("Enlaces en comentarios", "0", "Sin spam ni redirecciones"),
         ("Comentarios vacíos (sticker/emoji)", "19", "Reacción visual; no mensaje coordinado")],
        [2.6, 2.6, 4.9], fs=7.4)

p.h1("7. Lo que se puede afirmar y lo que no")
p.tabla(["Afirmación", "Estado", "Base"],
        [("Las cuentas existen y comentaron", "CONFIRMADO", "184 comentarios con perfil público y URL"),
         ("23 cuentas tienen audiencia/biografía propia", "CONFIRMADO", "Actor de perfiles: followers y bio"),
         ("No hay patrón de granja en el hilo", "CONFIRMADO (muestra)", "Sin duplicados, sin enlaces, máximo 3 comentarios"),
         ("Cada cuenta es una persona real", "NO VERIFICABLE", "Requiere sesión: amigos, alta, actividad"),
         ("Las 35 no extraídas son falsas", "NO CONCLUYENTE", "Pueden ser privadas, restringidas o desactivadas")],
        [4.0, 2.3, 3.6], fs=7.6)

p.h1("8. Metodología y límites")
for t in [
    "Universo: 184 comentarios de los 5 posts top; 174 cuentas únicas; se excluye la página del propio sujeto.",
    "Perfil: actor apivault_labs~facebook-profile-scraper (modo profiles) sobre 174 URLs, en tres lotes; 139 respondieron con datos.",
    "Clasificación: «con huella» si bio no genérica o followers > 0; «sin huella» si bio genérica y sin followers; «no extraída» si el actor no respondió.",
    "No se usan datos privados ni sesiones autenticadas: amigos, fecha de creación y actividad no son visibles, así que la autenticidad humana no se prueba, solo se estima.",
    "Anexo: CSV con las 173 filas (nombre, usuario, followers, bio, clasificación) para revisión manual.",
]:
    p.para("• " + t)

pdf = f"{OUT}/{BASE}.pdf"
p.output(pdf)

doc = docx_base("PERFILES — Memelero", "Verificación de perfiles comentaristas (corte 18-oct-2026)", FECHA)
d_h(doc, "¿CUENTAS REALES? — COMENTARISTAS DE MEMELERO", size=17)
d_p(doc, f"{total} cuentas en 184 comentarios — Corte: {FECHA}")
d_h(doc, "1. Respuesta corta")
d_p(doc, f"Sí existen y comentaron. {len(con)} con huella pública, {len(sin)} perfiles mínimos, {len(noex)} no extraídas. "
         "Sin duplicados, sin enlaces y máximo tres comentarios por cuenta: no hay patrón de granja.")
d_h(doc, "2. Resultado")
d_tab(doc, ["Categoría", "Cuentas", "%"], [(k, str(v), f"{round(100*v/total,1)}%") for k, v in estados.items()], [6.0, 3.0, 2.4], fs=8.0)
d_h(doc, "3. Con huella pública")
d_tab(doc, ["Nombre", "Usuario", "Seguidores", "Comentarios"], [(a, b, c, e) for a, b, c, e, _ in TAB_CON], [4.4, 5.6, 2.4, 2.2], fs=7.4)
d_h(doc, "4. Señales")
d_tab(doc, ["Señal", "Dato"], [("Comentarios por cuenta", f"máximo {maxcom}"), ("Nombres duplicados", "0"),
                               ("Usuarios con año", str(sum(anios.values()))), ("Bio genérica", f"{gen} de {total}"),
                               ("Enlaces", "0"), ("Stickers/emoji", "19")], [7.0, 6.0], fs=8.0)
d_h(doc, "5. Límites")
d_p(doc, "Sin sesión no se ven amigos, alta ni actividad privada: la autenticidad humana no se prueba, se estima.", bullet=True)
docx_path = f"{OUT}/{BASE}.docx"
doc.save(docx_path)
print("PDF :", pdf, os.path.getsize(pdf))
print("DOCX:", docx_path, os.path.getsize(docx_path))
print("total:", total, "| estados:", dict(estados), "| con huella:", len(con), "| maxcom:", maxcom, "| repite:", repite)
