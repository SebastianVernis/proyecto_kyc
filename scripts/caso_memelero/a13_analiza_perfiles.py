#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a13_analiza_perfiles.py — clasifica los perfiles comentaristas con las señales de Apify.
Entrada: a11_cuentas.json + a12_profiles.json
Salida: a13_analisis.json + reportes/MEMELERO_PERFILES_ANEXO.csv
"""
import csv
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
cuentas = json.load(open(os.path.join(AQUI, "a11_cuentas.json")))
raw = json.load(open(os.path.join(AQUI, "a12_profiles.json")))
items = []
for r in raw.get("runs", []):
    items += [x for x in r.get("items", []) if isinstance(x, dict)]


def norm(u):
    return (u or "").strip().rstrip("/").lower()


por_url = {}
for it in items:
    por_url[norm(it.get("inputUrl"))] = it

GENERICA = re.compile(r"is on Facebook\. Join Facebook|Facebook gives people the power", re.I)
ANIO = re.compile(r"[._-](20(2[0-9]))$")
DIGITOS = re.compile(r"[._-]\d{2,}$")

filas = []
for c in cuentas:
    it = por_url.get(norm(c.get("url"))) or por_url.get(norm("https://www.facebook.com/" + str(c.get("id"))))
    if it is None:
        # buscar por nombre exacto
        it = next((x for x in items if (x.get("fullName") or "").strip().lower() == c["name"].strip().lower()), None)
    bio = (it or {}).get("bio") or ""
    generica = bool(GENERICA.search(bio))
    fol = (it or {}).get("followerCount")
    score = (it or {}).get("dataCompletenessScore") or 0
    usuario = (it or {}).get("username") or ""
    if it is None or not it.get("success"):
        estado = "NO EXTRAÍDA"
    elif (not generica) or (isinstance(fol, int) and fol > 0):
        estado = "CON HUELLA PÚBLICA"
    else:
        estado = "SIN HUELLA PÚBLICA"
    anio = (ANIO.search(usuario or "") or [None, None])[1]
    filas.append({"nombre": c["name"], "url": c.get("url") or "", "id": c.get("id") or "",
                  "comentarios": c.get("n", 0), "likes": c.get("likes", 0),
                  "usuario": usuario, "bio": bio[:180], "generica": generica,
                  "followers": fol, "score": score, "anio_usuario": anio,
                  "usuario_numerico": bool(DIGITOS.search(usuario or "")),
                  "estado": estado})

import collections
res = collections.Counter(f["estado"] for f in filas)
con_huella = [f for f in filas if f["estado"] == "CON HUELLA PÚBLICA"]
anios = collections.Counter(f["anio_usuario"] for f in filas if f["anio_usuario"])
sin_fol = sum(1 for f in con_huella if not f["followers"])
max_fol = sorted(con_huella, key=lambda f: (f["followers"] or 0), reverse=True)[:8]

analisis = {"total": len(filas), "estados": dict(res), "con_huella": len(con_huella),
            "genericas": sum(1 for f in filas if f["generica"]),
            "sin_followers_entre_huella": sin_fol, "anios_usuario": dict(anios),
            "top_followers": [(f["nombre"], f["followers"]) for f in max_fol],
            "filas": filas}
json.dump(analisis, open(os.path.join(AQUI, "a13_analisis.json"), "w"), ensure_ascii=False, indent=1)

with open(f"{OUT}/MEMELERO_PERFILES_ANEXO.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
    w.writeheader()
    w.writerows(filas)

print("total:", len(filas), "| estados:", dict(res))
print("añadas en usuario:", dict(anios), "| genéricas:", analisis["genericas"])
print("top followers:", analisis["top_followers"][:5])
print("CSV ->", f"{OUT}/MEMELERO_PERFILES_ANEXO.csv")
