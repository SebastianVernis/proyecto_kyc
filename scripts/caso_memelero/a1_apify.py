#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a1_apify.py — barrido Apify de la página «Memelero Oaxaqueño» y sus rastros en redes.
Salida: a1_apify.json
"""
import json, os, sys, time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a1_apify.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

tok = env.get("APIFY_TOKEN")
assert tok, "sin APIFY_TOKEN"
b = ApifyBroker(tok)
R = {"objeto": "Memelero Oaxaqueño", "consultas": {}}


def corre(nombre, etiqueta, query, **kw):
    t0 = time.time()
    print(f"-> {etiqueta} ({nombre}) …", flush=True)
    try:
        res = b.run_named(nombre, query, **kw)
    except Exception as e:
        res = [{"error": str(e)[:300]}]
    seg = round(time.time() - t0, 1)
    n = len(res) if isinstance(res, list) else 0
    errores = [x for x in res if isinstance(x, dict) and "error" in x] if isinstance(res, list) else []
    print(f"   {etiqueta}: {n} item(s) en {seg}s{'  ERRORES: ' + str(len(errores)) if errores else ''}", flush=True)
    R["consultas"][etiqueta] = {"actor": nombre, "n": n, "seg": seg,
                                "error": errores[:2] if errores else None, "items": res}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return res


corre("facebook-search", "FB · búsqueda de la página", "Memelero Oaxaqueño", limit=20)
corre("facebook-user-search", "FB · perfiles con ese nombre", "Memelero Oaxaqueño", max_items=10)
corre("social-media-finder", "13 redes · Memelero Oaxaqueño",
      ["Memelero Oaxaqueño", "MemeleroOaxaqueno", "memelero_oaxaqueno"],
      socials=["instagram", "facebook", "tiktok", "twitter", "youtube"])

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
for k, v in R["consultas"].items():
    print(f"  {k:34} {v['n']:>3} items  {v['seg']:>6}s  {'ERROR' if v.get('error') else 'ok'}")
