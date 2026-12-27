#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a6_ig.py — reintento de perfil IG con dos actores (profile scraper + instagram-scraper).
Salida: a6_ig.json
"""
import json
import os
import time

import requests

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a6_ig.json")
BASE = "https://api.apify.com/v2"

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
TOK = env.get("APIFY_TOKEN")
R = {"objeto": "Memelero Oaxaqueño IG", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": {}}


def run(actor, payload, etiqueta, timeout=240):
    t0 = time.time()
    try:
        r = requests.post(f"{BASE}/acts/{actor}/run-sync-get-dataset-items",
                          params={"token": TOK, "timeout": timeout, "memory": 1024},
                          json=payload, timeout=timeout + 120)
        items = r.json() if r.headers.get("content-type", "").startswith("application/json") else [{"error": r.text[:200]}]
        if isinstance(items, dict):
            items = [items]
    except Exception as e:
        items = [{"error": f"{type(e).__name__}: {e}"}]
    seg = round(time.time() - t0, 1)
    errs = [x for x in items if isinstance(x, dict) and x.get("error")]
    print(f"[{etiqueta}] {len(items)} items {seg}s errores={len(errs)}", flush=True)
    R["runs"][etiqueta] = {"actor": actor, "n": len(items), "seg": seg, "items": items}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return items


run("apify~instagram-profile-scraper", {"usernames": ["memelero_oaxaqueno"]}, "profile_retry")
run("apify~instagram-scraper", {"username": ["memelero_oaxaqueno"], "resultsType": "details", "resultsLimit": 1}, "ig_scraper")
json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
