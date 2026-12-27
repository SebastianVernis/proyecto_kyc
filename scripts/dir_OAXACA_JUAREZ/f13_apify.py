#!/usr/bin/env python3
"""
f13_apify.py — Apify OSINT con el broker del propio proyecto (backend/apify_broker.py).
Se ejecuta DESDE EL HOST porque el contenedor no resuelve DNS (resolv.conf -> MagicDNS de Tailscale).
Actores: tri_angle~social-media-finder (13 redes), apify~facebook-search-scraper, lexis-solutions~facebook-user-search.
Salida: f13_apify.json
"""
import json, os, sys, time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
OUT = os.path.join(HERE, "f13_apify.json")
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
R = {"sujeto": "JANETH ILIANA HERRERA FLORES / «llana Herrera»", "objeto": 'página "El Blog del Capo"', "consultas": {}}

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

corre("social-media-finder", "13 redes · nombre completo", ["Janeth Iliana Herrera Flores", "llana Herrera"])
corre("facebook-user-search", "Facebook · búsqueda de persona", "Janeth Iliana Herrera Flores", max_items=10)
corre("facebook-search", "Facebook · página del caso", "El Blog del Capo", limit=15)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
for k, v in R["consultas"].items():
    print(f"  {k:34} {v['n']:>3} items  {v['seg']:>6}s  {'ERROR' if v.get('error') else 'ok'}")
