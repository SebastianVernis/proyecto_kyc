#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a3_apify_live.py — datos vivos de la página FB, sus posts (métricas) y el perfil IG.
Llama actores de Apify directamente (no todos están en el broker).
Salida: a3_live.json
"""
import json
import os
import sys
import time

import requests

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a3_live.json")
BASE = "https://api.apify.com/v2"

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
TOK = env.get("APIFY_TOKEN")
assert TOK, "sin APIFY_TOKEN"

R = {"objeto": "Memelero Oaxaqueño", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": {}}


def api_get(path, **params):
    params["token"] = TOK
    r = requests.get(f"{BASE}/{path}", params=params, timeout=60)
    return r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text[:400])


def run_actor(actor, payload, etiqueta, timeout=300, mem=1024):
    t0 = time.time()
    url = f"{BASE}/acts/{actor}/run-sync-get-dataset-items"
    try:
        r = requests.post(url, params={"token": TOK, "timeout": timeout, "memory": mem},
                          json=payload, timeout=timeout + 150)
        items = r.json() if r.headers.get("content-type", "").startswith("application/json") else [{"error": "no-json", "body": r.text[:300]}]
        if isinstance(items, dict):
            items = [items]
    except Exception as e:
        items = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    seg = round(time.time() - t0, 1)
    errs = [x for x in items if isinstance(x, dict) and x.get("error")]
    print(f"[{etiqueta}] {actor}: {len(items)} items · {seg}s · errores={len(errs)}", flush=True)
    R["runs"][etiqueta] = {"actor": actor, "n": len(items), "seg": seg, "error": errs[:3] or None, "items": items}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return items


print("== cuenta Apify:", api_get("users/me")[0], flush=True)
st, me = api_get("users/me")
if st == 200:
    d = me.get("data", {})
    print("   plan:", d.get("plan"), "| uso:", json.dumps(d.get("monthlyUsage", {}))[:300], flush=True)

run_actor("apify~facebook-pages-scraper",
          {"startUrls": [{"url": "https://www.facebook.com/memelero.oaxaqueno/"}]},
          "fb_page", timeout=180)

run_actor("apify~facebook-posts-scraper",
          {"startUrls": [{"url": "https://www.facebook.com/memelero.oaxaqueno/"}], "resultsLimit": 60},
          "fb_posts", timeout=300)

run_actor("apify~facebook-comments-scraper",
          {"startUrls": [{"url": "https://www.facebook.com/memelero.oaxaqueno/"}], "resultsLimit": 80},
          "fb_comments", timeout=300)

run_actor("apify~instagram-profile-scraper",
          {"usernames": ["memelero_oaxaqueno"]},
          "ig_profile", timeout=240)

print("\nJSON ->", OUT, flush=True)
for k, v in R["runs"].items():
    print(f"  {k:12s} {v['n']:>4} items {v['seg']:>6}s {'ERROR' if v.get('error') else 'ok'}")
