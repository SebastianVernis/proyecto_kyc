#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a5_comments.py — comentaristas de los posts top de Memelero (nodos de la red).
Toma los 5 posts con más interacción de a3_live.json y corre facebook-comments-scraper.
Salida: a5_comments.json
"""
import json
import os
import time

import requests

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a5_comments.json")
BASE = "https://api.apify.com/v2"

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
TOK = env.get("APIFY_TOKEN")

j = json.load(open(os.path.join(HERE, "a3_live.json")))
posts = j["runs"]["fb_posts"]["items"]


def c(p, k):
    v = p.get(k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            if "count" in kk.lower():
                return int(vv or 0)
    return int(v or 0) if isinstance(v, (int, float)) else 0


rank = sorted(posts, key=lambda p: c(p, "likes") * 2 + c(p, "shares") * 5, reverse=True)[:5]
urls = [p["url"] for p in rank if p.get("url")]
print("posts objetivo:", len(urls), flush=True)

R = {"objeto": "Memelero Oaxaqueño — comentaristas", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": {}}
url = f"{BASE}/acts/apify~facebook-comments-scraper/run-sync-get-dataset-items"
for i, u in enumerate(urls, 1):
    try:
        r = requests.post(url, params={"token": TOK, "timeout": 240, "memory": 1024},
                          json={"startUrls": [{"url": u}], "resultsLimit": 50}, timeout=360)
        items = r.json() if r.headers.get("content-type", "").startswith("application/json") else [{"error": r.text[:200]}]
        if isinstance(items, dict):
            items = [items]
    except Exception as e:
        items = [{"error": f"{type(e).__name__}: {e}"}]
    print(f"  [{i}/{len(urls)}] {len(items)} items", flush=True)
    R["runs"][u] = items
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
