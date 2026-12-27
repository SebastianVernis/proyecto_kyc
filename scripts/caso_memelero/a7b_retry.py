#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a7b_retry.py — reintento de las consultas lentas con timeouts amplios (autores, IG por username).
Salida: a7b_retry.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a7b_retry.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(env["APIFY_TOKEN"])
R = {"objeto": "Memelero Oaxaqueño — reintento verificación", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}


def run(nombre, etiqueta, query, timeout=280, **kw):
    t0 = time.time()
    try:
        res = b.run_named(nombre, query, timeout=timeout, **kw)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:200]}"}]
    if not isinstance(res, list):
        res = [res]
    seg = round(time.time() - t0, 1)
    errs = [x for x in res if isinstance(x, dict) and x.get("error")]
    print(f"[{etiqueta}] {nombre}: {len(res)} items · {seg}s · err={len(errs)}", flush=True)
    R["runs"].append({"etiqueta": etiqueta, "actor": nombre, "query": str(query)[:80], "n": len(res),
                      "seg": seg, "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return res


for q in ("René Reyes JR", "Abigail Torres", "Romeo Zúñiga", "Memelero Oaxaqueño"):
    run("facebook-user-search", "FB perfil (reintento): " + q, q, max_items=5)
for q in ("René Reyes JR", "Abigail Torres", "Romeo Zúñiga"):
    run("social-media-finder", "13 redes (reintento): " + q, q,
        socials=["facebook", "instagram", "threads", "tiktok", "youtube", "linkedin", "medium", "pinterest"], timeout=240)
run("instagram-search-users", "IG search-users", "memelero_oaxaqueno", mode="enriched", max_items=10, timeout=240)
run("instagram-user-search", "IG user-search (reintento)", "memelero_oaxaqueno", max_items=10, timeout=240)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nRESUMEN:", len(R["runs"]), "consultas ->", OUT, flush=True)
for r in R["runs"]:
    print(f"  {r['etiqueta'][:44]:46s} {r['n']:>3} items {'ERROR' if r.get('error') else 'ok'}")
