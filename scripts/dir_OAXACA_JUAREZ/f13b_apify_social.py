#!/usr/bin/env python3
"""
f13b_apify_social.py — social-media-finder (tri_angle) con la lista de redes VÁLIDA.
El broker trae por defecto socials=["...","twitter","snapchat","reddit","spotify"], y el actor
solo acepta: askfm, discord, facebook, github, instagram, linkedin, medium, pinterest, steam,
threads, tiktok, twitch, youtube  -> con el default SIEMPRE responde HTTP 400 invalid-input.
Salida: f13b_apify_social.json
"""
import json, os, sys, time

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
OUT = os.path.join(HERE, "f13b_apify_social.json")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from apify_broker import ApifyBroker  # noqa: E402

VALIDAS = ["facebook", "instagram", "linkedin", "tiktok", "youtube", "twitch",
           "medium", "pinterest", "github", "threads", "discord", "steam", "askfm"]
b = ApifyBroker(env["APIFY_TOKEN"])
R = {"actor": "tri_angle~social-media-finder", "socials": VALIDAS, "consultas": {}}

for etq, nombres in [("persona", ["Janeth Iliana Herrera Flores", "llana Herrera"]),
                     ("pagina", ["El Blog del Capo"])]:
    t0 = time.time()
    print(f"-> {etq}: {nombres}  …", flush=True)
    try:
        res = b.run_named("social-media-finder", nombres, socials=VALIDAS)
    except Exception as e:
        res = [{"error": f"{type(e).__name__}: {str(e)[:300]}"}]
    seg = round(time.time() - t0, 1)
    errs = [x for x in res if isinstance(x, dict) and "error" in x]
    print(f"   {etq}: {len(res)} item(s) en {seg}s {'ERROR: ' + json.dumps(errs[0], ensure_ascii=False)[:200] if errs else ''}", flush=True)
    R["consultas"][etq] = {"nombres": nombres, "n": len(res), "seg": seg, "items": res}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
for etq, v in R["consultas"].items():
    print(f"== {etq} ({v['n']} items)")
    for it in (v["items"] or [])[:8]:
        print("   ", json.dumps(it, ensure_ascii=False, default=str)[:300])
