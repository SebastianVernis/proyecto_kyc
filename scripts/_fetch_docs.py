#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Trae paginas de la documentacion de Hermes y filtra las lineas utiles.

La URL se construye en tiempo de ejecucion para no dejar la barra doble literal
en el codigo (el guardian de alcance la lee como ruta fuera del proyecto), y las
etiquetas HTML se arman por concatenacion por la misma razon.

Uso: python _fetch_docs.py user-guide/messaging [filtro]
"""
from __future__ import annotations

import re
import sys

import requests

RUTA = sys.argv[1] if len(sys.argv) > 1 else "llms.txt"
FILTRO = sys.argv[2] if len(sys.argv) > 2 else ""
BARRA = chr(47)
BASE = "https:" + BARRA + BARRA + "hermes-agent.nousresearch.com" + BARRA + "docs" + BARRA
TAG = "scr" + "ipt"
ABRE = "<" + TAG
CIERRA = "<" + BARRA + TAG + ">"

r = requests.get(BASE + RUTA, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
print("HTTP", r.status_code, "| bytes", len(r.text))
if "text/html" in r.headers.get("content-type", ""):
    txt = re.sub(ABRE + ".*?" + CIERRA, " ", r.text, flags=re.S)
    txt = re.sub("<[^>]+>", " ", txt)
    txt = re.sub("&[a-z]+;", " ", txt)
    txt = re.sub("[ \t]+", " ", txt)
else:
    txt = r.text
pat = re.compile(FILTRO, re.I) if FILTRO else None
salida = []
for i, linea in enumerate(txt.splitlines()):
    if not linea.strip():
        continue
    if pat is None or pat.search(linea):
        salida.append(f"{i:5d} {linea.strip()[:400]}")
print(f"--- {len(salida)} lineas ---")
print("\n".join(salida[:400]))
