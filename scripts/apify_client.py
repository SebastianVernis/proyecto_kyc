#!/usr/bin/env python3
"""Cliente mínimo de Apify para el proyecto KYC (perfil argos).

El token vive en el entorno del agente (APIFY_TOKEN) y NUNCA se imprime: este script
lo lee y lo usa internamente. Si falta, sale con código 2 y un mensaje claro.

Uso:
  python scripts/apify_client.py me                     # cuenta, plan y crédito del mes
  python scripts/apify_client.py actors -q "facebook posts"   # busca actores en la tienda
  python scripts/apify_client.py info <actor>           # ficha del actor (input schema, precio)
  python scripts/apify_client.py run <actor> --input '{"...":1}' [--wait 300] [--out datos.json]
  python scripts/apify_client.py dataset <datasetId> [--limit 500] [--out salida.json]
  python scripts/apify_client.py runs [--limit 10]      # últimas corridas y su costo

<actor> acepta "usuario/actor" o el id interno (p. ej. "apify/facebook-posts-scraper").
Los resultados se guardan en JSON; el script imprime sólo un resumen (nunca el token).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = 'https://api.apify.com/v2'
UA = 'argos-osint/1.0'


def token() -> str:
    t = (os.environ.get('APIFY_TOKEN') or '').strip()
    if not t:
        sys.exit('Falta APIFY_TOKEN en el entorno del agente.')
    return t


def call(path: str, params: dict | None = None, body: dict | None = None, method: str | None = None):
    q = dict(params or {})
    url = f'{API}{path}?' + urllib.parse.urlencode(q) if q else f'{API}{path}'
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method or ('POST' if body is not None else 'GET'),
                                 headers={'Authorization': f'Bearer {token()}',
                                          'Content-Type': 'application/json', 'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read()[:400].decode('utf-8', 'ignore')
        sys.exit(f'Apify HTTP {e.code}: {detail}')


def cmd_me(_a):
    me = call('/users/me')['data']
    lim = call('/users/me/limits')['data']
    mon = call('/users/me/usage/monthly')['data']
    usado = mon.get('totalUsageCreditsUsdAfterVolumeDiscount', 0)
    tope = (lim.get('monthlyUsageCycle') or {}).get('limitUsd') or lim.get('limits', {}).get('maxMonthlyUsageUsd')
    print(json.dumps({'usuario': me.get('username'), 'plan': (me.get('plan') or {}).get('id'),
                      'credito_usado_usd': round(float(usado), 2), 'tope_usd': tope,
                      'resets_at': (lim.get('monthlyUsageCycle') or {}).get('resetsAt')}, ensure_ascii=False))


def cmd_actors(a):
    d = call('/store', {'search': a.q, 'limit': a.limit, 'sortBy': 'popularity'})
    for it in d['data']['items'][:a.limit]:
        print(f"{it.get('username')}/{it.get('name')}\t{it.get('title')}\t"
              f"usos={it.get('stats',{}).get('totalRuns')}\tpricing={it.get('pricingModel')}")


def cmd_info(a):
    actor = urllib.parse.quote(a.actor.replace('/', '~'), safe='~')
    d = call(f'/acts/{actor}')['data']
    print(json.dumps({'id': d.get('id'), 'titulo': d.get('title'), 'usos': d.get('stats', {}).get('totalRuns'),
                      'precio': d.get('pricingInfos'), 'input': d.get('exampleRunInput')}, ensure_ascii=False)[:2500])


def cmd_run(a):
    actor = urllib.parse.quote(a.actor.replace('/', '~'), safe='~')
    payload = json.loads(a.input) if a.input else {}
    # El input del actor va en la RAÍZ del cuerpo, no anidado bajo "input"
    # (anidarlo devuelve «Field input.startUrls is required»). `waitForFinish` es un
    # parámetro de la URL, no del cuerpo.
    d = call(f'/acts/{actor}/runs', {'waitForFinish': 30}, dict(payload))['data']
    run_id = d.get('id')
    limite = time.time() + max(a.wait, 30)
    while d.get('status') in ('READY', 'RUNNING') and time.time() < limite:
        time.sleep(5)
        d = call(f'/actor-runs/{run_id}')['data']

    items = []
    if d.get('defaultDatasetId') and d.get('status') == 'SUCCEEDED':
        items = call(f"/datasets/{d['defaultDatasetId']}/items",
                     {'format': 'json', 'clean': 'true', 'limit': a.limit})
        if a.out:
            with open(a.out, 'w', encoding='utf-8') as f:
                json.dump(items, f, ensure_ascii=False, indent=1)

    # El uso se liquida unos segundos después de terminar: si viene vacío, se relee.
    if d.get('usageTotalUsd') is None:
        time.sleep(3)
        d = call(f'/actor-runs/{run_id}')['data']

    print(json.dumps({'run_id': run_id, 'status': d.get('status'),
                      'dataset': d.get('defaultDatasetId'),
                      'costo_usd': d.get('usageTotalUsd'),
                      'items': len(items) if items else d.get('stats', {}).get('itemCount')},
                     ensure_ascii=False))
    if a.out and items:
        print(f'guardado {a.out} ({len(items)} items)')


def cmd_dataset(a):
    items = call(f'/datasets/{a.dataset}/items', {'format': 'json', 'clean': 'true', 'limit': a.limit})
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        print(f'guardado {a.out} ({len(items)} items)')
    else:
        print(json.dumps(items[:5], ensure_ascii=False, indent=1)[:3000])
        print(f'... {len(items)} items')


def cmd_runs(a):
    for r in call('/actor-runs', {'limit': a.limit})['data']['items']:
        print(f"{r.get('id')}\t{r.get('status')}\t{r.get('startedAt')}\t{r.get('usageTotalUsd')}\t{r.get('actId')}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('me').set_defaults(f=cmd_me)
    p = sub.add_parser('actors'); p.add_argument('-q', default=''); p.add_argument('--limit', type=int, default=10)
    p.set_defaults(f=cmd_actors)
    p = sub.add_parser('info'); p.add_argument('actor'); p.set_defaults(f=cmd_info)
    p = sub.add_parser('run'); p.add_argument('actor'); p.add_argument('--input', default='{}')
    p.add_argument('--wait', type=int, default=120); p.add_argument('--out')
    p.add_argument('--limit', type=int, default=500)
    p.set_defaults(f=cmd_run)
    p = sub.add_parser('dataset'); p.add_argument('dataset'); p.add_argument('--limit', type=int, default=500)
    p.add_argument('--out'); p.set_defaults(f=cmd_dataset)
    p = sub.add_parser('runs'); p.add_argument('--limit', type=int, default=10); p.set_defaults(f=cmd_runs)
    a = ap.parse_args()
    a.f(a)


if __name__ == '__main__':
    main()
