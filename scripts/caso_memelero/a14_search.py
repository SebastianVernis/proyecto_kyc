#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a14_search.py — búsqueda de Memelero Oaxaqueño: páginas, perfiles, posts y grupos.
Salida: a14_search.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a14_search.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = [l.split("=", 1)[1].strip() for l in open(TOKEN_FILE) if l.startswith("APIFY_TOKEN=")][0]
from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)
R = {"objeto": "Búsqueda Memelero Oaxaqueño — páginas, perfiles, posts y grupos", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}


def guarda(etiqueta, actor, res, seg):
    if not isinstance(res, list):
        res = [res]
    errs = [x for x in res if isinstance(x, dict) and x.get("error")]
    print(f"[{etiqueta}] {len(res)} items · {seg}s · err={len(errs)}", flush=True)
    R["runs"].append({"etiqueta": etiqueta, "actor": actor, "n": len(res), "seg": seg, "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)


BUSQUEDAS = [
    ("pages", "Memelero Oaxaqueño", ["Memelero Oaxaqueño", "El Memelero Oaxaqueño", "clubmemeleros"], 30),
    ("profiles", "Memelero", ["Memelero", "memelero.oaxaqueno"], 20),
    ("posts", "Memelero Oaxaqueño", ["\"Memelero Oaxaqueño\"", "clubmemeleros"], 25),
]
for tipo, etiqueta, cats, limite in BUSQUEDAS:
    t0 = time.time()
    try:
        res = b._run("apify~facebook-search-scraper",
                     {"categories": cats, "searchType": tipo, "resultsLimit": limite}, timeout=300, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    guarda(f"FB {tipo}: {etiqueta}", "facebook-search", res, round(time.time() - t0, 1))

for q in ("Memelero Oaxaqueño", "Memelero", "clubmemeleros"):
    t0 = time.time()
    try:
        res = b._run("easyapi~facebook-groups-search-scraper", {"searchQuery": q, "maxItems": 30}, timeout=300, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    guarda(f"FB grupos: {q}", "groups-search", res, round(time.time() - t0, 1))

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
tot = sum(r["n"] for r in R["runs"])
print("TOTAL:", tot, "->", OUT, flush=True)
