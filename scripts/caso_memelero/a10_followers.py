#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a10_followers.py — seguidores de las páginas del caso con la API key nueva (free tier $5).
Actor: easyapi~facebook-followers-scraper ($0.00299/resultado en FREE).
Salida: a10_followers.json
"""
import json
import os
import sys
import time
import urllib.request

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a10_followers.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = None
for line in open(TOKEN_FILE, encoding="utf-8"):
    if line.startswith("APIFY_TOKEN="):
        tok = line.split("=", 1)[1].strip()
if not tok:
    for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
        if line.startswith("APIFY_TOKEN="):
            tok = line.split("=", 1)[1].strip()

from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)

PAGINAS = [
    ("Memelero Oaxaqueño (muestra)", "https://www.facebook.com/100087551287379", 1000, 36000),
    ("La Molienda", "https://www.facebook.com/1325966947268771", 50, 6),
    ("Uzeir Rustamoff (@RustamoV)", "https://www.facebook.com/100000391389136", 200, None),
    ("Зеленый чай +", "https://www.facebook.com/100066927231556", 250, 543),
    ("El Blog del Capo (retirada)", "https://www.facebook.com/1381316491723323", 50, 769),
]

R = {"objeto": "Seguidores de las páginas del caso (Apify, free tier)",
     "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}

for nombre, url, limite, declarados in PAGINAS:
    t0 = time.time()
    try:
        res = b._run("easyapi~facebook-followers-scraper", {"url": url, "maxItems": limite},
                     timeout=300, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    if not isinstance(res, list):
        res = [res]
    seg = round(time.time() - t0, 1)
    errs = [x for x in res if isinstance(x, dict) and x.get("error")]
    print(f"[{nombre}] {len(res)} items · {seg}s · err={len(errs)}", flush=True)
    if res and isinstance(res[0], dict):
        print("   muestra:", json.dumps(res[0], ensure_ascii=False)[:220], flush=True)
    R["runs"].append({"pagina": nombre, "url": url, "declarados": declarados, "limite": limite,
                      "n": len(res), "seg": seg, "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

total = sum(len([x for x in r["items"] if isinstance(x, dict) and not x.get("error")]) for r in R["runs"])
print(f"\nTOTAL items: {total} · costo aprox: ${total * 0.00299:.2f} + arranques", flush=True)
json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
