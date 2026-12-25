#!/usr/bin/env python3
"""Análisis completo del universo de anuncios de la página Salomón Jara Cruz."""
import json
import re
import csv
import collections
from datetime import datetime, date

BASE = 'datos/jara/'
SRC = BASE + 'gob_page_full.json'
MULT = {'K': 1_000, 'M': 1_000_000, 'B': 1_000_000_000}
RANGE = re.compile(r'(?:MX\$|\$)\s*([\d.,]+)\s*([KMB]?)\s*-\s*(?:MX\$|\$)\s*([\d.,]+)\s*([KMB]?)')
LESS = re.compile(r'<\s*(?:MX\$|\$)\s*([\d.,]+)\s*([KMB]?)')


def num(v, suf):
    try:
        n = float(v.replace(',', ''))
    except ValueError:
        return None
    return n * MULT.get(suf or '', 1)


def parse_spend(txt):
    if not txt:
        return None, None
    m = RANGE.search(txt)
    if m:
        return num(m.group(1), m.group(2)), num(m.group(3), m.group(4))
    m = LESS.search(txt)
    if m:
        return 0.0, num(m.group(1), m.group(2))
    return None, None


def parse_imp(txt):
    """'100K - 125K' -> (100000, 125000)"""
    if not txt:
        return None, None
    t = txt.replace(',', '').strip()
    parts = [p.strip() for p in t.split('-')]
    def one(s):
        s = s.replace('<', '').replace('>', '').strip()
        mult = 1
        if s.endswith('K'):
            mult, s = 1_000, s[:-1]
        elif s.endswith('M'):
            mult, s = 1_000_000, s[:-1]
        elif s.endswith('B'):
            mult, s = 1_000_000_000, s[:-1]
        try:
            return float(s) * mult
        except ValueError:
            return None
    lo = one(parts[0]) if parts else None
    hi = one(parts[-1]) if parts else None
    return lo, hi


def d(s):
    if not s:
        return None
    return datetime.strptime(s[:19], '%Y-%m-%d %H:%M:%S')


def cargar(path):
    ads = json.load(open(path, encoding='utf-8'))
    out = []
    for a in ads:
        snap = a.get('snapshot') or {}
        body = ((snap.get('body') or {}).get('text') or '')
        title = snap.get('title')
        if isinstance(title, dict):
            title = title.get('text')
        lo, hi = parse_spend(a.get('spend'))
        imlo, imhi = parse_imp((a.get('impressions_with_index') or {}).get('impressions_text'))
        st, en = d(a.get('start_date_formatted')), d(a.get('end_date_formatted'))
        out.append({
            'id': a.get('ad_archive_id'),
            'inicio': st, 'fin': en,
            'dias': (en - st).days if st and en else None,
            'activo': bool(a.get('is_active')),
            'gmin': lo or 0.0, 'gmax': hi or 0.0,
            'gmid': (lo + hi) / 2 if lo is not None and hi is not None else 0.0,
            'rango': a.get('spend'),
            'imin': imlo, 'imax': imhi,
            'imp_txt': (a.get('impressions_with_index') or {}).get('impressions_text'),
            'plataformas': a.get('publisher_platform') or [],
            'disclaimer': snap.get('disclaimer_label'),
            'formato': snap.get('display_format'),
            'cta': snap.get('cta_text'),
            'link': snap.get('link_url'),
            'cuerpo': body, 'titulo': title or '',
            'categoria': (snap.get('page_categories') or [None])[0],
            'ads_count': a.get('ads_count') or 1,
            'violaciones': bool(a.get('violation_types')),
            'collation': a.get('collation_id'),
            'page_id': a.get('page_id'),
            'page_name': a.get('page_name'),
        })
    return out


VEDAS = [
    ('Campaña y veda electoral Oaxaca 2022 (campaña 3 abr–1 jun; veda 2–5 jun; jornada 5 jun 2022)',
     date(2022, 4, 3), date(2022, 6, 5)),
    ('Campaña y veda electoral federal 2024 (campaña 1 mar–29 may; veda 30 may–2 jun; jornada 2 jun 2024)',
     date(2024, 3, 1), date(2024, 6, 2)),
]


def main():
    rows = cargar(SRC)
    for r in rows:
        r['anio'] = r['inicio'].year if r['inicio'] else None
        r['mes'] = r['inicio'].strftime('%Y-%m') if r['inicio'] else None

    tot = sum(r['gmid'] for r in rows)
    tmin = sum(r['gmin'] for r in rows)
    tmax = sum(r['gmax'] for r in rows)

    por_anio = collections.defaultdict(lambda: {'n': 0, 'min': 0.0, 'max': 0.0, 'mid': 0.0})
    for r in rows:
        k = str(r['anio'])
        por_anio[k]['n'] += 1
        por_anio[k]['min'] += r['gmin']
        por_anio[k]['max'] += r['gmax']
        por_anio[k]['mid'] += r['gmid']

    por_mes = collections.defaultdict(lambda: {'n': 0, 'mid': 0.0, 'min': 0.0, 'max': 0.0})
    for r in rows:
        k = r['mes']
        por_mes[k]['n'] += 1
        por_mes[k]['mid'] += r['gmid']
        por_mes[k]['min'] += r['gmin']
        por_mes[k]['max'] += r['gmax']

    # veda: anuncios que estuvieron activos dentro de la ventana
    veda = []
    for nombre, ini, fin in VEDAS:
        dentro = [r for r in rows if r['inicio'] and r['fin']
                  and r['inicio'].date() <= fin and r['fin'].date() >= ini]
        veda.append({
            'ventana': nombre, 'n': len(dentro),
            'gasto_mid': sum(x['gmid'] for x in dentro),
            'gasto_min': sum(x['gmin'] for x in dentro),
            'gasto_max': sum(x['gmax'] for x in dentro),
            'muestra': [{'inicio': x['inicio'].strftime('%Y-%m-%d'), 'fin': x['fin'].strftime('%Y-%m-%d'),
                         'gasto': x['rango'], 'texto': x['cuerpo'][:90]} for x in dentro[:3]],
        })

    # duplicación de creativos
    def norm(s):
        return re.sub(r'[^a-z0-9áéíóúñü ]', '', re.sub(r'\s+', ' ', s or '').strip().lower())
    creat = collections.defaultdict(list)
    for r in rows:
        creat[norm(r['cuerpo'])[:160]].append(r)
    dup = sorted(((k, v) for k, v in creat.items() if k and len(v) > 1), key=lambda t: -len(t[1]))
    dup_gasto = sum(sum(x['gmid'] for x in v) for k, v in dup)

    top = sorted(rows, key=lambda r: -r['gmid'])[:15]
    top_imp = sorted([r for r in rows if r['imax']], key=lambda r: -r['imax'])[:10]

    # formatos y plataformas
    fmt = collections.Counter(r['formato'] for r in rows)
    plat = collections.Counter('+'.join(sorted(r['plataformas'])) for r in rows)
    disc = collections.Counter(r['disclaimer'] or 'SIN ETIQUETA' for r in rows)
    con_link = [r for r in rows if r['link']]

    resumen = {
        'n_anuncios': len(rows),
        'gasto_min': tmin, 'gasto_max': tmax, 'gasto_mid': tot,
        'por_anio': dict(sorted(por_anio.items())),
        'por_mes': dict(sorted(por_mes.items())),
        'veda': veda,
        'duplicados': {
            'grupos': len(dup),
            'anuncios_en_grupos': sum(len(v) for k, v in dup),
            'gasto_mid': dup_gasto,
            'top': [{'texto': k[:120], 'n': len(v), 'gasto_mid': sum(x['gmid'] for x in v)} for k, v in dup[:10]],
        },
        'sin_disclaimer': sum(1 for r in rows if not r['disclaimer']),
        'gasto_sin_disclaimer': sum(r['gmid'] for r in rows if not r['disclaimer']),
        'formatos': fmt.most_common(),
        'plataformas': plat.most_common(),
        'disclaimer': disc.most_common(),
        'con_link': len(con_link),
        'top_gasto': [{'inicio': r['inicio'].strftime('%Y-%m-%d'), 'fin': r['fin'].strftime('%Y-%m-%d'),
                       'gasto': r['rango'], 'imp': r['imp_txt'], 'texto': r['cuerpo'][:110]} for r in top],
        'top_impresiones': [{'inicio': r['inicio'].strftime('%Y-%m-%d'), 'gasto': r['rango'],
                             'imp': r['imp_txt'], 'texto': r['cuerpo'][:80]} for r in top_imp],
        'duracion_prom': sum(r['dias'] or 0 for r in rows) / len(rows),
        'gasto_por_anuncio_mid': tot / len(rows),
    }
    json.dump(resumen, open(BASE + 'resumen_jara.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # CSV de trabajo
    with open(BASE + 'anuncios_jara.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['id', 'inicio', 'fin', 'dias', 'rango_gasto', 'gasto_min', 'gasto_max', 'impresiones',
                    'plataformas', 'disclaimer', 'formato', 'link', 'cuerpo'])
        for r in sorted(rows, key=lambda x: x['inicio'] or datetime(2000, 1, 1)):
            w.writerow([r['id'], r['inicio'].strftime('%Y-%m-%d') if r['inicio'] else '',
                        r['fin'].strftime('%Y-%m-%d') if r['fin'] else '', r['dias'], r['rango'],
                        int(r['gmin']), int(r['gmax']), r['imp_txt'], '+'.join(r['plataformas']),
                        r['disclaimer'] or '', r['formato'] or '', r['link'] or '',
                        re.sub(r'\s+', ' ', r['cuerpo'])[:300]])

    print(json.dumps({k: v for k, v in resumen.items() if k in
                      ('n_anuncios', 'gasto_min', 'gasto_max', 'gasto_mid', 'veda',
                       'sin_disclaimer', 'gasto_sin_disclaimer', 'duplicados', 'duracion_prom')},
                     ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
