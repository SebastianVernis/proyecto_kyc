#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a15_network.py — verifica duplicados, páginas replicadoras y el grupo donde circula Memelero.
Salida: a15_network.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a15_network.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = [l.split("=", 1)[1].strip() for l in open(TOKEN_FILE) if l.startswith("APIFY_TOKEN=")][0]
from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)
R = {"objeto": "Red ampliada — duplicados, replicadores y grupo", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}


def guarda(et, actor, res, seg):
    if not isinstance(res, list):
        res = [res]
    print(f"[{et}] {len(res)} items · {seg}s", flush=True)
    R["runs"].append({"etiqueta": et, "actor": actor, "n": len(res), "seg": seg, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)


PAGES = [
    ("Duplicado Memelero (61572866951736)", "https://www.facebook.com/61572866951736"),
    ("Entérate Oaxaca Nuevo León", "https://www.facebook.com/100064047249103"),
    ("Red de Denuncia Ciudadana Oaxaca", "https://www.facebook.com/100077213510497"),
    ("Intrigapolítica", "https://www.facebook.com/Intrigapolitica"),
]
for et, url in PAGES:
    t0 = time.time()
    try:
        res = b._run("apify~facebook-pages-scraper", {"startUrls": [{"url": url}]}, timeout=180, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {e}"}]
    guarda(et, "pages", res, round(time.time() - t0, 1))

t0 = time.time()
try:
    res = b._run("memo23~facebook-public-group-posts-scraper",
                 {"startUrls": [{"url": "https://www.facebook.com/groups/349159378813933"}], "search": "Memelero", "maxPosts": 20},
                 timeout=300, memory_mb=1024)
except Exception as e:
    res = [{"error": f"{type(e).__name__}: {e}"}]
guarda("Grupo 349159378813933 — posts con «Memelero»", "group-posts", res, round(time.time() - t0, 1))

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
