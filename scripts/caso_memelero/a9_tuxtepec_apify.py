#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a9_tuxtepec_apify.py — datos frescos de La Molienda (único nodo publicador que sigue en línea).
Salida: a9_tuxtepec.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a9_tuxtepec.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(env["APIFY_TOKEN"])
R = {"objeto": "Tuxtepec — datos frescos La Molienda", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}


def guarda(etiqueta, nombre, res, seg):
    if not isinstance(res, list):
        res = [res]
    errs = [x for x in res if isinstance(x, dict) and x.get("error")]
    print(f"[{etiqueta}] {nombre}: {len(res)} items · {seg}s · err={len(errs)}", flush=True)
    R["runs"].append({"etiqueta": etiqueta, "actor": nombre, "n": len(res), "seg": seg,
                      "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)


URL = "https://www.facebook.com/1325966947268771"
t0 = time.time()
try:
    res = b._run("apify~facebook-posts-scraper", {"startUrls": [{"url": URL}], "resultsLimit": 30}, timeout=120)
except Exception as e:
    res = [{"error": f"{type(e).__name__}: {e}"}]
guarda("La Molienda — posts", "facebook-posts-scraper", res, round(time.time() - t0, 1))

posts = [x for x in res if isinstance(x, dict) and not x.get("error") and x.get("url")]
posts = sorted(posts, key=lambda x: (x.get("likes") or x.get("likesCount") or 0), reverse=True)[:2]
for i, po in enumerate(posts, 1):
    t0 = time.time()
    try:
        cr = b._run("apify~facebook-comments-scraper", {"startUrls": [{"url": po["url"]}], "resultsLimit": 50}, timeout=120)
    except Exception as e:
        cr = [{"error": f"{type(e).__name__}: {e}"}]
    guarda(f"La Molienda — comentarios post {i}", "facebook-comments-scraper", cr, round(time.time() - t0, 1))

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
