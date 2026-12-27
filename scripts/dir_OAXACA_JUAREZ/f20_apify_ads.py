#!/usr/bin/env python3
"""
f20_apify_ads.py — ¿Compraron anuncios? Meta Ad Library, con el actor oficial.
Se usa la URL canónica "ver todos los anuncios de la página" (view_all_page_id), que es el input correcto
(el 400 anterior fue por activeStatus='all'; el enum válido es '', 'active' o 'inactive').
Se consultan tres objetos: la PÁGINA (1381316491723323), el PERFIL responsable (61594823667553) y
la PAGE de "La Molienda" (1325966947268771). Salida: f20_ads_<objeto>.json
"""
import json, os, time, urllib.request

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
TOK = ""
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    if line.strip().startswith("APIFY_TOKEN="):
        TOK = line.strip().split("=", 1)[1]

OBJETOS = {
    "pagina_blog_del_capo": "1381316491723323",
    "perfil_responsable": "61594823667553",
    "la_molienda": "1325966947268771",
}
ACTOR = "apify~facebook-ads-scraper"

def api(url, method="GET", payload=None, timeout=300):
    req = urllib.request.Request(url, method=method)
    data = json.dumps(payload).encode() if payload is not None else None
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=timeout) as r:
        return json.loads(r.read().decode())

def url_adlib(pid, estado):
    return (f"https://www.facebook.com/ads/library/?active_status={estado}&ad_type=all&country=MX"
            f"&view_all_page_id={pid}&search_type=page&media_type=all")

def gasto():
    try:
        return round(api(f"https://api.apify.com/v2/users/me/limits?token={TOK}")["data"]["current"]["monthlyUsageUsd"], 4)
    except Exception as e:
        return f"err {str(e)[:50]}"

g0 = gasto()
print(f"gasto antes: ${g0}", flush=True)
RES = {}
for nombre, pid in OBJETOS.items():
    for estado in ("active", "inactive"):
        etq = f"{nombre}__{estado}"
        entrada = {"startUrls": [{"url": url_adlib(pid, estado)}], "resultsLimit": 30}
        t0 = time.time()
        print(f"\n-> {etq}  ({pid}, {estado})", flush=True)
        try:
            items = api(f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items"
                        f"?token={TOK}&timeout=280&memory=1024", "POST", entrada)
        except Exception as e:
            items = {"error": f"{type(e).__name__}: {str(e)[:250]}"}
        seg = round(time.time() - t0, 1)
        n = 0 if isinstance(items, dict) else len(items)
        err = items.get("error") if isinstance(items, dict) else None
        print(f"   {n} item(s) en {seg}s{'  ERROR: ' + str(err)[:120] if err else ''}", flush=True)
        RES[etq] = {"page_id": pid, "estado": estado, "n": n, "seg": seg, "error": err}
        json.dump(items, open(os.path.join(HERE, f"f20_ads_{etq}.json"), "w"), ensure_ascii=False, indent=1, default=str)

g1 = gasto()
print(f"\ngasto después: ${g1}", flush=True)
json.dump({"objetos": OBJETOS, "gasto_antes": g0, "gasto_despues": g1, "resultados": RES},
          open(os.path.join(HERE, "f20_ads_resumen.json"), "w"), ensure_ascii=False, indent=1, default=str)
print("\n=== RESUMEN ADS ===")
for k, v in RES.items():
    print(f"  {k:36} {v['n']:>3} anuncio(s)  {v['seg']:>6}s  {'ERROR: ' + str(v['error'])[:70] if v['error'] else 'ok'}")
