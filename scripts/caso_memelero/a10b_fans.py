#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a10b_fans.py — reacciones (públicas) de los 3 posts top de Memelero, como muestra de audiencia.
Salida: a10b_fans.json"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a10b_fans.json")
TOKEN_FILE = "/home/sebastianvernis/.hermes/cache/scratch/apify_new.env"
sys.path.insert(0, BACKEND)

tok = [l.split("=", 1)[1].strip() for l in open(TOKEN_FILE) if l.startswith("APIFY_TOKEN=")][0]
from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(tok)
a3 = json.load(open(os.path.join(HERE, "a3_live.json")))
rec = [x for x in a3["runs"]["fb_posts"]["items"] if isinstance(x, dict)]


def L(p):
    v = p.get("likes")
    return int(v["count"]) if isinstance(v, dict) and "count" in v else int(v or 0)


top = sorted(rec, key=L, reverse=True)[:3]
R = {"objeto": "Reacciones de los posts top — Memelero Oaxaqueño", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}
for i, p in enumerate(top, 1):
    t0 = time.time()
    try:
        res = b._run("apify~facebook-likes-scraper", {"startUrls": [{"url": p["url"]}], "resultsLimit": 120},
                     timeout=300, memory_mb=1024)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {e}"}]
    print(f"[post {i}] {len(res)} reacciones · {round(time.time()-t0,1)}s", flush=True)
    R["runs"].append({"post": p.get("url"), "likes": L(p), "n": len(res), "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
