#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a7c_entities.py — verificación de las páginas/perfiles del caso Tuxtepec con pages-scraper.
URLs construidas a partir de los IDs documentados en el expediente.
Salida: a7c_entities.json
"""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a7c_entities.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(env["APIFY_TOKEN"])
R = {"objeto": "Caso Tuxtepec — verificación de páginas/perfiles", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}

IDS = [
    ("1381316491723323", "El Blog del Capo (página del expediente)"),
    ("61594823667553", "Perfil responsable 61594823667553"),
    ("100000391389136", "Perfil/página documentada (OCR)"),
    ("1383423591510549", "Perfil/página documentada (OCR)"),
    ("1325966947268771", "Perfil/página documentada (OCR)"),
    ("1364679346728085", "Perfil/página documentada (OCR)"),
    ("100066927231556", "Perfil/página documentada (OCR)"),
]

for pid, etiqueta in IDS:
    t0 = time.time()
    try:
        res = b._run("apify~facebook-pages-scraper",
                     {"startUrls": [{"url": f"https://www.facebook.com/{pid}"}]}, timeout=120)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {e}"}]
    if not isinstance(res, list):
        res = [res]
    errs = [x for x in res if isinstance(x, dict) and x.get("error")]
    print(f"[{pid}] {etiqueta}: {len(res)} items · {round(time.time()-t0,1)}s · err={len(errs)}", flush=True)
    R["runs"].append({"id": pid, "etiqueta": etiqueta, "n": len(res), "seg": round(time.time() - t0, 1),
                      "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
