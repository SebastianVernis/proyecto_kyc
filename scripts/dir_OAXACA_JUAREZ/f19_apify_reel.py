#!/usr/bin/env python3
"""
f19_apify_reel.py — Todo el reel 961583560339072 + Ads Library, con actores OFICIALES de Apify.
Se corre desde el HOST (el contenedor no resuelve DNS).

Trabajos:
  1 reel        apify~facebook-reels-scraper    -> ficha del reel (autor, texto, métricas)
  2 reacciones  apify~facebook-posts-scraper    -> desglose de reacciones/shares del post
  3 comentarios apify~facebook-comments-scraper -> TODOS los comentarios (y respuestas)
  4 pagina      apify~facebook-posts-scraper    -> publicaciones de la página del caso
  5 ads         apify~facebook-ads-scraper      -> ¿la página compró anuncios? (Ads Library)

Salida: f19_<trabajo>.json  y  f19_resumen.json
"""
import json, os, sys, time, urllib.request, urllib.parse

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
TOK = ""
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    if line.strip().startswith("APIFY_TOKEN="):
        TOK = line.strip().split("=", 1)[1]

REEL = "https://www.facebook.com/reel/961583560339072"
PAGINA_ID = "1381316491723323"
PERFIL_RESP = "https://www.facebook.com/profile.php?id=61594823667553"
ADLIB = ("https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country=MX"
         "&q=%22El%20Blog%20del%20Capo%22&search_type=keyword_unordered")

TRABAJOS = [
    ("reel", "apify~facebook-reels-scraper", {"startUrls": [{"url": REEL}], "resultsLimit": 5}),
    ("reacciones", "apify~facebook-posts-scraper", {"startUrls": [{"url": REEL}], "resultsLimit": 3}),
    ("comentarios", "apify~facebook-comments-scraper",
     {"startUrls": [{"url": REEL}], "resultsLimit": 200, "includeNestedComments": True}),
    ("pagina", "apify~facebook-posts-scraper",
     {"startUrls": [{"url": f"https://www.facebook.com/{PAGINA_ID}"}, {"url": PERFIL_RESP}], "resultsLimit": 30}),
    ("ads", "apify~facebook-ads-scraper",
     {"startUrls": [{"url": PERFIL_RESP}, {"url": ADLIB}], "resultsLimit": 25, "activeStatus": "all"}),
]

def api(url, method="GET", payload=None, timeout=90):
    req = urllib.request.Request(url, method=method)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=timeout) as r:
        return json.loads(r.read().decode())

def gasto():
    try:
        d = api(f"https://api.apify.com/v2/users/me/limits?token={TOK}")["data"]
        return round(d["current"]["monthlyUsageUsd"], 4)
    except Exception as e:
        return f"err {str(e)[:60]}"

def corre(nombre, actor, entrada, timeout_s=300):
    t0 = time.time()
    print(f"\n-> {nombre}  ({actor})  límite={entrada.get('resultsLimit')}", flush=True)
    url = (f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
           f"?token={TOK}&timeout={timeout_s}&memory=1024")
    try:
        items = api(url, "POST", entrada, timeout=timeout_s + 90)
    except Exception as e:
        items = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    seg = round(time.time() - t0, 1)
    if isinstance(items, dict):
        print(f"   ERROR en {seg}s: {json.dumps(items, ensure_ascii=False)[:250]}", flush=True)
        n = 0
    else:
        n = len(items)
        print(f"   {n} item(s) en {seg}s", flush=True)
    json.dump(items, open(os.path.join(HERE, f"f19_{nombre}.json"), "w"), ensure_ascii=False, indent=1, default=str)
    return {"trabajo": nombre, "actor": actor, "n": n, "seg": seg,
            "error": items.get("error") if isinstance(items, dict) else None}

if __name__ == "__main__":
    g0 = gasto()
    print(f"gasto Apify antes: ${g0}", flush=True)
    res = [corre(*t) for t in TRABAJOS]
    g1 = gasto()
    print(f"\ngasto Apify después: ${g1}", flush=True)
    R = {"reel": REEL, "pagina_id": PAGINA_ID, "gasto_antes": g0, "gasto_despues": g1, "trabajos": res}
    try:
        if isinstance(g0, float) and isinstance(g1, float):
            R["gastado"] = round(g1 - g0, 4)
    except Exception:
        pass
    json.dump(R, open(os.path.join(HERE, "f19_resumen.json"), "w"), ensure_ascii=False, indent=1, default=str)
    print("\n=== RESUMEN ===")
    for t in res:
        print(f"  {t['trabajo']:12} {t['n']:>4} items  {t['seg']:>6}s  {'ERROR: ' + str(t['error'])[:80] if t['error'] else 'ok'}")
    print("gastado:", R.get("gastado"))
