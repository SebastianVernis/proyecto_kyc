#!/usr/bin/env python3
"""Construye las tablas y hallazgos del informe de auditoría."""
import json
import re
import sys
import collections
from datetime import datetime, date

sys.path.insert(0, 'datos/jara')
from analiza2 import parse_spend  # noqa: E402

BASE = 'datos/jara/'
ads = json.load(open(BASE + 'gob_page_full.json', encoding='utf-8'))


def st(a):
    return datetime.strptime(a['start_date_formatted'][:19], '%Y-%m-%d %H:%M:%S').date()


def en(a):
    return datetime.strptime(a['end_date_formatted'][:19], '%Y-%m-%d %H:%M:%S').date() if a.get('end_date_formatted') else st(a)


def mid(a):
    lo, hi = parse_spend(a.get('spend'))
    return ((lo or 0) + (hi or 0)) / 2


def lo_(a):
    return parse_spend(a.get('spend'))[0] or 0


def hi_(a):
    return parse_spend(a.get('spend'))[1] or 0


def body(a):
    s = a.get('snapshot') or {}
    return re.sub(r'\s+', ' ', ((s.get('body') or {}).get('text') or ''))


def byline(a):
    return (a.get('snapshot') or {}).get('byline')


def fev_email(a):
    return (a.get('fev_info') or {}).get('email') or ''


tot_mid = sum(mid(a) for a in ads)
tot_lo = sum(lo_(a) for a in ads)
tot_hi = sum(hi_(a) for a in ads)

# por año
anios = collections.defaultdict(lambda: {'n': 0, 'lo': 0.0, 'hi': 0.0, 'mid': 0.0})
for a in ads:
    y = str(st(a).year)
    anios[y]['n'] += 1
    anios[y]['lo'] += lo_(a)
    anios[y]['hi'] += hi_(a)
    anios[y]['mid'] += mid(a)

# entidad pagadora (FEV)
fev = collections.defaultdict(lambda: {'n': 0, 'mid': 0.0, 'desde': date(2100, 1, 1), 'hasta': date(2000, 1, 1)})
for a in ads:
    e = fev_email(a)
    k = e if e else 'SIN ENTIDAD DECLARADA'
    fev[k]['n'] += 1
    fev[k]['mid'] += mid(a)
    fev[k]['desde'] = min(fev[k]['desde'], st(a))
    fev[k]['hasta'] = max(fev[k]['hasta'], en(a))

# byline
bl = collections.Counter(byline(a) or 'SIN FIRMA' for a in ads)

# temas
TEMAS = [
    ('Obra pública e inversión', r'invert|mdp|carretera|bacheo|reencarpet|inaugur|construcc|infraestructura'),
    ('Programas sociales y tarjetas', r'tarjeta|pensi[oó]n|\bapoyo|\bbeca|programa social'),
    ('Seguridad', r'segur|polic|guardia nacional|delito|homicid'),
    ('Informes de gobierno', r'informe'),
    ('Llamado al voto / electoral', r'\bvota\b|\bvoto\b|elecci|casilla|jornada electoral'),
    ('Crítica a la oposición', r'PRIAN|\bPRI\b|\bPAN\b|corrup'),
]
temas = []
for nombre, pat in TEMAS:
    sel = [a for a in ads if re.search(pat, body(a), re.I)]
    temas.append({'tema': nombre, 'n': len(sel), 'mid': sum(mid(a) for a in sel)})

# ventanas de veda
VEDAS = [
    ('Veda y jornada electoral federal 2024', date(2024, 5, 30), date(2024, 6, 2)),
    ('Veda y jornada elección judicial 2025', date(2025, 5, 29), date(2025, 6, 1)),
    ('Veda y jornada electoral Oaxaca 2022', date(2022, 6, 2), date(2022, 6, 5)),
]
vedas = []
for nombre, i, f in VEDAS:
    sel = [a for a in ads if st(a) <= f and en(a) >= i]
    vedas.append({'ventana': nombre, 'n': len(sel), 'mid': sum(mid(a) for a in sel),
                  'piezas': [{'ini': st(a).isoformat(), 'fin': en(a).isoformat(), 'gasto': a.get('spend'),
                              'texto': body(a)[:110], 'byline': byline(a)} for a in sel[:6]]})

# duplicados
def norm(s):
    return re.sub(r'[^a-z0-9áéíóúñü ]', '', re.sub(r'\s+', ' ', s or '').strip().lower())[:160]


grp = collections.defaultdict(list)
for a in ads:
    k = norm(body(a))
    if k:
        grp[k].append(a)
dups = sorted(((k, v) for k, v in grp.items() if len(v) > 1), key=lambda t: -len(t[1]))
dup_ads = sum(len(v) for k, v in dups)
dup_gasto = sum(sum(mid(x) for x in v) for k, v in dups)

# sin etiqueta
sin_et = [a for a in ads if not (a.get('snapshot') or {}).get('disclaimer_label')]
sin_et_anio = collections.Counter(str(st(a).year) for a in sin_et)

# gmail
gmail = [a for a in ads if 'gmail' in fev_email(a)]

# personas fisicas 2020-2021
pre = [a for a in ads if st(a).year < 2022]
pre_bl = collections.Counter(byline(a) or 'SIN FIRMA' for a in pre)

# gobierno
gob = [a for a in ads if st(a) >= date(2022, 12, 1)]
gob_bl = collections.Counter(byline(a) or 'SIN FIRMA' for a in gob)

# picos
dias = collections.Counter(st(a) for a in ads)
picos = dias.most_common(5)

res = {
    'n': len(ads),
    'tot': {'lo': tot_lo, 'mid': tot_mid, 'hi': tot_hi},
    'anios': dict(sorted(anios.items())),
    'fev': {k: {'n': v['n'], 'mid': v['mid'], 'desde': v['desde'].isoformat(), 'hasta': v['hasta'].isoformat()}
            for k, v in sorted(fev.items(), key=lambda kv: -kv[1]['n'])},
    'byline': bl.most_common(),
    'temas': temas,
    'vedas': vedas,
    'dups': {'grupos': len(dups), 'anuncios': dup_ads, 'mid': dup_gasto,
             'top': [{'texto': k[:130], 'n': len(v), 'mid': sum(mid(x) for x in v),
                      'ini': min(st(x) for x in v).isoformat(), 'fin': max(en(x) for x in v).isoformat()}
                     for k, v in dups[:8]]},
    'sin_etiqueta': {'n': len(sin_et), 'mid': sum(mid(a) for a in sin_et), 'por_anio': dict(sin_et_anio)},
    'gmail': {'n': len(gmail), 'mid': sum(mid(a) for a in gmail),
              'desde': min(st(a) for a in gmail).isoformat(), 'hasta': max(st(a) for a in gmail).isoformat()},
    'pre2022': {'n': len(pre), 'mid': sum(mid(a) for a in pre), 'firmas': pre_bl.most_common()},
    'gobierno': {'n': len(gob), 'mid': sum(mid(a) for a in gob), 'firmas': gob_bl.most_common()},
    'picos': [(d.isoformat(), n) for d, n in picos],
    'prom_dias': sum((en(a) - st(a)).days for a in ads) / len(ads),
}
json.dump(res, open(BASE + 'datos_informe.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ('n', 'tot', 'gobierno', 'gmail', 'sin_etiqueta', 'picos', 'prom_dias')},
                 ensure_ascii=False, indent=1))
print('\nVEDAS:', [(v['ventana'], v['n'], round(v['mid'])) for v in vedas])
print('\nFEV:', {k: (v['n'], round(v['mid'])) for k, v in res['fev'].items()})
print('\nDUPS:', res['dups']['grupos'], res['dups']['anuncios'], round(res['dups']['mid']))
