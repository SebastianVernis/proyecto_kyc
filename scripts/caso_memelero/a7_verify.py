#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a7_verify.py — verificación de TODOS los nodos de Memelero con actores de Apify.
Entidades: página FB, Instagram, autores, Revista/club, nodos Tuxtepec, dominio y rastro público.
Salida: a7_verify.json (incremental)."""
import json
import os
import sys
import time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero"
OUT = os.path.join(HERE, "a7_verify.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

b = ApifyBroker(env["APIFY_TOKEN"])
R = {"objeto": "Memelero Oaxaqueño — verificación", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": []}


def run(nombre, etiqueta, query, timeout=180, **kw):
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
    R["runs"].append({"etiqueta": etiqueta, "actor": nombre, "query": str(query)[:80],
                      "n": len(res), "seg": seg, "error": errs[:2] or None, "items": res})
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return res


# 1) Página FB (verificación base — actor directo, no está en el catálogo del broker)
t0 = time.time()
try:
    res = b._run("apify~facebook-pages-scraper",
                 {"startUrls": [{"url": "https://www.facebook.com/memelero.oaxaqueno/"}]},
                 timeout=120)
except Exception as e:
    res = [{"error": f"{type(e).__name__}: {e}"}]
if not isinstance(res, list):
    res = [res]
print(f"[FB página] apify~facebook-pages-scraper: {len(res)} items · {round(time.time()-t0,1)}s", flush=True)
R["runs"].append({"etiqueta": "FB página", "actor": "apify~facebook-pages-scraper",
                  "query": "memelero.oaxaqueno", "n": len(res), "seg": round(time.time() - t0, 1),
                  "error": [x for x in res if isinstance(x, dict) and x.get("error")][:1] or None, "items": res})
json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
# 2) Búsqueda de perfiles por nombre (autores + página)
for q in ("René Reyes JR", "Abigail Torres", "Romeo Zúñiga", "Memelero Oaxaqueño"):
    run("facebook-user-search", "FB perfil: " + q, q, max_items=10, timeout=150)
# 3) Búsqueda de páginas/entidades del ecosistema
for q in ("El Blog del Capo", "Sol Villegas", "Cuentos de la Cuarta", "La Molienda",
          "Gaby Delgado", "Fernando Huerta", "Revista El Memelero Oaxaqueño", "clubmemeleros",
          "Salomón Jara", "Claudia Sheinbaum", "Morena Oaxaca", "INE"):
    run("facebook-search", "FB página/entidad: " + q, q, limit=10, timeout=120)
# 4) Redes de los autores
for q in ("René Reyes JR", "Abigail Torres", "Romeo Zúñiga"):
    run("social-media-finder", "13 redes: " + q, q,
        socials=["facebook", "instagram", "threads", "tiktok", "youtube", "linkedin",
                 "medium", "pinterest", "askfm", "discord", "github", "steam", "twitch"], timeout=150)
# 5) Instagram (actores alternativos)
run("instagram-profile", "IG perfil retry", "memelero_oaxaqueno", timeout=150)
run("instagram-user-search", "IG búsqueda", "Memelero Oaxaqueño", max_items=15, timeout=150)
run("instagram-search-scraper", "IG search", "Memelero Oaxaqueño", limit=15, timeout=150)
# 6) Dominio (contactos en el sitio)
run("contact-info-scraper", "Web dominio", "https://memelerooaxaqueno.org/", max_depth=1, max_pages=5, timeout=150)
# 7) Rastro público en buscador
run("google-search", "Google", "Memelero Oaxaqueño", limit=10, timeout=150)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nRESUMEN:", len(R["runs"]), "consultas ->", OUT, flush=True)
for r in R["runs"]:
    print(f"  {r['etiqueta'][:44]:46s} {r['n']:>3} items {'ERROR' if r.get('error') else 'ok'}")
