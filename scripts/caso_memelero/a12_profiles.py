#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a12_profiles.py — verificación de los 174 perfiles que comentan.
Actor: apivault_labs~facebook-profile-scraper (mode=profiles).
Salida: a12_profiles.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a12_profiles.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = [l.split("=", 1)[1].strip() for l in open(TOKEN_FILE) if l.startswith("APIFY_TOKEN=")][0]
from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)
cuentas = json.load(open(os.path.join(HERE, "a11_cuentas.json")))
urls = [(c["url"] or c["id"]) for c in cuentas]
R = {"objeto": "Verificación de perfiles comentaristas — Memelero", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}

CH = 60
for i in range(0, len(urls), CH):
    lote = urls[i:i + CH]
    t0 = time.time()
    try:
        res = b._run("apivault_labs~facebook-profile-scraper", {"mode": "profiles", "profileUrls": lote},
                     timeout=300, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    if not isinstance(res, list):
        res = [res]
    print(f"[lote {i//CH+1}] {len(lote)} urls -> {len(res)} items · {round(time.time()-t0,1)}s", flush=True)
    R["runs"].append({"desde": i, "n_urls": len(lote), "n": len(res), "seg": round(time.time() - t0, 1), "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

tot = sum(len(r["items"]) for r in R["runs"])
print(f"\nTOTAL items: {tot} · costo aprox ${tot*0.004:.2f}", flush=True)
json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
