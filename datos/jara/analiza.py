#!/usr/bin/env python3
"""Analiza el dataset de la Biblioteca de Anuncios de Meta y produce hallazgos."""
import json
import re
import collections
from datetime import datetime

SRC = 'datos/jara/gob_page_full.json'
OUT = 'datos/jara/analisis.json'

MULT = {'K': 1_000, 'M': 1_000_000, 'B': 1_000_000_000}
RANGE = re.compile(r'(?:MX\$|\$)\s*([\d.,]+)\s*([KMB]?)\s*-\s*(?:MX\$|\$)\s*([\d.,]+)\s*([KMB]?)')


def parse_range(txt):
    """'MX$40K - MX$45K' -> (40000, 45000). Devuelve (None, None) si no parsea."""
    if not txt:
        return None, None
    m = RANGE.search(txt)
    if not m:
        return None, None
    def num(v, suf):
        v = v.replace(',', '')
        try:
            n = float(v)
        except ValueError:
            return None
        return n * MULT.get(suf or '', 1)
    lo = num(m.group(1), m.group(2))
    hi = num(m.group(3), m.group(4))
    return lo, hi


def parse_date(s):
    if not s:
        return None
    for f in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S.%fZ', '%Y-%m-%d'):
        try:
            return datetime.strptime(s[:19], f if len(s) >= 19 else '%Y-%m-%d')
        except ValueError:
            continue
    return None


def impression_mid(imp):
    """impressions_with_index -> (lo, hi) aproximado usando el índice 1..40."""
    if not imp:
        return None, None
    txt = imp.get('impressions_text') or ''
    t = txt.replace('<', '').replace('>', '').replace(',', '').strip()
    mult = 1
    if t.endswith('K'):
        mult, t = 1_000, t[:-1]
    elif t.endswith('M'):
        mult, t = 1_000_000, t[:-1]
    elif t.endswith('B'):
        mult, t = 1_000_000_000, t[:-1]
    try:
        v = float(t) * mult
    except ValueError:
        return None, None
    return v, v


def main():
    ads = json.load(open(SRC, encoding='utf-8'))
    rows = []
    for a in ads:
        lo, hi = parse_range(a.get('spend'))
        st = parse_date(a.get('start_date_formatted') or a.get('start_date'))
        en = parse_date(a.get('end_date_formatted') or a.get('end_date'))
        snap = a.get('snapshot') or {}
        body = ((snap.get('body') or {}).get('text') or '')
        title = ((snap.get('title') or {}).get('text') if isinstance(snap.get('title'), dict) else snap.get('title')) or ''
        imlo, imhi = impression_mid(a.get('impressions_with_index'))
        rows.append({
            'id': a.get('ad_archive_id'),
            'inicio': st.isoformat() if st else None,
            'fin': en.isoformat() if en else None,
            'dias': (en - st).days if st and en else None,
            'activo': bool(a.get('is_active')),
            'sin_fin': en is None,
            'gasto_min': lo, 'gasto_max': hi,
            'gasto_medio': (lo + hi) / 2 if lo and hi else None,
            'rango_gasto': a.get('spend'),
            'impresiones_txt': (a.get('impressions_with_index') or {}).get('impressions_text'),
            'impresiones_idx': (a.get('impressions_with_index') or {}).get('impressions_index'),
            'alcance_txt': a.get('reach_estimate'),
            'plataformas': a.get('publisher_platform') or [],
            'disclaimer': snap.get('disclaimer_label'),
            'formato': snap.get('display_format'),
            'cta': snap.get('cta_text'),
            'link': snap.get('link_url'),
            'cuerpo': body,
            'titulo': title,
            'categoria_pagina': (snap.get('page_categories') or [None])[0],
            'ads_count': a.get('ads_count'),
            'reportes': a.get('report_count'),
            'violaciones': a.get('violation_types'),
            'transparencia_ubicacion': bool(a.get('transparency_by_location')),
            'collation': a.get('collation_id'),
        })

    tot_min = sum(r['gasto_min'] or 0 for r in rows)
    tot_max = sum(r['gasto_max'] or 0 for r in rows)

    por_anio = collections.defaultdict(lambda: {'n': 0, 'min': 0, 'max': 0})
    for r in rows:
        y = (r['inicio'] or '?')[:4]
        por_anio[y]['n'] += 1
        por_anio[y]['min'] += r['gasto_min'] or 0
        por_anio[y]['max'] += r['gasto_max'] or 0

    # anomalías
    inv = [r for r in rows if r['inicio'] and r['fin'] and r['fin'] < r['inicio']]
    sin_disc = [r for r in rows if not r['disclaimer']]
    largos = [r for r in rows if (r['dias'] or 0) > 180]
    sin_fin = [r for r in rows if r['sin_fin']]
    cero = [r for r in rows if r['gasto_min'] == 0]
    textos = collections.Counter(re.sub(r'\s+', ' ', r['cuerpo']).strip()[:220] for r in rows if r['cuerpo'])

    res = {
        'n': len(rows),
        'gasto_min': tot_min, 'gasto_max': tot_max,
        'por_anio': dict(sorted(por_anio.items())),
        'anomalias': {
            'fin_antes_inicio': len(inv),
            'sin_disclaimer': len(sin_disc),
            'duracion_mas_180d': len(largos),
            'sin_fecha_fin': len(sin_fin),
            'gasto_min_cero': len(cero),
        },
        'top_textos_repetidos': textos.most_common(15),
    }
    json.dump({'resumen': res, 'ads': rows}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:3000])


if __name__ == '__main__':
    main()
