#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a16_related.py — verifica las páginas relacionadas del informe de administración.
Salida: a16_related.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a16_related.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = [l.split("=", 1)[1].strip() for l in open(TOKEN_FILE) if l.startswith("APIFY_TOKEN=")][0]
from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)
R = {"objeto": "Páginas relacionadas — informe de administración", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}

PAGINAS = [
    ("Colectivo Colibrí de Jade", "https://www.facebook.com/DEJADECOLIBRICOLECTIVO"),
    ("Memelerita Oaxaqueña", "https://www.facebook.com/profile.php?id=61574643520315"),
    ("Memelerito Oaxaqueño", "https://www.facebook.com/profile.php?id=61574756525999"),
    ("Pata de Guanaco", "https://www.facebook.com/pata.de.guanaco.2025"),
    ("Chiquerito Oaxaqueño", "https://www.facebook.com/profile.php?id=61561237799044"),
    ("Memelero MX", "https://www.facebook.com/profile.php?id=61551055456823"),
    ("Jade Colibrí (perfil)", "https://www.facebook.com/jade.colibri.2025"),
    ("Espacio-Arte Psicoactivx", "https://www.facebook.com/profile.php?id=100064761188479"),
    ("Librería Arte y Artesanías", "https://www.facebook.com/elcuervoledijoalgatonegro"),
    ("Colectivo Cultural Minatitlán", "https://www.facebook.com/minatitlancolectivocultural"),
    ("El Ángel de Fuego", "https://www.facebook.com/profile.php?id=61550493594338"),
]

for et, url in PAGINAS:
    t0 = time.time()
    try:
        res = b._run("apify~facebook-pages-scraper", {"startUrls": [{"url": url}]}, timeout=180, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {e}"}]
    if not isinstance(res, list):
        res = [res]
    print(f"[{et}] {len(res)} items · {round(time.time()-t0,1)}s", flush=True)
    R["runs"].append({"etiqueta": et, "url": url, "n": len(res), "seg": round(time.time() - t0, 1), "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

print("JSON ->", OUT, flush=True)
