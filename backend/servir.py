#!/usr/bin/env python3
"""Servidor HTTP ligero para consultar la base DuckDB del padrón INE 2018.

Sirve la API que consume buscar.html. Endpoints:
  GET  /                  → sirve buscar.html
  GET  /api/total         → conteo total de registros
  GET  /api/estados       → mapeo e (int) → nombre del estado
  POST /api/search        → búsqueda con WHERE dinámico
  GET  /api/curp/<curp>   → búsqueda exacta por CURP
  GET  /api/rfc/<rfc>     → no implementado, devuelve error (rfc no está en padron)

Uso:
  python3 servir.py [--db ine.duckdb] [--port 8765]
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import socket
import sys
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, quote

import duckdb
from providers.singula import SingulaClient
import auth
import audit
import normalizar_direccion as _norm_dir
from webauthn.helpers import options_to_json, options_to_json_dict
import urllib.request
import urllib.parse

ROOT = Path(__file__).parent.resolve()

# Cuando servir.py corre como __main__ (producción: `python servir.py`),
# cualquier `from servir import ...` posterior RECARGABA este archivo como
# un módulo nuevo con globales frescas (`_extended_con = None`), creando un
# SEGUNDO motor DuckDB sobre los mismos archivos — con WAL pendiente eso
# corrompe los índices ART secundarios (duckdb/duckdb#23788) y deja la base
# invalidada. Se alias el nombre al módulo vivo para que todos compartan
# una sola conexión.
sys.modules.setdefault("servir", sys.modules[__name__])

# Inicializar auth DB y admin por defecto
auth.init_db()
auth.ensure_default_admin()

# === SEPOMEX + Marco Geoestadístico INEGI (mismo SQLite) ===============
GEO_DB = ROOT.parent / "bases" / "geo.db"
SEPOMEX_DB = ROOT.parent / "bases" / "sepomex.db"
INEGI_BASE = ROOT.parent / "inegi" / "15_mexico" / "conjunto_de_datos"
_sepomex = None
_inegi = None
def get_sepomex():
    global _sepomex
    if _sepomex is None:
        import sqlite3
        _sepomex = sqlite3.connect(str(SEPOMEX_DB), check_same_thread=False)
        _sepomex.row_factory = sqlite3.Row
    return _sepomex
def get_inegi():
    global _inegi
    if _inegi is None:
        import sqlite3
        _inegi = sqlite3.connect(str(GEO_DB), check_same_thread=False)
        _inegi.row_factory = sqlite3.Row
    return _inegi

_shapes_m_cache = None
_shapes_ageb_cache = None
def get_inegi_shapes_m():
    global _shapes_m_cache
    if _shapes_m_cache is None:
        import shapefile as pyshp
        sf = pyshp.Reader(str(INEGI_BASE / "15m.shp"), encoding="iso-8859-1")
        _shapes_m_cache = {rec[0]: shp for shp, rec in zip(sf.shapes(), sf.records())}
    return _shapes_m_cache

def get_inegi_shapes_ageb():
    global _shapes_ageb_cache
    if _shapes_ageb_cache is None:
        import shapefile as pyshp
        sf = pyshp.Reader(str(INEGI_BASE / "15a.shp"), encoding="iso-8859-1")
        _shapes_ageb_cache = {rec[0]: {"shape": shp, "record": list(rec)} for shp, rec in zip(sf.shapes(), sf.records())}
    return _shapes_ageb_cache

# Estados con código INE (e)
ESTADOS = {
    1: "Aguascalientes", 2: "Baja California", 3: "Baja California Sur",
    4: "Campeche", 5: "Coahuila", 6: "Colima", 7: "Chiapas", 8: "Chihuahua",
    9: "Ciudad de México", 10: "Durango", 11: "Guanajuato", 12: "Guerrero",
    13: "Hidalgo", 14: "Jalisco", 15: "México", 16: "Michoacán", 17: "Morelos",
    18: "Nayarit", 19: "Nuevo León", 20: "Oaxaca", 21: "Puebla", 22: "Querétaro",
    23: "Quintana Roo", 24: "San Luis Potosí", 25: "Sinaloa", 26: "Sonora",
    27: "Tabasco", 28: "Tamaulipas", 29: "Tlaxcala", 30: "Veracruz",
    31: "Yucatán", 32: "Zacatecas",
}

COLUMNAS = [
    "id", "curp", "nombre", "paterno", "materno", "fecnac", "sexo",
    "calle", "int", "ext", "colonia", "cp", "e", "d", "m", "s",
    "l", "mza", "consec", "cred", "folio", "nac", "fuente",
]

# columnas permitidas para ORDER BY
ALLOWED_SORT = set(COLUMNAS) | {"int", "ext"}

# Límite máximo de filas que el servidor puede devolver por consulta
MAX_LIMIT = 1000


class DB:
    def __init__(self, path: str):
        self.con = duckdb.connect(path, read_only=True)

    def total(self) -> int:
        return self.con.execute("SELECT COUNT(*) FROM padron").fetchone()[0]

    def search(self, where: str, params: list, limit: int, offset: int,
               order_by: str = "id"):
        limit = max(1, min(int(limit), MAX_LIMIT))
        offset = max(0, int(offset))
        order_col = order_by if order_by in ALLOWED_SORT else "id"
        sql_count = f"SELECT COUNT(*) FROM padron {where}"
        sql_rows = (
            f"SELECT {', '.join(COLUMNAS)} FROM padron {where} "
            f"ORDER BY {order_col} LIMIT {limit} OFFSET {offset}"
        )
        t0 = time.time()
        total = self.con.execute(sql_count, params).fetchone()[0]
        rows = self.con.execute(sql_rows, params).fetchall()
        ms = (time.time() - t0) * 1000
        return total, [dict(zip(COLUMNAS, r)) for r in rows], ms

    def by_curp(self, curp: str):
        sql = f"SELECT {', '.join(COLUMNAS)} FROM padron WHERE curp = ? LIMIT 50"
        rows = self.con.execute(sql, [curp.strip().upper()]).fetchall()
        return [dict(zip(COLUMNAS, r)) for r in rows]

    def search_free(self, where: str, params: list, limit: int = 20):
        """Búsqueda libre usada por OSINT (sin order_by fijo)."""
        sql = (
            f"SELECT {', '.join(COLUMNAS)} FROM padron {where} "
            f"LIMIT {int(limit)}"
        )
        rows = self.con.execute(sql, params).fetchall()
        return [dict(zip(COLUMNAS, r)) for r in rows]


# === Validador de WHERE seguro (rechaza inyecciones) ====================

FORBIDDEN = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|"
    r"PRAGMA|UNION|EXEC|EXECUTE|COPY|ATTACH|DETACH|INSTALL|LOAD)\b",
    re.IGNORECASE,
)


def validate_where(where: str, params: list) -> tuple[bool, str]:
    """Valida que la cláusula WHERE solo use placeholders y operaciones
    de lectura seguras. params debe tener el mismo número que placeholders $N.
    Acepta tanto '?' como '$N' como placeholders.
    """
    if not where:
        return True, ""
    # contar placeholders (acepta $1, $2... o '?')
    placeholders_num = re.findall(r"\$\d+", where)
    placeholders_q = where.count("?")
    total_placeholders = len(placeholders_num) + placeholders_q
    if total_placeholders != len(params):
        return False, f"placeholders ({total_placeholders}) != params ({len(params)})"
    # palabras prohibidas
    if FORBIDDEN.search(where):
        return False, "WHERE contiene palabras no permitidas"
    # solo permite comillas simples y operadores comunes
    if any(c in where for c in (";", "--", "/*", "*/")):
        return False, "caracteres SQL no permitidos"
    return True, ""


# === Parseo de coordenadas / links de mapas =============================

# Rango plausible para México (evita interpretar basura como coords válidas
# cuando el input viene "de corrido"). Se sigue validando el rango global
# [-90,90]/[-180,180] aguas abajo; esto solo desambigua el orden lat/lon.
_DEC = r"[-+]?\d{1,3}(?:\.\d+)?"


def _dms_to_decimal(dms: str):
    """'16°48'41.3"N 99°50'40.9"W' → (16.81147, -99.84469) o None."""
    m = re.search(
        r"(\d+)[°:\s]+(\d+)[\'′:\s]+(\d+(?:\.\d+)?)[\"″\s]*([NSEW])"
        r"[,;\s]+(\d+)[°:\s]+(\d+)[\'′:\s]+(\d+(?:\.\d+)?)[\"″\s]*([NSEW])",
        dms, re.I)
    if not m:
        return None
    d1, m1, s1, h1, d2, m2, s2, h2 = m.groups()
    lat = int(d1) + int(m1) / 60 + float(s1) / 3600
    lon = int(d2) + int(m2) / 60 + float(s2) / 3600
    if h1.upper() == "S":
        lat = -lat
    if h2.upper() == "W":
        lon = -lon
    # Si el primer par trae E/W (orden lon,lat), intercambiar.
    if h1.upper() in ("E", "W"):
        lat, lon = lon, lat
    return round(lat, 7), round(lon, 7)


def _coords_from_maps_url(text: str):
    """Extrae (lat, lon) de una URL de Google Maps (o texto que la contenga).
    Cubre @lat,lon · q=/ll=/query=/center=/destination= · !3dLAT!4dLON ·
    /place/LAT,LON. Devuelve (lat, lon, patrón) o None.
    """
    # Orden de más exacto a menos: el pin real (!3d!4d) y las coords explícitas
    # (q=/ll=) mandan sobre @, que es solo el CENTRO del encuadre del mapa y en
    # links de lugar/street-view suele estar desviado del punto real.
    # 1) datos de lugar embebidos: !3dLAT!4dLON (el pin exacto)
    m = re.search(rf"!3d({_DEC})!4d({_DEC})", text)
    if m:
        return float(m.group(1)), float(m.group(2)), "url:!3d"
    # 2) parámetros de query: q= ll= query= center= destination= (permite 'loc:')
    m = re.search(
        rf"[?&](?:q|ll|query|center|destination|daddr|saddr|sll)=(?:loc:)?"
        rf"({_DEC}),({_DEC})", text, re.I)
    if m:
        return float(m.group(1)), float(m.group(2)), "url:q"
    # 3) /place/LAT,LON o /dir/LAT,LON
    m = re.search(rf"/(?:place|dir)/({_DEC}),({_DEC})", text)
    if m:
        return float(m.group(1)), float(m.group(2)), "url:place"
    # 4) .../@LAT,LON,zoom → centro del mapa (último recurso, puede desviarse)
    m = re.search(rf"@({_DEC}),({_DEC})", text)
    if m:
        return float(m.group(1)), float(m.group(2)), "url:@"
    return None


def _expand_short_map_url(url: str, _depth: int = 0) -> str:
    """Sigue los redirects de un link corto (maps.app.goo.gl, goo.gl/maps,
    g.co) hasta la URL final de Google Maps. Devuelve la URL final (o la
    original si no se pudo expandir). Solo para hosts de acortadores de mapas.
    """
    if _depth > 5:
        return url
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return url
    _SHORT = ("goo.gl", "maps.app.goo.gl", "g.co", "app.goo.gl")
    if not any(host == s or host.endswith("." + s) for s in _SHORT):
        return url
    try:
        req = urllib.request.Request(url, method="HEAD", headers={
            "User-Agent": "Mozilla/5.0 (KYCSearch coord-resolver)",
        })
        with urllib.request.urlopen(req, timeout=8) as resp:
            final = resp.geturl()
        # Algunos acortadores encadenan a otro acortador.
        if final and final != url:
            return _expand_short_map_url(final, _depth + 1)
        return final or url
    except Exception:
        # HEAD a veces no está permitido → intentar GET (leer poco).
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (KYCSearch coord-resolver)",
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                final = resp.geturl()
                body = resp.read(4096).decode("utf-8", "replace")
            got = _coords_from_maps_url(final) or _coords_from_maps_url(body)
            if got:
                # Codificar como URL parseable aguas arriba.
                return f"https://maps.google.com/?q={got[0]},{got[1]}"
            if final and final != url:
                return _expand_short_map_url(final, _depth + 1)
        except Exception:
            pass
        return url


def parse_coord_input(text: str, allow_network: bool = True) -> dict:
    """Interpreta una entrada libre de coordenadas y devuelve
    {'lat', 'lon', 'source'} o {'error'}.

    Acepta:
      - par decimal "de corrido": '16.81, -99.84' | '16.81 -99.84' | '16.81/-99.84'
      - DMS: '16°48'41.3"N 99°50'40.9"W'
      - link de Google Maps (completo o corto maps.app.goo.gl/goo.gl)
    """
    if not text or not text.strip():
        return {"error": "entrada vacía"}
    text = text.strip()

    is_url = bool(re.match(r"https?://", text, re.I))
    src = None
    got = None

    if is_url:
        expanded = _expand_short_map_url(text) if allow_network else text
        got = _coords_from_maps_url(expanded)
        if got:
            lat, lon = got[0], got[1]
            src = got[2] + ("+expand" if expanded != text else "")
        else:
            return {"error": "no encontré coordenadas en el link",
                    "detail": "¿es un link de Google Maps con ubicación?"}
    else:
        # DMS primero (tiene °/'/N/S/E/W, no se confunde con decimal)
        if re.search(r"[°′\"″]|[NSEW]\b", text, re.I):
            d = _dms_to_decimal(text)
            if d:
                lat, lon, src = d[0], d[1], "dms"
        if src is None:
            # par decimal separado por coma, espacio, ';' o '/'
            m = re.search(rf"({_DEC})\s*[,;/ ]\s*({_DEC})", text)
            if not m:
                return {"error": "no reconocí coordenadas",
                        "detail": "usa 'lat, lon', DMS, o un link de Google Maps"}
            lat, lon, src = float(m.group(1)), float(m.group(2)), "decimal"

    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        # Puede venir invertido (lon, lat). Intentar swap si eso lo arregla.
        if -90 <= lon <= 90 and -180 <= lat <= 180:
            lat, lon = lon, lat
            src = (src or "") + "+swap"
        else:
            return {"error": "coordenadas fuera de rango",
                    "detail": f"lat={lat}, lon={lon}"}

    if abs(lat) < 0.0001 and abs(lon) < 0.0001:
        return {"error": "coordenadas (0,0) no son válidas"}

    return {"lat": round(lat, 7), "lon": round(lon, 7), "source": src}


# === Generación del expediente (compartida HTTP + job de dossier) ==========


def _enriquecer_bundle_2026_12(sujeto: dict, enrichment: dict | None = None,
                               cap: int = 25) -> dict:
    """Consulta las tres bases del bundle de dic-2026 para un sujeto.

    INFONAVIT (27.4M), Control Vehicular (57k) y Visa (169k) no pasan por
    `_enriquecer_bases_externas` porque su esquema no es el bancario: aquí se
    resuelven por CURP/RFC/NSS y, si no hay match, por teléfono conocido.

    Devuelve `{infonavit|control_vehicular|visa: {rows, count, total, error, cols}}`,
    el mismo contrato que las demás fuentes del enriquecimiento, para que el
    expediente las pueda mostrar en «presencia por fuente».
    """
    sujeto = sujeto or {}
    enrichment = enrichment or {}
    curp = str(sujeto.get("curp") or "").strip().upper()
    rfc = str(sujeto.get("rfc") or "").strip().upper()
    rfc10 = rfc[:10]
    nss = re.sub(r"\D", "", str(sujeto.get("nss") or ""))

    telefonos: list = []
    for v in (sujeto.get("telefono"), sujeto.get("celular"), sujeto.get("tel"),
              enrichment.get("telefono")):
        d = re.sub(r"\D", "", str(v or ""))
        if len(d) >= 10 and d[-10:] not in telefonos:
            telefonos.append(d[-10:])

    out = {
        "infonavit": {"rows": [], "count": 0, "total": 0, "error": None,
                      "cols": ["rfc", "curp", "nss", "nombre", "nombre_ref",
                               "telefono", "celular", "direccion", "ciudad"]},
        "control_vehicular": {"rows": [], "count": 0, "total": 0, "error": None,
                              "cols": ["curp", "rfc", "nombre", "sexo", "fecnac",
                                       "telefono", "celular", "direccion", "localidad",
                                       "limitacion_fisica", "hipertension", "diabetes",
                                       "agudeza_visual"]},
        "visa": {"rows": [], "count": 0, "total": 0, "error": None,
                 "cols": ["nombre", "apellido", "direccion", "colonia", "delegacion",
                          "ciudad", "estado", "municipio", "cp", "telefono", "id_visa"]},
    }
    if not (curp or rfc or nss or telefonos):
        return out

    con = _init_extended_con()
    if con is None:
        return out

    def _consulta(key: str, vista: str, condiciones: list, params: list):
        """Corre una consulta capada y deja el resultado en `out[key]`."""
        if not condiciones:
            return
        where = " OR ".join(condiciones)
        cols = out[key]["cols"]
        sel = ", ".join(cols)
        try:
            out[key]["total"] = con.execute(
                f"SELECT COUNT(*) FROM api.{vista} WHERE {where}", params).fetchone()[0]
            if out[key]["total"]:
                rows = con.execute(
                    f"SELECT {sel} FROM api.{vista} WHERE {where} LIMIT ?",
                    params + [cap]).fetchall()
                out[key]["rows"] = [dict(zip(cols, r)) for r in rows]
                out[key]["count"] = len(rows)
        except duckdb.Error as e:
            out[key]["error"] = f"{type(e).__name__}: {str(e)[:160]}"

    def _identidad(con_nss: bool):
        """Cláusulas comunes por CURP/RFC/NSS (las que tenga la vista)."""
        cond, par = [], []
        if curp and len(curp) == 18:
            cond.append("curp = ?")
            par.append(curp)
        if rfc:
            cond.append("(rfc = ? OR rfc LIKE ? || '%')")
            par.extend([rfc, rfc10])
        if con_nss and nss:
            cond.append("nss = ?")
            par.append(nss)
        return cond, par

    # INFONAVIT: CURP/RFC/NSS + los dos celulares que trae la base.
    cond, par = _identidad(True)
    for t in telefonos:
        cond.append("telefono = ?")
        par.append(t)
        cond.append("celular = ?")
        par.append(t)
    _consulta("infonavit", "infonavit_persona", cond, par)

    # Control Vehicular: CURP/RFC + ambos teléfonos.
    cond, par = _identidad(False)
    for t in telefonos:
        cond.append("telefono = ?")
        par.append(t)
        cond.append("celular = ?")
        par.append(t)
    _consulta("control_vehicular", "control_vehicular_persona", cond, par)

    # Visa: sin CURP ni RFC en la fuente; sólo teléfono.
    cond = ["telefono = ?" for _ in telefonos]
    _consulta("visa", "visa_persona", cond, list(telefonos))

    return out


def _generar_reporte_sujeto_html_pdf(sujeto: dict, enrichment: dict, narrative: str,
                                     out_format: str, *, ai_meta: dict | None = None,
                                     inteligencia_data: dict | None = None) -> dict:
    """Arma el expediente completo de un sujeto en HTML/PDF.

    Es la parte cara —mapas estáticos, direcciones en todas las bases, actas y
    render— y vive FUERA del Handler a propósito: el job de dossier corre en un
    hilo de fondo y no tiene un `self` con socket al que responder.

    `inteligencia_data` es la salida de `inteligencia_completa.ejecutar_inteligencia_completa`;
    cuando se pasa, el reporte incluye la sección 08b (domicilio, parentesco,
    CFE y banca). Sin ella el PDF sale con todo lo demás pero SIN el análisis
    relacional, que es justamente lo que el usuario pide leer.

    Devuelve {"formato": "pdf"|"html"|"json", "contenido": bytes|str, "html": str}.
    """
    ai_meta = ai_meta or {}
    from report_generator import generate_subject_html, generate_html_to_pdf
    sujeto["_modelo_ia"] = ai_meta.get("model") or "none"

    # 2026-12-24: bundle nuevo (INFONAVIT / Control Vehicular / Visa). Se consulta
    # aquí para que el expediente las reporte en «presencia por fuente»; si la
    # clave ya viene en el enriquecimiento, se respeta la que llegó.
    if not isinstance(enrichment, dict):
        enrichment = {}
    try:
        for _k, _v in _enriquecer_bundle_2026_12(sujeto, enrichment=enrichment).items():
            enrichment.setdefault(_k, _v)
    except Exception as _e:
        print(f"[!] bundle 2026-12 no consultado: {_e}", file=sys.stderr)

    # Generar mapa estático del padrón
    map_b64, map_location = _generate_map_for_sujeto(sujeto)

    # Generar mapa del CP de CheckID si difiere del padrón
    checkid_cp = ""
    checkid_map_b64 = None
    checkid_map_location = None
    try:
        checkid_data = (enrichment or {}).get("checkid", {}) if isinstance(enrichment, dict) else {}
        if isinstance(checkid_data, dict):
            chk_cp = _extract_checkid_str(checkid_data.get("codigo_postal"), "codigoPostal")
            if chk_cp and chk_cp != str(sujeto.get("cp", "")):
                checkid_cp = str(chk_cp).strip().zfill(5)[:5]
                checkid_map_b64, checkid_map_location = _generate_map_for_cp(
                    checkid_cp, source="checkid"
                )
    except Exception:
        pass

    # 2026-08-13: recolectar TODAS las direcciones en TODAS las bases
    extra_maps = []
    repuve_list = []
    non_matched_list = []
    try:
        addresses, repuve_list = _collect_addresses_for_sujeto(sujeto, enrichment=enrichment)
        extra_maps, non_matched_list = _generate_maps_for_addresses(
            addresses, max_maps=25, subject=sujeto
        )
    except Exception:
        extra_maps = []
        non_matched_list = []
        repuve_list = []

    # recolectar actas del sujeto para anexos al final del reporte
    actas_anexos = []
    curp_sujeto = (sujeto.get("curp") or "").upper().strip()
    if curp_sujeto and len(curp_sujeto) == 18:
        try:
            import auth
            from config import config
            r2_base = getattr(config, "r2_public_base_url", "").rstrip("/")
            with auth._db() as conn:
                rows = conn.execute(
                    """SELECT uuid, acta_type, con_folio, status,
                              created_at, received_at
                       FROM actas_submissions
                       WHERE curp=? AND status='completed'
                       ORDER BY created_at DESC""",
                    (curp_sujeto,),
                ).fetchall()
            for r in rows:
                key = (
                    f"actas/{r['curp']}/{r['acta_type']}"
                    f"{'.foliada' if r['con_folio'] else ''}/{r['uuid']}.pdf"
                )
                actas_anexos.append({
                    "uuid": r["uuid"],
                    "acta_type": r["acta_type"],
                    "con_folio": bool(r["con_folio"]),
                    "created_at": r["created_at"],
                    "status": r["status"],
                    "r2_key": key,
                    "r2_url": f"{r2_base}/{key}" if r2_base else "",
                })
        except Exception:
            actas_anexos = []

    html = generate_subject_html(sujeto, narrative=narrative, enrichment=enrichment,
                                 map_image_base64=map_b64,
                                 map_location=map_location,
                                 checkid_map_image_base64=checkid_map_b64,
                                 checkid_map_location=checkid_map_location,
                                 checkid_cp=checkid_cp,
                                 extra_maps=extra_maps,
                                 repuve_addresses=repuve_list,
                                 non_matched_addresses=non_matched_list,
                                 inteligencia_data=inteligencia_data,
                                 actas_anexos=actas_anexos)
    if out_format == "pdf":
        return {"formato": "pdf", "contenido": generate_html_to_pdf(html), "html": html}
    if out_format == "json":
        return {"formato": "json", "contenido": html, "html": html}
    return {"formato": "html", "contenido": html, "html": html}


# === Dossier de fondo: inteligencia + mapa familiar + PDF ==================


def _cargar_enrichment_singula(curp: str) -> dict:
    """Envoltorio de `Handler._load_singula_enrichment` para el job de fondo.

    Ese método no usa `self` (sólo lee el store Singula de disco), así que se
    puede invocar sin instancia. El llamador lo envuelve en try/except: un
    expediente sin las secciones externas es aceptable, un expediente que no
    sale no lo es.
    """
    return Handler._load_singula_enrichment(None, curp)  # type: ignore[arg-type]


def _slug_dossier(sujeto: dict, curp: str) -> str:
    """Nombre de archivo del dossier: APELLIDOS_NOMBRE_CURP, como el resto de
    los reportes del proyecto."""
    partes = [sujeto.get("paterno"), sujeto.get("materno"),
              sujeto.get("nombre") or sujeto.get("nombre_completo"), curp]
    crudo = "_".join(str(p) for p in partes if p)
    limpio = re.sub(r"[^A-Za-z0-9]+", "_", crudo).strip("_").upper()
    return limpio[:90] or ("SUJETO_" + curp)


def _sujeto_desde_inteligencia(data: dict, curp: str) -> dict:
    """Arma el `subject_data` que espera report_generator a partir del sujeto
    raíz del dossier: el padrón ya lo trajo la propia inteligencia, así que no
    hay que volver a consultarlo."""
    sujeto: dict = {}
    for x in (data.get("dossier_sujetos") or []):
        if str(x.get("categoria") or "").lower().startswith("sujeto"):
            sujeto = dict(x.get("identidad") or {})
            break
    if not sujeto:
        for x in (data.get("dossier_sujetos") or []):
            if x.get("identidad"):
                sujeto = dict(x["identidad"])
                break

    sujeto["curp"] = (sujeto.get("curp") or curp or "").upper().strip()
    sujeto["rfc"] = (data.get("rfc") or sujeto.get("rfc") or "").upper().strip()
    if not sujeto.get("nombre_completo"):
        sujeto["nombre_completo"] = " ".join(
            p for p in (sujeto.get("nombre"), sujeto.get("paterno"), sujeto.get("materno")) if p
        ).strip()
    sujeto["interior"] = sujeto.get("interior") or sujeto.get("int") or ""
    # El padrón guarda la entidad como clave numérica (`e`/`m`): el nombre del
    # estado y del municipio se resuelven por CP contra SEPOMEX, que es local.
    sujeto.setdefault("municipio", "")
    sujeto.setdefault("estado", "")
    try:
        from mapa_familia import resolver_municipio_estado
        resolver_municipio_estado([sujeto])
    except Exception:
        pass
    return sujeto


def _job_dossier(curp: str, opciones: dict | None = None):
    """Devuelve el `fn(progreso, carpeta, job_id)` que corre el dossier completo.

    Orden deliberado: primero lo barato y determinista (el motor), luego el
    mapa (lo más lento por la geocodificación), y al final el PDF, que reutiliza
    la inteligencia ya calculada en vez de volver a pagarla.
    """
    opciones = opciones or {}

    def fn(progreso, carpeta, job_id):
        import dossier_jobs as jobs

        curp_u = (curp or "").upper().strip()
        if len(curp_u) != 18:
            raise ValueError("CURP inválida: se requieren 18 caracteres")

        # ── 1. Motor de inteligencia relacional ────────────────────────────
        progreso("Ejecutando el motor de inteligencia relacional…", 3)
        from inteligencia_completa import ejecutar_inteligencia_completa
        data = ejecutar_inteligencia_completa(
            curp=curp_u,
            extended_con=_init_extended_con(),
        )
        if not isinstance(data, dict):
            raise RuntimeError("el motor de inteligencia no devolvió datos")
        if data.get("error") and "dossier_sujetos" not in data:
            raise RuntimeError(str(data["error"]))

        sujeto = _sujeto_desde_inteligencia(data, curp_u)
        slug = _slug_dossier(sujeto, curp_u)
        jobs.guardar_json(job_id, f"{slug}_inteligencia.json", data)
        progreso(f"Inteligencia lista: {data.get('total_sujetos_auditados', 0)} sujetos auditados.", 20)

        # ── 2. Mapa interactivo de la familia ───────────────────────────────
        progreso("Generando el mapa interactivo de la familia…", 22)
        from mapa_familia import generar_mapa_familia
        mapa = generar_mapa_familia(
            data, curp=curp_u, rfc=sujeto.get("rfc") or "",
            workdir=carpeta,
            progress=lambda msg, pct=None: progreso(msg, 22 + int((pct or 0) * 0.5)),
            presupuesto_tiles=int(opciones.get("presupuesto_tiles") or 1600),
        )
        (carpeta / f"{slug}_mapa_familia.html").write_text(mapa["html"], encoding="utf-8")
        (carpeta / f"{slug}_ubicaciones.csv").write_text(mapa["csv"], encoding="utf-8")
        jobs.guardar_json(job_id, f"{slug}_mapa_stats.json", mapa["stats"])
        progreso(
            f"Mapa listo: {mapa['stats']['con_coordenada']} nodos ubicados de "
            f"{mapa['stats']['nodos']}.", 72)

        # ── 3. Expediente PDF con TODO el análisis ──────────────────────────
        progreso("Armando el expediente PDF con todo el análisis…", 74)
        enrichment = {}
        try:
            enrichment = _cargar_enrichment_singula(curp_u) or {}
        except Exception:
            enrichment = {}
        narrativa = opciones.get("narrativa")
        texto_nar = ""
        if narrativa:
            try:
                from config import config
                if config.ollama_api_key:
                    from providers.ollama_cloud import OllamaCloudClient
                    texto_nar = OllamaCloudClient(
                        config.ollama_api_key, model=config.ollama_model
                    ).generate_report_narrative({"padron": sujeto, "enrichment": enrichment}) or ""
            except Exception:
                texto_nar = ""
        res = _generar_reporte_sujeto_html_pdf(
            sujeto, enrichment, texto_nar, "pdf",
            ai_meta={"model": None}, inteligencia_data=data,
        )
        (carpeta / f"{slug}_dossier.pdf").write_bytes(res["contenido"])
        (carpeta / f"{slug}_expediente.html").write_text(res["html"], encoding="utf-8")
        progreso("Expediente listo.", 96)

        # ── 4. Paquete ──────────────────────────────────────────────────────
        progreso("Comprimiendo el paquete…", 97)
        jobs.empaquetar_zip(job_id)
        progreso("Dossier completo.", 100)

    return fn


# === HTTP handler ========================================================

# Extensiones que el catch-all puede servir desde `frontend/`. La lista es
# explícita a propósito: sin ella, una ruta manipulada podría alcanzar
# cualquier archivo legible por el proceso (un `.env`, por ejemplo).
EXT_PAGINA_SERVIBLE = frozenset({
    ".html", ".htm", ".md", ".txt", ".json", ".css", ".js",
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".woff", ".woff2",
})


class Handler(BaseHTTPRequestHandler):
    db: DB = None
    html_path: Path = None
    db_path: str = ""

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[{time.strftime('%H:%M:%S')}] {fmt % args}\n")

    def _get_origin(self):
        host = self.headers.get("Host", "localhost:8765")
        scheme = "https" if self.headers.get("X-Forwarded-Proto") == "https" or host.endswith(("trycloudflare.com", "pages.dev", "workers.dev")) or ".cuartodepaz.org" in host else "http"
        return f"{scheme}://{host}"

    def _set_auth_rp(self):
        host = self.headers.get("Host", "localhost")
        origin = self._get_origin()
        auth.set_rp(host, origin)

    def _get_session_token(self):
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header.split(" ", 1)[1].strip()
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            kv = part.strip().split("=", 1)
            if len(kv) == 2 and kv[0] == "session":
                return kv[1]
        return ""

    def _require_session(self):
        self._set_auth_rp()
        token = self._get_session_token()
        session = auth.validate_session(token)
        if not session:
            self._json(401, {"error": "no autenticado"})
            return None
        return session

    # Rutas de API que un usuario sin plan sí puede usar: identidad, cobro,
    # cuenta y administración. Todo lo demás bajo /api/ es herramienta y se
    # bloquea sin suscripción activa.
    _API_SIN_PLAN = (
        "/api/auth/", "/api/subscribe/", "/api/konfio/", "/api/payment/",
        "/api/contact", "/api/usage", "/api/onboarding/", "/api/account/",
        "/api/admin/", "/api/history", "/api/reports", "/api/perfiles",
    )

    # Capacidades por plan (PLAN_LIMITS: osint / api / usuarios). El candado de
    # arriba sólo distingue "tiene plan / no tiene plan"; esto distingue planes.
    # Clave = prefijo de ruta; valor = bandera de PLAN_LIMITS que la habilita.
    _CAPACIDAD_POR_RUTA = (
        ("/api/osint", "osint"),
        ("/api/oraculo", "osint"),
    )

    # Páginas que son herramienta: sin plan activo no se sirven (redirect a
    # /subscribe). El Worker sirve estáticos por su cuenta, así que esto es
    # defensa en profundidad; el candado real es _gate_api_plan.
    _PAGINAS_HERRAMIENTA = (
        "buscar.html", "buscar_direccion.html", "busquedas_adicionales.html",
        "sujeto.html", "oraculo.html", "cfe_coordenadas.html", "issste.html",
        "m.html",
    )

    def _limites_plan(self, session):
        """Límites del plan activo, o None si no hay plan.

        is_admin devuelve un plan "todo concedido" (histórico: los admin nunca
        pagaron y no debe romperse su acceso a las herramientas).
        """
        if not session:
            return None
        try:
            with auth._db() as conn:
                row = conn.execute(
                    "SELECT is_admin FROM users WHERE id=?", (session["user_id"],)
                ).fetchone()
                if row and row["is_admin"]:
                    return {k: True for k in ("osint", "singula", "api", "usuarios")}
        except Exception:
            pass
        try:
            acceso = auth.check_subscription_access(session["user_id"])
        except Exception:
            return None
        if not acceso.get("has_subscription"):
            return None
        return acceso.get("limits") or {}

    def _es_admin(self, session) -> bool:
        """True si la cuenta tiene users.is_admin (salta plan y cupos)."""
        if not session:
            return False
        try:
            with auth._db() as conn:
                row = conn.execute(
                    "SELECT is_admin FROM users WHERE id=?", (session["user_id"],)
                ).fetchone()
                return bool(row and row["is_admin"])
        except Exception:
            return False

    def _usuario_con_plan(self, session) -> bool:
        """True si es admin o tiene una suscripción activa (no vencida)."""
        return self._limites_plan(session) is not None

    def _capacidad_de_ruta(self, path: str):
        """Bandera de PLAN_LIMITS que exige la ruta, o None si no pide ninguna."""
        for prefijo, capacidad in self._CAPACIDAD_POR_RUTA:
            if path == prefijo or path.startswith(prefijo + "/"):
                return capacidad
        return None

    def _gate_api_plan(self, path: str) -> bool:
        """Bloquea herramientas sin plan. True si ya respondió (401/403)."""
        if not path.startswith("/api/"):
            return False
        if any(path == p or path.startswith(p) for p in self._API_SIN_PLAN):
            return False
        session = self._require_session()
        if not session:
            return True
        limites = self._limites_plan(session)
        if limites is None:
            self._json(403, {
                "error": "Suscripción requerida",
                "code": "NO_SUBSCRIPTION",
            })
            return True
        capacidad = self._capacidad_de_ruta(path)
        if capacidad and not limites.get(capacidad, False):
            plan = None
            try:
                plan = (auth.check_subscription_access(session["user_id"]) or {}).get("plan")
            except Exception:
                pass
            # Qué plan incluye la capacidad, para que el frontend ofrezca el salto
            minimo = next(
                (p for p in ("profesional", "empresarial", "corporativo")
                 if auth.PLAN_LIMITS.get(p, {}).get(capacidad)),
                None,
            )
            self._json(403, {
                "error": f"Tu plan ({plan or 'sin plan'}) no incluye {capacidad.upper()}",
                "code": "PLAN_FEATURE",
                "capacidad": capacidad,
                "plan_actual": plan,
                "plan_requerido": minimo,
            })
            return True
        return False

    def _serve_html_con_plan(self, filename=None):
        """Como _serve_html_protected, pero además exige plan activo."""
        self._set_auth_rp()
        session = auth.validate_session(self._get_session_token())
        if not session:
            self.send_response(302)
            self.send_header("Location", "/login.html")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if not self._usuario_con_plan(session):
            self.send_response(302)
            self.send_header("Location", "/subscribe.html")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._serve_html(filename)

    def _client_ip(self) -> str:
        """Devuelve la IP del cliente. Prioriza X-Forwarded-For (Cloudflare
        tunnel) y cae al peer directo. Trunca a 64 chars."""
        xff = self.headers.get("X-Forwarded-For", "")
        if xff:
            # primer hop es el cliente original
            return xff.split(",")[0].strip()[:64]
        # client_address está en BaseHTTPRequestHandler
        try:
            return (self.client_address[0] or "")[:64]
        except Exception:
            return ""

    def _user_agent(self) -> str:
        return (self.headers.get("User-Agent", "") or "")[:200]

    def _audit(self, *, session, action, endpoint, method, status_code,
               duration_ms, query_summary=None, results_count=None):
        """Helper de auditoría. Fire-and-forget — no propaga excepciones."""
        audit.log_activity(
            session=session,
            action=action,
            endpoint=endpoint,
            method=method,
            status_code=status_code,
            duration_ms=duration_ms,
            query_summary=query_summary or {},
            results_count=results_count,
            ip=self._client_ip(),
            user_agent=self._user_agent(),
        )

    def _serve_html_protected(self, filename=None):
        self._set_auth_rp()
        token = self._get_session_token()
        session = auth.validate_session(token)
        if not session:
            # Redirigir a login para navegadores
            self.send_response(302)
            self.send_header("Location", "/login.html")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._serve_html(filename)

    def _auth_json(self, status, obj, set_cookie=None):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if set_cookie is not None:
            val = set_cookie if set_cookie else ""
            attr = "Path=/; HttpOnly; SameSite=Lax; Max-Age=604800" if val else "Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
            self.send_header("Set-Cookie", f"session={val}; {attr}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _read_json_body(self):
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            return json.loads(raw.decode("utf-8"))
        except Exception as e:
            return {"_error": str(e)}

    def _send(self, status: int, body: bytes, ctype: str = "application/json"):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            # No cachear HTML (para que cambios en buscar.html se vean al instante)
            if ctype.startswith("text/html"):
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                self.send_header("Pragma", "no-cache")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # cliente cerró la conexión antes de tiempo (típico con Apify 60-120s)
            pass

    def _json(self, status: int, obj):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_OPTIONS(self):
        self._send(204, b"")

    def do_GET(self):
        url = urlparse(self.path)
        path = url.path
        # Force HTTPS redirect
        if self.headers.get('X-Forwarded-Proto', 'https') == 'http':
            host = self.headers.get('Host', '')
            if host:
                self.send_response(301)
                self.send_header('Location', 'https://' + host + self.path)
                self.end_headers()
                return
        self._set_auth_rp()
        if self._gate_api_plan(path):
            return
        # /health — liveness sin auth: confirma que el proceso HTTP responde,
        # no solo que el socket abre. Lo usan los healthchecks de Docker/compose.
        if path == "/health":
            self._json(200, {"status": "ok", "service": "kyc-backend"})
            return
        if path == "/login.html":
            self._serve_html("login.html")
            return
        if path == "/dashboard.html":
            self._serve_html("dashboard.html")
            return
        if path == "/admin.html":
            self._serve_html("admin.html")
            return
        if path == "/index.html" or path == "/":
            self._serve_html("index.html")
            return
        if path == "/buscar.html":
            self._serve_html_con_plan("buscar.html")
            return
        if path == "/subscribe.html":
            self._serve_html("subscribe.html")
            return
        if path == "/checkout.html":
            self._serve_html("checkout.html")
            return
        if path == "/payment-success.html":
            self._serve_html("payment-success.html")
            return
        if path == "/payment-declined.html":
            self._serve_html("payment-declined.html")
            return
        if path == "/terms.html":
            self._serve_html("terms.html")
            return
        if path == "/privacy.html":
            self._serve_html("privacy.html")
            return
        if path == "/contact.html":
            self._serve_html("contact.html")
            return
        if path.startswith("/payment/success/"):
            self._serve_payment_page("success", path)
            return
        if path.startswith("/payment/declined/"):
            self._serve_payment_page("declined", path)
            return
        if path == "/oraculo.html" or path == "/oraculo":
            self._serve_html_con_plan("oraculo.html")
            return
        # PWA mobile
        if path == "/m" or path == "/m.html" or path == "/m/":
            self._serve_html_con_plan("m.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path)
            return
        if path.startswith("/css/") or path.startswith("/js/") or path.startswith("/assets/"):
            self._serve_frontend_file(path)
            return
        # 2026-10-08: el catch-all estático se movió al FINAL de do_GET.
        # Estaba aquí (antes de todo el bloque /api/*) y se tragaba la API
        # completa: cualquier /api/... o *.html caía en este 404 de texto plano
        # sin llegar nunca a su handler. El healthcheck no lo detectaba porque
        # solo comprueba que el socket TCP abra.
        if path == "/sw.js":
            self._serve_static("/static/sw.js")
            return
        if path == "/manifest.json":
            self._serve_static("/static/manifest.json")
            return
        if path == "/api/oraculo/chat":
            self._handle_oraculo_chat_get(url)
            return
        if path == "/api/oraculo/memoria":
            self._handle_oraculo_memoria()
            return
        if path == "/api/oraculo/audit":
            self._handle_oraculo_audit()
            return
        if path == "/api/subscribe/status":
            self._handle_subscribe_status()
            return
        if path == "/api/konfio/mis-pagos":
            self._handle_konfio_mis_pagos()
            return
        if path == "/api/admin/konfio/pagos":
            self._handle_admin_konfio_pagos()
            return
        if path == "/api/contact":
            self._handle_contact()
            return
        if path == "/api/usage":
            self._handle_usage()
            return
        if path == "/api/history":
            self._handle_search_history()
            return
        if path == "/api/perfiles":
            self._handle_perfiles_list()
            return
        if path == "/api/reports":
            self._handle_reports_list()
            return
        if path.startswith("/api/reports/"):
            self._handle_report_detail(path)
            return
        if path == "/api/admin/pending-users":
            self._handle_admin_pending_users()
            return
        if path == "/api/admin/kyc-pending":
            self._handle_admin_kyc_pending()
            return
        if path == "/sujeto.html":
            self._serve_html_con_plan("sujeto.html")
            return
        if path == "/cfe_coordenadas.html":
            self._serve_html_con_plan("cfe_coordenadas.html")
            return
        if path == "/issste.html":
            self._serve_html_con_plan("issste.html")
            return
        if path == "/api/total":
            session = self._require_session()
            if not session: return
            self._json(200, {"total": self.db.total()})
            return
        if path == "/api/estados":
            session = self._require_session()
            if not session: return
            self._json(200, ESTADOS)
            return
        m = re.fullmatch(r"/api/curp/([A-Z0-9]{18})", path, re.IGNORECASE)
        if m:
            session = self._require_session()
            if not session: return
            t0 = time.time()
            curp = m.group(1).upper()
            rows = self.db.by_curp(curp)
            # 2026-08-20: fallback a CheckID si el padrón no tiene la CURP.
            # Solo se dispara si hay créditos disponibles (ver _checkid_creditos_disponibles).
            checkid_data = None
            checkid_skipped = None
            if not rows:
                ck = _checkid_lookup(curp)
                if ck is None:
                    # Distinguir "no se consultó por falta de créditos" vs
                    # "se consultó y devolvió error de negocio" requiere
                    # checar el caché de créditos por separado.
                    if _checkid_creditos_disponibles():
                        # raro: había créditos pero get_full devolvió None por excepción
                        checkid_skipped = "error en consulta CheckID"
                    else:
                        checkid_skipped = "sin créditos CheckID (umbral mínimo)"
                else:
                    checkid_data = ck
            self._audit(
                session=session, action="view_curp",
                endpoint=path, method="GET", status_code=200,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={
                    "curp_prefix": curp[:4],
                    "checkid": "yes" if checkid_data else ("skipped" if checkid_skipped else "no"),
                },
                results_count=len(rows),
            )
            payload = {"rows": rows, "total": len(rows)}
            if checkid_data is not None:
                payload["checkid"] = checkid_data
            elif checkid_skipped is not None:
                payload["checkid_skipped"] = checkid_skipped
            self._json(200, payload)
            return
            session = self._require_session()
            if not session: return
            from config import config
            self._json(200, {
                "status": "ok",
                "username": session["username"],
                "servicios": config.servicios_disponibles,
                "api_keys_configuradas": sum(1 for v in config.servicios_disponibles.values() if v),
            })
            return
        # 2026-08-05: ping rápido de Singula para detectar key expirada
        # o quota excedida sin tener que abrir una ficha de sujeto.
            session = self._require_session()
            if not session: return
            self._handle_singula_health()
            return
        if path == "/api/sujeto":
            session = self._require_session()
            if not session: return
            self._handle_sujeto()
            return
            session = self._require_session()
            if not session: return
            self._handle_sujeto_verificar_unificada()
            return
        if path == "/api/auth/me":
            session = auth.validate_session(self._get_session_token())
            
            # Enrich with is_admin
            if session:
                try:
                    with auth._db() as conn:
                        u = conn.execute("SELECT is_admin, display_name, username FROM users WHERE id=?", (session["user_id"],)).fetchone()
                        if u:
                            session["is_admin"] = bool(u["is_admin"])
                            session["display_name"] = u["display_name"] or u["username"]
                except Exception: pass
            self._json(200, {"ok": bool(session), "user": session})
            return
        # === ENDPOINTS ADMIN (sólo admin) ===
        if path == "/admin.html":
            self._serve_html_protected("admin.html")
            return
        if path == "/account.html":
            # 2026-08-24: self-service de API keys per-usuario.
            self._serve_html_protected("account.html")
            return
        if path == "/api/admin/activity":
            self._handle_admin_activity()
            return
        if path == "/api/admin/stats":
            self._handle_admin_stats()
            return
        if path == "/api/admin/users":
            self._handle_admin_users_list()
            return
        if path == "/api/admin/subscriptions":
            self._handle_admin_subscriptions()
            return
        # === provider keys per-usuario (self-service) ===
        if path == "/api/account/profile":
            self._handle_account_profile()
            return
        if path == "/api/account/provider-keys":
            self._handle_account_provider_keys_list()
            return
        if path == "/api/account/provider-keys/available":
            self._handle_account_provider_keys_available()
            return
        m = re.fullmatch(r"/api/account/provider-keys/([^/]+)", path)
        if m:
            self._handle_account_provider_key_one(m.group(1))
            return
        # === provider keys per-usuario (admin sobre otros usuarios) ===
        m = re.fullmatch(r"/api/admin/users/([^/]+)/provider-keys", path)
        if m:
            self._handle_admin_user_provider_keys_list(m.group(1))
            return
        if path.startswith("/api/admin/users/") and path.endswith("/provider-keys/available"):
            # /api/admin/users/{user}/provider-keys/available
            parts = path.split("/")
            # parts: ['', 'api', 'admin', 'users', '{user}', 'provider-keys', 'available']
            target_user = parts[4]
            self._handle_admin_user_provider_keys_available(target_user)
            return
        m = re.fullmatch(r"/api/admin/users/([^/]+)/provider-keys/([^/]+)", path)
        if m:
            self._handle_admin_user_provider_key_one(m.group(1), m.group(2))
            return
        m = re.fullmatch(r"/api/sepomex/cp/(\d{5})", path)
        if m:
            self._handle_sepomex_cp(m.group(1))
            return
        m = re.fullmatch(r"/api/sepomex/search", path)
        if m:
            self._handle_sepomex_search()
            return
        m = re.fullmatch(r"/api/geo/geocode/(\d{5})", path)
        if m:
            self._handle_geo_geocode(m.group(1))
            return
        # === ENDPOINTS DE REPORTE ===
        # /api/report/html?curp=XXX  → devuelve HTML
        # /api/report/pdf?curp=XXX   → devuelve PDF
        # === ENDPOINTS DE ENRIQUECIMIENTO (BASES EXTERNAS) ===
        # /api/v1/persona/rfc/<rfc>          → búsqueda por RFC en att+empleadores
        # /api/v1/persona/rfc/<rfc>/todo     → incluye agregados de fuentes
        m = re.fullmatch(r"/api/v1/persona/rfc/([A-ZÑ&0-9]{10,13})(?:/(todo))?", path, re.IGNORECASE)
        if m:
            session = self._require_session()
            if not session: return
            self._handle_persona_rfc(m.group(1), m.group(2) == "todo")
            return
        # /api/v1/persona/curp/<curp>        → búsqueda por CURP en las 6 bases
        # /api/v1/persona/curp/<curp>/todo   → incluye agregados de fuentes
        # 2026-08-05: usa b_imss_s como xwalk curp→rfc en línea, ya que la DISTINCT
        # completa tarda >120s — pero el lookup puntual WHERE curp_clean=? usa
        # zone-map y es sub-segundo.
        m = re.fullmatch(r"/api/v1/persona/curp/([A-Z0-9]{18})(?:/(todo))?", path, re.IGNORECASE)
        if m:
            session = self._require_session()
            if not session: return
            self._handle_persona_curp(m.group(1).upper(), m.group(2) == "todo")
            return
        # /api/v1/persona/lineas/rfc/<rfc>[/todo]
        # /api/v1/persona/lineas/curp/<curp>[/todo]
        # 2026-08-05: lista TODAS las líneas telcel + registros att asociados al
        # RFC o CURP del sujeto, con TODOS los campos disponibles (full-detail).
        # Cap de líneas por respuesta para no explotar el payload en empresas
        # con >N líneas (BBVA Bancomer tiene 89k; limita a 5000 default).
        m = re.fullmatch(r"/api/v1/persona/lineas/(rfc|curp)/([A-Z0-9]{10,18})(?:/(todo))?", path, re.IGNORECASE)
        if m:
            session = self._require_session()
            if not session: return
            self._handle_persona_lineas(
                kind=m.group(1).lower(),
                key=m.group(2).upper(),
                todo=m.group(3) == "todo"
            )
            return
        # /api/v1/health/bases               → diagnóstico de bases externas
        if path == "/api/v1/health/bases":
            session = self._require_session()
            if not session: return
            self._handle_health_bases()
            return
        # /api/v1/persona/cfe/<num_servicio>          → lookup exacto por num_servicio
        # /api/v1/persona/cfe/buscar?nombre=&cp=&division= → búsqueda fuzzy
        # 2026-08-05: CFE medidores (66M filas, 14 layouts heterogéneos).
        # NO comparte clave con padrón; la PK es num_servicio (11-12 dígitos CFE).
        m = re.fullmatch(r"/api/v1/persona/cfe/buscar", path, re.IGNORECASE)
        if m:
            session = self._require_session()
            if not session: return
            self._handle_persona_cfe_buscar()
            return
        m = re.fullmatch(r"/api/v1/persona/cfe/([0-9]{10,12})", path)
        if m:
            session = self._require_session()
            if not session: return
            self._handle_persona_cfe_servicio(m.group(1))
            return
        # /api/v1/telcel/buscar?telefono=... — 2026-08-06: búsqueda por número
        # de teléfono en la base telcel. La base tiene 9.7M de líneas, pero
        # los números pueden venir con padding (10 dígitos + 3 espacios);
        # el endpoint normaliza y busca con LIKE %x%.
        if path == "/api/v1/telcel/buscar":
            session = self._require_session()
            if not session: return
            self._handle_telcel_buscar()
            return
        # 2026-08-22: /api/v1/telcel_2/buscar?telefono=... — búsqueda en
        # la base adicional "telcel 46M.db" (44.6M filas). Misma firma que
        # /api/v1/telcel/buscar pero consulta b_telcel_2.
        if path == "/api/v1/telcel_2/buscar":
            session = self._require_session()
            if not session: return
            self._handle_telcel_2_buscar()
            return
        # /api/v1/direccion/candidatos?calle=..&ext=..&colonia=..&cp=.. —
        # candidatos del padrón (exacto en cascada o fuzzy) para que el
        # usuario decida con cuál enriquecer una dirección que no cruzó.
        if path == "/api/v1/direccion/candidatos":
            session = self._require_session()
            if not session: return
            self._handle_direccion_candidatos()
            return
        # /api/v1/att/buscar?telefono=... — idem para ATT (1M de registros)
        if path == "/api/v1/att/buscar":
            session = self._require_session()
            if not session: return
            self._handle_att_buscar()
            return
        # /api/v1/cfe/buscar_domicilio?calle=&colonia=&cp=&limit=
        # Búsqueda de medidores CFE por dirección (calle/colonia/cp) en lugar
        # de por num_servicio. Devuelve los medidores (titular/régimen/
        # dirección) que coincidan con la dirección buscada. Útil para
        # confirmar un domicilio conocido contra el padrón de CFE.
        if path == "/api/v1/cfe/buscar_domicilio":
            session = self._require_session()
            if not session: return
            self._handle_cfe_buscar_domicilio()
            return
        # /api/v1/cfe/coordenadas?lat=&lon=&limit=
        # Flujo "coordenadas GPS → dirección → CFE" descrito en
        # docs/operativos/CFE_flujo_coordenadas.md
        if path == "/api/v1/cfe/coordenadas":
            session = self._require_session()
            if not session: return
            self._handle_cfe_coordenadas()
            return
        # /api/v1/geo/parse?q=<texto>
        # Interpreta coordenadas de corrido / DMS / link de Google Maps
        # (incluye expansión de links cortos maps.app.goo.gl/goo.gl que el
        # navegador no puede seguir por CORS). Devuelve {lat, lon, source}.
        if path == "/api/v1/geo/parse":
            session = self._require_session()
            if not session: return
            self._handle_geo_parse()
            return
        # /api/v1/cfe/buscar_por_nombre?nombre=&paterno=&materno=&regex=&limit=
        # 2026-08-13: búsqueda regex/ LIKE por titular en api.cfe_medidor (66M filas).
        if path == "/api/v1/cfe/buscar_por_nombre":
            session = self._require_session()
            if not session: return
            self._handle_cfe_buscar_por_nombre()
            return
        # /api/v1/issste/buscar?nombre=&paterno=&materno=&sexo=&limit=
        # Búsqueda por nombre + paterno + materno en api.issste_empleado
        # (2.7M filas del padrón federal). Devuelve sueldo, ramo, sector.
        if path == "/api/v1/issste/buscar":
            session = self._require_session()
            if not session: return
            self._handle_issste_buscar()
            return
        # /api/v1/repuve/buscar?rfc=&placa=&nombre=&no_serie=&limit=
        # 2026-08-20: búsqueda directa en api.repuve_de_persona (1.7M vehículos).
        # Antes solo se llegaba a REPUVE indirectamente vía RFC en _handle_persona_rfc.
        # Ahora soporta búsqueda por RFC, placa exacta, VIN (no_serie), o LIKE por
        # nombre del propietario.
        if path == "/api/v1/repuve/buscar":
            session = self._require_session()
            if not session: return
            self._handle_repuve_buscar()
            return

        # === 2026-08-25: endpoints manuales de búsqueda (inciso 3c+) ===
        # A partir del refactor, el backend ejecuta automáticamente solo
        # hasta 3b. Los siguientes endpoints son para validación MANUAL
        # del operador: cada uno devuelve una lista de candidatos con
        # score bag-of-words para que el usuario decida cuáles son válidos.
        from busqueda_manual import (
            handle_cfe_buscar_avanzado,
            handle_banco_buscar,
            handle_issste_buscar_avanzado,
            handle_att_buscar_avanzado,
            handle_telcel_buscar_avanzado,
            BUSQUEDA_MANUAL_ENTIDADES as _BME,
        )
        if path == "/api/v1/cfe/buscar_avanzado":
            session = self._require_session()
            if not session: return
            handle_cfe_buscar_avanzado(self)
            return
        # Endpoints individuales bancarios: /api/v1/<banco>/buscar
        for _entidad in _BME:
            _path_prefix = f"/api/v1/{_entidad}/buscar"
            if path == _path_prefix:
                session = self._require_session()
                if not session: return
                handle_banco_buscar(self, _entidad)
                return
        if path == "/api/v1/issste/buscar_avanzado":
            session = self._require_session()
            if not session: return
            handle_issste_buscar_avanzado(self)
            return
        if path == "/api/v1/att/buscar_avanzado":
            session = self._require_session()
            if not session: return
            handle_att_buscar_avanzado(self)
            return
        if path == "/api/v1/telcel/buscar_avanzado":
            session = self._require_session()
            if not session: return
            handle_telcel_buscar_avanzado(self)
            return

        # === 2026-10-08: fuentes que el runtime no cubría ===
        # ine_2018.duckdb (padrón 2018 por estado — 34 tablas con esquema, por
        # eso `show tables` devolvía vacío), covid_clinico (la tabla clínica,
        # hoy inalcanzable porque el archivo se attachea por `personas`) y el
        # cruce telefónico unificado por teléfono/RFC/CURP.
        from busqueda_multifuente import (
            handle_ine2018_buscar,
            handle_covid_buscar,
            handle_telefonia_buscar,
        )
        if path == "/api/v1/ine2018/buscar":
            session = self._require_session()
            if not session: return
            handle_ine2018_buscar(self)
            return
        if path == "/api/v1/covid/buscar":
            session = self._require_session()
            if not session: return
            handle_covid_buscar(self)
            return
        if path == "/api/v1/telefonia/buscar":
            session = self._require_session()
            if not session: return
            handle_telefonia_buscar(self)
            return

        # /api/v1/familia/mapa?paterno=&materno=&estado=&ciudad=&limit=
        # 2026-08-06: análisis de familia. Busca todas las personas con un
        # apellido dado en att+telcel+repuve, las agrupa por (estado, ciudad,
        # colonia, direccion_normalizada) para detectar clusters familiares
        # (varias personas con el mismo apellido en la misma dirección), y
        # opcionalmente las cruza contra el padrón por nombre+apellido si se
        # pasa `nombre` como argumento adicional.
        if path == "/api/v1/familia/mapa":
            session = self._require_session()
            if not session: return
            self._handle_familia_mapa()
            return
        # /api/v1/familia/hermanos?curp=... o ?paterno=&materno=&fecnac=
        # 2026-08-06: detección de hermanos probables con score de certeza.
        # Combina: igualdad de apellidos, proximidad geográfica (CP),
        # diferencia de edad plausible, domicilio, entidad de nacimiento.
        if path == "/api/v1/familia/hermanos":
            session = self._require_session()
            if not session: return
            self._handle_familia_hermanos()
            return
        # /api/v1/familia/progenitores?curp=...
        # 2026-08-06: extrae nombres del padre y madre del sujeto via
        # consulta CURP del RENAPO (gob.mx). Si no hay red, intenta
        # inferir de los apellidos y devuelve la CURP de los padres si
        # los encuentra en el padrón.
        if path == "/api/v1/familia/progenitores":
            session = self._require_session()
            if not session: return
            self._handle_familia_progenitores()
            return
        # ── Dossier de fondo: inteligencia + mapa familiar + PDF ───────────
        # El trabajo tarda minutos (motor + geocodificación + mosaicos + PDF),
        # así que se modela como job: se crea con POST y aquí se sondea el
        # avance y se bajan los archivos. Sondear y bajar son baratos; por eso
        # van antes del catch-all estático, que se los tragaría.
        if path.startswith("/api/v1/familia/dossier/estado/"):
            session = self._require_session()
            if not session: return
            import dossier_jobs as _dj
            est = _dj.estado(path.split("/")[-1])
            if not est:
                self._json(404, {"error": "job no encontrado (¿expirado?)"})
                return
            self._json(200, est)
            return
        if path.startswith("/api/v1/familia/dossier/archivo/"):
            session = self._require_session()
            if not session: return
            import dossier_jobs as _dj
            import mimetypes as _mt
            import urllib.parse as _up
            partes = path[len("/api/v1/familia/dossier/archivo/"):].split("/", 1)
            if len(partes) != 2 or not partes[0] or not partes[1]:
                self._json(400, {"error": "se espera /archivo/<job_id>/<nombre>"})
                return
            archivo = _dj.ruta_archivo(partes[0], _up.unquote(partes[1]))
            if not archivo:
                self._json(404, {"error": "archivo no encontrado"})
                return
            ctype = _mt.guess_type(archivo.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/json", "application/xml"):
                ctype += "; charset=utf-8"
            self._send(200, archivo.read_bytes(), ctype)
            return
        if path.startswith("/api/v1/familia/dossier/borrar/"):
            session = self._require_session()
            if not session: return
            import dossier_jobs as _dj
            ok = _dj.borrar(path.split("/")[-1])
            self._json(200 if ok else 404, {"ok": ok})
            return
        # 2026-08-15: /api/v1/sujeto/resolver_desde_hint — hint→curp.
        # Inverso de _enriquecer_bases_externas: dado un hit de una base
        # sin CURP (CFE, Telcel, ATT, REPUVE, ISSSTE), encuentra la CURP
        # más probable en el padrón. Cascada: RFC > NSS > nombre+extras.
        if path == "/api/v1/sujeto/resolver_desde_hint":
            session = self._require_session()
            if not session: return
            self._handle_sujeto_resolver_desde_hint()
            return
        # /api/v1/sujeto/enriquecido — cruce con 6 bases externas.
        # Acepta: curp, rfc, nss, nombre, paterno, materno, fecnac (cualquier
        # subconjunto no-vacío). Si no hay curp, el xwalk cae a rfc → nombre
        # → paterno+materno → fecnac. La curp sigue siendo la PK preferida
        # pero ya no es requerida.
        if path == "/api/v1/sujeto/enriquecido":
            session = self._require_session()
            if not session: return
            import urllib.parse as _up
            qs = _up.parse_qs(_up.urlparse(self.path).query)
            curp    = (qs.get("curp",    [""])[0] or "").upper().strip()
            rfc     = (qs.get("rfc",     [""])[0] or "").upper().strip() or None
            nss     = (qs.get("nss",     [""])[0] or "").strip() or None
            nombre  = (qs.get("nombre",  [""])[0] or "").strip() or None
            paterno = (qs.get("paterno", [""])[0] or "").strip() or None
            materno = (qs.get("materno", [""])[0] or "").strip() or None
            fecnac  = (qs.get("fecnac",  [""])[0] or "").strip() or None
            # Validar curp solo si se envió
            if curp and len(curp) != 18:
                self._json(400, {"error": "curp inválida (debe ser 18 chars)"})
                return
            # Al menos uno debe estar presente
            if not any([curp, rfc, nss, (nombre and paterno and materno), fecnac]):
                self._json(400, {"error": "se requiere al menos: curp, rfc, nss, o (nombre+paterno+materno)"})
                return
            self._handle_sujeto_enriquecido(
                curp=curp, rfc=rfc, nss=nss,
                nombre=nombre, paterno=paterno, materno=materno, fecnac=fecnac,
            )
            return

        # /api/v1/sujeto/mapear — Mapeo completo de sujeto desde padrón
        # CheckID + CFE + clasificación de coincidencias. 3 créditos.
        if path == "/api/v1/sujeto/mapear":
            session = self._require_subscription_with_usage("busqueda")
            if not session: return
            # Admin bypass para créditos adicionales
            user_row = None
            try:
                with auth._db() as conn:
                    user_row = conn.execute("SELECT is_admin FROM users WHERE id=?", (session["user_id"],)).fetchone()
            except Exception: pass
            is_admin = user_row and user_row["is_admin"]
            # No-admin ya gastó 1 crédito en _require_subscription_with_usage
            # Necesita 2 más (total 3)
            if not is_admin:
                for _ in range(2):
                    auth.check_and_increment(session["user_id"], "busqueda")
            body = self._read_json_body()
            curp = (body.get("curp") or "").upper().strip()
            if not curp or len(curp) != 18:
                self._json(400, {"error": "curp requerida (18 caracteres)"})
                return
            try:
                from sujeto_mapear import mapear_sujeto
                con_ext = _init_extended_con()
                payload = mapear_sujeto(
                    curp=curp,
                    nombre=body.get("nombre", ""),
                    paterno=body.get("paterno", ""),
                    materno=body.get("materno", ""),
                    calle=body.get("calle", ""),
                    ext=body.get("ext", ""),
                    colonia=body.get("colonia", ""),
                    cp=body.get("cp", ""),
                    estado=body.get("estado", ""),
                    municipio=body.get("municipio", ""),
                    seccion=body.get("seccion", ""),
                    con_extended=con_ext,
                )
            except Exception as e:
                self._json(500, {"error": f"mapear falló: {str(e)[:200]}"})
                return
            self._audit(
                session=session, action="sujeto_mapear",
                endpoint="/api/v1/sujeto/mapear", method="POST",
                status_code=200, duration_ms=payload["metadata"]["elapsed_ms"],
                query_summary={"curp_prefix": curp[:4]},
            )
            self._json(200, payload)
            return

        # 2026-08-22: /api/v1/sujeto/inteligencia_completa — Motor Integral KYC Relacional
        # Ejecuta el flujo pericial completo: Sujeto Central + CFE + Convivientes del predio
        # + Mapeo Consanguíneo en Padrón + Cruce de cada vínculo en las 29 bases + Dictamen.
        if path in ("/api/v1/sujeto/inteligencia_completa", "/api/sujeto/inteligencia_completa"):
            session = self._require_session()
            if not session: return
            import urllib.parse as _up
            qs = _up.parse_qs(_up.urlparse(self.path).query)
            curp    = (qs.get("curp",    [""])[0] or "").upper().strip()
            rfc     = (qs.get("rfc",     [""])[0] or "").upper().strip() or None
            nombre  = (qs.get("nombre",  [""])[0] or "").strip() or None
            paterno = (qs.get("paterno", [""])[0] or "").strip() or None
            materno = (qs.get("materno", [""])[0] or "").strip() or None
            fecnac  = (qs.get("fecnac",  [""])[0] or "").strip() or None
            try:
                lim_fam = int(qs.get("limite_familiares", [30])[0])
            except: lim_fam = 30
            try:
                lim_conv = int(qs.get("limite_convivientes", [30])[0])
            except: lim_conv = 30

            self._handle_sujeto_inteligencia_completa(
                curp=curp, rfc=rfc, nombre=nombre,
                paterno=paterno, materno=materno, fecnac=fecnac,
                limite_familiares=lim_fam, limite_convivientes=lim_conv
            )
            return
        # /api/v1/direccion/buscar (GET) — el frontend (buscar.html) llama este
        # path por GET con querystring; el handler ya soporta command == "GET".
        # Antes solo estaba ruteado bajo do_POST en /api/direccion/buscar, así
        # que el GET caía en el 404 "not found". Aceptamos ambos paths.
        if path in ("/api/v1/direccion/buscar", "/api/direccion/buscar"):
            self._handle_direccion_buscar()
            return
        # 2026-08-24: endpoints de validación individual/unificada por entidad.
        # /api/v1/sujeto/validar/<entidad>          → busca en TODAS las bases de la entidad
        # /api/v1/sujeto/validar/<entidad>/<base>  → busca en UNA sola base
        if path.startswith("/api/v1/sujeto/validar/"):
            self._handle_validar_dispatch(url)
            return

        # Consulta Única — status de acta
        if path.startswith("/api/consultaunica/actas/status/"):
            uuid_ = path.split("/")[-1]
            self._handle_consultaunica_actas_status(uuid_)
            return

        # 2026-10-08: catch-all de páginas del frontend — AL FINAL a propósito.
        # Todo lo que no casó arriba (rutas /api/* no reconocidas, /m,
        # estáticos no previstos) se intenta servir como página; si no existe,
        # 404 de texto plano como antes.
        #
        # 2026-10-09: estaba doblemente roto y dejaba DOS páginas muertas
        # (busquedas_adicionales.html y buscar_direccion.html, a la primera
        # apunta el botón "Búsquedas ext." del expediente):
        #   1) buscaba en `frontend/pages/`, un subdirectorio que no existe en
        #      el repo — ni en local ni en el contenedor;
        #   2) recortaba la ruta con `path[7:]`, un desplazamiento pensado para
        #      "/pages/" que sobre una ruta raíz se comía 7 letras del propio
        #      nombre del archivo ("/busquedas…" -> "das_…").
        # Ahora busca en la raíz real del frontend y valida la ruta resuelta.
        if path.startswith("/"):
            import mimetypes as _mt
            rel = path.lstrip("/")
            if rel in self._PAGINAS_HERRAMIENTA:
                session = auth.validate_session(self._get_session_token())
                if not session:
                    self.send_response(302)
                    self.send_header("Location", "/login.html")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if not self._usuario_con_plan(session):
                    self.send_response(302)
                    self.send_header("Location", "/subscribe.html")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
            raiz = self._frontend_dir().resolve()
            for candidato in (raiz / rel, raiz / "pages" / rel):
                try:
                    objetivo = candidato.resolve()
                    # la ruta debe seguir colgando del frontend: nada de ../ ni
                    # de enlaces simbólicos que salgan del árbol
                    objetivo.relative_to(raiz)
                except (ValueError, OSError):
                    continue
                if objetivo.suffix.lower() not in EXT_PAGINA_SERVIBLE:
                    continue
                try:
                    data = objetivo.read_bytes()
                except (FileNotFoundError, IsADirectoryError, PermissionError):
                    continue
                ctype = _mt.guess_type(objetivo.name)[0] or "text/html"
                if ctype.startswith("text/") or ctype in ("application/json", "image/svg+xml"):
                    ctype += "; charset=utf-8"
                self._send(200, data, ctype)
                return
            self._send(404, f"{path} no encontrado".encode(), "text/plain")
            return

        self._json(404, {"error": "not found", "path": path})

    def do_PUT(self):
        """PUT handler — actualmente solo usado por endpoints de provider keys."""
        self._set_auth_rp()
        url = urlparse(self.path)
        if url.path == "/api/account/provider-keys/available":
            self._json(404, {"error": "/available es solo GET, no PUT"})
            return
        m = re.fullmatch(r"/api/account/provider-keys/([^/]+)", url.path)
        if m and m.group(1) != "available":
            self._handle_account_provider_key_one(m.group(1))
            return
        m = re.fullmatch(r"/api/admin/users/([^/]+)/provider-keys/([^/]+)", url.path)
        if m:
            self._handle_admin_user_provider_key_one(m.group(1), m.group(2))
            return
        self._json(404, {"error": f"PUT {url.path} no existe"})

    def do_DELETE(self):
        """DELETE handler — actualmente solo usado por endpoints de provider keys."""
        self._set_auth_rp()
        url = urlparse(self.path)
        if url.path == "/api/account/provider-keys/available":
            self._json(404, {"error": "/available es solo GET, no DELETE"})
            return
        m = re.fullmatch(r"/api/account/provider-keys/([^/]+)", url.path)
        if m and m.group(1) != "available":
            self._handle_account_provider_key_one(m.group(1))
            return
        m = re.fullmatch(r"/api/admin/users/([^/]+)/provider-keys/([^/]+)", url.path)
        if m:
            self._handle_admin_user_provider_key_one(m.group(1), m.group(2))
            return
        self._json(404, {"error": f"DELETE {url.path} no existe"})

    def do_POST(self):
        url = urlparse(self.path)
        self._set_auth_rp()
        if self._gate_api_plan(url.path):
            return
        if url.path == "/api/auth/register/options":
            self._handle_auth_register_options()
        elif url.path == "/api/auth/register/verify":
            self._handle_auth_register_verify()
        elif url.path == "/api/auth/login/options":
            self._handle_auth_login_options()
        elif url.path == "/api/auth/login/verify":
            self._handle_auth_login_verify()
        elif url.path == "/api/auth/register/password":
            self._handle_auth_register_password()
        elif url.path == "/api/auth/login/password":
            self._handle_auth_login_password()
        elif url.path == "/api/auth/logout":
            self._handle_auth_logout()
        elif url.path == "/api/account/profile":
            self._handle_account_profile_update()
        elif url.path == "/api/account/password":
            self._handle_account_password_change()
        elif url.path == "/api/subscribe/status":
            self._handle_subscribe_status()
        elif url.path == "/api/subscribe/confirm":
            self._handle_subscribe_confirm()
        elif url.path == "/api/konfio/pago":
            self._handle_konfio_pago()
        elif url.path == "/api/admin/konfio/pagos":
            self._handle_admin_konfio_pagos_action()
        elif url.path == "/api/onboarding/complete":
            self._handle_onboarding_complete()
        elif url.path == "/api/admin/approve-user":
            self._handle_admin_approve_user()
        elif url.path == "/api/admin/approve-kyc":
            self._handle_admin_approve_kyc()
        elif url.path == "/api/contact":
            self._handle_contact()
        elif url.path == "/api/payment/create-token":
            self._handle_payment_create_token()
        elif url.path == "/api/payment/activate":
            self._handle_payment_activate()
        elif url.path == "/api/payment/declined":
            self._handle_payment_declined_callback()
        elif url.path == "/api/admin/users":
            self._handle_admin_users_action()
        elif url.path == "/api/admin/subscriptions":
            self._handle_admin_subscriptions_action()
        elif url.path == "/api/osint":
            self._handle_osint()
        elif url.path == "/api/kyc":
            self._handle_kyc()
        elif url.path == "/api/report/generate":
            self._handle_report_generate()
        elif url.path == "/api/validar":
            self._handle_validar()
        elif url.path == "/api/v1/rastreo/relacion":
            self._handle_rastreo_relacion()
        elif url.path == "/api/oraculo/chat":
            self._handle_oraculo_chat()
        elif url.path == "/api/oraculo/chat/guardar":
            self._handle_oraculo_chat_guardar()
        elif url.path == "/api/v1/sujeto/mapear":
            self._handle_sujeto_mapear()
        elif url.path == "/api/v1/familia/dossier":
            self._handle_dossier_crear()
        elif url.path == "/api/v1/uso/consumir":
            self._handle_uso_consumir()
        elif url.path == "/api/perfil/crear":
            self._handle_perfil_crear()
        elif url.path == "/api/v1/bancos/mapeo":
            self._handle_bancos_mapeo()
        elif url.path == "/webhook/consultaunica/actas":
            self._handle_webhook_consultaunica_actas()
        elif url.path == "/api/consultaunica/afore":
            self._handle_consultaunica_afore()
        elif url.path == "/api/consultaunica/ifetel":
            self._handle_consultaunica_ifetel()
        elif url.path == "/api/consultaunica/actas":
            self._handle_consultaunica_actas_submit()
        elif url.path == "/api/consultaunica/actas/matrimonio":
            self._handle_consultaunica_actas_matrimonio()
        elif url.path.startswith("/api/consultaunica/actas/status/"):
            uuid_ = url.path.split("/")[-1]
            self._handle_consultaunica_actas_status(uuid_)
        else:
            self._json(404, {"error": "endpoint no existe"})

    def _handle_uso_consumir(self):
        """POST /api/v1/uso/consumir — Incrementa 1 crédito de búsqueda."""
        session = self._require_subscription_with_usage("busqueda")
        if not session:
            return
        self._json(200, {"ok": True, "credits_used": 1})

    def _handle_webhook_consultaunica_actas(self):
        """POST /webhook/consultaunica/actas — Callback de Consulta Única.

        Auth: HMAC-SHA256 con CONSULTAUNICA_API_KEY (no sesión).
        Payload: {version, uuid, status: pending|completed|failed,
                  pdfBase64, errorMessage}.

        Responsabilidades del backend:
          1. Validar firma HMAC (ventana ±5 min).
          2. Dedup por uuid (actas_submissions).
          3. Registrar/actualizar actas_submissions con el uuid → curp.
          4. Responder con {uuid, status, curp, actaType, conFolio, pdfBase64}
             para que el Worker suba el PDF a R2 y construya la key.

        El PDF NUNCA se escribe a disco aquí. El Worker lo sube a R2.
        """
        from providers.consultaunica import ConsultaUnicaClient
        from config import config
        import auth

        if not config.consultaunica_api_key:
            self._json(503, {"error": "consultaunica no configurado"})
            return

        # leer body crudo (necesario para validar firma sin re-serializar)
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b""
        except Exception as e:
            self._json(400, {"error": f"body inválido: {e}"})
            return

        headers_dict = {k: v for k, v in self.headers.items()}
        ok, payload = ConsultaUnicaClient.verify_webhook(
            raw_body=raw,
            headers=headers_dict,
            api_key=config.consultaunica_api_key,
        )
        if not ok:
            self._json(401, {"error": "firma inválida o timestamp fuera de ventana"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "payload JSON inválido"})
            return

        uuid_ = (payload.get("uuid") or self.headers.get("X-CU-Uuid") or "").strip()
        status = (payload.get("status") or "").lower()
        if not uuid_:
            self._json(400, {"error": "falta uuid"})
            return
        if status not in ("completed", "failed", "pending"):
            self._json(400, {"error": f"status inválido: {status}"})
            return

        # consultar el mapping uuid → curp guardado al hacer acta_submit
        row = None
        try:
            with auth._db() as conn:
                row = conn.execute(
                    """SELECT uuid, curp, acta_type, con_folio, status
                       FROM actas_submissions WHERE uuid=?""",
                    (uuid_,),
                ).fetchone()
        except Exception:
            pass

        if not row:
            # llegó un uuid que no registramos (race directo a la API externa
            # sin pasar por nuestro acta_submit). Lo registramos vacío para
            # futuras referencias pero devolvemos 200 con warning.
            try:
                with auth._db() as conn:
                    conn.execute(
                        """INSERT INTO actas_submissions
                           (uuid, curp, acta_type, status)
                           VALUES (?, '', 'desconocido', ?)""",
                        (uuid_, status),
                    )
            except Exception:
                pass
            self._json(200, {
                "ok": True,
                "uuid": uuid_,
                "status": status,
                "warning": "uuid no estaba registrado previamente; no se puede keying por curp",
            })
            return

        # Dedup: si ya procesamos este uuid con status terminal igual, 200
        if row["status"] in ("completed", "failed") and row["status"] == status:
            self._json(200, {
                "ok": True,
                "dedup": True,
                "uuid": uuid_,
                "status": status,
                "curp": row["curp"],
                "actaType": row["acta_type"],
                "conFolio": bool(row["con_folio"]),
            })
            return

        # Actualizar registro con el nuevo estado
        try:
            with auth._db() as conn:
                conn.execute(
                    """UPDATE actas_submissions
                       SET status=?, received_at=strftime('%s','now'),
                           error_message=?
                       WHERE uuid=?""",
                    (status, payload.get("errorMessage"), uuid_),
                )
        except Exception:
            pass

        # Respuesta con metadata para que el Worker construya la R2 key
        # y suba el PDF. Incluimos pdfBase64 transparentemente hacia el Worker.
        self._json(200, {
            "ok": True,
            "uuid": uuid_,
            "status": status,
            "curp": row["curp"],
            "actaType": row["acta_type"],
            "conFolio": bool(row["con_folio"]),
            "pdfBase64": payload.get("pdfBase64"),
            "errorMessage": payload.get("errorMessage"),
        })

    # ==== Consulta Única: endpoints de consulta — SOLO admin ====

    def _cu_client_or_403(self):
        """Devuelve el cliente CU si el usuario es admin y la key existe, o None
        (con respuesta 403/503 ya enviada)."""
        session = self._require_admin()
        if not session:
            return None
        from config import config
        if not config.consultaunica_api_key:
            self._json(503, {"error": "consultaunica no configurado"})
            return None
        from providers.consultaunica import ConsultaUnicaClient
        return ConsultaUnicaClient(
            api_key=config.consultaunica_api_key,
            mock=config.consultaunica_mock,
        )

    def _handle_consultaunica_actas_status(self, uuid_):
        """GET /api/consultaunica/actas/status/<uuid> — Consulta estado de acta."""
        if not uuid_ or len(uuid_) < 10:
            self._json(400, {"error": "UUID inválido"})
            return
        cu = self._cu_client_or_403()
        if not cu:
            return
        try:
            r = cu.acta_status(uuid_)
            status = r.get("status", "unknown")
            result = {
                "ok": True,
                "uuid": uuid_,
                "status": status,
            }
            if status == "completed" and r.get("pdfBase64"):
                result["pdfBase64"] = r["pdfBase64"]
            elif status == "failed":
                result["errorMessage"] = r.get("errorMessage", "")
            self._json(200, result)
        except Exception as e:
            self._json(502, {"error": str(e)[:200]})

    def _handle_consultaunica_afore(self):
        """POST /api/consultaunica/afore — SOLO admin. Body: {curp}."""
        cu = self._cu_client_or_403()
        if not cu:
            return
        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "CURP requerida (18 caracteres)"})
            return
        try:
            r = cu.afore_details(curp)
        except Exception as e:
            self._json(502, {"error": str(e)})
            return
        self._json(200, r)

    def _handle_consultaunica_ifetel(self):
        """POST /api/consultaunica/ifetel — SOLO admin. Body: {phone}."""
        cu = self._cu_client_or_403()
        if not cu:
            return
        body = self._read_json_body()
        phone = str(body.get("phone", "")).strip()
        if not phone:
            self._json(400, {"error": "teléfono requerido"})
            return
        try:
            r = cu.ifetel_lookup(phone)
        except Exception as e:
            self._json(502, {"error": str(e)})
            return
        self._json(200, r)

    def _handle_consultaunica_actas_submit(self):
        """POST /api/consultaunica/actas — SOLO admin.

        Body: {curp, acta_type?, con_folio?, webhook_url?, idempotency_key?}
        Devuelve el uuid de la solicitud. El resultado llega por webhook y
        queda como anexo en el reporte.
        """
        session = self._require_admin()
        if not session:
            return
        cu = self._cu_client_or_403()
        if not cu:
            return
        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "CURP requerida (18 caracteres)"})
            return
        acta_type = (body.get("acta_type") or "nacimiento").strip().lower()
        con_folio = bool(body.get("con_folio", False))
        webhook_url = body.get("webhook_url")
        idem = body.get("idempotency_key")
        # Por defecto apuntar el webhook al worker desplegado (que valida firma
        # y sube a R2). El frontend puede overridear si usa otro host.
        if not webhook_url:
            from config import config
            webhook_url = getattr(config, "consultaunica_webhook_url", "") or None
        try:
            r = cu.acta_submit(
                curp=curp, acta_type=acta_type, con_folio=con_folio,
                webhook_url=webhook_url, idempotency_key=idem,
                user_id=session.get("user_id"),
            )
        except Exception as e:
            self._json(502, {"error": str(e)})
            return
        self._json(200, r)

    def _handle_consultaunica_actas_matrimonio(self):
        """POST /api/consultaunica/actas/matrimonio — SOLO admin.

        Body: {curp, con_folio?, webhook_url?, idempotency_key?}
        Solicita el acta de matrimonio (acta_type fijo). Resultado por
        webhook → R2 → anexo en el reporte.
        """
        session = self._require_admin()
        if not session:
            return
        cu = self._cu_client_or_403()
        if not cu:
            return
        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "CURP requerida (18 caracteres)"})
            return
        con_folio = bool(body.get("con_folio", False))
        webhook_url = body.get("webhook_url")
        idem = body.get("idempotency_key")
        if not webhook_url:
            from config import config
            webhook_url = getattr(config, "consultaunica_webhook_url", "") or None
        try:
            r = cu.acta_submit(
                curp=curp, acta_type="matrimonio", con_folio=con_folio,
                webhook_url=webhook_url, idempotency_key=idem,
                user_id=session.get("user_id"),
            )
        except Exception as e:
            self._json(502, {"error": str(e)})
            return
        self._json(200, r)

    def _handle_perfil_crear(self):
        """POST /api/perfil/crear — Crea perfil completo del sujeto.

        Flujo estricto (en orden):
          1. INSERT padrón → 2. CheckID → 3. IMSS → 4. ATT → 5. Telcel
          6. REPUVE → 7. Empleadores → 8. ISSSTE → 9. CFE

        Opcional: body.solicitar_acta (bool) — SOLO admin. Si viene, además
        se solicita el acta de nacimiento para el CURP vía Consulta Única
        (el resultado llega por webhook y queda como anexo en el reporte).
        Nunca rompe el flujo del perfil.
        """
        session = self._require_session()
        if not session:
            return

        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "CURP requerida (18 caracteres)"})
            return

        # Fase "local" (gratis): construye el perfil con las bases locales y
        # devuelve de inmediato los datos del padrón. No cobra crédito ni toca
        # proveedores externos. La fase "completo" (default) sí cobra el uso.
        fase = (body.get("fase") or "completo").lower()
        if fase != "local":
            session = self._require_subscription_with_usage("busqueda")
            if not session:
                return

        try:
            from perfil_crear import crear_perfil
            con_ext = _init_extended_con()
            # Plan real del usuario (de su suscripción): AFOR solo aplica en
            # "corporativo". `validacion_previa` la marca el administrador.
            try:
                sub = auth.check_subscription_access(session["user_id"])
                plan_usuario = (sub.get("plan") or "").lower()
            except Exception:
                plan_usuario = ""
            result = crear_perfil(
                curp=curp,
                con_extended=con_ext,
                con_padron=Handler.db.con,
                plan=plan_usuario,
                validacion_previa=bool(session.get("is_admin")),
                fase=fase,
            )
        except Exception as e:
            self._json(500, {"error": f"Error creando perfil: {str(e)[:200]}"})
            return

        # Paso opcional: solicitar acta(s) (solo admin, no crítico).
        # Flags: solicitar_acta (nacimiento) y solicitar_acta_matrimonio.
        actas_opcionales = {
            "solicitar_acta": "nacimiento",
            "solicitar_acta_matrimonio": "matrimonio",
        }
        if session.get("username") == "admin" and any(body.get(f) for f in actas_opcionales):
            actas_result = {}
            try:
                from config import config
                from providers.consultaunica import ConsultaUnicaClient
                if config.consultaunica_api_key:
                    cu = ConsultaUnicaClient(
                        api_key=config.consultaunica_api_key,
                        mock=config.consultaunica_mock,
                    )
                    webhook_url = getattr(config, "consultaunica_webhook_url", "") or None
                    for flag, acta_type in actas_opcionales.items():
                        if body.get(flag):
                            try:
                                actas_result[acta_type] = cu.acta_submit(
                                    curp=curp, acta_type=acta_type,
                                    webhook_url=webhook_url,
                                    user_id=session.get("user_id"),
                                )
                            except Exception as e:
                                actas_result[acta_type] = {"error": str(e)}
            except Exception as e:
                actas_result = {"error": str(e)}
            if actas_result:
                result.setdefault("metadata", {})["actas_solicitadas"] = actas_result

        self._audit(
            session=session, action="perfil_crear",
            endpoint="/api/perfil/crear", method="POST",
            status_code=200,
            duration_ms=result["metadata"]["elapsed_ms"],
            query_summary={"curp": curp},
        )
        self._json(200, result)

    def _handle_bancos_mapeo(self):
        """POST /api/v1/bancos/mapeo — cruza al sujeto con TODAS las bases bancarias.

        Se dispara al abrir el expediente (no hay búsqueda manual de bancos).
        Usa el RFC del perfil (prefijo de 10: las bases lo guardan sin
        homoclave) y, si no hay aciertos, el par de apellidos + nombre.

        Body: {curp: str, refrescar?: bool}
        Respuesta: {bancos: {entidad: {etiqueta, criterio, total, registros}},
                    total_coincidencias, total_fuertes, bancos_con_datos,
                    consultas, elapsed_s, cache}

        Es gratis: sólo toca bases locales. El resultado se persiste en
        `perfil_completo.bancos_data` para que reabrir no repita el cruce.
        """
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "CURP requerida (18 caracteres)"})
            return
        refrescar = bool(body.get("refrescar"))

        try:
            from perfil_completo_db import leer_perfil, updatear_bancos
            con = _init_extended_con()
            row = leer_perfil(con, curp)
            if not row:
                self._json(404, {
                    "error": "El sujeto no tiene perfil todavía: primero hay que "
                             "crearlo con /api/perfil/crear",
                })
                return

            padron = row.get("padron_data")
            if isinstance(padron, str):
                try:
                    padron = json.loads(padron)
                except Exception:
                    padron = {}
            padron = padron or {}
            rfc = row.get("rfc") or padron.get("rfc") or ""
            nombre = padron.get("nombre") or ""
            paterno = padron.get("paterno") or ""
            materno = padron.get("materno") or ""

            guardado = row.get("bancos_data")
            if isinstance(guardado, str):
                try:
                    guardado = json.loads(guardado)
                except Exception:
                    guardado = None
            if guardado and not refrescar:
                # Reutilizar sólo si se buscó con la misma identidad.
                c = guardado.get("consultas") or {}
                misma = (
                    (c.get("rfc") or "") == (rfc or "").upper()
                    and (c.get("paterno") or "") == paterno.upper()
                    and (c.get("materno") or "") == materno.upper()
                )
                if misma:
                    guardado["cache"] = True
                    self._json(200, guardado)
                    return

            from bancos_mapeo import mapear_bancos
            resultado = mapear_bancos(
                con, curp=curp, rfc=rfc, nombre=nombre,
                paterno=paterno, materno=materno,
            )
            resultado["cache"] = False
            resultado["curp"] = curp
            if not resultado.get("error"):
                resultado["guardado"] = updatear_bancos(con, curp, resultado)
        except Exception as e:
            self._json(500, {"error": f"Error mapeando bancos: {str(e)[:200]}"})
            return

        try:
            self._audit(
                session=session, action="bancos_mapeo",
                endpoint="/api/v1/bancos/mapeo", method="POST",
                status_code=200,
                duration_ms=int(float(resultado.get("elapsed_s", 0)) * 1000),
                query_summary={"curp": curp},
            )
        except Exception:
            pass
        self._json(200, resultado)

    def _handle_oraculo_chat(self):
        """POST /api/oraculo/chat — un turno de la conversación guiada.

        Body: {conv_id?, mensaje}
        Devuelve los bloques del turno; el hilo completo se pide por GET.

        El flujo (qué preguntar, cuándo avanzar) lo decide
        oraculo.conversacion, no el LLM: así una respuesta en prosa del modelo
        ya no puede convertirse en "veredicto".
        """
        session = self._require_session()
        if not session:
            return
        payload = self._read_json_body()
        if payload.get("_error"):
            self._json(400, {"error": f"JSON inválido: {payload['_error']}"})
            return
        texto = (payload.get("mensaje") or "").strip()
        if not texto:
            self._json(400, {"error": "falta 'mensaje' en el body"})
            return

        user_id = session.get("user_id", 1)
        from auth import user_tenants
        tenants = user_tenants(user_id)
        if not tenants:
            self._json(403, {"error": "no perteneces a ningún tenant"})
            return
        tenant_id = tenants[0]["id"]

        from oraculo import conversacion as cv
        conv = cv.cargar(payload.get("conv_id") or "", user_id) if payload.get("conv_id") else None
        if conv is None:
            conv = cv.nueva(user_id, tenant_id)
        conv["tenant_id"] = tenant_id

        cv._guardar_mensaje(conv["id"], "user", [{"tipo": "texto_usuario", "texto": texto}])
        try:
            bloques, estado = cv.turno(conv, texto)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            self._json(500, {"error": f"falló el turno: {e}"})
            return
        cv._guardar_mensaje(conv["id"], "bot", bloques)
        self._json(200, {
            "conv_id": conv["id"],
            "bloques": bloques,
            "estado": {
                "fase": estado.get("fase"),
                "slots": estado.get("slots", {}),
                "score": estado.get("score", 0.0),
                "titulo": (estado.get("slots", {}).get("nombre", {}) or {}).get("valor", ""),
            },
        })

    def _handle_oraculo_chat_get(self, url):
        """GET /api/oraculo/chat[?conv_id=…] — reanuda el hilo o lista los hilos."""
        session = self._require_session()
        if not session:
            return
        from urllib.parse import parse_qs
        user_id = session.get("user_id", 1)
        qs = parse_qs(url.query or "")
        conv_id = (qs.get("conv_id") or [""])[0]
        from oraculo import conversacion as cv
        if not conv_id:
            ult = cv.ultima(user_id)
            if not ult:
                self._json(200, {"conv_id": None, "mensajes": [], "chats": cv.listar(user_id)})
                return
            conv_id = ult["id"]
        conv = cv.cargar(conv_id, user_id)
        if not conv:
            self._json(404, {"error": "conversación no encontrada"})
            return
        self._json(200, {
            "conv_id": conv["id"],
            "mensajes": cv.historial(conv["id"]),
            "estado": {"fase": conv["estado"].get("fase"),
                       "slots": conv["estado"].get("slots", {}),
                       "score": conv["estado"].get("score", 0.0)},
            "chats": cv.listar(user_id),
        })

    def _handle_oraculo_chat_guardar(self):
        """POST /api/oraculo/chat/guardar — guarda al sujeto en la memoria del tenant."""
        session = self._require_session()
        if not session:
            return
        payload = self._read_json_body()
        if payload.get("_error"):
            self._json(400, {"error": payload["_error"]})
            return
        user_id = session.get("user_id", 1)
        from oraculo import conversacion as cv
        conv = cv.cargar(payload.get("conv_id") or "", user_id)
        if not conv:
            self._json(404, {"error": "conversación no encontrada"})
            return
        st = conv["estado"]
        row = st.get("padron") or {}
        curp = (row.get("curp") or "").upper()
        if not curp:
            self._json(400, {"error": "la conversación todavía no tiene una identidad confirmada"})
            return
        nombre = (st.get("slots", {}).get("nombre", {}) or {}).get("valor", "")
        from auth import user_tenants
        tenants = user_tenants(user_id)
        tenant_id = tenants[0]["id"] if tenants else 1
        fuentes = "; ".join(f"{h.get('titulo','')} — {h.get('fuente','')}"
                            for h in (st.get("hallazgos") or []))
        err = ""
        resumen = (f"Identificado por padrón ({st.get('slots',{}).get('entidad',{}).get('valor','')}). "
                   f"Confianza {int(float(st.get('score') or 0) * 100)}%.")
        try:
            from oraculo import memory
            memory.remember_sujeto(tenant_id, curp, nombre, resumen, fuentes)
            ok = True
        except Exception as e:  # noqa: BLE001
            ok = False
            err = str(e)
        if not ok:
            self._json(500, {"error": f"no se pudo guardar: {err}"})
            return
        self._json(200, {"ok": True, "curp": curp, "nombre": nombre,
                         "url": f"/sujeto.html?curp={curp}"})

    def _handle_sujeto_mapear(self):
        """POST /api/v1/sujeto/mapear — Mapeo completo de sujeto desde padrón."""
        session = self._require_subscription_with_usage("busqueda")
        if not session: return
        # Admin bypass para créditos adicionales
        user_row = None
        try:
            with auth._db() as conn:
                user_row = conn.execute("SELECT is_admin FROM users WHERE id=?", (session["user_id"],)).fetchone()
        except Exception: pass
        is_admin = user_row and user_row["is_admin"]
        # No-admin ya gastó 1 crédito en _require_subscription_with_usage
        # Necesita 2 más (total 3)
        if not is_admin:
            for _ in range(2):
                auth.check_and_increment(session["user_id"], "busqueda")
        body = self._read_json_body()
        curp = (body.get("curp") or "").upper().strip()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "curp requerida (18 caracteres)"})
            return
        try:
            from sujeto_mapear import mapear_sujeto
            con_ext = _init_extended_con()
            payload = mapear_sujeto(
                curp=curp,
                nombre=body.get("nombre", ""),
                paterno=body.get("paterno", ""),
                materno=body.get("materno", ""),
                calle=body.get("calle", ""),
                ext=body.get("ext", ""),
                colonia=body.get("colonia", ""),
                cp=body.get("cp", ""),
                estado=body.get("estado", ""),
                municipio=body.get("municipio", ""),
                seccion=body.get("seccion", ""),
                con_extended=con_ext,
            )
        except Exception as e:
            self._json(500, {"error": f"mapear falló: {str(e)[:200]}"})
            return
        self._audit(
            session=session, action="sujeto_mapear",
            endpoint="/api/v1/sujeto/mapear", method="POST",
            status_code=200, duration_ms=payload["metadata"]["elapsed_ms"],
            query_summary={"curp_prefix": curp[:4]},
        )
        self._json(200, payload)
        return
    def _handle_oraculo_memoria(self):
        """GET /api/oraculo/memoria?tenant_id=1 — Preferencias, aliases y sujetos recientes."""
        session = self._require_session()
        if not session: return
        from oraculo import memory
        from auth import user_tenants, user_belongs_to_tenant
        from urllib.parse import parse_qs
        qs = parse_qs(urlparse(self.path).query)
        user_id = session.get("user_id", 1)
        tenants = user_tenants(user_id)
        tenant_ids = [t["id"] for t in tenants]
        if not tenant_ids:
            self._json(200, {"preferencias": [], "aliases": {}, "sujetos": [], "tenants": []}); return
        requested = qs.get("tenant_id")
        if requested:
            requested = int(requested[0])
            if not user_belongs_to_tenant(user_id, requested):
                self._json(403, {"error": "no autorizado"}); return
            tenant_id = requested
        else:
            tenant_id = tenant_ids[0]
        self._json(200, {
            "tenants": tenants,
            "tenant_id": tenant_id,
            "preferencias": [{"clave": k, "valor": v} for k, v in memory.get_preferencias(tenant_id).items()],
            "aliases": memory.get_aliases(tenant_id),
            "sujetos": memory.get_sujetos_recientes(tenant_id, 10),
        })

    def _handle_oraculo_audit(self):
        """GET /api/oraculo/audit?limit=20 — Últimas queries."""
        session = self._require_session()
        if not session: return
        from urllib.parse import parse_qs
        qs = parse_qs(urlparse(self.path).query)
        limit = min(int(qs.get("limit", ["20"])[0]), 100)
        import sqlite3 as _sq
        from pathlib import Path as _P
        db = ROOT.parent / "bases" / "oraculo_audit.db"
        if not db.exists():
            self._json(200, {"queries": []}); return
        con = _sq.connect(str(db))
        rows = con.execute("SELECT id, tenant_id, query, started_at, finished_at, status, final_json FROM queries ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        con.close()
        self._json(200, {"queries": [
            {"id": r[0], "tenant_id": r[1], "query": r[2], "started_at": r[3], "finished_at": r[4],
             "status": r[5], "final_json": r[6]} for r in rows
        ]})

    def _handle_rastreo_relacion(self):
        """POST /api/v1/rastreo/relacion — Rastreo situacional + relación de hechos
        y sujetos con análisis IA vía Ollama Cloud.

        Ver backend/rastreo_relacion.py para documentación completa.
        """
        from rastreo_relacion import _handle_rastreo_relacion as _impl
        _impl(self)

    def _handle_auth_register_options(self):
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": body["_error"]})
            return
        username = (body.get("username") or "").strip().lower()
        if not username:
            self._json(400, {"error": "falta username"})
            return
        try:
            data = auth.get_registration_options(username)
            self._json(200, {"options": options_to_json_dict(data["options"]), "username": data["username"]})
        except Exception as e:
            self._json(500, {"error": str(e)})

    def _handle_auth_register_verify(self):
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": body["_error"]})
            return
        username = (body.get("username") or "").strip().lower()
        credential = body.get("credential")
        if not username or not credential:
            self._json(400, {"error": "faltan datos"})
            return
        try:
            res = auth.verify_registration(username, credential)
            sess = auth.create_session(res["user_id"], username)
            self._auth_json(200, sess, set_cookie=sess["token"])
        except Exception as e:
            self._json(400, {"error": str(e)})

    def _handle_auth_login_options(self):
        body = self._read_json_body()
        username = (body.get("username") or "").strip().lower() or None
        try:
            data = auth.get_authentication_options(username)
            self._json(200, {"options": options_to_json_dict(data["options"])})
        except Exception as e:
            self._json(500, {"error": str(e)})

    def _handle_auth_login_verify(self):
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": body["_error"]})
            return
        credential = body.get("credential")
        if not credential:
            self._json(400, {"error": "falta credential"})
            return
        try:
            sess = auth.verify_authentication(credential)
            self._auth_json(200, sess, set_cookie=sess["token"])
        except Exception as e:
            self._json(400, {"error": str(e)})

    def _handle_auth_logout(self):
        session = self._require_session()
        t0 = time.time()
        token = self._get_session_token()
        auth.logout(token)
        self._audit(
            session=session, action="logout",
            endpoint="/api/auth/logout", method="POST", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
        )
        self._auth_json(200, {"ok": True}, set_cookie="")

    # ============================================================
    # SUBSCRIPTION ENDPOINTS
    # ============================================================

    def _handle_subscribe_status(self):
        session = self._require_session()
        if not session:
            return
        result = auth.check_subscription_access(session["user_id"])
        self._json(200, result)

    def _handle_subscribe_confirm(self):
        # El flujo de Clip se retiró: activar aquí sin cobro permitía a
        # cualquier sesión darse un plan gratis. Ahora la única vía es
        # registrar el pago Konfio y que un admin lo coteje.
        self._json(410, {
            "error": "El flujo de Clip fue retirado. Registra tu pago en /checkout.html"
        })

    def _handle_konfio_pago(self):
        """POST /api/konfio/pago — el usuario declara el pago que hizo en Konfio.

        No activa nada: guarda el folio/referencia para que un admin lo coteje
        en el panel de Konfio dentro de las siguientes 24 horas.
        """
        session = self._require_session()
        if not session:
            return
        t0 = time.time()
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": "JSON inválido"})
            return
        try:
            pago = auth.crear_pago_konfio(
                user_id=session["user_id"],
                plan=body.get("plan"),
                titular=body.get("titular"),
                referencia=body.get("referencia"),
                metodo=body.get("metodo") or "tarjeta",
                email=body.get("email"),
                notas=body.get("notas"),
            )
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        except Exception as e:
            self._json(500, {"error": f"No se pudo registrar el pago: {e}"})
            return
        self._audit(
            session=session, action="konfio_pago_registrado",
            endpoint="/api/konfio/pago", method="POST", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"folio": pago["folio"], "plan": pago["plan"],
                           "monto": pago["monto"], "metodo": body.get("metodo")},
        )
        self._json(200, {
            "ok": True,
            **pago,
            "mensaje": ("Pago registrado. Cotejamos el abono y activamos tu plan "
                        "en un máximo de 24 horas."),
        })

    def _handle_konfio_mis_pagos(self):
        """GET /api/konfio/mis-pagos — estado de los pagos del usuario."""
        session = self._require_session()
        if not session:
            return
        qs = parse_qs(urlparse(self.path).query)
        status = (qs.get("status") or [None])[0]
        pagos = auth.listar_pagos_konfio(user_id=session["user_id"],
                                         status=status, limit=50)
        self._json(200, {
            "pagos": pagos,
            "pendientes": sum(1 for p in pagos if p["status"] == "pendiente"),
        })

    def _handle_onboarding_complete(self):
        session = self._require_session()
        if not session:
            return
        auth.complete_onboarding(session["user_id"])
        self._json(200, {"ok": True})

    def _handle_usage(self):
        session = self._require_session()
        if not session:
            return
        usage = auth.get_all_usage(session["user_id"])
        # La UI necesita saber qué incluye el plan, no sólo cuánto lleva usado:
        # así la vista se adapta (candados, aviso de plan) sin adivinar.
        limites = self._limites_plan(session) or {}
        sub = auth.get_subscription(session["user_id"]) or {}
        usage["plan"] = "admin" if self._es_admin(session) else sub.get("plan")
        usage["capacidades"] = {
            k: bool(limites.get(k)) for k in ("osint", "singula", "api")
        }
        self._json(200, usage)

    # ============================================================
    # SEARCH HISTORY
    # ============================================================

    def _handle_search_history(self):
        session = self._require_session()
        if not session:
            return
        url = urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(url.query))
        limit = int(params.get("limit", "50"))
        offset = int(params.get("offset", "0"))
        history = auth.get_search_history(session["user_id"], limit=limit, offset=offset)
        total = auth.get_search_history_count(session["user_id"])
        self._json(200, {"history": history, "total": total})

    def _handle_perfiles_list(self):
        """GET /api/perfiles — Lista todos los perfiles creados en perfil_completo."""
        session = self._require_session()
        if not session:
            return
        url = urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(url.query))
        limit = int(params.get("limit", "100"))
        offset = int(params.get("offset", "0"))
        try:
            from perfil_completo_db import listar_perfiles
            result = listar_perfiles(limit=limit, offset=offset)
            self._json(200, result)
        except Exception as e:
            self._json(500, {"error": str(e)})

    # ============================================================
    # SAVED REPORTS
    # ============================================================

    def _handle_reports_list(self):
        session = self._require_session()
        if not session:
            return
        url = urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(url.query))
        status = params.get("status", "active")
        reports = auth.get_saved_reports(session["user_id"], status=status)
        self._json(200, {"reports": reports})

    def _handle_report_detail(self, path):
        session = self._require_session()
        if not session:
            return
        try:
            report_id = int(path.split("/")[-1])
        except (ValueError, IndexError):
            self._json(400, {"error": "ID de reporte inválido"})
            return
        report = auth.get_report_detail(session["user_id"], report_id)
        if not report:
            self._json(404, {"error": "Reporte no encontrado"})
            return
        self._json(200, report)

    def _handle_report_save(self):
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        report_id = auth.save_report(
            user_id=session["user_id"],
            title=body.get("title", "Reporte KYC"),
            subject_name=body.get("subject_name"),
            subject_curp=body.get("subject_curp"),
            subject_rfc=body.get("subject_rfc"),
            report_type=body.get("report_type", "kyc"),
            report_html=body.get("report_html"),
            report_json=body.get("report_json"),
            file_path=body.get("file_path"),
        )
        self._audit(session=session, action="report_save", endpoint="/api/reports/save", method="POST", status_code=200, duration_ms=0, query_summary={"report_id": report_id})
        self._json(200, {"ok": True, "report_id": report_id})

    def _handle_report_archive(self):
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        auth.archive_report(session["user_id"], body.get("report_id"))
        self._json(200, {"ok": True})

    def _handle_report_delete(self):
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        auth.delete_report(session["user_id"], body.get("report_id"))
        self._json(200, {"ok": True})

    # ============================================================
    # KYC VERIFICATION
    # ============================================================

    # ============================================================
    # ADMIN: USER APPROVALS & KYC
    # ============================================================

    def _handle_admin_pending_users(self):
        session = self._require_session()
        if not session:
            return
        if not session.get("is_admin"):
            self._json(403, {"error": "Solo admin"})
            return
        pending = auth.get_pending_users()
        self._json(200, {"pending_users": pending})

    def _handle_admin_approve_user(self):
        session = self._require_session()
        if not session:
            return
        if not session.get("is_admin"):
            self._json(403, {"error": "Solo admin"})
            return
        body = self._read_json_body()
        user_id = body.get("user_id")
        status = body.get("status", "approved")
        reason = body.get("reason")
        if not user_id:
            self._json(400, {"error": "user_id requerido"})
            return
        auth.approve_user(user_id, session["user_id"], status=status, rejection_reason=reason)
        self._audit(session=session, action="admin_approve_user", endpoint="/api/admin/approve-user", method="POST", status_code=200, duration_ms=0, query_summary={"target_user": user_id, "status": status})
        self._json(200, {"ok": True})

    def _handle_admin_kyc_pending(self):
        session = self._require_session()
        if not session:
            return
        if not session.get("is_admin"):
            self._json(403, {"error": "Solo admin"})
            return
        pending = auth.get_kyc_verifications(status="pending")
        self._json(200, {"pending_verifications": pending})

    def _handle_admin_approve_kyc(self):
        session = self._require_session()
        if not session:
            return
        if not session.get("is_admin"):
            self._json(403, {"error": "Solo admin"})
            return
        body = self._read_json_body()
        ver_id = body.get("verification_id")
        status = body.get("status", "approved")
        reason = body.get("reason")
        if not ver_id:
            self._json(400, {"error": "verification_id requerido"})
            return
        auth.approve_kyc_verification(ver_id, session["user_id"], status=status, rejection_reason=reason)
        self._json(200, {"ok": True})

    # ============================================================
    # PAYMENT CALLBACK FLOW (Clip → our platform)
    # ============================================================

    def _handle_contact(self):
        body = self._read_json_body()
        name = body.get("name", "")
        email = body.get("email", "")
        subject = body.get("subject", "")
        message = body.get("message", "")
        if not email or not message:
            self._json(400, {"error": "email y mensaje requeridos"})
            return
        # Log the contact form (in production, send email)
        import datetime
        ts = datetime.datetime.now().isoformat()
        log_entry = "[" + ts + "] " + name + " <" + email + "> (" + subject + "): " + message[:200] + "\n"
        try:
            log_path = ROOT.parent / "contact_log.txt"
            with open(log_path, "a") as f:
                f.write(log_entry)
        except Exception:
            pass
        self._json(200, {"ok": True, "message": "Mensaje recibido. Te responderemos pronto."})

    def _serve_payment_page(self, page_type, path):
        """Serve payment success/declined page with plan from URL."""
        plan = path.split("/")[-1]  # /payment/success/basico → basico
        if plan not in auth.PLAN_PRICES and plan not in ("basico","profesional","empresarial","corporativo"):
            self._send(400, b"Plan invalido", "text/plain")
            return
        # Serve the appropriate page
        if page_type == "success":
            self._serve_html("payment-success.html")
        else:
            self._serve_html("payment-declined.html")

    def _handle_payment_create_token(self):
        """POST /api/payment/create-token — Generate a one-time token before going to Clip."""
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        plan = body.get("plan")
        clip_url = body.get("clip_url")
        if not plan or plan not in auth.PLAN_PRICES:
            self._json(400, {"error": "plan requerido"})
            return
        token = auth.create_payment_token(session["user_id"], plan, clip_url)
        self._json(200, {"token": token, "plan": plan, "expires_in": 3600})

    def _handle_payment_activate(self):
        """POST /api/payment/activate — RETIRADO.

        El token lo generaba el propio usuario, así que llamar aquí activaba un
        plan sin cobro. Toda activación pasa ahora por un pago Konfio revisado.
        """
        self._json(410, {
            "error": "El flujo de Clip fue retirado. Registra tu pago en /checkout.html"
        })

    def _handle_payment_declined_callback(self):
        """POST /api/payment/declined — Called by payment-declined.html."""
        body = self._read_json_body()
        payment_token = body.get("token")
        if not payment_token:
            self._json(400, {"error": "token requerido"})
            return
        result = auth.validate_payment_token(payment_token)
        if not result:
            self._json(401, {"error": "token inválido o expirado"})
            return
        auth.register_declined(
            user_id=result["user_id"],
            plan=result["plan"],
            code=body.get("code"),
            reason=body.get("reason"),
            ip=self.client_address[0],
            ua=self.headers.get("User-Agent", ""),
        )
        self._json(200, {"ok": True})

    def _require_subscription_with_usage(self, counter_type="busqueda"):
        """Check session + subscription + usage quota. Returns session or None (response already sent)."""
        session = self._require_session()
        if not session:
            return None
        # Admin bypass
        user_row = None
        try:
            with auth._db() as conn:
                user_row = conn.execute("SELECT is_admin FROM users WHERE id=?", (session["user_id"],)).fetchone()
        except Exception:
            pass
        if user_row and user_row["is_admin"]:
            return session
        # Check subscription
        sub = auth.check_subscription_access(session["user_id"])
        if not sub["has_subscription"]:
            self._json(403, {"error": "Suscripción requerida", "code": "NO_SUBSCRIPTION"})
            return None
        # Check and increment usage
        result = auth.check_and_increment(session["user_id"], counter_type)
        if not result["allowed"]:
            self._json(429, {"error": result["error"], "code": "QUOTA_EXCEEDED", "usage": result})
            return None
        return session

    def _handle_sepomex_cp(self, cp: str):
        session = self._require_session()
        if not session:
            return
        con = get_sepomex()
        rows = con.execute(
            "SELECT cp, colonia, tipo, municipio, estado FROM cp WHERE cp=? ORDER BY colonia",
            (cp,),
        ).fetchall()
        if not rows:
            self._json(404, {"error": "CP no encontrado", "cp": cp})
            return
        self._json(200, {
            "cp": cp,
            "estado": rows[0]["estado"],
            "municipio": rows[0]["municipio"],
            "colonias": [{"nombre": r["colonia"], "tipo": r["tipo"]} for r in rows],
        })

    def _handle_geo_geocode(self, cp: str):
        """Geocodifica un CP mexicano vía Nominatim (OpenStreetMap).
        Acepta ?q= (dirección completa opcional) para geocodificar la dirección
        exacta del padrón en lugar del centroide del CP.
        Devuelve lat, lon, boundingbox y display_name."""
        session = self._require_session()
        if not session:
            return
        try:
            qs = parse_qs(urlparse(self.path).query)
            direccion = qs.get("q", [""])[0].strip()

            # 2026-08-14: si vino dirección exacta (?q=) y Nominatim no encuentra,
            # reintentar con solo el CP antes de devolver 404. El operador siempre
            # ve al menos el centroide del CP en el mapa.
            cp_fallback_params = urllib.parse.urlencode({
                "postalcode": cp,
                "country": "Mexico",
                "format": "json",
                "limit": "1",
            })
            if direccion:
                # Geocodificar dirección completa: calle + número + colonia + municipio + estado
                # Nominatim no permite mezclar 'q' con parámetros estructurados (country, etc.)
                # así que metemos "Mexico" en el query string
                params = urllib.parse.urlencode({
                    "q": f"{direccion}, Mexico",
                    "format": "json",
                    "limit": "1",
                })
            else:
                # Sin ?q=: vamos directo por CP-centroid
                params = cp_fallback_params

            def _call_nominatim(params_):
                """Llama Nominatim local; si falla, público. Devuelve (data, source)."""
                local_url = os.environ.get("NOMINATIM_LOCAL_URL", "http://127.0.0.1:8088")
                url = f"{local_url}/search?{params_}"
                req = urllib.request.Request(url, headers={"Accept": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        return json.loads(resp.read().decode()), "local"
                except Exception:
                    public_url = "https://nominatim.openstreetmap.org/search"
                    url = f"{public_url}?{params_}"
                    req = urllib.request.Request(url, headers={
                        "User-Agent": "ArgosOSINT/1.0 (argos-osint.com)",
                        "Accept": "application/json",
                    })
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        return json.loads(resp.read().decode()), "public"

            data, geocode_source = _call_nominatim(params)

            # 2026-08-14: fallback al centroide del CP si la dirección exacta no matchea.
            if not data and direccion:
                data, geocode_source = _call_nominatim(cp_fallback_params)
                if data:
                    geocode_source = f"{geocode_source}_cp_fallback"

            if data:
                r = data[0]
                self._json(200, {
                    "cp": cp,
                    "lat": float(r["lat"]),
                    "lon": float(r["lon"]),
                    "display_name": r.get("display_name", ""),
                    "boundingbox": [float(x) for x in r.get("boundingbox", [])],
                    "query": direccion or f"CP {cp}",
                    "geocode_source": geocode_source,
                })
            else:
                self._json(404, {
                    "error": "Dirección y CP-centroid no encontrados en Nominatim",
                    "cp": cp,
                })
        except Exception as e:
            self._json(500, {"error": f"Error geocodificando: {e}"})

    def _handle_sepomex_search(self):
        session = self._require_session()
        if not session:
            return
        url = urlparse(self.path)
        q = (parse_qs(url.query).get("q", [""])[0] or "").strip().upper()
        limit = min(int(parse_qs(url.query).get("limit", ["50"])[0] or "50"), 200)
        if len(q) < 3:
            self._json(400, {"error": "q debe tener al menos 3 caracteres"})
            return
        con = get_sepomex()
        like = f"%{q}%"
        rows = con.execute(
            "SELECT cp, colonia, tipo, municipio, estado FROM cp "
            "WHERE cp LIKE ? OR UPPER(colonia) LIKE ? OR UPPER(municipio) LIKE ? "
            "ORDER BY cp, colonia LIMIT ?",
            (f"{q[:5]}%", like, like, limit),
        ).fetchall()
        self._json(200, {
            "query": q,
            "results": [dict(r) for r in rows],
        })

    def _handle_auth_register_password(self):
        """POST /api/auth/register/password — Register with email + password."""
        body = self._read_json_body()
        username = (body.get("username") or "").strip().lower()
        password = body.get("password") or ""
        nombre = (body.get("nombre") or "").strip()
        email = (body.get("email") or "").strip().lower()
        if not username or not password or not email:
            self._json(400, {"error": "usuario, correo y contraseña requeridos"})
            return
        if len(password) < 8:
            self._json(400, {"error": "La contraseña debe tener al menos 8 caracteres"})
            return
        if "@" not in email:
            self._json(400, {"error": "Correo inválido"})
            return
        try:
            # Create user via auth module
            import auth as auth_mod
            with auth_mod._db() as conn:
                # Check if username exists
                existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
                if existing:
                    self._json(409, {"error": "El usuario ya existe"})
                    return
                # Check if email exists
                existing_email = conn.execute("SELECT id FROM users WHERE username=?", (email,)).fetchone()
                if existing_email:
                    self._json(409, {"error": "El correo ya está registrado"})
                    return
                # Create user
                password_hash = auth_mod._hash_password(password)
                conn.execute(
                    "INSERT INTO users (username, display_name, password_hash, is_admin, is_active) VALUES (?, ?, ?, 0, 0)",
                    (email, nombre, password_hash)
                )
                user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                # Create approval request
                conn.execute(
                    "INSERT INTO user_approvals (user_id, status) VALUES (?, 'pending')",
                    (user_id,)
                )
                # Add to default tenant
                tenant = conn.execute("SELECT id FROM tenants WHERE slug='plataforma-encuentra'").fetchone()
                if tenant:
                    conn.execute(
                        "INSERT OR IGNORE INTO tenants_users (tenant_id, user_id, rol) VALUES (?, ?, 'member')",
                        (tenant["id"], user_id)
                    )
                conn.commit()
            self._audit(session=None, action="register", endpoint="/api/auth/register/password", method="POST", status_code=200, duration_ms=0, query_summary={"username": email, "nombre": nombre})
            self._json(200, {"ok": True, "message": "Cuenta creada. Pendiente de aprobación administrativa.", "status": "pending"})
        except Exception as e:
            self._json(500, {"error": str(e)})

    def _handle_auth_login_password(self):
        t0 = time.time()
        body = self._read_json_body()
        username = (body.get("username") or "").strip().lower()
        password = body.get("password") or ""
        if not username or not password:
            self._audit(
                session=None, action="login_fail",
                endpoint="/api/auth/login", method="POST", status_code=400,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={"reason": "faltan campos"},
            )
            self._json(400, {"error": "faltan usuario o contraseña"})
            return
        try:
            sess = auth.verify_password(username, password)
            self._audit(
                session=sess, action="login",
                endpoint="/api/auth/login", method="POST", status_code=200,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={"username": username},
            )
            self._auth_json(200, sess, set_cookie=sess["token"])
        except Exception as e:
            self._audit(
                session=None, action="login_fail",
                endpoint="/api/auth/login", method="POST", status_code=401,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={"username_attempt": username, "error": str(e)[:80]},
            )
            self._json(401, {"error": str(e)})

    def _handle_osint(self):
        url = urlparse(self.path)
        if url.path != "/api/osint":
            self._json(404, {"error": "endpoint no existe"})
            return
        # parsear payload
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": f"JSON inválido: {e}"})
            return

        # ejecutar OSINT local (padrón) y fuentes externas vía subprocess
        # 1) Búsqueda local inmediata
        result = {
            "metadata": {"fecha": datetime.datetime.now().isoformat()},
            "sujeto": payload,
            "padron": [],
            "email_lookup": None,
            "brechas_filtradas": [],
            "psbdmp": [],
            "dominio_reputacion": None,
            "github": [],
            "linkedin": [],
            "dialnet": [],
            "google_results": [],
            "sintesis": {},
        }
        # mapeo payload -> columnas
        where_parts, where_params = [], []
        if payload.get("curp"):
            where_parts.append("curp = ?"); where_params.append(payload["curp"].upper())
        if payload.get("nombre"):
            where_parts.append("nombre ILIKE ?"); where_params.append(f"%{payload['nombre'].upper()}%")
        if payload.get("paterno"):
            where_parts.append("paterno ILIKE ?"); where_params.append(f"%{payload['paterno'].upper()}%")
        if payload.get("materno"):
            where_parts.append("materno ILIKE ?"); where_params.append(f"%{payload['materno'].upper()}%")
        if payload.get("fecnac"):
            where_parts.append("fecnac = ?"); where_params.append(payload["fecnac"])
        where = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""
        if where:
            try:
                # sanitizar el where igual que en search
                ok, msg = validate_where(where, where_params)
                if ok:
                    result["padron"] = self.db.search_free(where, where_params, limit=20)
            except Exception as e:
                result["padron_error"] = str(e)

        # 2) Ejecutar el script osint.py para fuentes externas (en background)
        # Crear archivo temporal con los argumentos
        import tempfile, subprocess
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name
        out_path = tempfile.mktemp(suffix=".json")
        # Construir comando
        osint_script = str(ROOT / "osint.py")
        cmd = [
            sys.executable, osint_script,
            "--db", str(self.db_path if hasattr(self, "db_path") else (ROOT / "ine.duckdb")),
            "--json", out_path,
            "--quiet",
        ]
        for k in ("curp", "rfc", "nombre", "paterno", "materno", "fecnac", "email", "telefono"):
            v = (payload.get(k) or "").strip()
            if v:
                cmd += [f"--{k}", v]
        os.unlink(tmp_path)

        # Guardar padrón local ANTES del subprocess (es más rápido y completo)
        padron_local = result["padron"]

        try:
            # Timeout debe quedar por DEBAJO del timeout de origen del túnel
            # Cloudflare (~100s): si el subprocess corre 180s la conexión se
            # cae y el navegador recibe un 502 HTML -> JSON.parse falla en el
            # frontend. Con 45s devolvemos el padrón local + lo que alcanzó a
            # traer osint.py, en lugar de un 502.
            cp = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=45,
                cwd=str(ROOT),
            )
            # leer el JSON de salida
            if os.path.exists(out_path):
                with open(out_path, encoding="utf-8") as f:
                    full = json.load(f)
                # mezclar resultados externos con locales
                for k in ("padron", "email_lookup", "brechas_filtradas",
                          "psbdmp", "dominio_reputacion", "github",
                          "linkedin", "dialnet", "google_results",
                          "sintesis", "metadata", "sujeto"):
                    if k in full:
                        result[k] = full[k]
                # usar padrón local (más rápido) si existe
                if padron_local:
                    result["padron"] = padron_local
            os.unlink(out_path)
        except subprocess.TimeoutExpired:
            result["osint_error"] = "timeout ejecutando osint.py (180s)"
        except Exception as e:
            result["osint_error"] = f"error ejecutando osint.py: {e}"

        # síntesis: si osint.py no la llenó (clave ausente), calcular una básica
        # Si osint.py devuelve sintesis: {} (dict vacío), eso cuenta como "llenado"
        if "sintesis" not in result:
            s = {
                "total_padron": len(result.get("padron") or []),
                "total_brechas": len(result.get("brechas_filtradas") or []),
                "total_pastebin_hits": len(result.get("psbdmp") or []),
                "total_github_perfiles": len(result.get("github") or []),
                "total_linkedin": len(result.get("linkedin") or []),
                "total_dialnet": len(result.get("dialnet") or []),
                "total_google": sum(len(r.get("resultados", []))
                                    for r in (result.get("google_results") or [])),
                "alertas": [],
            }
            if s["total_pastebin_hits"]:
                s["alertas"].append("Email aparece en pastebin leaks (psbdmp)")
            if s["total_brechas"]:
                s["alertas"].append(f"dominio con {s['total_brechas']} filtraciones conocidas")
            result["sintesis"] = s

        self._json(200, result)

    def _get_broker_clients(self):
        """Helper legacy: devuelve clients con keys globales (compatibilidad).

        Preferir `_get_broker_clients_for_user(username)` para soporte
        per-usuario. Esta función se conserva para los pocos call-sites
        que aún no reciben session (ejecutar pruebas, scripts offline).
        """
        from config import config
        if not config._broker_clients:
            try:
                from providers.tlaloc import TlalocClient
                from providers.singula import SingulaClient
                from providers.moffin import MoffinClient
                from providers.apify_osint import ApifyOSINTClient
                from providers.ollama_cloud import OllamaCloudClient
                if config.tlaloc_api_key:
                    config._broker_clients["tlaloc"] = TlalocClient(config.tlaloc_api_key)
                if config.singula_api_key:
                    config._broker_clients["singula"] = SingulaClient(
                        config.singula_api_key, env=config.singula_env
                    )
                if config.moffin_api_key:
                    config._broker_clients["moffin"] = MoffinClient(
                        config.moffin_api_key, base_url=config.moffin_base_url
                    )
                if config.apify_token:
                    config._broker_clients["apify"] = ApifyOSINTClient(config.apify_token)
                if config.ollama_api_key:
                    config._broker_clients["ollama"] = OllamaCloudClient(
                        config.ollama_api_key, model=config.ollama_model
                    )
            except Exception as e:
                print(f"[servir] error inicializando clients: {e}")
        return config._broker_clients

    def _get_broker_clients_for_user(self, username: str) -> dict:
        """Per-usuario: cada usuario tiene su propio cache de clients.

        - Singula/Tlaloc/Apify: usan key per-usuario (fallback global).
        - Moffin/Ollama/CheckID: solo globales (no soportan per-user en MVP).

        Cache anidada por username en config._broker_clients_per_user[username].
        """
        from config import config
        from providers.provider_factory import (
            resolve_api_key, get_singula_client, get_tlaloc_client, get_apify_client,
        )
        if not hasattr(config, "_broker_clients_per_user"):
            config._broker_clients_per_user = {}
        cache = config._broker_clients_per_user.setdefault(username, {})

        # Singula
        if "singula" not in cache:
            sg = get_singula_client(username)
            if sg:
                cache["singula"] = sg
        # Tlaloc
        if "tlaloc" not in cache:
            tl = get_tlaloc_client(username)
            if tl:
                cache["tlaloc"] = tl
        # Apify
        if "apify" not in cache:
            ap = get_apify_client(username)
            if ap:
                cache["apify"] = ap
        # Globales (Moffin, Ollama) — una sola instancia compartida
        # Si ya existen en config._broker_clients, reutilizarlos.
        legacy = self._get_broker_clients()
        for k in ("moffin", "ollama"):
            if k in legacy and k not in cache:
                cache[k] = legacy[k]
        return cache

    def _handle_kyc(self):
        """Endpoint KYC — consulta múltiples proveedores en paralelo."""
        url = urlparse(self.path)
        if url.path != "/api/kyc":
            self._json(404, {"error": "endpoint no existe"})
            return
        # parsear payload
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": f"JSON inválido: {e}"})
            return

        # ejecutar broker
        try:
            from kyc_broker import KYCBroker
            broker = KYCBroker(verbose=True)
            result = broker.full_kyc(
                curp=payload.get("curp"),
                rfc=payload.get("rfc"),
                nombre=payload.get("nombre"),
                paterno=payload.get("paterno"),
                materno=payload.get("materno"),
                fecnac=payload.get("fecnac"),
                email=payload.get("email"),
                telefono=payload.get("telefono"),
            )
            self._json(200, result)
        except Exception as e:
            self._json(500, {"error": f"error en KYC: {e}"})

    def _handle_health_bases(self):
        """GET /api/v1/health/bases — diagnóstico de bases externas attacheadas."""
        con = _init_extended_con()
        bases = []
        for alias, (path, _) in EXTENDED_DBS.items():
            entry = {"alias": alias, "path": path, "exists": os.path.exists(path)}
            if entry["exists"]:
                try:
                    # Tablas que tiene la base externa (cross-database OK para SHOW)
                    tabs = [r[0] for r in con.execute(
                        f"SHOW TABLES FROM {alias}"
                    ).fetchall()]
                    entry["tables"] = tabs
                    # Conteos
                    for t in tabs:
                        try:
                            c = con.execute(f"SELECT COUNT(*) FROM {alias}.main.{t}").fetchone()
                            entry.setdefault("counts", {})[t] = c[0]
                        except Exception:
                            pass
                except Exception as e:
                    entry["error"] = str(e)[:200]
            bases.append(entry)
        # Vistas api disponibles
        vistas = [r[0] for r in con.execute(
            "SELECT view_name FROM duckdb_views() WHERE schema_name='api'"
        ).fetchall()]
        self._json(200, {
            "ok": True,
            "extended_dbs": bases,
            "api_vistas": vistas,
        })

    def _handle_persona_rfc(self, rfc: str, todo: bool = False):
        """GET /api/v1/persona/rfc/<rfc>[/todo]

        Busca el RFC normalizado en las bases externas (att, empleadores)
        y devuelve la información disponible. Si `todo=1`, incluye el agregado
        de fuentes y, si hay coincidencia en el padrón por nombre, lo intenta
        (curp-rfc no se puede unir directamente sin tabla puente).
        """
        con = _init_extended_con()
        rfc = rfc.strip().upper()

        # 1) att — datos de la persona (dirección, teléfonos, nombre)
        att_rows = []
        try:
            att_rows = con.execute("""
                SELECT rfc, nombre_completo, nombres, apellido_paterno, apellido_materno,
                       telefono_fijo, celular, direccion, num_interior, num_exterior,
                       colonia, municipio, estado, estado_origen, rfc_kind
                FROM api.att_persona WHERE rfc = ?
            """, [rfc]).fetchall()
            att_cols = ["rfc","nombre_completo","nombres","apellido_paterno","apellido_materno",
                        "telefono_fijo","celular","direccion","num_interior","num_exterior",
                        "colonia","municipio","estado","estado_origen","rfc_kind"]
        except duckdb.Error as e:
            att_cols = []
            att_rows = []
            att_err = str(e)[:200]
        else:
            att_err = None

        # 2) empleadores — si la persona RFC es dueña de empresa (PF13) o es la empresa misma (PM12)
        emp_rows = []
        try:
            emp_rows = con.execute("""
                SELECT rfc, razon_social, nombre_comercial, num_empleados, descripcion,
                       correo, web, contacto_cargo, contacto_nombre, contacto_paterno,
                       contacto_materno, contacto_telefono, contacto_correo, contacto_extension,
                       dom_calle, dom_ext, dom_int, dom_colonia, dom_municipio, dom_entidad,
                       dom_cp, rfc_kind
                FROM api.empleadores WHERE rfc = ?
            """, [rfc]).fetchall()
            emp_cols = ["rfc","razon_social","nombre_comercial","num_empleados","descripcion",
                        "correo","web","contacto_cargo","contacto_nombre","contacto_paterno",
                        "contacto_materno","contacto_telefono","contacto_correo","contacto_extension",
                        "dom_calle","dom_ext","dom_int","dom_colonia","dom_municipio","dom_entidad",
                        "dom_cp","rfc_kind"]
        except duckdb.Error as e:
            emp_cols = []
            emp_rows = []
            emp_err = str(e)[:200]
        else:
            emp_err = None

        # 2b) telcel — 2026-08-06: bug fix. Antes solo se devolvía el conteo en
        # `fuentes` pero los rows nunca llegaban al response, por lo que el
        # usuario veía "3 telcel" en el conteo y 0 rows en telcel, asumiendo
        # que el cruce estaba roto.
        telcel_rows = []
        try:
            telcel_rows = con.execute("""
                SELECT cuenta, telefono, plan_actual, marca, modelo,
                       estado_linea, titular_nombre1, titular_nombre2,
                       titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                       fecha_activacion, fecha_cancelacion,
                       esn, imei, iccid, archivo_origen, rfc_kind
                FROM api.telcel_lineas_full
                WHERE rfc = ?
                ORDER BY fecha_activacion DESC NULLS LAST, cuenta
                LIMIT 50
            """, [rfc]).fetchall()
            telcel_cols = ["cuenta","telefono","plan_actual","marca","modelo",
                           "estado_linea","titular_nombre1","titular_nombre2",
                           "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                           "fecha_activacion","fecha_cancelacion",
                           "esn","imei","iccid","archivo_origen","rfc_kind"]
        except duckdb.Error as e:
            telcel_cols = []
            telcel_rows = []
            telcel_err = str(e)[:200]
        else:
            telcel_err = None

        # 2026-08-22: telcel_2 — base adicional (44.6M filas). Solo se
        # consulta si telcel v1 no devolvió nada (deduplicación).
        telcel_2_rows = []
        telcel_2_cols = []
        telcel_2_err = None
        if not telcel_rows:
            try:
                telcel_2_rows = con.execute("""
                    SELECT cuenta, telefono, plan_actual, marca, modelo,
                           titular_nombre1, titular_nombre2,
                           titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                           fecha_activacion, imei, iccid, archivo_origen, rfc_kind
                    FROM api.telcel_2_lineas_full
                    WHERE rfc = ?
                    LIMIT 50
                """, [rfc]).fetchall()
                telcel_2_cols = ["cuenta","telefono","plan_actual","marca","modelo",
                                 "titular_nombre1","titular_nombre2",
                                 "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                                 "fecha_activacion","imei","iccid","archivo_origen","rfc_kind"]
            except duckdb.Error as e:
                telcel_2_cols = []
                telcel_2_rows = []
                telcel_2_err = str(e)[:200]

        # 2c) repuve — vehículos a nombre del RFC
        repuve_rows = []
        try:
            repuve_rows = con.execute("""
                SELECT rfc, placa, no_serie, marca, modelo, color, uso,
                       propietario, direccion_propietario, telefono_propietario, rfc_kind
                FROM api.repuve_de_persona WHERE rfc = ?
                LIMIT 50
            """, [rfc]).fetchall()
            repuve_cols = ["rfc","placa","no_serie","marca","modelo","color","uso",
                           "propietario","direccion_propietario","telefono_propietario","rfc_kind"]
        except duckdb.Error as e:
            repuve_cols = []
            repuve_rows = []
            repuve_err = str(e)[:200]
        else:
            repuve_err = None

        # 2d) imss_segmentacion — si el RFC está en imss_s, devolver los rows
        imss_s_rows = []
        try:
            imss_s_rows = con.execute("""
                SELECT curp, rfc, nss, nombre, apellido_paterno, apellido_materno,
                       unidad_medica, modalidad, fecha_de_nacimiento,
                       segmentacion_cancer_de_mama, segmentacion_cancer_de_prostata,
                       segmentacion_diabetes_mellitus, segmento_hipertension,
                       desc_enfermedad_cap, desc_enfermedad_hipertension, rfc_kind
                FROM api.imss_salud_full
                WHERE rfc = ?
                LIMIT 50
            """, [rfc]).fetchall()
            imss_s_cols = ["curp","rfc","nss","nombre","apellido_paterno","apellido_materno",
                           "unidad_medica","modalidad","fecha_de_nacimiento",
                           "segmentacion_cancer_de_mama","segmentacion_cancer_de_prostata",
                           "segmentacion_diabetes_mellitus","segmento_hipertension",
                           "desc_enfermedad_cap","desc_enfermedad_hipertension","rfc_kind"]
        except duckdb.Error as e:
            imss_s_cols = []
            imss_s_rows = []
            imss_s_err = str(e)[:200]
        else:
            imss_s_err = None

        # 2026-08-22: bancarias_nuevas — lookup en las 15 bases nuevas
        # (bancarias + telcel adicionales) via view consolidada
        # api.bancarias_todas. Mismo patrón que /api/v1/sujeto/enriquecido.
        bancarias_rows = []
        bancarias_cols = []
        bancarias_err = None
        try:
            _has_banc = con.execute("""
                SELECT COUNT(*) FROM duckdb_views()
                WHERE schema_name='api' AND view_name='bancarias_todas'
            """).fetchone()[0] > 0
            if _has_banc:
                bancarias_rows = con.execute("""
                    SELECT rfc, cuenta, telefono, marca, modelo, asesor,
                           titular_nombre1, titular_nombre2, rfc_original,
                           titular_domicilio, titular_colonia, titular_ciudad,
                           titular_estado, titular_cp, imei, iccid, archivo_origen
                    FROM api.bancarias_todas
                    WHERE rfc = ?
                    LIMIT 50
                """, [rfc]).fetchall()
                bancarias_cols = ["rfc","cuenta","telefono","marca","modelo","asesor",
                                   "titular_nombre1","titular_nombre2","rfc_original",
                                   "titular_domicilio","titular_colonia","titular_ciudad",
                                   "titular_estado","titular_cp","imei","iccid","archivo_origen"]
        except duckdb.Error as e:
            bancarias_cols = []
            bancarias_rows = []
            bancarias_err = str(e)[:200]

        response = {
            "rfc": rfc,
            "found": bool(att_rows or emp_rows or telcel_rows or telcel_2_rows
                          or repuve_rows or imss_s_rows or bancarias_rows),
            "att": {
                "rows": [dict(zip(att_cols, r)) for r in att_rows] if att_rows else [],
                "count": len(att_rows),
                "error": att_err,
            },
            "empleadores": {
                "rows": [dict(zip(emp_cols, r)) for r in emp_rows] if emp_rows else [],
                "count": len(emp_rows),
                "error": emp_err,
            },
            "telcel": {
                "rows": [dict(zip(telcel_cols, r)) for r in telcel_rows] if telcel_rows else [],
                "count": len(telcel_rows),
                "error": telcel_err,
            },
            # 2026-08-22: telcel_2 (44.6M filas adicionales). Solo poblado
            # si telcel v1 no devolvió nada (sin duplicación).
            "telcel_2": {
                "rows": [dict(zip(telcel_2_cols, r)) for r in telcel_2_rows] if telcel_2_rows else [],
                "count": len(telcel_2_rows),
                "error": telcel_2_err,
            },
            "repuve": {
                "rows": [dict(zip(repuve_cols, r)) for r in repuve_rows] if repuve_rows else [],
                "count": len(repuve_rows),
                "error": repuve_err,
            },
            "imss_salud": {
                "rows": [dict(zip(imss_s_cols, r)) for r in imss_s_rows] if imss_s_rows else [],
                "count": len(imss_s_rows),
                "error": imss_s_err,
            },
            # 2026-08-22: consolidado de las 15 bases nuevas (bancarias +
            # telcel adicionales) via view api.bancarias_todas.
            "bancarias_nuevas": {
                "rows": [dict(zip(bancarias_cols, r)) for r in bancarias_rows] if bancarias_rows else [],
                "count": len(bancarias_rows),
                "error": bancarias_err,
            },
        }

        if todo:
            # 3) Agregado de fuentes: ¿en qué bases aparece este RFC y cuántas veces?
            fuentes = []
            try:
                fuentes = con.execute("""
                    SELECT fuente, n FROM api.fuentes_por_rfc WHERE rfc = ?
                """, [rfc]).fetchall()
            except duckdb.Error:
                pass
            response["fuentes"] = [{"fuente": f, "registros": n} for f, n in fuentes]
            # 4) Total histórico
            total = sum(n for _, n in fuentes)
            response["total_registros_externos"] = total

        # Auditoría
        try:
            self._audit(
                session=session, action="view_rfc_enriquecido",
                endpoint=f"/api/v1/persona/rfc/{rfc}" + ("/todo" if todo else ""),
                method="GET", status_code=200,
                query_summary={"rfc_prefix": rfc[:4]},
                results_count=len(att_rows) + len(emp_rows) + len(telcel_rows) + len(repuve_rows) + len(imss_s_rows),
            )
        except Exception:
            pass  # no fallar el endpoint si la auditoría tiene problemas

        self._json(200, response)

    def _handle_persona_curp(self, curp: str, todo: bool = False):
        """GET /api/v1/persona/curp/<curp>[/todo]

        Búsqueda por CURP en las 6 bases externas attacheadas (2026-08-05):

        1. **xwalk curp→rfc** vía `b_imss_s.main.imss_personas`: la única base
           con ambas columnas (curp_clean + rfc_clean) en 23.8M filas. Lookup
           directo con zone-map (sub-segundo).
        2. **CURP-keyed**: `api.imss_asegurado` (patrones + sueldo + cp5) +
           `api.imss_salud` (segmentación diabetes/hipertensión/cáncer).
        3. **RFC-keyed via xwalk**: `api.att_persona` + `api.empleadores` +
           `api.repuve_de_persona` + `api.telcel_lineas`. Una sola query por
           base usando `WHERE rfc IN (...)` para todos los RFCs del xwalk.

        Si `todo=1`, incluye `api.fuentes_por_rfc` agregado y un KPI resumen
        (total_registros_externos, vehiculos_count, lineas_count, etc.).

        2026-08-20: si `?checkid=true` (default) y hay créditos disponibles,
        agrega bloque `checkid` con RFC real / NSS / régimen / lista 69B,
        incluso cuando las bases internas no encontraron al sujeto.
        """
        # 2026-08-20: leer ?checkid= de query string; default True.
        import urllib.parse as _up2
        _qs = _up2.parse_qs(_up2.urlparse(self.path).query)
        with_checkid_flag = _qs.get("checkid", ["true"])[0].lower() in ("1", "true", "yes", "on")
        con = _init_extended_con()
        curp = curp.strip().upper()

        # 1) xwalk curp→rfc (lookup directo, no materializa DISTINCT global).
        #    Devuelve RFCs PF13/PF10/PM12/PM10 (claves que aparecen en bases RFC-keyed).
        rfcs = []
        try:
            # 2026-08-31: LIMIT 5 al xwalk. Para KYC forense típicamente un CURP
            # tiene 1-3 RFCs (PF13 real + 1-2 homoclaves históricas). Cortar a 5
            # evita GROUP BY sobre 952k filas en b_imss_s para un solo CURP que
            # aparece en muchos registros de segmentación. Si un sujeto tiene >5
            # RFCs históricos, los primeros 5 son suficientes para investigación.
            rfcs = [r[0] for r in con.execute("""
                SELECT rfc_clean FROM b_imss_s.main.imss_personas
                WHERE curp_clean = ? AND rfc_clean IS NOT NULL
                  AND rfc_kind IN ('PF13','PM12','PF10','PM10')
                GROUP BY rfc_clean LIMIT 5
            """, [curp]).fetchall()]
            xwalk_err = None
        except duckdb.Error as e:
            xwalk_err = str(e)[:200]

        # 2) imss_asegurado (CURP-keyed) — patrones + sueldo
        imss_a_rows = []
        imss_a_err = None
        try:
            imss_a_rows = con.execute("""
                SELECT curp, nss, nss_raw, curp_raw, registro_patron, nombre_patron,
                       empresa_nombre, empresa_domicilio, empresa_ciudad_estado,
                       empresa_cp_raw, empresa_cp, empresa_giro, sueldo,
                       curp_len, curp_kind
                FROM api.imss_asegurado_full WHERE curp = ?
            """, [curp]).fetchall()
        except duckdb.Error as e:
            imss_a_err = str(e)[:200]
        imss_a_cols = ["curp","nss","nss_raw","curp_raw","registro_patron","nombre_patron",
                       "empresa_nombre","empresa_domicilio","empresa_ciudad_estado",
                       "empresa_cp_raw","empresa_cp","empresa_giro","sueldo",
                       "curp_len","curp_kind"]

        # 3) imss_salud (CURP-keyed) — segmentación salud FULL.
        # 2026-08-05: ampliado a _full (61 cols vs 17 de la legacy).
        imss_s_rows = []
        imss_s_err = None
        try:
            imss_s_rows = con.execute("""
                SELECT curp, rfc, nss, curp_raw, nss_raw, rfc_raw,
                       id_persona, id_calidad, id_segmento, id_segmento_cama,
                       id_segmento_cap, id_segmento_ht, id_tipo_derechohabiente,
                       cve_delegacion, cve_modalidad, cve_nivel_atencion, cve_region,
                       cve_unidadmedica,
                       region, col_origen, porcentaje, porcentaje_ooad,
                       porcentaje_unidad_medica, agregado_medico,
                       personas, personas_2,
                       prioridad, prioridad_cama, prioridad_cap, prioridad_ht,
                       unidad_medica, ooad, modalidad, tipo_de_derechohabiente,
                       desc_nivel_atencion, convenio, correo_electronico,
                       ref_celular, telefono,
                       nombre, apellido_paterno, apellido_materno,
                       rango_de_edad, edad, genero,
                       fecha_de_nacimiento, fecha_segmentacion,
                       segmentacion_cancer_de_mama, segmentacion_cancer_de_prostata,
                       segmentacion_diabetes_mellitus, segmento_hipertension,
                       desc_enfermedad_cama, desc_enfermedad_cap,
                       desc_enfermedad_diabetes, desc_enfermedad_hipertension,
                       registro_patronal, razon_social,
                       curp_len, curp_kind, rfc_kind
                FROM api.imss_salud_full WHERE curp = ?
            """, [curp]).fetchall()
        except duckdb.Error as e:
            imss_s_err = str(e)[:200]
        imss_s_cols = [
            "curp","rfc","nss","curp_raw","nss_raw","rfc_raw",
            "id_persona","id_calidad","id_segmento","id_segmento_cama",
            "id_segmento_cap","id_segmento_ht","id_tipo_derechohabiente",
            "cve_delegacion","cve_modalidad","cve_nivel_atencion","cve_region",
            "cve_unidadmedica","region","col_origen","porcentaje",
            "porcentaje_ooad","porcentaje_unidad_medica","agregado_medico",
            "personas","personas_2","prioridad","prioridad_cama","prioridad_cap",
            "prioridad_ht","unidad_medica","ooad","modalidad",
            "tipo_de_derechohabiente","desc_nivel_atencion","convenio",
            "correo_electronico","ref_celular","telefono","nombre",
            "apellido_paterno","apellido_materno","rango_de_edad","edad",
            "genero","fecha_de_nacimiento","fecha_segmentacion",
            "segmentacion_cancer_de_mama","segmentacion_cancer_de_prostata",
            "segmentacion_diabetes_mellitus","segmento_hipertension",
            "desc_enfermedad_cama","desc_enfermedad_cap",
            "desc_enfermedad_diabetes","desc_enfermedad_hipertension",
            "registro_patronal","razon_social","curp_len","curp_kind",
            "rfc_kind",
        ]   # 59 cols; el count exacto se valida contra DESCRIBE al primer hit

        # 4) Bases RFC-keyed via WHERE rfc IN (...) — sólo si tenemos al menos 1 RFC
        att_rows, emp_rows, repuve_rows, telcel_rows = [], [], [], []
        att_err = emp_err = repuve_err = telcel_err = None
        if rfcs:
            ph = ",".join(["?"] * len(rfcs))
            params = rfcs

            # att
            try:
                att_rows = con.execute(f"""
                    SELECT rfc, nombre_completo, nombres, apellido_paterno, apellido_materno,
                           telefono_fijo, celular, direccion, num_interior, num_exterior,
                           colonia, municipio, estado, estado_origen, rfc_kind
                    FROM api.att_persona WHERE rfc IN ({ph})
                """, params).fetchall()
            except duckdb.Error as e:
                att_err = str(e)[:200]
            att_cols = ["rfc","nombre_completo","nombres","apellido_paterno","apellido_materno",
                        "telefono_fijo","celular","direccion","num_interior","num_exterior",
                        "colonia","municipio","estado","estado_origen","rfc_kind"]

            # empleadores
            try:
                emp_rows = con.execute(f"""
                    SELECT rfc, razon_social, nombre_comercial, num_empleados,
                           dom_calle, dom_ext, dom_int, dom_colonia, dom_municipio,
                           dom_entidad, dom_cp, rfc_kind
                    FROM api.empleadores WHERE rfc IN ({ph})
                """, params).fetchall()
            except duckdb.Error as e:
                emp_err = str(e)[:200]
            emp_cols = ["rfc","razon_social","nombre_comercial","num_empleados",
                        "dom_calle","dom_ext","dom_int","dom_colonia","dom_municipio",
                        "dom_entidad","dom_cp","rfc_kind"]

            # repuve
            try:
                repuve_rows = con.execute(f"""
                    SELECT rfc, placa, no_serie, marca, modelo, color, uso,
                           propietario, direccion_propietario, telefono_propietario, rfc_kind
                    FROM api.repuve_de_persona WHERE rfc IN ({ph})
                """, params).fetchall()
            except duckdb.Error as e:
                repuve_err = str(e)[:200]
            repuve_cols = ["rfc","placa","no_serie","marca","modelo","color","uso",
                           "propietario","direccion_propietario","telefono_propietario","rfc_kind"]

            # telcel
            try:
                telcel_rows = con.execute(f"""
                    SELECT rfc, telefono, plan, marca, modelo, esn, imei, iccid,
                           estado_linea, estado_cuenta, fecha_activacion,
                           fecha_cancelacion, titular_nombre1, titular_nombre2, rfc_kind
                    FROM api.telcel_lineas WHERE rfc IN ({ph})
                """, params).fetchall()
            except duckdb.Error as e:
                telcel_err = str(e)[:200]
            telcel_cols = ["rfc","telefono","plan","marca","modelo","esn","imei","iccid",
                           "estado_linea","estado_cuenta","fecha_activacion",
                           "fecha_cancelacion","titular_nombre1","titular_nombre2","rfc_kind"]
        else:
            att_cols = emp_cols = repuve_cols = telcel_cols = []

        response = {
            "curp": curp,
            "xwalk": {
                "rfcs": rfcs,
                "count": len(rfcs),
                "error": xwalk_err,
            },
            "imss_asegurado": {
                "rows": [dict(zip(imss_a_cols, r)) for r in imss_a_rows] if imss_a_rows else [],
                "count": len(imss_a_rows),
                "error": imss_a_err,
            },
            "imss_salud": {
                "rows": [dict(zip(imss_s_cols, r)) for r in imss_s_rows] if imss_s_rows else [],
                "count": len(imss_s_rows),
                "error": imss_s_err,
            },
            "att": {
                "rows": [dict(zip(att_cols, r)) for r in att_rows] if att_rows else [],
                "count": len(att_rows),
                "error": att_err,
            },
            "empleadores": {
                "rows": [dict(zip(emp_cols, r)) for r in emp_rows] if emp_rows else [],
                "count": len(emp_rows),
                "error": emp_err,
            },
            "repuve": {
                "rows": [dict(zip(repuve_cols, r)) for r in repuve_rows] if repuve_rows else [],
                "count": len(repuve_rows),
                "error": repuve_err,
            },
            "telcel": {
                "rows": [dict(zip(telcel_cols, r)) for r in telcel_rows] if telcel_rows else [],
                "count": len(telcel_rows),
                "error": telcel_err,
            },
            # 2026-08-22: telcel_2 — base adicional (44.6M filas). Lookup
            # por RFC del xwalk. Solo si telcel v1 no devolvió nada.
            "telcel_2": {
                "rows": [],
                "count": 0,
                "error": None,
            },
            "found": bool(
                len(rfcs) or imss_a_rows or imss_s_rows
                or att_rows or emp_rows or repuve_rows or telcel_rows
            ),
        }

        # 2026-08-22: telcel_2 lookup RFC-based (después de telcel v1).
        # Solo si telcel v1 no devolvió nada (evita duplicación cuando
        # el mismo RFC existe en ambas fuentes). Verifico que la vista
        # api.telcel_2_lineas_full exista (= b_telcel_2 attacheada).
        if rfcs and not telcel_rows:
            _has_t2 = con.execute("""
                SELECT COUNT(*) FROM duckdb_views()
                WHERE schema_name='api' AND view_name='telcel_2_lineas_full'
            """).fetchone()[0] > 0
            if _has_t2:
                try:
                    telcel_2_rows = con.execute(f"""
                        SELECT cuenta, telefono, plan_actual, marca, modelo,
                               estado_linea, titular_nombre1, titular_nombre2,
                               titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                               fecha_activacion,
                               esn, imei, iccid, archivo_origen, rfc_kind
                        FROM api.telcel_2_lineas_full
                        WHERE rfc IN ({ph})
                        LIMIT 50
                    """, params).fetchall()
                    telcel_2_cols = ["cuenta","telefono","plan_actual","marca","modelo",
                                     "estado_linea","titular_nombre1","titular_nombre2",
                                     "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                                     "fecha_activacion",
                                     "esn","imei","iccid","archivo_origen","rfc_kind"]
                    response["telcel_2"]["rows"] = [dict(zip(telcel_2_cols, r)) for r in telcel_2_rows]
                    response["telcel_2"]["count"] = len(telcel_2_rows)
                    if telcel_2_rows:
                        response["found"] = True
                except duckdb.Error as e:
                    response["telcel_2"]["error"] = str(e)[:200]

        # 2026-08-20: fallback a CheckID. Si las bases internas no encontraron
        # nada (found=False) y hay créditos, consultar CheckID para no perder
        # al sujeto. Si found=True pero los datos están incompletos, también
        # consultar — CheckID trae RFC real, NSS, régimen fiscal y lista 69B
        # que no existen en las otras bases.
        if with_checkid_flag and _checkid_creditos_disponibles():
            ck = _checkid_lookup(curp)
            if ck is not None:
                response["checkid"] = ck
            else:
                response["checkid_skipped"] = "sin créditos o error en CheckID"
        elif with_checkid_flag:
            response["checkid_skipped"] = "sin créditos CheckID (umbral mínimo)"

        if todo:
            # KPI agregados (sumas a través de las 6 bases)
            vehiculos = repuve_rows  # ya filtrado por curp
            lineas = telcel_rows
            patrones = imss_a_rows
            response["kpi"] = {
                "rfcs_encontrados": len(rfcs),
                "patrones_imss": len(patrones),
                "vehiculos_repuve": len(vehiculos),
                "lineas_telcel": len(lineas),
                "empleadores": len(emp_rows),
                "registros_att": len(att_rows),
                "segmentaciones_salud": len(imss_s_rows),
                "total_registros_externos": (
                    len(imss_a_rows) + len(imss_s_rows)
                    + len(att_rows) + len(emp_rows)
                    + len(repuve_rows) + len(telcel_rows)
                ),
            }

        # Auditoría
        try:
            self._audit(
                session=session, action="view_curp_enriquecido",
                endpoint=f"/api/v1/persona/curp/{curp}" + ("/todo" if todo else ""),
                method="GET", status_code=200,
                query_summary={"curp_prefix": curp[:8], "rfcs_count": len(rfcs)},
                results_count=response["kpi"]["total_registros_externos"] if todo else (
                    len(imss_a_rows) + len(imss_s_rows) + len(att_rows) + len(emp_rows)
                    + len(repuve_rows) + len(telcel_rows)
                ),
            )
        except Exception:
            pass

        self._json(200, response)

    # Cap de líneas devueltas por RFC/CURP en el endpoint /lineas.
    # BBVA Bancomer (BBA830831LJ2) tiene 89,532 líneas telcel — devolverlas
    # todas sería ~30MB de JSON. El cap protege el cliente sin perder
    # utilidad (las primeras N ordenadas por fecha_activacion cubren casos
    # típicos). Si se necesitan más, llamar con `?cap=` o usar /todo.
    LINEAS_DEFAULT_CAP = 5000
    LINEAS_MAX_CAP = 50000

    def _handle_persona_lineas(self, kind: str, key: str, todo: bool = False):
        """GET /api/v1/persona/lineas/{rfc,curp}/<key>[/todo]

        Lista TODAS las líneas telcel (full-detail, 45 columnas)
        y registros att (full-detail, 18 columnas) asociados al
        RFC o CURP del sujeto.

        Args:
            kind: 'rfc' o 'curp'.
            key: el identificador (10-18 chars, ya normalizado a MAYÚSCULAS).
            todo: si True incluye resumen estadístico por plan/estado.

        Cap por respuesta: 5,000 líneas telcel por defecto (BBVA Bancomer
        tiene 89k, no las queremos todas en una sola respuesta). Para
        forzar el total, pasar `?cap=50000` como query string. El cap
        afecta sólo a telcel — att es típicamente <10 rows.

        Si kind='curp', primero resuelve el xwalk via b_imss_s para
        obtener RFCs (mismo patrón que /api/v1/persona/curp/<curp>).
        """
        from urllib.parse import urlparse, parse_qs
        url = urlparse(self.path)
        params = parse_qs(url.query)
        try:
            cap = int(params.get("cap", [str(self.LINEAS_DEFAULT_CAP)])[0])
        except (TypeError, ValueError):
            cap = self.LINEAS_DEFAULT_CAP
        cap = max(1, min(cap, self.LINEAS_MAX_CAP))

        con = _init_extended_con()

        # Si el lookup es por CURP, primero resolver RFCs via xwalk
        rfcs = []
        curp_query = None
        xwalk_err = None
        if kind == "curp":
            curp_query = key
            try:
                # 2026-08-31: LIMIT 5 (mismo rationale que _handle_persona_curp).
                # GROUP BY en lugar de DISTINCT (más eficiente en DuckDB).
                rfcs = [r[0] for r in con.execute("""
                    SELECT rfc_clean FROM b_imss_s.main.imss_personas
                    WHERE curp_clean = ? AND rfc_clean IS NOT NULL
                      AND rfc_kind IN ('PF13','PM12','PF10','PM10')
                    GROUP BY rfc_clean LIMIT 5
                """, [curp_query]).fetchall()]
            except duckdb.Error as e:
                xwalk_err = str(e)[:200]
        else:
            rfcs = [key]

        telcel_rows = []
        telcel_total = 0
        att_rows = []
        att_total = 0
        telcel_err = att_err = None

        if rfcs:
            ph = ",".join(["?"] * len(rfcs))

            # TELCEL full-detail (45 cols) — aplicar cap
            try:
                # Si el cap es >= al total, no LIMIT (cuesta más proyectar 45 cols).
                # Primero contar total exacto, luego aplicar LIMIT si necesario.
                telcel_total = con.execute(
                    f"SELECT COUNT(*) FROM api.telcel_lineas_full WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                if telcel_total <= cap:
                    telcel_rows = con.execute(f"""
                        SELECT
                            cuenta, telefono, plan_actual, plan_origen, marca, modelo,
                            estado_linea, estado_cuenta, estado_cobranza, clase_credito,
                            tipo, ciclo, motivo,
                            fecha_activacion, fecha_cancelacion, fecha_termino,
                            fecha_celular, fecha_plan, fecha_equipo,
                            titular_nombre1, titular_nombre2, titular_domicilio,
                            titular_numero, titular_interior, titular_colonia,
                            titular_ciudad, titular_estado, titular_cp,
                            titular_tel_contacto,
                            esn, imei, iccid, asesor, adendum, plazo,
                            datos_origen, datos_actuales, gsm_indicador,
                            tipo_rfc, tipo_pago, tc, contacto1, contacto2,
                            renaut, archivo_origen, rfc_kind
                        FROM api.telcel_lineas_full
                        WHERE rfc IN ({ph})
                        ORDER BY fecha_activacion DESC NULLS LAST
                    """, rfcs).fetchall()
                else:
                    telcel_rows = con.execute(f"""
                        SELECT
                            cuenta, telefono, plan_actual, plan_origen, marca, modelo,
                            estado_linea, estado_cuenta, estado_cobranza, clase_credito,
                            tipo, ciclo, motivo,
                            fecha_activacion, fecha_cancelacion, fecha_termino,
                            fecha_celular, fecha_plan, fecha_equipo,
                            titular_nombre1, titular_nombre2, titular_domicilio,
                            titular_numero, titular_interior, titular_colonia,
                            titular_ciudad, titular_estado, titular_cp,
                            titular_tel_contacto,
                            esn, imei, iccid, asesor, adendum, plazo,
                            datos_origen, datos_actuales, gsm_indicador,
                            tipo_rfc, tipo_pago, tc, contacto1, contacto2,
                            renaut, archivo_origen, rfc_kind
                        FROM api.telcel_lineas_full
                        WHERE rfc IN ({ph})
                        ORDER BY fecha_activacion DESC NULLS LAST
                        LIMIT ?
                    """, rfcs + [cap]).fetchall()
            except duckdb.Error as e:
                telcel_err = str(e)[:200]

            # ATT full-detail (18 cols)
            try:
                att_total = con.execute(
                    f"SELECT COUNT(*) FROM api.att_persona_full WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                att_rows = con.execute(f"""
                    SELECT
                        rfc, nombres, apellido_paterno, apellido_materno,
                        telefono_fijo, celular, direccion, num_interior, num_exterior,
                        colonia, municipio, estado, estado_origen,
                        rfc_original, rfc_len, archivo_origen, rfc_kind
                    FROM api.att_persona_full
                    WHERE rfc IN ({ph})
                """, rfcs).fetchall()
            except duckdb.Error as e:
                att_err = str(e)[:200]

        telcel_cols = [
            "cuenta","telefono","plan_actual","plan_origen","marca","modelo",
            "estado_linea","estado_cuenta","estado_cobranza","clase_credito",
            "tipo","ciclo","motivo",
            "fecha_activacion","fecha_cancelacion","fecha_termino",
            "fecha_celular","fecha_plan","fecha_equipo",
            "titular_nombre1","titular_nombre2","titular_domicilio",
            "titular_numero","titular_interior","titular_colonia",
            "titular_ciudad","titular_estado","titular_cp",
            "titular_tel_contacto",
            "esn","imei","iccid","asesor","adendum","plazo",
            "datos_origen","datos_actuales","gsm_indicador",
            "tipo_rfc","tipo_pago","tc","contacto1","contacto2",
            "renaut","archivo_origen","rfc_kind",
        ]
        att_cols = [
            "rfc","nombres","apellido_paterno","apellido_materno",
            "telefono_fijo","celular","direccion","num_interior","num_exterior",
            "colonia","municipio","estado","estado_origen",
            "rfc_original","rfc_len","archivo_origen","rfc_kind",
        ]

        response = {
            "kind": kind,
            "key": key,
            "rfcs": rfcs,
            "cap": cap,
            "truncated_telcel": bool(telcel_total > cap),
            "telcel": {
                "rows": [dict(zip(telcel_cols, r)) for r in telcel_rows],
                "count": len(telcel_rows),
                "total": telcel_total,
                "error": telcel_err,
            },
            "att": {
                "rows": [dict(zip(att_cols, r)) for r in att_rows],
                "count": len(att_rows),
                "total": att_total,
                "error": att_err,
            },
            "found": bool(telcel_rows or att_rows),
        }

        if curp_query:
            response["curp"] = curp_query
            response["xwalk_error"] = xwalk_err

        if todo and telcel_rows:
            # Resumen por plan + estado_linea + marca
            from collections import Counter
            planes = Counter(r[telcel_cols.index("plan_actual")] or "(vacío)" for r in telcel_rows)
            estados = Counter(r[telcel_cols.index("estado_linea")] or "(vacío)" for r in telcel_rows)
            marcas = Counter(f"{(r[telcel_cols.index('marca')] or '?').strip()}/{(r[telcel_cols.index('modelo')] or '?').strip()}"
                              for r in telcel_rows)
            response["resumen"] = {
                "planes": dict(planes.most_common(20)),
                "estados_linea": dict(estados.most_common()),
                "top_marca_modelo": dict(marcas.most_common(10)),
            }

        # Auditoría
        try:
            self._audit(
                session=session, action="view_lineas_enriquecido",
                endpoint=f"/api/v1/persona/lineas/{kind}/{key}" + ("/todo" if todo else ""),
                method="GET", status_code=200,
                query_summary={"key_kind": kind, "key_prefix": key[:6], "cap": cap,
                               "rfcs_count": len(rfcs)},
                results_count=len(telcel_rows) + len(att_rows),
            )
        except Exception:
            pass

        self._json(200, response)

    def _load_singula_enrichment(self, curp: str) -> dict:
        """Carga el enrichment completo + validaciones cacheadas del store
        local Singula (singula_cache.db) y lo devuelve en el formato que
        espera report_generator.generate_subject_html.

        Returns: dict con keys {checkid, tlaloc_curp, tlaloc_rfc, singula, ...}
        """
        out = {}
        try:
            from providers import singula_store
            cached = singula_store.get_all_for_curp(curp)
            if not cached:
                return out

            customer_id = cached.get("customer_id")
            enrichment = cached.get("enrichment") or {}
            validations = cached.get("validations_cache") or {}

            # checkid (mapeado desde enrichment.checkid)
            if "checkid" in enrichment:
                ck = enrichment["checkid"]
                out["checkid"] = {
                    "exitoso": True,
                    "rfc": ck.get("rfc"),
                    "razon_social": ck.get("razon_social"),
                    "nss": ck.get("nss"),
                    "codigo_postal": {"codigoPostal": ck.get("codigo_postal")} if ck.get("codigo_postal") else None,
                    "regimen_fiscal": {"regimenesFiscales": [ck.get("regimen_fiscal")]} if ck.get("regimen_fiscal") else None,
                    "estado_69_69b": ck.get("estado_69_69b"),
                    "email": ck.get("email_contacto"),
                }

            # tlaloc_curp / tlaloc_rfc (mapeado desde enrichment.tlaloc)
            if "tlaloc" in enrichment:
                tl = enrichment["tlaloc"]
                if "curp_renapo" in tl:
                    out["tlaloc_curp"] = {
                        "valid": tl["curp_renapo"].get("valid"),
                        "status": tl["curp_renapo"].get("status"),
                        "nombres": tl["curp_renapo"].get("nombres"),
                        "primerApellido": tl["curp_renapo"].get("apellido_paterno"),
                        "segundoApellido": tl["curp_renapo"].get("apellido_materno"),
                        "sexo": tl["curp_renapo"].get("sexo"),
                        "fechaNacimiento": tl["curp_renapo"].get("fecha_nacimiento"),
                        "nacionalidad": tl["curp_renapo"].get("nacionalidad"),
                        "entidad": tl["curp_renapo"].get("entidad"),
                    }
                if "rfc_sat" in tl:
                    out["tlaloc_rfc"] = tl["rfc_sat"]

            # apify_social (mapeado al formato del reporte)
            if "apify_social" in enrichment:
                out["social_media"] = enrichment["apify_social"]

            # issste (mapeado al formato del reporte)
            # 2026-08-13: el enrichment de Singula puede incluir resultados
            # de búsqueda en api.issste_empleado (cacheado por CURP).
            # Si NO hay cache y el subject tiene nombre+paterno+materno,
            # ejecutar la búsqueda directamente sobre la vista api.issste_empleado.
            if "issste" in enrichment:
                iss = enrichment["issste"]
                if isinstance(iss, dict):
                    # Normalizar formato: el reporte espera {"matches": [...]}
                    if "matches" not in iss and "rows" in iss:
                        iss = {"matches": iss.get("rows", []), **iss}
                    out["issste"] = iss
            elif out.get("issste") is None:
                # Auto-búsqueda issste: solo si tenemos nombre+paterno (sin RFC/CURP)
                # y la conexión extendida está inicializada.
                try:
                    # Necesitamos el subject del store para obtener nombre/paterno
                    # El caller (_load_singula_enrichment) no recibe el sujeto.
                    # Por lo tanto la auto-búsqueda se hace en /api/v1/issste/buscar
                    # y se guarda manualmente vía _save_enrichment si se quiere cachear.
                    pass  # no-op aquí; se deja el endpoint HTTP para uso explícito.
                except Exception:
                    pass

            # singula (datos completos del pipeline)
            if customer_id and (enrichment or validations):
                # construir estructura "singula" que el reporte entiende
                singula_section = {
                    "customer_id": customer_id,
                    "enrich_ok": True,
                    "enrich_sources": enrichment.get("sources", []),
                    "enrichment": enrichment,
                    "validations": validations,
                }
                # marcar cuáles se reusaron del cache
                from datetime import datetime, timezone, timedelta
                now = datetime.now(timezone.utc)
                from_cache = {}
                for k, v in validations.items():
                    ts = v.get("cached_at") if isinstance(v, dict) else None
                    if ts:
                        try:
                            dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
                            if (now - dt) < timedelta(days=7):
                                from_cache[k] = True
                        except Exception:
                            pass
                singula_section["validations_from_cache"] = from_cache
                singula_section["validations_executed"] = []  # no se ejecutaron aquí, sólo lectura
                out["singula"] = singula_section

        except Exception:
            pass
        return out

    def _handle_report_generate(self):
        """POST /api/report/generate

        Body: {
          sujeto: {datos padrón},
          enrichment: {fiscal, social, blacklist},
          style: 'formal' | 'investigative' | 'concise',
          format: 'html' | 'pdf' | 'json',
        }

        Genera reporte con narrativa AI (Ollama Cloud) + HTML/PDF.
        """
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": f"JSON inválido: {e}"})
            return

        sujeto = payload.get("sujeto", {})
        enrichment = payload.get("enrichment", {})
        style = payload.get("style", "formal")
        out_format = payload.get("format", "html")

        if not sujeto:
            self._json(400, {"error": "campo 'sujeto' requerido"})
            return

        # 1) generar narrativa con Ollama y fallback explícito a Gemini.
        # Se conserva el error del proveedor primario en metadata sin exponer
        # secretos ni impedir que el reporte se genere.
        narrative = ""
        ai_status = "skipped"
        ai_provider = None
        ai_model = None
        full_data = {"padron": sujeto, "enrichment": enrichment}
        try:
            from config import config
            if config.ollama_api_key:
                from providers.ollama_cloud import OllamaCloudClient
                ollama = OllamaCloudClient(config.ollama_api_key, model=config.ollama_model)
                narrative = ollama.generate_report_narrative(full_data, style=style)
                if narrative:
                    ai_status, ai_provider, ai_model = "ok", "ollama", config.ollama_model
                else:
                    ai_status = "ollama_empty"
            else:
                ai_status = "ollama_no_api_key"
        except Exception as exc:
            ai_status = f"ollama_error: {type(exc).__name__}"

        if not narrative:
            try:
                from providers.gemini import GeminiClient
                from config import config
                if config.gemini_api_key:
                    gemini = GeminiClient(config.gemini_api_key, model=config.gemini_model)
                    narrative = gemini.generate_report_narrative(full_data, style=style)
                    if narrative:
                        ai_status, ai_provider, ai_model = "fallback_ok", "gemini", config.gemini_model
                    else:
                        ai_status = "gemini_empty"
                elif ai_status in ("skipped", "ollama_no_api_key", "ollama_empty"):
                    ai_status = "no_provider_api_key"
            except Exception as exc:
                ai_status = f"gemini_error: {type(exc).__name__}"

        # 2) generar HTML/PDF
        try:
            # El análisis relacional es opcional y CARO (20 s de consultas
            # nacionales): se acepta ya calculado (`inteligencia_data`, lo que
            # hace el botón del frontend tras pintar la pestaña) o se pide
            # calcular aquí con `inteligencia: true`.
            inteligencia_data = payload.get("inteligencia_data") or None
            if inteligencia_data is None and payload.get("inteligencia"):
                try:
                    from inteligencia_completa import ejecutar_inteligencia_completa
                    inteligencia_data = ejecutar_inteligencia_completa(
                        curp=(sujeto.get("curp") or "").upper().strip(),
                        rfc=(sujeto.get("rfc") or "").upper().strip(),
                        nombre=sujeto.get("nombre") or "",
                        paterno=sujeto.get("paterno") or "",
                        materno=sujeto.get("materno") or "",
                        fecnac=sujeto.get("fecnac") or "",
                        extended_con=_init_extended_con(),
                    )
                    if isinstance(inteligencia_data, dict) and inteligencia_data.get("error"):
                        inteligencia_data = None
                except Exception:
                    inteligencia_data = None

            res = _generar_reporte_sujeto_html_pdf(
                sujeto, enrichment, narrative, out_format,
                ai_meta={"status": ai_status, "provider": ai_provider, "model": ai_model},
                inteligencia_data=inteligencia_data,
            )
            if res["formato"] == "pdf":
                self._send(200, res["contenido"], "application/pdf")
            elif res["formato"] == "json":
                self._json(200, {
                    "html": res["contenido"],
                    "narrative": narrative,
                    "ai_status": ai_status,
                    "ai_provider": ai_provider,
                    "ai_model": ai_model,
                    "inteligencia_incluida": bool(inteligencia_data),
                    "metadata": {
                        "sujeto": sujeto.get("nombre_completo"),
                        "curp": sujeto.get("curp"),
                        "timestamp": time.time(),
                    }
                })
            else:  # html
                self._send(200, res["contenido"].encode("utf-8"), "text/html; charset=utf-8")
        except Exception as e:
            import traceback
            self._json(500, {"error": f"error generando reporte: {e}", "trace": traceback.format_exc()[:500]})

    def _frontend_dir(self):
        """Directorio real del frontend.

        2026-10-08: ROOT es el directorio del backend (/app en el contenedor,
        backend/ en local). El código buscaba siempre ROOT.parent/"frontend"
        = "/frontend", pero docker-compose monta `./frontend` en
        /app/frontend, así que en el contenedor TODO el frontend daba 404.
        Se resuelve probando, en orden: $KYC_FRONTEND_DIR, ROOT/"frontend"
        (layout del contenedor) y ROOT.parent/"frontend" (layout local).
        """
        cache = getattr(self, "_frontend_dir_cache", None)
        if cache:
            return cache
        candidatos = []
        env = os.environ.get("KYC_FRONTEND_DIR")
        if env:
            candidatos.append(Path(env))
        candidatos += [ROOT / "frontend", ROOT.parent / "frontend"]
        for c in candidatos:
            if (c / "index.html").exists() or (c / "login.html").exists():
                self._frontend_dir_cache = c
                return c
        self._frontend_dir_cache = candidatos[-1]
        return candidatos[-1]

    def _serve_html(self, filename=None):
        try:
            # ROOT = directorio del script (backend/). Los HTML viven en el
            # sibling frontend/ (local) o en /app/frontend (contenedor).
            frontend_dir = self._frontend_dir()
            path = frontend_dir / (filename or "buscar.html")
            data = path.read_bytes()
            self._send(200, data, "text/html; charset=utf-8")
        except FileNotFoundError:
            self._send(404, f"{filename or 'buscar.html'} no encontrado".encode(), "text/plain")

    def _serve_static(self, url_path):
        """Sirve archivos de frontend/static/{...} con content-type correcto.
        url_path viene como /static/... o /sw.js o /manifest.json (rutas absolutas).
        """
        frontend_dir = self._frontend_dir()
        # normalizar
        rel = url_path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[7:]  # quitar "static/"
        full = frontend_dir / "static" / rel
        try:
            data = full.read_bytes()
        except FileNotFoundError:
            self._send(404, b"not found", "text/plain"); return
        # mimetype
        ext = full.suffix.lower()
        mime = {
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/manifest+json; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".svg": "image/svg+xml",
            ".ico": "image/x-icon",
            ".css": "text/css; charset=utf-8",
        }.get(ext, "application/octet-stream")
        self._send(200, data, mime)

    def _serve_frontend_file(self, url_path):
        """Sirve archivos de frontend/css/, frontend/js/, frontend/assets/."""
        frontend_dir = self._frontend_dir()
        rel = url_path.lstrip("/")
        full = frontend_dir / rel
        try:
            data = full.read_bytes()
        except FileNotFoundError:
            self._send(404, b"not found", "text/plain"); return
        ext = full.suffix.lower()
        mime = {
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".svg": "image/svg+xml",
            ".ico": "image/x-icon",
            ".webp": "image/webp",
            ".woff2": "font/woff2",
            ".woff": "font/woff",
        }.get(ext, "application/octet-stream")
        self._send(200, data, mime)

    def _handle_sujeto(self):
        """GET /api/sujeto?curp=XXXX — devuelve datos del padrón + RFC + Tlaloc + validaciones disponibles."""
        t0 = time.time()
        session = self._require_session()
        if not session:
            return
        username = session["username"]
        try:
            query = parse_qs(urlparse(self.path).query)
            curp = query.get("curp", [""])[0].upper().strip()
            if not curp:
                self._json(400, {"error": "falta ?curp=..."})
                return

            t0 = time.time()
            sujeto = _find_sujeto(curp)
            checkid_fallback_data = None
            if not sujeto:
                # 2026-08-20: fallback a CheckID antes de devolver 404.
                # Si la CURP no está en padrón, intentamos obtener al menos
                # RFC + datos fiscales de CheckID y construimos un sujeto
                # mínimo para no perder al usuario.
                ck = _checkid_lookup(curp)
                if ck and ck.get("exitoso"):
                    checkid_fallback_data = ck
                    curp_node = ck.get("curp") or {}
                    cp_node = ck.get("codigo_postal") or {}
                    cp_val = (cp_node.get("codigoPostal") if isinstance(cp_node, dict) else None) or ""
                    curp_val = (curp_node.get("curp") if isinstance(curp_node, dict) else None) or curp
                    fecnac = (curp_node.get("fechaNacimientoText") if isinstance(curp_node, dict) else None) or ""
                    # 2026-08-20: parsear razon_social en nombre/paterno/materno.
                    # CheckID devuelve "MARIO ANTONIO DE LA ROSA GUTIERREZ" como
                    # una sola cadena; el frontend espera campos separados.
                    # Estrategia: detectar prefijos/particulas de apellidos
                    # compuestos comunes en México (DE, DE LA, DE LOS, DEL,
                    # LA, LAS, LOS, SAN, SANTA, VDA., Y).
                    APELLIDO_PARTS = {"DE", "DE LA", "DE LOS", "DEL", "LA", "LAS", "LOS",
                                       "SAN", "SANTA", "VDA.", "Y"}
                    def _es_part_apellido(tokens, idx):
                        # ¿El token actual + siguiente(s) forman parte del apellido?
                        if idx >= len(tokens):
                            return False
                        t = tokens[idx]
                        if t in APELLIDO_PARTS:
                            return True
                        # "DE LA" / "DE LOS" → mirar 2 tokens
                        if idx + 1 < len(tokens):
                            dos = t + " " + tokens[idx+1]
                            if dos in APELLIDO_PARTS:
                                return True
                        return False

                    razon = (ck.get("razon_social") or "").strip()
                    tokens = razon.split() if razon else []
                    nombre_v = ""
                    paterno_v = ""
                    materno_v = ""
                    if len(tokens) >= 3:
                        # apellidos compuestos: empezar a consumir desde el final
                        # las 2 últimas palabras como materno, pero si la penúltima
                        # es una partícula, expandir.
                        # materno = último token siempre
                        materno_v = tokens[-1]
                        i = len(tokens) - 2  # penúltimo
                        # consumir partículas hacia atrás
                        while i >= 0 and _es_part_apellido(tokens, i):
                            # partícula → unir al materno
                            materno_v = tokens[i] + " " + materno_v
                            i -= 1
                            # si la partícula es de 2 palabras (DE LA), retroceder 1 más
                            if i + 2 < len(tokens):
                                # verificar si formaba par con la que acabamos de consumir
                                pass
                        # paterno = token en i
                        paterno_v = tokens[i]
                        i -= 1
                        # consumir partículas hacia atrás (más raro en paterno, pero posible)
                        while i >= 0 and _es_part_apellido(tokens, i):
                            paterno_v = tokens[i] + " " + paterno_v
                            i -= 1
                        # nombre = todo lo anterior
                        nombre_v = " ".join(tokens[:i+1])
                    elif len(tokens) == 2:
                        paterno_v = tokens[0]
                        materno_v = tokens[1]
                    elif len(tokens) == 1:
                        nombre_v = tokens[0]
                    # 2026-08-20: agregar estado_nombre desde CheckID. El nodo
                    # "entidad" de CheckID devuelve "CHIAPAS" en texto; lo
                    # mapeamos al código numérico para que el frontend lo use.
                    entidad_ck = (curp_node.get("entidad") if isinstance(curp_node, dict) else None) or ""
                    # ESTADOS (de sirv.py línea 85) tiene clave numérica→nombre;
                    # invertimos localmente con keys en MAYÚSCULAS para
                    # case-insensitive lookup (CheckID devuelve "CHIAPAS").
                    _estados_inv = {v.upper(): k for k, v in ESTADOS.items() if isinstance(v, str)}
                    e_num_ck = _estados_inv.get(entidad_ck.upper(), 0)
                    sujeto = {
                        "curp": curp_val or curp,
                        "nombre": nombre_v,
                        "paterno": paterno_v,
                        "materno": materno_v,
                        "nombre_completo": razon,
                        "fecnac": fecnac,
                        "sexo": (curp_node.get("sexo") if isinstance(curp_node, dict) else None) or "",
                        "calle": "",
                        "int": None,
                        "ext": "",
                        "colonia": "",
                        "cp": cp_val,
                        "estado": "",
                        "estado_nombre": entidad_ck,
                        "e": e_num_ck,
                        "municipio": "",
                        "folio": "",
                        "credencial": "",
                        "anio_reg": "",
                        "seccion": "",
                        "fuente": "checkid-fallback",
                    }
                else:
                    self._json(404, {
                        "error": "curp no encontrada en padron",
                        "checkid_intentado": True,
                        "checkid_ok": bool(ck),
                        "sugerencia": "verifica que la CURP esté bien escrita o usa búsqueda por nombre en /buscar.html",
                    })
                    return

            # 2026-08-24: NO se llama a Singula para extraer RFC. Para RFC
            # se usa CheckID (más confiable, datos fiscales reales del SAT).
            # El cálculo local (rfc_local) solo se usa como hint para CheckID
            # en caso de que su plan no permita búsqueda por CURP.
            rfc_sat = None
            rfc_local = None
            singula_err = None  # siempre None: ya no usamos Singula para RFC

            # calcular RFC local (solo como hint, sin homoclave)
            rfc_local = None
            rfc_local_10 = ""
            try:
                from rfc_utils import calcular_rfc_desde_curp
                rfc_local_value = calcular_rfc_desde_curp(curp)
                if rfc_local_value and len(rfc_local_value) == 10:
                    rfc_local = {
                        "rfc_10": rfc_local_value,
                        "fuente": "cálculo local SAT (sin homoclave real)",
                    }
                    rfc_local_10 = rfc_local_value
                else:
                    rfc_local = {"rfc_10": rfc_local_value[:10] if rfc_local_value else "", "fuente": "local"}
                    rfc_local_10 = rfc_local["rfc_10"]
            except Exception:
                rfc_local = None
                rfc_local_10 = ""

            # ==========================================================
            # CheckID — consulta fiscal principal por CURP o RFC
            # 2026-08-24: AHORA es la fuente primaria de RFC, ya que
            # Singula se descartó para esta extracción.
            # ==========================================================
            checkid_data = None
            checkid_err = None
            checkid_rfc = None
            try:
                # 2026-08-20: si ya hicimos fallback a CheckID arriba
                # (porque el padrón no tenía al sujeto), reusamos esa respuesta
                # en vez de gastar otro crédito.
                if checkid_fallback_data is not None:
                    checkid_resp = checkid_fallback_data
                else:
                    cc = get_checkid_client()
                    # intentamos por CURP; si el plan no lo permite fallback por RFC local (sin homoclave)
                    rfc_hint = rfc_local.get("rfc_10", "") if rfc_local else ""
                    checkid_resp = cc.get_full(curp, rfc_hint=rfc_hint)
                if checkid_resp.get("exitoso"):
                    checkid_data = checkid_resp
                    checkid_rfc = checkid_resp.get("rfc")
                    # extraer emailContacto del nodo rfc si existe
                    rfc_node = (checkid_resp.get("raw") or {}).get("resultado", {}).get("rfc", {})
                    email_checkid = rfc_node.get("emailContacto") or rfc_node.get("email")
                else:
                    checkid_err = f"{checkid_resp.get('codigo_error')}: {checkid_resp.get('error')}"
                    # si CheckID devolvió un RFC válido aunque con error parcial, lo usamos
                    checkid_rfc = checkid_resp.get("rfc")
            except Exception as e:
                checkid_err = str(e)

            # CheckID es la fuente principal; si no dio RFC, fallback a local
            if checkid_rfc and len(checkid_rfc) >= 13:
                rfc_sat = checkid_rfc
                source = "CheckID SAT"
            elif rfc_local and rfc_local.get("rfc_10"):
                source = "local (incompleto, falta homoclave)"
            else:
                source = "no disponible"

            # comparar RFC local vs SAT final (después de resolver CheckID/Singula)
            if rfc_local and rfc_local_10 and rfc_sat:
                rfc_local["coincide_con_sat"] = (rfc_local_10 == rfc_sat[:10])

            # sujeto final con RFC
            sujeto["rfc"] = rfc_sat if rfc_sat and len(rfc_sat) >= 13 else (rfc_local.get("rfc_10", "") if rfc_local else "")

            # Validar Tlaloc CURP
            tlaloc_curp = None
            try:
                tc = get_tlaloc_client(username)
                tlaloc_curp = tc.validate_curp(curp)
            except Exception as e:
                tlaloc_curp = {"error": str(e)}

            # Validar Tlaloc RFC (automático)
            tlaloc_rfc = None
            if rfc_sat:
                try:
                    tc = get_tlaloc_client(username)
                    tlaloc_rfc = tc.validate_rfc(rfc_sat)
                except Exception as e:
                    tlaloc_rfc = {"error": str(e)}

            # ==========================================================
            # Cruce con bases externas RFC-keyed (att, empleadores, repuve,
            # telcel, imss_asegurado_full, imss_salud_full) — 2026-08-05.
            # Se dispara UNA VEZ por sujeto, después de CheckID/Singula
            # resolver el RFC SAT real (PF13/PM12 con homoclave). Si
            # todavía no hay RFC >= 13, usamos el RFC local (PF10) para
            # att/empleadores, pero telcel/repuve requieren PF13/PM12.
            # ==========================================================
            externas_por_rfc = {
                "rfcs_consultados": [],
                "att":              {"rows": [], "count": 0, "error": None},
                "empleadores":      {"rows": [], "count": 0, "error": None},
                "repuve":           {"rows": [], "count": 0, "error": None},
                "telcel":           {"rows": [], "count": 0, "error": None},
                "imss_asegurado":   {"rows": [], "count": 0, "error": None},
                "imss_salud":       {"rows": [], "count": 0, "error": None},
            }
            try:
                con_ext = _init_extended_con()
                if con_ext is not None:
                    # Lista única de RFCs a cruzar (dedup, sin vacíos)
                    rfc_canon = (rfc_sat or "").strip().upper()[:13]
                    rfc_local_10 = (rfc_local.get("rfc_10", "") if rfc_local else "").strip().upper()[:10]
                    rfcs_a_buscar = []
                    if rfc_canon and len(rfc_canon) >= 13:
                        rfcs_a_buscar.append(rfc_canon)
                        if rfc_canon[:10] and rfc_canon[:10] != rfc_canon:
                            rfcs_a_buscar.append(rfc_canon[:10])
                    elif rfc_local_10 and len(rfc_local_10) == 10:
                        rfcs_a_buscar.append(rfc_local_10)
                    rfcs_a_buscar = list({r for r in rfcs_a_buscar if r})
                    externas_por_rfc["rfcs_consultados"] = rfcs_a_buscar
                    if rfcs_a_buscar:
                        # Tabla temporal con los RFCs a cruzar.
                        # Usamos INSERT por fila en vez de unnest(?::VARCHAR[])
                        # porque la sintaxis con unnest es frágil entre
                        # versiones de duckdb-python. Esta forma es siempre
                        # portable y arregla el bug de "IN ()" cuando la
                        # lista venía vacía.
                        con_ext.execute("CREATE OR REPLACE TEMP TABLE _rfcs_x(rfc VARCHAR)")
                        con_ext.executemany(
                            "INSERT INTO _rfcs_x VALUES (?)",
                            [(r,) for r in rfcs_a_buscar],
                        )
                        ext_queries = [
                            ("att",
                             """SELECT rfc, nombres, apellido_paterno, apellido_materno,
                                       telefono_fijo, celular, direccion, num_interior,
                                       num_exterior, colonia, municipio, estado,
                                       estado_origen, rfc_kind
                                FROM api.att_persona
                                WHERE rfc IN (SELECT rfc FROM _rfcs_x)""",
                             ["rfc","nombres","apellido_paterno","apellido_materno",
                              "telefono_fijo","celular","direccion","num_interior",
                              "num_exterior","colonia","municipio","estado",
                              "estado_origen","rfc_kind"]),
                            ("empleadores",
                             """SELECT rfc, razon_social, nombre_comercial, num_empleados,
                                       correo, web, contacto_nombre, contacto_telefono,
                                       dom_calle, dom_colonia, dom_municipio, dom_entidad,
                                       dom_cp, rfc_kind
                                FROM api.empleadores
                                WHERE rfc IN (SELECT rfc FROM _rfcs_x)""",
                             ["rfc","razon_social","nombre_comercial","num_empleados",
                              "correo","web","contacto_nombre","contacto_telefono",
                              "dom_calle","dom_colonia","dom_municipio","dom_entidad",
                              "dom_cp","rfc_kind"]),
                            ("repuve",
                             """SELECT rfc, placa, no_serie, marca, tipo, modelo, color,
                                       propietario, direccion_propietario,
                                       telefono_propietario, rfc_kind
                                FROM api.repuve_de_persona
                                WHERE rfc IN (SELECT rfc FROM _rfcs_x)
                                LIMIT 100""",
                             ["rfc","placa","no_serie","marca","tipo","modelo","color",
                              "propietario","direccion_propietario",
                              "telefono_propietario","rfc_kind"]),
                            ("telcel",
                             """SELECT rfc, telefono, plan, marca, modelo, estado_linea,
                                       estado_cuenta, fecha_activacion,
                                       titular_nombre1, titular_nombre2,
                                       colonia, ciudad, estado, cp, rfc_kind
                                FROM api.telcel_lineas
                                WHERE rfc IN (SELECT rfc FROM _rfcs_x)
                                LIMIT 100""",
                             ["rfc","telefono","plan","marca","modelo","estado_linea",
                              "estado_cuenta","fecha_activacion",
                              "titular_nombre1","titular_nombre2",
                              "colonia","ciudad","estado","cp","rfc_kind"]),
                            ("imss_asegurado",
                             """SELECT curp, nss, nombre_patron, registro_patron,
                                       empresa_nombre, empresa_domicilio,
                                       empresa_ciudad_estado, empresa_cp,
                                       empresa_giro, sueldo, curp_kind
                                FROM api.imss_asegurado_full
                                WHERE curp = ?""",
                             ["curp","nss","nombre_patron","registro_patron",
                              "empresa_nombre","empresa_domicilio",
                              "empresa_ciudad_estado","empresa_cp",
                              "empresa_giro","sueldo","curp_kind"]),  # CURP-keyed (no RFC)
                            ("imss_salud",
                             """SELECT curp, rfc, nss, unidad_medica, ooad,
                                       segmentacion_diabetes_mellitus,
                                       segmento_hipertension,
                                       desc_enfermedad_diabetes,
                                       desc_enfermedad_hipertension,
                                       curp_kind
                                FROM api.imss_salud_full
                                WHERE curp = ?
                                LIMIT 1""",
                             ["curp","rfc","nss","unidad_medica","ooad",
                              "segmentacion_diabetes_mellitus",
                              "segmento_hipertension",
                              "desc_enfermedad_diabetes",
                              "desc_enfermedad_hipertension",
                              "curp_kind"]),  # CURP-keyed (no RFC)
                        ]
                        for key, sql, cols in ext_queries:
                            try:
                                if key in ("imss_asegurado", "imss_salud"):
                                    rows = con_ext.execute(sql, [curp]).fetchall()
                                else:
                                    rows = con_ext.execute(sql).fetchall()
                                if rows and cols:
                                    rows_dicts = [dict(zip(cols, r)) for r in rows]
                                else:
                                    rows_dicts = []  # si cols es None o rows vacío, dejar lista vacía
                                externas_por_rfc[key] = {
                                    "rows": rows_dicts,
                                    "count": len(rows),
                                    "error": None,
                                }
                            except duckdb.Error as e:
                                externas_por_rfc[key]["error"] = str(e)[:200]
                            except Exception as e:
                                externas_por_rfc[key]["error"] = str(e)[:200]
            except Exception as e:
                externas_por_rfc["error"] = str(e)[:200]

            # ==========================================================
            # Social Media Finder — automático como CheckID
            # Busca perfiles en 13 redes y filtra solo coincidencias exactas de nombre.
            # 2026-08-04: cache local con TTL 7d para no cobrar Apify en cada apertura.
            # 2026-08-04: bloque duplicado eliminado — el que corría en 2700-2731
            # sobre-escribía el resultado de éste. Se cobraba Apify DOS veces.
            # ==========================================================
            social_media = None
            social_media_err = None
            nombre_buscar = f"{sujeto.get('nombre','')} {sujeto.get('paterno','')} {sujeto.get('materno','')}".strip()
            if nombre_buscar:
                # 1) intentar cache local por CURP (TTL 7d)
                cached_sm = None
                try:
                    import json
                    from datetime import datetime, timezone, timedelta
                    sm_cache_path = "/root/nuevas_bases/social_media_cache.json"  # placeholder, ver init abajo
                    # la cache real está en sqlite (auth.db). Por simplicidad y para
                    # evitar nuevo archivo, usamos el cache existente de singula_store
                    # indexado por CURP (que tiene el customer_id y un campo extra).
                    from providers import singula_store as _ss
                    curp = sujeto.get("curp", "")
                    if curp:
                        row = _ss.get_all_for_curp(curp)
                        if row and row.get("social_media_cache"):
                            entry = row["social_media_cache"]
                            if isinstance(entry, dict) and entry.get("cached_at"):
                                age = datetime.now(timezone.utc) - datetime.fromtimestamp(
                                    float(entry["cached_at"]), tz=timezone.utc
                                )
                                if age < timedelta(days=7):
                                    cached_sm = {k: v for k, v in entry.items() if k != "cached_at"}
                                    cached_sm["from_cache"] = True
                except Exception:
                    pass
                if cached_sm is not None:
                    social_media = cached_sm
                    social_media_err = None
                else:
                    try:
                        from apify_broker import ApifyBroker
                        from providers.provider_factory import resolve_api_key
                        from providers.apify_osint import ApifyOSINTClient
                        apify_key, _ = resolve_api_key(username, "apify")
                        if apify_key:
                            # 2026-08-24: usar key per-usuario (fallback global).
                            # ApifyBroker no expone /health, así que sólo instanciamos
                            # via factory para validar la key existe; el find_social_media
                            # que sigue ya hace requests.HTTPException si la key falla.
                            _ = ApifyOSINTClient(api_key=apify_key)
                            broker = ApifyBroker(apify_key)
                            raw = broker.find_social_media([nombre_buscar])
                            all_candidates = []
                            for search_name, items in raw.items():
                                if isinstance(items, list):
                                    for item in items:
                                        if isinstance(item, dict) and not item.get("error"):
                                            item["_search_name"] = search_name
                                            all_candidates.append(item)
                            exact_matches = _filter_exact_name_matches(all_candidates, nombre_buscar)
                            social_media = {
                                "total_encontrados": len(all_candidates),
                                "coincidencias_exactas": len(exact_matches),
                                "perfiles": exact_matches,
                            }
                            # 2) persistir en cache local para próximas aperturas
                            try:
                                from providers import singula_store as _ss_save
                                curp = sujeto.get("curp", "")
                                if curp:
                                    row = _ss_save.get_all_for_curp(curp)
                                    if row:
                                        # usar save_enrichment para anexar al JSON
                                        enrichment = _ss_save.get_enrichment(row["customer_id"]) or {}
                                        import json as _json, time as _time
                                        enrichment["social_media_cache"] = dict(social_media)
                                        enrichment["social_media_cache"]["cached_at"] = _time.time()
                                        _ss_save.save_enrichment(
                                            customer_id=row["customer_id"], curp=curp,
                                            enrichment=enrichment, custom_id=curp,
                                        )
                            except Exception:
                                pass
                        else:
                            social_media_err = "APIFY_TOKEN no configurado"
                    except Exception as e:
                        social_media_err = str(e)
            else:
                social_media_err = "sin nombre para buscar"

            # NOTA 2026-08-04: el segundo bloque duplicado "Social Media Finder"
            # que corría justo antes del pipeline Singula (líneas 2700-2731)
            # quedó ELIMINADO. Era idéntico a éste pero se ejecutaba después,
            # sobre-escribiendo el resultado. Causaba DOBLE cobro Apify por apertura.

            # sujeto final con RFC
            sujeto["rfc"] = rfc_sat if rfc_sat and len(rfc_sat) >= 13 else (rfc_local.get("rfc_10", "") if rfc_local else "")
            sujeto["nombre_completo"] = f"{sujeto.get('nombre','')} {sujeto.get('paterno','')} {sujeto.get('materno','')}".strip()
            # agregar nombres de estado y municipio para SEPOMEX
            e_num = sujeto.get("e")
            sujeto["estado_nombre"] = ESTADOS.get(e_num, "") if isinstance(e_num, int) else ""
            # buscar municipio desde sepomex.db usando el CP
            municipio_nombre = ""
            try:
                cp_sujeto = str(sujeto.get("cp", "")).strip().zfill(5)[:5]
                if cp_sujeto and cp_sujeto.isdigit():
                    sep_con = get_sepomex()
                    mrow = sep_con.execute(
                        "SELECT municipio FROM cp WHERE cp=? LIMIT 1", (cp_sujeto,)
                    ).fetchone()
                    if mrow:
                        municipio_nombre = mrow["municipio"] or ""
            except Exception:
                pass
            sujeto["municipio_nombre"] = municipio_nombre

            # extraer email de CheckID si existe
            email_checkid = None
            if checkid_data and checkid_data.get("raw"):
                rfc_node = checkid_data.get("raw", {}).get("resultado", {}).get("rfc", {})
                email_checkid = rfc_node.get("emailContacto") or rfc_node.get("email")
            if email_checkid:
                sujeto["email_checkid"] = email_checkid
                sujeto["email"] = email_checkid  # preferimos este email sobre el del padrón

            # ==========================================================
            # SEPOMEX — dirección completa desde el CP (colonia, municipio, estado)
            # ==========================================================
            sepomex_data = None
            try:
                cp_sujeto_sep = str(sujeto.get("cp", "")).strip().zfill(5)[:5]
                if cp_sujeto_sep and cp_sujeto_sep.isdigit():
                    sep_con = get_sepomex()
                    mrow = sep_con.execute(
                        "SELECT municipio, estado, asentamiento FROM cp WHERE cp=? LIMIT 1",
                        (cp_sujeto_sep,),
                    ).fetchone()
                    if mrow:
                        sepomex_data = {
                            "cp": cp_sujeto_sep,
                            "municipio": mrow["municipio"] or "",
                            "estado": mrow["estado"] or "",
                            "asentamiento": mrow["asentamiento"] or "",
                        }
                        # completar sujeto si no se había llenado
                        if not sujeto.get("municipio_nombre"):
                            sujeto["municipio_nombre"] = sepomex_data["municipio"]
            except Exception:
                pass

            # ==========================================================
            # SINGULA: pipeline completo
            #   1) BUSCAR primero en cache local por CURP → descargar customer
            #      existente de Singula y reusar su enrichment + validaciones
            #      cacheadas. Si NO hay match, crear customer nuevo.
            #   2) enriquecer con padrón + checkid + tlaloc + sepomex + apify
            #      (si no vino del cache)
            #   3) ejecutar validaciones automáticas con el perfil enriquecido
            # ==========================================================
            # 2026-08-04: ELIMINADO el segundo bloque "Social Media Finder"
            # que corría justo antes de este — sobre-escribía el resultado
            # cacheado/calculado arriba. Era un DOBLE cobro de Apify.
            # 2026-08-04: lookup por CURP en store local ANTES de crear
            # customer — bloquea validaciones que ya existen en cache y
            # evita cobro de Singula por reaperturas del mismo sujeto.
            singula_customer_id = None
            singula_create_err = None
            singula_enrich = None
            singula_validations = None
            singula_enrich_err = None
            singula_validations_err = None
            singula_customer_created = None
            singula_cache_lookup = None  # metadata del lookup para exponer al frontend
            try:
                sc = get_singula_client(username)
                if sc is not None:
                    # 0) BUSCAR customer existente por CURP en store local.
                    # Si existe y está vivo en Singula, descargamos enrichment
                    # y validaciones_cache. Las validaciones que ya tenemos
                    # en cache fresco (TTL 7d) se BLOQUEAN en _build_validations
                    # (enabled=False) y se sirven desde cache sin cobrar.
                    cached_lookup = _lookup_cached_customer_by_curp(sc, curp, sujeto=sujeto)
                    singula_cache_lookup = {
                        "found_in_local_store": cached_lookup["found"],
                        "validations_total": cached_lookup["validations_total"],
                        "validations_fresh": cached_lookup["validations_fresh"],
                        "stale_validations": cached_lookup["stale_validations"],
                        "store_purged": cached_lookup["store_purged"],
                        "ensure_error": cached_lookup["ensure_error"],
                    }

                    if cached_lookup["found"]:
                        # 1a) REUSAR customer existente — no se crea nuevo
                        singula_customer_id = cached_lookup["customer_id"]
                        singula_customer_created = False
                        cached_enrich = cached_lookup["enrichment"]
                        # 2026-08-05: anti-duplicado. El store local puede
                        # tener un customer_id obsoleto si alguien (el
                        # usuario desde el dashboard, un cron, otro
                        # proceso) creó un customer en Singula con la
                        # misma CURP por su cuenta. Antes de gastar
                        # créditos en este cid local, verificamos que
                        # sea el "último" buscando por nombre+CURP en
                        # Singula. Si hay un cid más reciente, lo usamos
                        # y actualizamos el store.
                        try:
                            remote = sc._search_customer_by_custom_id(
                                custom_id_anchor="",
                                curp=curp,
                                name=sujeto.get("nombre", ""),
                                last_name=sujeto.get("paterno", ""),
                                mothers_last_name=sujeto.get("materno", ""),
                            )
                            if isinstance(remote, dict) and remote.get("id"):
                                remote_cid = remote["id"]
                                if remote_cid != singula_customer_id:
                                    # Hay un customer más reciente para
                                    # esta CURP en Singula. Tomar ese.
                                    singula_cache_lookup["duplicate_detected"] = {
                                        "local_cid": singula_customer_id,
                                        "remote_cid": remote_cid,
                                    }
                                    singula_customer_id = remote_cid
                                    cached_enrich = None  # no tenemos local del nuevo
                                    # Actualizar el store local para próximas
                                    # veces (sin pisar enrichment que ya
                                    # tenía; ON CONFLICT sólo toca curp)
                                    try:
                                        from providers import singula_store
                                        singula_store.save_enrichment(
                                            customer_id=remote_cid,
                                            curp=curp,
                                            enrichment={"_migrated_from_local_duplicate": True,
                                                        "_previous_local_cid": singula_cache_lookup["duplicate_detected"]["local_cid"]},
                                            custom_id=remote.get("custom_id") or "",
                                        )
                                    except Exception:
                                        pass
                        except Exception:
                            pass
                        if isinstance(cached_enrich, dict) and cached_enrich:
                            singula_enrich = {
                                "ok": True,
                                "enrichment": cached_enrich,
                                "error": None,
                                "from_local_cache": True,
                            }
                        else:
                            singula_enrich_err = "cache sin enrichment (re-ejecutar pipeline manual)"
                    else:
                        # 1b) no hay cache local → crear customer nuevo
                        fn = parse_fecnac(sujeto.get("fecnac"))
                        res_create = sc.get_or_create_customer(
                            curp=curp,
                            name=sujeto.get("nombre", ""),
                            last_name=sujeto.get("paterno", ""),
                            mothers_last_name=sujeto.get("materno", ""),
                            email=email_checkid or sujeto.get("email", ""),
                            phone=sujeto.get("telefono", ""),
                            rfc=sujeto.get("rfc", ""),
                            gender=sujeto.get("sexo", "H"),
                            birth_day=fn.get("day"),
                            birth_month=fn.get("month"),
                            birth_year=fn.get("year"),
                        )
                        singula_customer_id = res_create.get("id")
                        singula_customer_created = res_create.get("created")
                        singula_create_err = (
                            res_create.get("customer", {}).get("error")
                            if isinstance(res_create.get("customer"), dict)
                            else None
                        )

                        # 2) enriquecer con TODOS los datos consolidados (customer nuevo)
                        if singula_customer_id:
                            singula_enrich = _enrich_singula_customer(
                                sc, singula_customer_id, sujeto,
                                checkid_data=checkid_data,
                                tlaloc_curp=tlaloc_curp,
                                tlaloc_rfc=tlaloc_rfc,
                                sepomex=sepomex_data,
                                social_media=social_media,
                                rfc_sat=rfc_sat,
                            )
                            singula_enrich_err = singula_enrich.get("error")

                    # 3) ejecutar validaciones automáticas con el perfil enriquecido.
                    # Esto ya reusa por sí mismo desde validations_cache (TTL 7d),
                    # así que aunque tengamos cache local, las validaciones
                    # stale (>7d) se ejecutarán; las fresh se reusan.
                    if singula_customer_id:
                        try:
                            singula_validations = _run_singula_validations(
                                sc, singula_customer_id, sujeto
                            )
                            if isinstance(singula_validations, dict) and singula_validations.get("error"):
                                singula_validations_err = singula_validations["error"]
                        except Exception as e:
                            singula_validations_err = str(e)
            except Exception as e:
                singula_create_err = str(e)

            # 4) validaciones disponibles (modal de pago por validación).
            # Si el cache local tenía validaciones frescas, las marcamos
            # enabled=False para que el botón ▶ Ejecutar aparezca deshabilitado
            # y muestre "cache" en lugar de cobrar al usuario al pulsarlo.
            validations_cache_for_blocking = (
                (singula_cache_lookup or {}).get("validations_fresh_cache") or {}
            )
            if not validations_cache_for_blocking and singula_cache_lookup and singula_cache_lookup.get("found_in_local_store"):
                # rebuilt from singula_validations_cache_fresh (set after _run)
                pass
            validations = _build_validations(sujeto)
            # 2026-08-04: marcar enabled=False en validaciones Singula que ya
            # tenemos en cache fresco (no se pueden re-ejecutar sin cobrar).
            if singula_cache_lookup and singula_cache_lookup.get("found_in_local_store"):
                _id_to_key = {
                    "singula-judicial": "judicial",
                    "singula-blacklist": "blacklist",
                    "singula-email-lookup": "email_lookup",
                    "singula-intel-basic": "intel_basic",
                    "singula-intel-premium": "intel_premium",
                }
                # Determinar qué keys tenemos en cache fresco
                fresh_keys = set()
                sv_cache = (singula_validations or {}).get("from_cache", {}) if isinstance(singula_validations, dict) else {}
                for k_v, k_internal in _id_to_key.items():
                    if sv_cache.get(k_internal):
                        fresh_keys.add(k_v)
                for v in validations:
                    if v.get("provider") == "singula" and v["id"] in fresh_keys:
                        v["enabled"] = False
                        existing_desc = v.get("description", "")
                        v["description"] = f"✓ Reusado del cache local (≤7d). {existing_desc}".strip()

            self._json(200, {
                "curp": curp,
                "sujeto": sujeto,
                "rfc": {
                    "rfc": sujeto["rfc"],
                    "local": rfc_local,
                    "sat": {"rfc": rfc_sat, "homoclave": rfc_sat[10:13] if rfc_sat and len(rfc_sat) >= 13 else None, "dv": rfc_sat[-1] if rfc_sat and len(rfc_sat) >= 13 else None} if rfc_sat and len(rfc_sat) >= 13 else None,
                    "match": (rfc_local.get("rfc_10") == rfc_sat[:10]) if (rfc_local and rfc_sat and len(rfc_sat) >= 10) else None,
                    "source": source,
                    "error": singula_err,
                },
                "checkid": {
                    "exitoso": checkid_data.get("exitoso") if checkid_data else False,
                    "rfc": checkid_data.get("rfc") if checkid_data else None,
                    "razon_social": checkid_data.get("razon_social") if checkid_data else None,
                    "nss": _extract_checkid_str(checkid_data.get("nss"), "nss") if checkid_data else None,
                    "codigo_postal": _extract_checkid_str(checkid_data.get("codigo_postal"), "codigoPostal") if checkid_data else None,
                    "regimen_fiscal": _extract_checkid_str(checkid_data.get("regimen_fiscal"), "regimenesFiscales") if checkid_data else None,
                    "estado_69_69b": checkid_data.get("estado_69_69b") if checkid_data else None,
                    "email": email_checkid,
                    "error": checkid_err,
                },
                "tlaloc_curp": tlaloc_curp,
                "tlaloc_rfc": tlaloc_rfc,
                # 2026-08-05: cruce RFC-keyed post-checkid. Atributo agregado
                # al JSON del sujeto para que el frontend pueda renderizar
                # att/repuve/telcel/empleadores en una seccion separada.
                "externas_por_rfc": externas_por_rfc,
                "sepomex": sepomex_data,
                "social_media": social_media if social_media else {"error": social_media_err} if social_media_err else None,
                "singula": {
                    "customer_id": singula_customer_id,
                    "create_error": singula_create_err,
                    "customer_created": singula_customer_created,
                    # 2026-08-04: metadata del lookup por CURP en store local.
                    # Útil para mostrar en UI "✓ datos del cache" y depurar.
                    "cache_lookup": singula_cache_lookup,
                    "enrich_ok": bool(singula_enrich and singula_enrich.get("ok")),
                    "enrich_from_local_cache": (singula_enrich or {}).get("from_local_cache", False),
                    "enrich_sources": (singula_enrich or {}).get("enrichment", {}).get("sources", []),
                    "enrichment": (singula_enrich or {}).get("enrichment", {}),
                    "enrich_error": singula_enrich_err,
                    "validations": singula_validations,
                    "validations_from_cache": (singula_validations or {}).get("from_cache", {}),
                    "validations_executed": (singula_validations or {}).get("executed", []),
                    "validations_error": singula_validations_err,
                },
                "validations": validations,
                "duracion_seg": round(time.time() - t0, 2),
            })
            # auditoría (happy path)
            self._audit(
                session=session, action="view_sujeto",
                endpoint="/api/sujeto", method="GET", status_code=200,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={"curp_prefix": curp[:4]},
                results_count=1,
            )
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._audit(
                session=session, action="view_sujeto",
                endpoint="/api/sujeto", method="GET", status_code=500,
                duration_ms=int((time.time() - t0) * 1000),
                query_summary={"curp_prefix": (curp if 'curp' in locals() else "")[:4],
                               "error": str(e)[:80]},
            )
            self._json(500, {"error": str(e)})

    # 2026-08-05: CFE medidores (66M filas, 14 layouts heterogéneos).
    # No comparte clave con padrón (sin CURP/RFC). PK = num_servicio (11-12
    # dígitos CFE). La vista api.cfe_medidor aplica TRIM + extrae num_servicio
    # y cp con heurísticas universales (ver _init_extended_con).
    CFE_BUSCAR_DEFAULT_CAP = 50
    CFE_BUSCAR_MAX_CAP = 500
    CFE_BUSCAR_TIMEOUT_S = 2.0   # hard cap en segundos; pasado eso, aborta

    def _handle_persona_cfe_servicio(self, num_servicio: str):
        """GET /api/v1/persona/cfe/<num_servicio> — lookup exacto.

        Devuelve todos los registros CFE con ese num_servicio (puede haber
        varios: titular + histórico de cambios de tarifa o dirección).
        Si algún titular matchea por nombre+CP contra el padrón INE, devuelve
        el `curp` para que el frontend pueda abrir /sujeto.html?curp=...
        """
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return
        num_servicio = num_servicio.strip()
        if not (10 <= len(num_servicio) <= 12 and num_servicio.isdigit()):
            self._json(400, {"error": "num_servicio inválido (10-12 dígitos)"})
            return

        # Lookup exacto en la vista (columnas normalizadas, no c01..c19)
        rows = []
        err = None
        try:
            rows = con.execute("""
                SELECT numero_servicio, division, zona_cod, zona_nom,
                       agencia_cod, agencia_nom,
                       codigo_medidor, numero_medidor,
                       cp, nombre, direccion, calle_adicional_1,
                       calle_adicional_2, colonia, campo_adicional_1,
                       hilos, source_folder, source_file
                FROM api.cfe_medidor
                WHERE numero_servicio = ?
                ORDER BY source_folder, source_file
                LIMIT 100
            """, [num_servicio]).fetchall()
        except duckdb.Error as e:
            err = str(e)[:200]

        cols = ["num_servicio","division","zona_cod","zona_nom",
                "agencia_cod","agencia_nom",
                "codigo_medidor","numero_medidor",
                "cp","nombre","direccion","calle_adicional_1",
                "calle_adicional_2","colonia","campo_adicional_1",
                "hilos","source_folder","source_file"]

        result = {
            "num_servicio": num_servicio,
            "rows": [dict(zip(cols, r)) for r in rows],
            "count": len(rows),
            "error": err,
            "found": bool(rows),
        }

        # Cross-link con padrón INE: si el titular matchea por nombre+CP
        # intentamos sacar la CURP. Esto es fuzzy y best-effort.
        # IMPORTANTE: el padrón NO tiene índice en paterno/nombre; cualquier
        # query ILIKE / = sobre las 88M filas tarda 1-3s. Para NO bloquear
        # el ThreadingHTTPServer (cada request cuelga a todas las demás),
        # este bloque corre con timeout duro de 1.5s y se aborta silencioso.
        if rows:
            candidate_name = None
            try:
                # 2026-08-13: la vista normalizada tiene la columna "nombre"
                # directamente (antes había que escarbar en c07..c14).
                first = rows[0]
                rowd = dict(zip(cols, first))
                candidate_name = (rowd.get("nombre") or "").strip() or None
                cp_hint = (rowd.get("cp") or "").strip()
                if candidate_name and len(cp_hint) == 5 and cp_hint.isdigit():
                    parts = candidate_name.split()
                    paterno = parts[0] if parts else None
                    nombre  = parts[2] if len(parts) >= 3 else (parts[1] if len(parts) >= 2 else None)
                    if paterno and len(paterno) >= 3:
                        # Pre-filtrar por CP primero: WHERE cp = ? es EXACTO
                        # y zone-map (mucho más rápido que paterno=). El CP
                        # reduce 88M → ~3000 filas (CP5 ≈ 3000 ciudadanos).
                        # Luego paterno + nombre sobre ese set chico.
                        t0 = time.time()
                        curp_rows = self.db.execute("""
                            SELECT curp, nombre, paterno, materno, fecnac, cp
                            FROM padron
                            WHERE cp = ? AND paterno = ?
                            LIMIT 20
                        """, [cp_hint, paterno.upper()]).fetchall()
                        if time.time() - t0 > 1.5:
                            # demasiado lento; abortar best-effort
                            result["padron_match_error"] = "padron lookup >1.5s (sin índice)"
                            curp_rows = []
                        # Filtrar por nombre en Python (set chico, no requiere SQL)
                        if nombre and curp_rows:
                            nombre_up = nombre.upper()
                            curp_rows = [r for r in curp_rows if (r[1] or "").upper().startswith(nombre_up[:3])][:5]
                        if curp_rows:
                            result["padron_match"] = {
                                "curp":     curp_rows[0][0],
                                "nombre":   curp_rows[0][1],
                                "paterno":  curp_rows[0][2],
                                "materno":  curp_rows[0][3],
                                "fecnac":   curp_rows[0][4],
                                "cp":       curp_rows[0][5],
                                "candidatos": [
                                    {"curp": r[0], "nombre": r[1], "paterno": r[2],
                                     "materno": r[3], "fecnac": r[4], "cp": r[5]}
                                    for r in curp_rows
                                ],
                            }
            except Exception as e:
                # El cross-link con padrón es best-effort; un fallo no rompe el endpoint
                result["padron_match_error"] = str(e)[:200]

        # Auditoría
        try:
            self._audit(
                session=session, action="view_cfe_servicio",
                endpoint=f"/api/v1/persona/cfe/{num_servicio}",
                method="GET", status_code=200,
                query_summary={"num_servicio": num_servicio},
                results_count=len(rows),
            )
        except Exception:
            pass

        self._json(200, result)

    def _handle_persona_cfe_buscar(self):
        """GET /api/v1/persona/cfe/buscar?nombre=&cp=&division=&limit=

        Búsqueda fuzzy por nombre del titular + CP opcional + división CFE
        opcional. Como la base es heterogénea y no tiene índices, devolvemos
        los primeros N resultados con timeout duro (2s). Cobertura parcial
        esperada (~80% para queries bien formadas); documentado en
        `references/cfe-integration.md`.
        """
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        nombre  = (qs.get("nombre",   [""])[0] or "").strip().upper()
        cp      = (qs.get("cp",       [""])[0] or "").strip().zfill(5)
        division = (qs.get("division", [""])[0] or "").strip().upper()
        try:
            limit = int(qs.get("limit", [str(self.CFE_BUSCAR_DEFAULT_CAP)])[0])
        except (TypeError, ValueError):
            limit = self.CFE_BUSCAR_DEFAULT_CAP
        limit = max(1, min(limit, self.CFE_BUSCAR_MAX_CAP))

        if len(nombre) < 4:
            self._json(400, {"error": "nombre debe tener al menos 4 caracteres"})
            return
        if cp and (len(cp) != 5 or not cp.isdigit()):
            self._json(400, {"error": "cp inválido (5 dígitos)"})
            return

        # Tomar el primer token del nombre como apellido paterno (heurística
        # KYC típica: los CFE escriben "PATERNO MATERNO NOMBRES").
        # Esto convierte "LARA CHAVEZ PERFECTO" en paterno="LARA".
        nombre_parts = nombre.split()
        paterno = nombre_parts[0] if nombre_parts else nombre

        # 2026-08-13: api.cfe_medidor (vista normalizada) tiene columnas
        # "nombre" (titular) — no c10..c14. Adaptamos:
        #   WHERE upper(nombre) LIKE paterno + '%'  (prefijo, usa zone-map)
        where = ["UPPER(TRIM(COALESCE(nombre, ''))) LIKE ?"]
        params = [f"{paterno}%"]
        if cp:
            where.append("cp = ?")
            params.append(cp)
        if division:
            where.append("division = ?")
            params.append(division)
        where_sql = " AND ".join(where)

        rows, err = [], None
        try:
            t0 = time.time()
            sql = f"""
                SELECT numero_servicio, division, zona_cod, zona_nom,
                       agencia_cod, agencia_nom,
                       cp, nombre, direccion, calle_adicional_1,
                       calle_adicional_2, colonia, source_folder
                FROM api.cfe_medidor
                WHERE {where_sql}
                LIMIT ?
            """
            params.append(limit)
            rows = con.execute(sql, params).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            err = str(e)[:200]
            elapsed = None

        cols = ["num_servicio","division","zona_cod","zona_nom",
                "agencia_cod","agencia_nom","cp","nombre",
                "direccion","calle_adicional_1","calle_adicional_2",
                "colonia","source_folder"]
        result = {
            "query": {"nombre": nombre, "cp": cp or None, "division": division or None, "limit": limit},
            "rows": [dict(zip(cols, r)) for r in rows],
            "count": len(rows),
            "elapsed_s": round(elapsed, 3) if elapsed else None,
            "truncated": len(rows) >= limit,
            "error": err,
            "found": bool(rows),
        }

        try:
            self._audit(
                session=session, action="view_cfe_busqueda",
                endpoint="/api/v1/persona/cfe/buscar",
                method="GET", status_code=200,
                query_summary={"paterno_prefix": paterno[:4], "cp": cp or None, "limit": limit},
                results_count=len(rows),
            )
        except Exception:
            pass

        self._json(200, result)

    # 2026-08-13: flujo "coordenadas GPS → dirección → servicios CFE"
    # Implementa CFE_flujo_coordenadas.md:
    #   1. Recibe coordenadas decimales (lat, lon)
    #   2. Geocodifica vía Nominatim/OpenStreetMap → dirección
    #   3. Busca servicios CFE que coincidan con la calle/colonia
    #   4. Devuelve los servicios + flag para exportar CSV
    #
    # Q: ¿Por qué no usar /api/v1/cfe/buscar_domicilio directamente?
    # R: Porque requiere que el usuario sepa la calle. Con coordenadas,
    #    el sistema descubre la dirección automáticamente.
    #
    # Nominatim respeta la política de uso de OSM:
    #   - User-Agent identificable (KYCSearch/1.0 + contacto)
    #   - Rate limit: máx 1 req/seg (aplicado en este handler)
    def _handle_geo_parse(self):
        """GET /api/v1/geo/parse?q=<texto> → {lat, lon, source} | {error}.
        Interpreta par decimal, DMS o link de Google Maps (expande cortos)."""
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        raw = (qs.get("q", [""])[0] or qs.get("url", [""])[0] or "").strip()
        if not raw:
            self._json(400, {"error": "falta parámetro q"})
            return
        res = parse_coord_input(raw)
        if res.get("error"):
            self._json(422, res)
        else:
            self._json(200, res)

    def _handle_cfe_coordenadas(self):
        import urllib.parse as _up
        import urllib.request as _urlreq
        import json as _json
        qs = _up.parse_qs(_up.urlparse(self.path).query)

        # 1. Parsear coordenadas
        try:
            lat = float(qs.get("lat", [""])[0])
            lon = float(qs.get("lon", [""])[0])
        except (TypeError, ValueError):
            self._json(400, {"error": "lat/lon requeridos (decimales, ej 16.8114)"})
            return

        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            self._json(400, {"error": "lat debe estar en [-90,90], lon en [-180,180]"})
            return

        # Coords ≈ (0,0) probablemente son dummy → rechazar
        if abs(lat) < 0.0001 and abs(lon) < 0.0001:
            self._json(400, {"error": "coordenadas (0,0) no son válidas"})
            return

        try:
            limit = int(qs.get("limit", ["25"])[0])
        except (TypeError, ValueError):
            limit = 25
        limit = max(1, min(limit, 100))

        export_csv = qs.get("csv", ["0"])[0] in ("1", "true", "yes")

        # 2. Geocodificación inversa vía Nominatim
        # 2026-08-13: intentar LOCAL primero (sin rate limit, sin internet),
        # fallback al público si falla. Configurable vía env:
        #   NOMINATIM_LOCAL_URL=http://127.0.0.1:8088  (default)
        #   NOMINATIM_PUBLIC_URL=https://nominatim.openstreetmap.org
        # Para desactivar local: NOMINATIM_LOCAL_URL=
        import urllib.parse as _up
        import urllib.request as _urlreq
        import json as _json
        import os as _os
        local_url = _os.environ.get("NOMINATIM_LOCAL_URL", "http://127.0.0.1:8088")
        public_url = _os.environ.get("NOMINATIM_PUBLIC_URL",
                                      "https://nominatim.openstreetmap.org")
        ua = "ArgosOSINT/1.0 (argos-osint.com)"  # TOS OSM, solo para público
        query = f"lat={lat}&lon={lon}&format=jsonv2&zoom=18&addressdetails=1"

        geo = None
        geo_err = None
        geo_source = None  # "local" | "public"
        geo_display_name = ""  # 2026-08-13: display_name completo

        def _extract_geo(candidate):
            """Nominatim /reverse devuelve LISTA de dicts (típicamente 1 elemento).
            Si es lista, tomar el primer dict. Si es dict, usar directo.
            """
            if isinstance(candidate, list):
                if candidate:
                    return candidate[0], (candidate[0].get("display_name") or "")
            elif isinstance(candidate, dict):
                return candidate, (candidate.get("display_name") or "")
            return None, ""

        # Intentar local primero (sin UA — Nominatim local lo ignora)
        if local_url:
            try:
                req = _urlreq.Request(f"{local_url}/reverse?{query}",
                                       headers={"Accept": "application/json"},
                                       method="GET")
                with _urlreq.urlopen(req, timeout=2) as resp:
                    body = resp.read().decode()
                    try:
                        candidate = _json.loads(body)
                        g, dn = _extract_geo(candidate)
                        if g:
                            geo = g
                            geo_display_name = dn
                            geo_source = "local"
                    except _json.JSONDecodeError:
                        geo_err = f"local: json decode error"
            except Exception as e:
                geo_err = f"local: {type(e).__name__}: {str(e)[:80]}"

        # Fallback al público si local falló
        if geo is None and public_url:
            try:
                req = _urlreq.Request(f"{public_url}/reverse?{query}",
                                       headers={"User-Agent": ua,
                                                "Accept": "application/json"},
                                       method="GET")
                with _urlreq.urlopen(req, timeout=10) as resp:
                    body = resp.read().decode()
                    try:
                        candidate = _json.loads(body)
                        g, dn = _extract_geo(candidate)
                        if g:
                            geo = g
                            geo_display_name = dn
                            geo_source = "public"
                    except _json.JSONDecodeError:
                        geo_err = f"{geo_err or ''} | public: json decode error"
            except Exception as e:
                geo_err = f"{geo_err or ''} | public: {type(e).__name__}: {str(e)[:80]}"

        if geo is None:
            self._json(503, {
                "error": "no se pudo geocodificar",
                "detail": geo_err,
                "lat": lat, "lon": lon,
                "fallback": "usar /api/v1/cfe/buscar_domicilio con calle/colonia/cp conocidos"
            })
            return

        addr = geo.get("address", {})
        calle    = (addr.get("road") or addr.get("pedestrian") or
                    addr.get("path") or addr.get("display_name", "")).split(",")[0].strip().upper()
        colonia  = (addr.get("neighbourhood") or addr.get("suburb") or
                    addr.get("quarter") or "").strip().upper()
        cp       = (addr.get("postcode") or "").strip()
        municipio = (addr.get("city") or addr.get("town") or
                     addr.get("village") or addr.get("municipality") or "").strip()
        estado   = (addr.get("state") or "").strip()

        if not (calle or colonia or cp):
            self._json(200, {
                "input": {"lat": lat, "lon": lon},
                "geocoded": geo,
                "geocode_source": geo_source,
                "display_name": geo_display_name,
                "address": {"calle": calle or None, "colonia": colonia or None,
                            "cp": cp or None, "municipio": municipio or None,
                            "estado": estado or None},
                "rows": [],
                "count": 0,
                "found": False,
                "nota": "Nominatim devolvió un punto sin dirección postal; "
                        "no hay con qué buscar en CFE.",
            })
            return

        # 3. Buscar en CFE
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return

        # Si Nominatim dio CP, lo priorizamos (zone-map rápido)
        where, params = [], []
        if calle:
            where.append("""(
                UPPER(TRIM(COALESCE(direccion, ''))) LIKE ? OR
                UPPER(TRIM(COALESCE(calle_adicional_1, ''))) LIKE ? OR
                UPPER(TRIM(COALESCE(calle_adicional_2, ''))) LIKE ?
            )""")
            params.extend([f"%{calle}%"] * 3)
        if colonia:
            where.append("UPPER(TRIM(COALESCE(colonia, ''))) LIKE ?")
            params.append(f"%{colonia}%")
        if cp and len(cp) == 5 and cp.isdigit():
            where.append("cp = ?")
            params.append(cp.zfill(5))
        if not where:
            self._json(200, {
                "input": {"lat": lat, "lon": lon},
                "address": {"calle": calle, "colonia": colonia, "cp": cp},
                "rows": [], "count": 0, "found": False,
                "nota": "Nominatim no dio datos suficientes para buscar.",
            })
            return
        where_sql = " AND ".join(where)
        params.append(limit)

        rows, err, elapsed = [], None, None
        try:
            t0 = time.time()
            sql = f"""
                SELECT numero_servicio, division, zona_cod, zona_nom,
                       agencia_cod, agencia_nom,
                       cp, nombre, direccion, calle_adicional_1,
                       calle_adicional_2, colonia, source_folder
                FROM api.cfe_medidor
                WHERE {where_sql}
                LIMIT ?
            """
            rows = con.execute(sql, params).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            err = str(e)[:200]

        cols = ["num_servicio","division","zona_cod","zona_nom",
                "agencia_cod","agencia_nom","cp","nombre",
                "direccion","calle_adicional_1","calle_adicional_2",
                "colonia","source_folder"]
        cfe_rows = [dict(zip(cols, r)) for r in rows]

        result = {
            "input": {"lat": lat, "lon": lon},
            "geocode_source": geo_source,
            "display_name": geo_display_name,
            "address": {"calle": calle or None, "colonia": colonia or None,
                        "cp": cp or None, "municipio": municipio or None,
                        "estado": estado or None},
            "nominatim_display": geo.get("display_name"),
            "rows": cfe_rows,
            "count": len(cfe_rows),
            "elapsed_s": round(elapsed, 3) if elapsed else None,
            "truncated": len(cfe_rows) >= limit,
            "found": bool(cfe_rows),
            "error": err,
            "nota": ("Si count=0 y cp!=None, intentar con solo cp: "
                     "/api/v1/cfe/buscar_domicilio?cp=" + (cp or "")),
        }

        # 4. Exportación a CSV (opcional, ?csv=1)
        if export_csv and cfe_rows:
            import csv as _csv
            import io as _io
            buf = _io.StringIO()
            w = _csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for row in cfe_rows:
                w.writerow(row)
            csv_data = buf.getvalue()
            result["csv"] = csv_data
            result["csv_size"] = len(csv_data)

        try:
            self._audit(
                session=session, action="view_cfe_coordenadas",
                endpoint="/api/v1/cfe/coordenadas", method="GET", status_code=200,
                query_summary={"lat": round(lat, 4), "lon": round(lon, 4),
                               "cp": cp or None, "limit": limit},
                results_count=len(cfe_rows),
            )
        except Exception:
            pass

        self._json(200, result)

    # 2026-08-06: handler para /api/v1/telcel/buscar?telefono=...
    # Búsqueda por número de teléfono en b_telcel. La base tiene números
    # VARCHAR padded con espacios (ej '5550983677   '). Normalizamos a
    # LIKE %x% sobre los últimos 7-10 dígitos para encontrar la línea.
    def _handle_direccion_candidatos(self):
        """Candidatos de domicilio en el padrón para decisión manual.

        Query params: calle?, ext?, colonia?, cp?, municipio?, entidad?,
        limit? (default 10, max 50), refs? (csv de rowids para traer las
        personas de un candidato ya elegido).
        """
        import urllib.parse as _up
        import fuzzy_direccion as F
        qs = _up.parse_qs(_up.urlparse(self.path).query)

        def g(k):
            return (qs.get(k, [""])[0] or "").strip() or None

        refs_csv = g("refs")
        if refs_csv:
            try:
                refs = [int(r) for r in refs_csv.split(",")[:50]]
            except ValueError:
                self._json(400, {"error": "refs debe ser csv de enteros"})
                return
            self._json(200, {"personas": F.personas_de_refs(refs)})
            return

        if not (g("calle") or g("colonia") or g("cp")):
            self._json(400, {"error": "se requiere calle, colonia o cp"})
            return
        try:
            limit = max(1, min(int(g("limit") or 10), 50))
        except ValueError:
            limit = 10
        try:
            t0 = time.time()
            res = F.candidatos(calle=g("calle"), ext=g("ext"),
                               colonia=g("colonia"), cp=g("cp"),
                               municipio=g("municipio"), entidad=g("entidad"),
                               limit=limit)
            res["elapsed_s"] = round(time.time() - t0, 3)
            self._json(200, res)
        except Exception as e:
            self._json(500, {"error": f"candidatos: {str(e)[:200]}"})

    def _handle_telcel_buscar(self):
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        telefono = (qs.get("telefono", [""])[0] or "").strip()
        try:
            limit = int(qs.get("limit", ["50"])[0])
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))
        # Limpiar el número: dejar solo dígitos
        tel_digits = "".join(c for c in telefono if c.isdigit())
        if len(tel_digits) < 7:
            self._json(400, {"error": "telefono debe tener al menos 7 dígitos"})
            return
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return
        # 2026-08-24: búsqueda EXACTA del número. Antes usaba LIKE %x% con
        # wildcards que matcheaba parcial (6643861 matcheaba 6643861456 y
        # cualquier otro con esos 7 dígitos). Ahora matchea 100% con los
        # últimos 10 dígitos limpios. La base tiene padding con espacios
        # así que usamos REGEXP_REPLACE para quedarnos solo con dígitos
        # y comparamos exacto.
        sql_suffix = tel_digits[-10:] if len(tel_digits) >= 10 else tel_digits
        try:
            t0 = time.time()
            rows = con.execute(f"""
                SELECT rfc_clean, telefono, TRIM(nombre1), TRIM(nombre2),
                       plan_actual, TRIM(marca), TRIM(modelo),
                       TRIM(st_tel), TRIM(st_cta), fecha_activ, fecha_cancel,
                       TRIM(domicilio), TRIM(numero), TRIM(interior),
                       TRIM(colonia), TRIM(ciudad), TRIM(edo), TRIM(cp),
                       archivo_origen
                FROM b_telcel.main.telcel
                WHERE REGEXP_REPLACE(TRIM(telefono), '[^0-9]', '', 'g') = ?
                   OR REGEXP_REPLACE(telefono, '[^0-9]', '', 'g') = ?
                LIMIT ?
            """, [sql_suffix, sql_suffix, limit]).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            self._json(500, {"error": f"telcel lookup: {str(e)[:200]}"})
            return
        cols = ["rfc","telefono","nombre1","nombre2","plan_actual","marca","modelo",
                "estado_linea","estado_cuenta","fecha_activacion","fecha_cancelacion",
                "domicilio","numero","interior","colonia","ciudad","estado","cp",
                "archivo_origen"]
        result = {
            "query": {"telefono_input": telefono, "digits_used": sql_suffix, "limit": limit},
            "rows": [dict(zip(cols, r)) for r in rows],
            "count": len(rows),
            "elapsed_s": round(elapsed, 3),
            "truncated": len(rows) >= limit,
            "found": bool(rows),
            "nota": "Si count=0, el número no está en la base Telcel cargada (9 archivos parquet, cobertura parcial)",
        }
        try:
            self._audit(
                session=session, action="view_telcel_busqueda",
                endpoint="/api/v1/telcel/buscar", method="GET", status_code=200,
                query_summary={"telefono_suffix": sql_suffix[-4:], "limit": limit},
                results_count=len(rows),
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-22: handler para /api/v1/telcel_2/buscar?telefono=...
    # Búsqueda por número en b_telcel_2 (44.6M filas, telcel 46M.db).
    # Misma firma que /api/v1/telcel/buscar. La base nueva tiene telefono
    # como VARCHAR sin padding (datos limpios), así que la búsqueda es exacta
    # sobre los últimos 7-10 dígitos.
    def _handle_telcel_2_buscar(self):
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        telefono = (qs.get("telefono", [""])[0] or "").strip()
        try:
            limit = int(qs.get("limit", ["50"])[0])
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))
        tel_digits = "".join(c for c in telefono if c.isdigit())
        if len(tel_digits) < 7:
            self._json(400, {"error": "telefono debe tener al menos 7 dígitos"})
            return
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return
        sql_suffix = tel_digits[-10:] if len(tel_digits) >= 10 else tel_digits
        session = self._require_session()
        try:
            t0 = time.time()
            # 2026-08-24: match EXACTO por teléfono (antes era LIKE %x%).
            rows = con.execute(f"""
                SELECT rfc_clean, telefono, TRIM(nombre1), TRIM(nombre2),
                       plan_actual, TRIM(marca), TRIM(modelo),
                       TRIM(domicilio), TRIM(colonia), TRIM(ciudad),
                       TRIM(edo), TRIM(cp),
                       archivo_origen
                FROM b_telcel_2.telcel_46m_proc
                WHERE REGEXP_REPLACE(TRIM(telefono), '[^0-9]', '', 'g') = ?
                   OR REGEXP_REPLACE(telefono, '[^0-9]', '', 'g') = ?
                LIMIT ?
            """, [sql_suffix, sql_suffix, limit]).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            self._json(500, {"error": f"telcel_2 lookup: {str(e)[:200]}"})
            return
        cols = ["rfc","telefono","nombre1","nombre2","plan_actual","marca","modelo",
                "domicilio","colonia","ciudad","estado","cp","archivo_origen"]
        result = {
            "query": {"telefono_input": telefono, "digits_used": sql_suffix, "limit": limit},
            "rows": [dict(zip(cols, r)) for r in rows],
            "count": len(rows),
            "elapsed_s": round(elapsed, 3),
            "truncated": len(rows) >= limit,
            "found": bool(rows),
            "nota": "Búsqueda en telcel_2 (44.6M filas). La base es 'telcel 46M.db' con cobertura ampliada vs /api/v1/telcel/buscar.",
        }
        try:
            self._audit(
                session=session, action="view_telcel_2_busqueda",
                endpoint="/api/v1/telcel_2/buscar", method="GET", status_code=200,
                query_summary={"telefono_suffix": sql_suffix[-4:], "limit": limit},
                results_count=len(rows),
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-06: handler para /api/v1/att/buscar?telefono=...
    # Búsqueda por número de teléfono en b_att (1M de registros).
    # ATT tiene dos campos: tel1 (fijo) y celular.
    def _handle_att_buscar(self):
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        telefono = (qs.get("telefono", [""])[0] or "").strip()
        try:
            limit = int(qs.get("limit", ["50"])[0])
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))
        tel_digits = "".join(c for c in telefono if c.isdigit())
        if len(tel_digits) < 7:
            self._json(400, {"error": "telefono debe tener al menos 7 dígitos"})
            return
        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return
        sql_suffix = tel_digits[-10:] if len(tel_digits) >= 10 else tel_digits
        try:
            t0 = time.time()
            # 2026-08-24: match EXACTO por teléfono (antes era LIKE %x%).
            # ATT tiene dos campos: tel1 (fijo) y celular. La normalización
            # con REGEXP_REPLACE quita caracteres no numéricos antes de comparar.
            rows = con.execute(f"""
                SELECT rfc_clean, TRIM(pat), TRIM(may), TRIM(nombres),
                       TRIM(tel1), TRIM(celular),
                       TRIM(direccion), TRIM(interior), TRIM(exterior),
                       TRIM(colonia), TRIM(municipio), estado_origen,
                       archivo_origen
                FROM b_att.main.att
                WHERE REGEXP_REPLACE(TRIM(tel1), '[^0-9]', '', 'g') = ?
                   OR REGEXP_REPLACE(TRIM(celular), '[^0-9]', '', 'g') = ?
                   OR REGEXP_REPLACE(tel1, '[^0-9]', '', 'g') = ?
                   OR REGEXP_REPLACE(celular, '[^0-9]', '', 'g') = ?
                LIMIT ?
            """, [sql_suffix, sql_suffix, sql_suffix, sql_suffix, limit]).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            self._json(500, {"error": f"att lookup: {str(e)[:200]}"})
            return
        cols = ["rfc","paterno","materno","nombres","telefono_fijo","celular",
                "direccion","num_interior","num_exterior","colonia","municipio",
                "estado","archivo_origen"]
        result = {
            "query": {"telefono_input": telefono, "digits_used": sql_suffix, "limit": limit},
            "rows": [dict(zip(cols, r)) for r in rows],
            "count": len(rows),
            "elapsed_s": round(elapsed, 3),
            "truncated": len(rows) >= limit,
            "found": bool(rows),
            "nota": "Si count=0, el número no está en la base ATT cargada (1M de registros, cobertura parcial)",
        }
        try:
            self._audit(
                session=session, action="view_att_busqueda",
                endpoint="/api/v1/att/buscar", method="GET", status_code=200,
                query_summary={"telefono_suffix": sql_suffix[-4:], "limit": limit},
                results_count=len(rows),
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-06: handler para /api/v1/cfe/buscar_domicilio?calle=&colonia=&cp=
    # Búsqueda de medidores CFE por dirección (sin num_servicio). Útil para
    # confirmar un domicilio conocido: el padrón CFE tiene num_servicio +
    # dirección, y a partir de ahí se puede inferir el titular si la dirección
    # es de una casa, o detectar anomalías (mismo domicilio con muchos
    # medidores = edificio, fraccionamiento, etc.).
    #
    # ATENCIÓN: la búsqueda es fuzzy (LIKE %x%) sobre 66M de filas y tarda
    # varios segundos. Cap default 25, max 100. Recomendable pasar SIEMPRE
    # cp (5 dígitos) para acotar el resultado.

    def _handle_issste_buscar(self):
        """GET /api/v1/issste/buscar?nombre=&paterno=&materno=&sexo=&limit=&regex=

        Búsqueda en api.issste_empleado (2.7M filas del padrón ISSSTE).
        Al menos uno de (paterno) es obligatorio. Búsqueda por
        paterno LIKE %x% y nombre LIKE %x% (case-insensitive).

        2026-08-13: integración issste_v1.duckdb en runtime. Sin RFC/CURP
        (el padrón es solo nombre + estructura organizacional).
        2026-08-14: soporte regex=1 para búsqueda PCRE.
        """
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        nombre   = (qs.get("nombre",   [""])[0] or "").strip().upper()
        paterno  = (qs.get("paterno",  [""])[0] or "").strip().upper()
        materno  = (qs.get("materno",  [""])[0] or "").strip().upper()
        sexo     = (qs.get("sexo",     [""])[0] or "").strip().upper()
        regex    = (qs.get("regex",    ["0"])[0] or "0").strip() == "1"
        try:
            limit = int(qs.get("limit", ["50"])[0])
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 100))

        if not (paterno or nombre or materno):
            self._json(400, {"error": "se requiere al menos uno: paterno, nombre, materno"})
            return

        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return

        where = []
        params = []
        if regex:
            if paterno:
                where.append("regexp_matches(paterno, ?)")
                params.append(paterno)
            if nombre:
                where.append("regexp_matches(nombres, ?)")
                params.append(nombre)
            if materno:
                where.append("regexp_matches(materno, ?)")
                params.append(materno)
        else:
            if paterno:
                where.append("paterno LIKE ?")
                params.append(f"%{paterno}%")
            if nombre:
                where.append("nombres LIKE ?")
                params.append(f"%{nombre}%")
            if materno:
                where.append("materno LIKE ?")
                params.append(f"%{materno}%")
        if sexo and sexo in ("H", "M"):
            where.append("sexo = ?")
            params.append(sexo)
        where_sql = " AND ".join(where) if where else "1=1"
        params.append(limit)

        rows, err, elapsed = [], None, None
        try:
            t0 = time.time()
            sql = f"""
                SELECT id, paterno, materno, nombres,
                       cargo, sexo, sueldo,
                       ramo, entidad, modalidad, sector, estado
                FROM api.issste_empleado
                WHERE {where_sql}
                ORDER BY sueldo DESC NULLS LAST
                LIMIT ?
            """
            rows = con.execute(sql, params).fetchall()
            elapsed = time.time() - t0
        except Exception as e:
            err = str(e)[:200]

        cols = ["id","paterno","materno","nombres","cargo",
                "sexo","sueldo","ramo","entidad","modalidad",
                "sector","estado"]
        iss_rows = [dict(zip(cols, r)) for r in rows]

        # 2026-08-14: filtro IA opcional. Si ai=1 y hay paterno/nombre del
        # sujeto conocido, la IA determina cuáles matches realmente corresponden.
        ai_analysis = None
        if qs.get("ai", ["0"])[0] == "1" and iss_rows:
            subj = {
                "paterno": paterno or None,
                "materno": materno or None,
                "nombre":  nombre or None,
                "curp":    (qs.get("curp", [""])[0] or "").strip().upper() or None,
                "rfc":     (qs.get("rfc",  [""])[0] or "").strip().upper() or None,
            }
            subj = {k: v for k, v in subj.items() if v}
            if subj:
                ai_analysis = _ai_filter_matches(subj, iss_rows, fuente="issste")
                if not ai_analysis.get("skipped"):
                    iss_rows = ai_analysis["matches_filtrados"]

        result = {
            "query": {"paterno": paterno or None, "nombre": nombre or None,
                      "materno": materno or None, "sexo": sexo or None,
                      "regex": regex, "limit": limit,
                      "ai": ai_analysis is not None},
            "rows": iss_rows,
            "count": len(iss_rows),
            "elapsed_s": round(elapsed, 3) if elapsed else None,
            "truncated": len(iss_rows) >= limit,
            "found": bool(iss_rows),
            "ai_analysis": ai_analysis,
            "error": err,
            "nota": "ISSSTE = padrón de empleados federales. 2.7M filas, "
                    "sin RFC/CURP/dirección. Útil para confirmar employment "
                    "en sector público.",
        }
        try:
            self._audit(
                session=session, action="view_issste_search",
                endpoint="/api/v1/issste/buscar", method="GET", status_code=200,
                query_summary={"paterno_prefix": paterno[:6],
                               "nombre_prefix": nombre[:6], "limit": limit},
                results_count=len(rows),
            )
        except Exception:
            pass
        self._json(200, result)

    def _handle_repuve_buscar(self):
        """GET /api/v1/repuve/buscar?rfc=&placa=&nombre=&no_serie=&limit=

        Búsqueda directa en api.repuve_de_persona (1.7M vehículos).
        Cualquier combinación de filtros es válida. Si no se pasa ninguno,
        devuelve 400.

        Args:
            rfc:      RFC exacto (PF13/PM12/PF10/PM10) — match exacto
            placa:    Placa exacta (uppercase) — match exacto
            no_serie: VIN (Vehicle Identification Number) — match exacto
            nombre:   Nombre del propietario (LIKE case-insensitive)
            limit:    1-500 (default 50)

        Cada fila devuelta incluye: rfc, placa, no_serie, marca, modelo,
        color, tipo, uso, propietario, direccion_propietario,
        telefono_propietario, rfc_kind.
        """
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        rfc      = (qs.get("rfc",      [""])[0] or "").strip().upper()
        placa    = (qs.get("placa",    [""])[0] or "").strip().upper()
        no_serie = (qs.get("no_serie", [""])[0] or "").strip().upper()
        nombre   = (qs.get("nombre",   [""])[0] or "").strip()
        try:
            limit = int(qs.get("limit", ["50"])[0])
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 500))

        if not (rfc or placa or no_serie or nombre):
            self._json(400, {"error": "se requiere al menos uno: rfc, placa, no_serie, nombre"})
            return

        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return

        where, params = [], []
        if rfc:
            where.append("rfc = ?")
            params.append(rfc)
        if placa:
            where.append("UPPER(TRIM(placa)) = ?")
            params.append(placa)
        if no_serie:
            where.append("UPPER(TRIM(no_serie)) = ?")
            params.append(no_serie)
        if nombre:
            where.append("UPPER(TRIM(propietario)) LIKE ?")
            params.append(f"%{nombre.upper()}%")
        where_sql = " AND ".join(where) if where else "1=1"
        params.append(limit)

        rows, err, elapsed = [], None, None
        try:
            t0 = time.time()
            sql = f"""
                SELECT rfc, placa, no_serie, marca, modelo, color,
                       tipo, uso, propietario, direccion_propietario,
                       telefono_propietario, rfc_kind
                FROM api.repuve_de_persona
                WHERE {where_sql}
                LIMIT ?
            """
            rows = con.execute(sql, params).fetchall()
            elapsed = time.time() - t0
        except Exception as e:
            err = str(e)[:200]

        cols = ["rfc","placa","no_serie","marca","modelo","color",
                "tipo","uso","propietario","direccion_propietario",
                "telefono_propietario","rfc_kind"]
        repuve_rows = [dict(zip(cols, r)) for r in rows]

        result = {
            "query": {"rfc": rfc or None, "placa": placa or None,
                      "no_serie": no_serie or None, "nombre": nombre or None,
                      "limit": limit},
            "rows": repuve_rows,
            "count": len(repuve_rows),
            "elapsed_s": round(elapsed, 3) if elapsed else None,
            "truncated": len(repuve_rows) >= limit,
            "found": bool(repuve_rows),
            "error": err,
            "nota": "REPUVE = padrón vehicular nacional. 1.7M vehículos, "
                    "100% cobertura en placa/VIN/marca/propietario. "
                    "Útil para confirmar ownership y cruzar con dirección "
                    "del titular para clusters familiares.",
        }
        session = self._require_session()
        try:
            self._audit(
                session=session, action="view_repuve_search",
                endpoint="/api/v1/repuve/buscar", method="GET", status_code=200,
                duration_ms=int(elapsed * 1000) if elapsed else None,
                query_summary={"rfc": rfc[:6] if rfc else None,
                               "placa": placa[:4] if placa else None,
                               "limit": limit},
                results_count=len(repuve_rows),
            )
        except Exception:
            pass
        self._json(200, result)

    def _handle_cfe_buscar_por_nombre(self):
        """GET /api/v1/cfe/buscar_por_nombre?nombre=&paterno=&materno=&regex=&limit=

        Búsqueda en api.cfe_medidor (66M filas) por nombre del titular
        con soporte de regex PCRE (PostgreSQL/DuckDB syntax).

        Sin regex: LIKE case-insensitive (rápido).
        Con regex: regex_matches() case-sensitive por defecto.

        Args:
            nombre: nombre(s) del titular (LIKE o regex según flag)
            paterno: apellido paterno
            materno: apellido materno
            regex: '1' para activar regex en lugar de LIKE
            limit: 1-100 (default 25)
        """
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        nombre  = (qs.get("nombre",  [""])[0] or "").strip()
        paterno = (qs.get("paterno", [""])[0] or "").strip()
        materno = (qs.get("materno", [""])[0] or "").strip()
        regex   = (qs.get("regex",   ["0"])[0] or "0").strip() == "1"
        try:
            limit = int(qs.get("limit", ["25"])[0])
        except (TypeError, ValueError):
            limit = 25
        limit = max(1, min(limit, 100))

        if not (nombre or paterno or materno):
            self._json(400, {"error": "se requiere al menos uno: nombre, paterno, materno"})
            return

        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return

        where, params = [], []
        if regex:
            # DuckDB regexp_matches() — case-sensitive por defecto.
            # Si el usuario pasa (?i) se activa case-insensitive.
            # NOTA: DuckDB no soporta \b (word boundary). Usar patrón simple.
            # CFE solo tiene columna `nombre` (apellidos+nombre concatenados).
            if nombre:
                where.append("regexp_matches(nombre, ?)")
                params.append(nombre)
            if paterno:
                where.append("regexp_matches(nombre, ?)")
                params.append(paterno)
            if materno:
                where.append("regexp_matches(nombre, ?)")
                params.append(materno)
        else:
            if nombre:
                where.append("UPPER(TRIM(nombre)) LIKE ?")
                params.append(f"%{nombre.upper()}%")
            if paterno:
                where.append("UPPER(TRIM(nombre)) LIKE ?")
                params.append(f"%{paterno.upper()}%")
            if materno:
                where.append("UPPER(TRIM(nombre)) LIKE ?")
                params.append(f"%{materno.upper()}%")
        where_sql = " AND ".join(where) if where else "1=1"
        params.append(limit)

        rows, err, elapsed = [], None, None
        try:
            t0 = time.time()
            sql = f"""
                SELECT numero_servicio, division, zona_cod, zona_nom,
                       agencia_cod, agencia_nom,
                       cp, nombre, direccion, calle_adicional_1,
                       calle_adicional_2, colonia, source_folder
                FROM api.cfe_medidor
                WHERE {where_sql}
                LIMIT ?
            """
            rows = con.execute(sql, params).fetchall()
            elapsed = time.time() - t0
        except duckdb.Error as e:
            err = str(e)[:200]

        cols = ["num_servicio","division","zona_cod","zona_nom",
                "agencia_cod","agencia_nom","cp","nombre",
                "direccion","calle_adicional_1","calle_adicional_2",
                "colonia","source_folder"]
        cfe_rows = [dict(zip(cols, r)) for r in rows]

        # 2026-08-14: filtro IA opcional. Si ai=1 y hay paterno/nombre del
        # sujeto conocido, lo pasamos al cliente y la IA determina cuáles
        # matches realmente corresponden.
        ai_analysis = None
        if qs.get("ai", ["0"])[0] == "1" and cfe_rows:
            # Construir subject mínimo desde query params (sin sesión)
            subj = {
                "paterno": paterno or None,
                "materno": materno or None,
                "nombre":  nombre or None,
                "curp":    (qs.get("curp", [""])[0] or "").strip().upper() or None,
                "rfc":     (qs.get("rfc",  [""])[0] or "").strip().upper() or None,
                "cp":      (qs.get("sujeto_cp", [""])[0] or "").strip() or None,
            }
            subj = {k: v for k, v in subj.items() if v}
            if subj:
                ai_analysis = _ai_filter_matches(subj, cfe_rows, fuente="cfe")
                # Reemplazar rows con la versión enriquecida por IA
                if not ai_analysis.get("skipped"):
                    cfe_rows = ai_analysis["matches_filtrados"]

        result = {
            "query": {"nombre": nombre or None, "paterno": paterno or None,
                      "materno": materno or None, "regex": regex,
                      "limit": limit, "ai": ai_analysis is not None},
            "rows": cfe_rows,
            "count": len(cfe_rows),
            "found": bool(cfe_rows),
            "truncated": len(cfe_rows) >= limit,
            "ai_analysis": ai_analysis,
            "elapsed_s": round(elapsed, 3) if elapsed else None,
            "error": err,
            "nota": ("regex_matches() PCRE de DuckDB. "
                     "Use (?i) para case-insensitive. "
                     "66M filas, LIMIT default 25 max 100.") if regex else
                    ("LIKE %x% case-insensitive. "
                     "Para regex, agregar &regex=1 (PCRE DuckDB)."),
        }
        try:
            self._audit(
                session=session, action="view_cfe_buscar_por_nombre",
                endpoint="/api/v1/cfe/buscar_por_nombre", method="GET", status_code=200,
                query_summary={"paterno_prefix": paterno[:6],
                               "regex": regex, "limit": limit},
                results_count=len(cfe_rows),
            )
        except Exception:
            pass
        self._json(200, result)

    def _handle_cfe_buscar_domicilio(self):
        """GET /api/v1/cfe/buscar_domicilio?calle=&colonia=&cp=&division=&limit=

        Wrapper HTTP de _search_cfe_by_domicilio (lógica reusable).
        2026-08-13: cp "00000" o vacío se considera como no-provisto
        (zfill convertía "" a "00000", lo que hacía pasar el check).
        """
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        calle    = (qs.get("calle",    [""])[0] or "").strip().upper()
        colonia  = (qs.get("colonia",  [""])[0] or "").strip().upper()
        cp_raw   = (qs.get("cp",       [""])[0] or "").strip()
        cp       = cp_raw.zfill(5) if cp_raw else ""
        division = (qs.get("division", [""])[0] or "").strip().upper()
        try:
            limit = int(qs.get("limit", ["25"])[0])
        except (TypeError, ValueError):
            limit = 25
        limit = max(1, min(limit, 100))

        if not (calle or colonia or (cp and cp != "00000")):
            self._json(400, {"error": "se requiere al menos uno: calle, colonia, cp"})
            return
        if cp and cp != "00000" and (len(cp) != 5 or not cp.isdigit()):
            self._json(400, {"error": "cp inválido (5 dígitos)"})
            return
        if len(calle) < 3 and len(colonia) < 3 and not (cp and cp != "00000"):
            self._json(400, {"error": "calle o colonia deben tener al menos 3 caracteres"})
            return

        result = _search_cfe_by_domicilio(
            calle=calle, colonia=colonia, cp=cp,
            division=division, limit=limit,
        )
        try:
            self._audit(
                session=session, action="view_cfe_domicilio",
                endpoint="/api/v1/cfe/buscar_domicilio", method="GET", status_code=200,
                query_summary={"calle_prefix": calle[:6], "colonia_prefix": colonia[:6],
                               "cp": cp or None, "limit": limit},
                results_count=result["count"],
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-06: análisis de familia.
    # GET /api/v1/familia/mapa?paterno=&materno=&estado=&ciudad=&nombre=&limit=
    #
    # Algoritmo:
    #   1) Recolecta personas con `paterno` (y opcionalmente `materno`) de:
    #      - b_att (pat + may exactos, devuelve celular/dirección)
    #      - b_telcel (nombre2 contiene paterno+materno)
    #      - b_repuve (nom_prop_fix contiene paterno)
    #   2) Normaliza cada dirección: (estado_upper, ciudad_upper,
    #      colonia_upper, direccion_upper) y agrupa por esa tupla.
    #   3) Devuelve clusters con >= 2 personas en la misma dirección
    #      (típico de familias, roommates, empresa familiar).
    #   4) Si el usuario pasa `nombre` (opcional), también busca en el
    #      padrón INE local por (paterno + materno + nombre LIKE %x%) y
    #      devuelve los matches con su curp/domicilio del padrón. Esto
    #      permite confirmar si las personas del cluster son ciudadanos
    #      registrados y obtener su domicilio oficial.
    def _handle_familia_mapa(self):
        import urllib.parse as _up
        from collections import defaultdict
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        paterno = (qs.get("paterno", [""])[0] or "").strip().upper()
        materno = (qs.get("materno", [""])[0] or "").strip().upper()
        nombre  = (qs.get("nombre",  [""])[0] or "").strip()
        curp_in = (qs.get("curp",    [""])[0] or "").strip().upper()
        estado_filter = (qs.get("estado",  [""])[0] or "").strip().upper()
        ciudad_filter = (qs.get("ciudad",  [""])[0] or "").strip().upper()
        try:
            limit_per_base = int(qs.get("limit", ["500"])[0])
        except (TypeError, ValueError):
            limit_per_base = 500
        limit_per_base = max(50, min(limit_per_base, 5000))

        # Si pasaron curp, sacar los datos del sujeto del padrón para
        # auto-completar paterno/materno/estado si faltan. Esto permite
        # llamar al endpoint con solo ?curp=XXXX y que el sistema arme
        # automáticamente los apellidos del sujeto.
        if curp_in and len(curp_in) == 18:
            try:
                from config import config
                db_path = getattr(config, "padron_db_path", "ine.duckdb")
                pc = duckdb.connect(db_path, read_only=True)
                try:
                    # La columna de entidad en el padrón es `e` (clave
                    # numérica), NO `estado_nombre`. Hacemos el lookup
                    # del estado vía SEPOMEX con el CP después.
                    row = pc.execute("""
                        SELECT paterno, materno, fecnac, cp, e
                        FROM padron WHERE curp = ? LIMIT 1
                    """, [curp_in]).fetchone()
                    if row:
                        if not paterno and row[0]:
                            paterno = row[0].upper()
                        if not materno and row[1]:
                            materno = row[1].upper()
                        if not fecnac and row[2]:
                            fecnac = row[2]
                        if not estado_filter:
                            # Buscar estado_nombre desde SEPOMEX con el CP
                            try:
                                import sqlite3 as _sq
                                _sep = _sq.connect(str(GEO_DB))
                                _r = _sep.execute(
                                    "SELECT estado FROM cp WHERE cp = ? LIMIT 1",
                                    [str(row[3] or "")]
                                ).fetchone()
                                _sep.close()
                                if _r:
                                    estado_filter = _r[0].upper()
                            except Exception:
                                pass
                finally:
                    pc.close()
            except Exception:
                pass

        if len(paterno) < 3:
            self._json(400, {"error": "paterno debe tener al menos 3 caracteres (o pasar ?curp= de 18 chars)"})
            return

        con = _init_extended_con()
        if con is None:
            self._json(503, {"error": "extendido no inicializado"})
            return

        # Personas unificadas: cada entry es un dict con
        # {fuente, rfc, nombre_completo, direccion, colonia, ciudad, estado}
        personas = []

        # ── 1) ATT (mejor calidad: tiene paterno+materno+nombres separados) ──
        try:
            t0 = time.time()
            sql = """
                SELECT rfc_clean, TRIM(nombres), TRIM(pat), TRIM(may),
                       TRIM(celular), TRIM(tel1),
                       UPPER(TRIM(COALESCE(direccion,''))) as dir,
                       UPPER(TRIM(COALESCE(colonia,''))) as col,
                       UPPER(TRIM(COALESCE(municipio,''))) as ciu,
                       UPPER(COALESCE(estado,'')) as edo
                FROM b_att.main.att
                WHERE UPPER(TRIM(pat)) = ?
                  """ + ("AND UPPER(TRIM(may)) = ? " if materno else "") + """
                LIMIT ?
            """
            params = [paterno] + ([materno] if materno else []) + [limit_per_base]
            for r in con.execute(sql, params).fetchall():
                personas.append({
                    "fuente": "att", "rfc": r[0],
                    "nombre": f"{r[1]} {r[2]} {r[3]}".strip(),
                    "telefono": (r[4] or r[5] or "").strip(),
                    "direccion": r[6], "colonia": r[7], "ciudad": r[8], "estado": r[9],
                })
            elapsed_att = time.time() - t0
        except duckdb.Error as e:
            elapsed_att = None
            self._audit_meta("att", str(e)[:200])

        # ── 2) TELCEL (nombre2 = "PATERNO MATERNO", nombre1 = nombres) ──
        try:
            t0 = time.time()
            if materno:
                # paterno + materno en nombre2; la base guarda "PATERNO MATERNO"
                # en cualquier orden, así que probamos ambas
                sql = """
                    SELECT rfc_clean, telefono, TRIM(nombre1), TRIM(nombre2),
                           UPPER(TRIM(COALESCE(domicilio,''))) as dir,
                           UPPER(TRIM(COALESCE(colonia,''))) as col,
                           UPPER(TRIM(COALESCE(ciudad,''))) as ciu,
                           UPPER(TRIM(COALESCE(edo,''))) as edo
                    FROM b_telcel.main.telcel
                    WHERE (UPPER(TRIM(nombre2)) = ? OR UPPER(TRIM(nombre2)) = ?
                           OR UPPER(TRIM(nombre2)) LIKE ? OR UPPER(TRIM(nombre2)) LIKE ?)
                    LIMIT ?
                """
                params = [f"{paterno} {materno}", f"{materno} {paterno}",
                          f"%{paterno}%{materno}%", f"%{materno}%{paterno}%",
                          limit_per_base]
            else:
                sql = """
                    SELECT rfc_clean, telefono, TRIM(nombre1), TRIM(nombre2),
                           UPPER(TRIM(COALESCE(domicilio,''))) as dir,
                           UPPER(TRIM(COALESCE(colonia,''))) as col,
                           UPPER(TRIM(COALESCE(ciudad,''))) as ciu,
                           UPPER(TRIM(COALESCE(edo,''))) as edo
                    FROM b_telcel.main.telcel
                    WHERE UPPER(TRIM(nombre2)) LIKE ?
                    LIMIT ?
                """
                params = [f"%{paterno}%", limit_per_base]
            for r in con.execute(sql, params).fetchall():
                # r[3] = nombre2 (PATERNO MATERNO). Lo limpiamos para no
                # contaminar el match: si nombre2 no contiene paterno, skip.
                nom2 = (r[3] or "").upper()
                if paterno not in nom2:
                    continue
                if materno and materno not in nom2:
                    continue
                personas.append({
                    "fuente": "telcel", "rfc": r[0],
                    "telefono": (r[1] or "").strip(),
                    "nombre": f"{(r[2] or '').strip()} {(r[3] or '').strip()}".strip(),
                    "direccion": r[4], "colonia": r[5], "ciudad": r[6], "estado": r[7],
                })
            elapsed_telcel = time.time() - t0
        except duckdb.Error as e:
            elapsed_telcel = None
            self._audit_meta("telcel", str(e)[:200])

        # ── 3) REPUVE (nom_prop_fix = "PATERNO MATERNO NOMBRES") ──
        try:
            t0 = time.time()
            sql = """
                SELECT rfc_clean, TRIM(nom_prop_fix), TRIM(dir_prop_fix),
                       TRIM(tel_prop)
                FROM b_repuve.main.repuve
                WHERE UPPER(nom_prop_fix) LIKE ?
                LIMIT ?
            """
            params = [f"%{paterno}%", limit_per_base]
            for r in con.execute(sql, params).fetchall():
                nom = (r[1] or "").upper()
                if materno and materno not in nom:
                    continue
                dir_fix = r[2] or ""
                # El dir_prop_fix es una sola string; no tiene separados
                # ciudad/estado. Tratamos toda la string como "direccion".
                personas.append({
                    "fuente": "repuve", "rfc": r[0],
                    "nombre": (r[1] or "").strip(),
                    "telefono": (r[3] or "").strip(),
                    "direccion": dir_fix.upper(), "colonia": "", "ciudad": "", "estado": "",
                })
            elapsed_repuve = time.time() - t0
        except duckdb.Error as e:
            elapsed_repuve = None
            self._audit_meta("repuve", str(e)[:200])

        # ── 4) Aplicar filtros de estado/ciudad si los pasaron ──
        if estado_filter or ciudad_filter:
            personas_filtradas = []
            for p in personas:
                if estado_filter and p["estado"] and estado_filter not in p["estado"]:
                    continue
                if ciudad_filter and p["ciudad"] and ciudad_filter not in p["ciudad"]:
                    continue
                personas_filtradas.append(p)
            personas = personas_filtradas

        # ── 5) Agrupar por (estado, ciudad, colonia, direccion) ──
        clusters_dict = defaultdict(list)
        for p in personas:
            # key: si no hay direccion, agrupar por ciudad+colonia nada más
            dir_key = p["direccion"] or "(sin direccion)"
            col_key = p["colonia"] or "(sin colonia)"
            ciu_key = p["ciudad"] or "(sin ciudad)"
            edo_key = p["estado"] or "(sin estado)"
            # En repuve, direccion trae toda la dirección; lo que nos importa
            # es agrupar gente en la misma zona. Para repuve usamos ciudad=dir
            # para no romper la agrupación.
            if p["fuente"] == "repuve":
                ciu_key = "(repuve_solo_dir)"
            key = (edo_key, ciu_key, col_key, dir_key)
            clusters_dict[key].append(p)

        # ── 6) Devolver solo clusters con >= 2 personas ──
        clusters = []
        for (edo, ciu, col, direc), grupo in clusters_dict.items():
            if len(grupo) < 2:
                continue
            # Dedup por (rfc, telefono) — una persona puede aparecer varias
            # veces (varias líneas telcel, varios vehículos)
            seen = set()
            uniq = []
            for p in grupo:
                k = (p["rfc"], p["telefono"])
                if k in seen:
                    continue
                seen.add(k)
                uniq.append(p)
            if len(uniq) < 2:
                continue
            # Si el cluster no tiene ciudad (caso repuve) y tampoco estado,
            # lo descartamos porque no es analizable geográficamente.
            if ciu == "(repuve_solo_dir)" and not direc.strip():
                continue
            # Ordenar las fuentes preferentemente
            fuentes = sorted({p["fuente"] for p in uniq})
            clusters.append({
                "estado": edo,
                "ciudad": ciu,
                "colonia": col,
                "direccion": direc,
                "personas": uniq,
                "n_personas_unicas": len(uniq),
                "fuentes": fuentes,
                "rfcs_unicos": sorted({p["rfc"] for p in uniq if p["rfc"]}),
            })

        # Ordenar clusters por tamaño (mayor primero)
        clusters.sort(key=lambda c: c["n_personas_unicas"], reverse=True)

        # ── 7) Si pasaron `nombre` o `curp`, cruzar con el padrón local ──
        # El padrón principal (ine.duckdb) NO está attacheado a la conexión
        # extendida, así que abrimos una conexión efímera como hace
        # _find_sujeto(). Adicionalmente cruzamos con SEPOMEX (geo.db) para
        # obtener los nombres legibles de estado/municipio/ciudad a partir
        # del CP.
        # 2026-08-06: también agrupamos los matches del padrón por dirección
        # para detectar clusters familiares directos del padrón (mismo
        # apellido+materno en la misma calle+dirección, sin pasar por
        # att/telcel/repuve). Esto es especialmente útil cuando la persona
        # del padrón NO aparece en las bases externas, pero sus familiares sí.
        # 2026-08-06: si se pasó `curp`, además mapeamos los familiares
        # del padre y madre (sus clusters respectivos) usando los
        # apellidos paterno del padre y materno de la madre.
        padre_clusters = []
        madre_clusters  = []
        padre_meta = None
        madre_meta  = None
        padron_matches = []
        padron_clusters = []
        if paterno:
            # ── Conexión única al padrón que se reutiliza en TODAS
            # las sub-queries (padron_matches, padron_clusters,
            # padre_meta, madre_meta, padre_clusters, madre_clusters,
            # lookup inicial con curp). El bug original era que se
            # abría una conexión `pc` para el lookup inicial y luego
            # se cerraba, dejando sin conexión al resto del bloque.
            pad_con = None
            sepomex_cp = {}  # también movido aquí para no cargarlo 2 veces
            try:
                from config import config
                db_path = getattr(config, "padron_db_path", "ine.duckdb")
                pad_con = duckdb.connect(db_path, read_only=True)
                # Cargar SEPOMEX una sola vez (se usa en múltiples bloques)
                try:
                    import sqlite3
                    _sep = sqlite3.connect(str(GEO_DB))
                    for r in _sep.execute(
                        "SELECT cp, estado, municipio FROM cp"
                    ).fetchall():
                        sepomex_cp[str(r[0])] = {
                            "estado_nombre": r[1],
                            "municipio_nombre": r[2],
                        }
                    _sep.close()
                except Exception:
                    pass
            except Exception as e:
                self._json(500, {"error": f"padron connect: {str(e)[:200]}"})
                return

            try:
                from config import config
                db_path = getattr(config, "padron_db_path", "ine.duckdb")
                # Sujeto del padrón: si pasaron curp, lo cargamos una vez
                sujeto_pad = None
                if curp_in and len(curp_in) == 18:
                    pc = duckdb.connect(db_path, read_only=True)
                    try:
                        row = pc.execute("""
                            SELECT curp, nombre, paterno, materno, fecnac, edad, sexo,
                                   calle, ext, colonia, cp, e, d, m, s
                            FROM padron WHERE curp = ? LIMIT 1
                        """, [curp_in]).fetchone()
                        if row:
                            cols = [d[0] for d in pc.description]
                            sujeto_pad = dict(zip(cols, row))
                    finally:
                        pc.close()
                # Cargamos SEPOMEX
                try:
                    import sqlite3
                    _sep = sqlite3.connect(str(GEO_DB))
                    for r in _sep.execute(
                        "SELECT cp, estado, municipio FROM cp"
                    ).fetchall():
                        sepomex_cp[str(r[0])] = {
                            "estado_nombre": r[1],
                            "municipio_nombre": r[2],
                        }
                    _sep.close()
                except Exception:
                    pass

                    # Si pasaron nombre, filtrar por nombre (búsqueda dirigida).
                    # Si NO, traer TODOS los del apellido (clustering exhaustivo).
                    if nombre:
                        nombre_l = nombre.strip().upper()
                        sql_pad = """
                            SELECT curp, nombre, paterno, materno, fecnac, sexo, edad,
                                   calle, "int", ext, colonia, cp, e, d, m, s
                            FROM padron
                            WHERE paterno = ?
                              """ + ("AND materno = ? " if materno else "") + """
                              AND UPPER(nombre) LIKE ?
                            LIMIT 50
                        """
                        pparams = [paterno]
                        if materno:
                            pparams.append(materno)
                        pparams.append(f"%{nombre_l}%")
                    else:
                        sql_pad = """
                            SELECT curp, nombre, paterno, materno, fecnac, sexo, edad,
                                   calle, "int", ext, colonia, cp, e, d, m, s
                            FROM padron
                            WHERE paterno = ?
                              """ + ("AND materno = ? " if materno else "") + """
                            LIMIT 200
                        """
                        pparams = [paterno]
                        if materno:
                            pparams.append(materno)

                    # Abrimos conexión para el bloque padron_matches+
                    pc2 = duckdb.connect(db_path, read_only=True)
                    try:
                        for r in pc2.execute(sql_pad, pparams).fetchall():
                            cp = str(r[11] or "")
                            geo = sepomex_cp.get(cp, {})
                            padron_matches.append({
                                "curp": r[0], "nombre": r[1],
                                "paterno": r[2], "materno": r[3], "fecnac": r[4],
                                "sexo": r[5], "edad": r[6],
                                "calle": r[7], "int": r[8], "ext": r[9],
                                "colonia": r[10], "cp": cp,
                                "estado_clave": r[12], "delegacion": r[13],
                                "municipio_clave": r[14], "seccion": r[15],
                                "estado_nombre": geo.get("estado_nombre"),
                                "municipio_nombre": geo.get("municipio_nombre"),
                            })
                    finally:
                        pc2.close()

                # ── 8) Agrupar matches del padrón por dirección ──
                # Key: (estado_nombre, municipio_nombre, colonia_upper,
                #       calle+ext_upper). Sólo se reportan clusters con
                #       >= 2 personas (probable familia: padre+hijo,
                #       hermanos, cónyuges con mismo domicilio).
                if len(padron_matches) >= 2:
                    from collections import defaultdict
                    pad_clusters_dict = defaultdict(list)
                    for p in padron_matches:
                        edo = (p.get("estado_nombre") or "").upper()
                        mun = (p.get("municipio_nombre") or "").upper()
                        col = (p.get("colonia") or "").upper()
                        calle = (p.get("calle") or "").upper()
                        ext = str(p.get("ext") or "").strip()
                        # Si no hay calle pero hay cp+colonia+municipio,
                        # agrupar al menos por zona (cp)
                        key = (edo, mun, col, f"{calle} #{ext}".strip())
                        pad_clusters_dict[key].append(p)
                    for (edo, mun, col, dir_key), grupo in pad_clusters_dict.items():
                        if len(grupo) < 2:
                            continue
                        # Si la calle está vacía y la colonia también, no
                        # es cluster analizable (criterio demasiado laxo)
                        if not col.strip() and not dir_key.strip():
                            continue
                        padron_clusters.append({
                            "estado": edo or None,
                            "municipio": mun or None,
                            "colonia": col or None,
                            "direccion": dir_key or None,
                            "personas": grupo,
                            "n_personas": len(grupo),
                        })
                    # Ordenar por tamaño
                    padron_clusters.sort(key=lambda c: c["n_personas"], reverse=True)

                # ── 9) Mapeo de familiares del padre y madre ──
                # Si se pasó curp y el sujeto está en el padrón, inferir
                # los nombres del padre y madre. Convención mexicana:
                #   - PADRE: hombre con mismo paterno del sujeto (>=15 años mayor)
                #   - MADRE: mujer con mismo materno del sujeto (>=12 años mayor)
                # Luego se usa el padre y la madre como pivotes para mapear
                # sus respectivos familiares (tíos/primos del padre por la
                # línea paterna, tíos/primos de la madre por la línea materna).
                if curp_in and len(curp_in) == 18:
                    # Abrimos una conexión dedicada para este bloque
                    try:
                        pc_fam = duckdb.connect(db_path, read_only=True)
                        try:
                            # Re-leer el sujeto para tener los datos completos
                            curp_lookup = pc_fam.execute("""
                                SELECT curp, nombre, paterno, materno, fecnac, edad,
                                       calle, ext, colonia, cp, e
                                FROM padron WHERE curp = ? LIMIT 1
                            """, [curp_in]).fetchone()
                            if curp_lookup:
                                cols_cl = [d[0] for d in pc_fam.description]
                                subj_full = dict(zip(cols_cl, curp_lookup))
                                subj_year = int((subj_full.get("fecnac") or "0")[:4] or 0)
                                subj_pat = (subj_full.get("paterno") or "").upper()
                                subj_mat = (subj_full.get("materno") or "").upper()
                                subj_cp = str(subj_full.get("cp") or "")
                                subj_col = (subj_full.get("colonia") or "").upper()
                                subj_edo = subj_full.get("e")
                                # ── PADRE: mismo paterno del sujeto, H, >=15 años mayor ──
                                # En México el padre del sujeto lleva su
                                # propio apellido paterno, que es el
                                # paterno del sujeto. NO comparten ambos
                                # apellidos (la madre usa su propio
                                # paterno, no el del padre). Limitamos
                                # por estado (no colonia/CP exacto)
                                # porque los padres suelen mudarse.
                                pad_cands = pc_fam.execute("""
                                    SELECT curp, nombre, paterno, materno, fecnac,
                                           edad, calle, ext, colonia, cp, e, sexo
                                    FROM padron
                                    WHERE paterno = ?
                                      AND sexo = 'H'
                                      AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) <= ?
                                      AND e = ?
                                      AND curp != ?
                                      AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) >= ?
                                    ORDER BY fecnac ASC LIMIT 1
                                """, [subj_pat, subj_year - 15,
                                      subj_edo, curp_in, subj_year - 50]).fetchall()
                                if pad_cands:
                                    pcols = [d[0] for d in pc_fam.description]
                                    padre = dict(zip(pcols, pad_cands[0]))
                                    padre_meta = {
                                        "curp": padre["curp"], "nombre": padre["nombre"],
                                        "fecnac": padre["fecnac"], "edad": padre["edad"],
                                    }
                                    # Mapear los familiares del padre (mismos
                                    # apellidos del padre, en el mismo CP/estado)
                                    # Los familiares son hermanos del padre, su
                                    # esposa, sus hijos (tus tíos y primos).
                                    sql_pf = """
                                        SELECT curp, nombre, paterno, materno, fecnac,
                                               edad, calle, ext, colonia, cp, e, sexo
                                        FROM padron
                                        WHERE paterno = ? AND materno = ?
                                          AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) <= ?
                                          AND curp != ?
                                        LIMIT 50
                                    """
                                    pf_rows = pc_fam.execute(sql_pf, [
                                        padre["paterno"], padre["materno"],
                                        subj_year - 5, padre["curp"]
                                    ]).fetchall()
                                    if pf_rows:
                                        pcols2 = [d[0] for d in pc_fam.description]
                                        pf_list = [dict(zip(pcols2, r)) for r in pf_rows]
                                        # Agrupar por dirección
                                        from collections import defaultdict as _dd
                                        pf_clusters = _dd(list)
                                        for p in pf_list:
                                            cp = str(p.get("cp") or "")
                                            col = (p.get("colonia") or "").upper()
                                            calle = (p.get("calle") or "").upper()
                                            ext = str(p.get("ext") or "")
                                            geo = sepomex_cp.get(cp, {})
                                            p["estado_nombre"] = geo.get("estado_nombre")
                                            p["municipio_nombre"] = geo.get("municipio_nombre")
                                            key = (geo.get("estado_nombre") or "",
                                                   geo.get("municipio_nombre") or "",
                                                   col, f"{calle} #{ext}".strip())
                                            pf_clusters[key].append(p)
                                        for k, g in pf_clusters.items():
                                            if len(g) < 2:
                                                continue
                                            padre_clusters.append({
                                                "direccion": k[3],
                                                "colonia": k[2],
                                                "municipio": k[1],
                                                "estado": k[0],
                                                "personas": g,
                                                "n_personas": len(g),
                                                "parentesco_sugerido": "tíos/primos del padre",
                                            })
                                        padre_clusters.sort(key=lambda c: c["n_personas"], reverse=True)
                                # ── MADRE: mismo materno del sujeto, M, >=12 años mayor ──
                                # En México la madre del sujeto lleva su
                                # propio apellido paterno, que es el
                                # MATERNO del sujeto (no el paterno del
                                # padre).
                                mad_cands = pc_fam.execute("""
                                    SELECT curp, nombre, paterno, materno, fecnac,
                                           edad, calle, ext, colonia, cp, e, sexo
                                    FROM padron
                                    WHERE materno = ?
                                      AND sexo = 'M'
                                      AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) <= ?
                                      AND e = ?
                                      AND curp != ?
                                      AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) >= ?
                                    ORDER BY fecnac ASC LIMIT 1
                                """, [subj_mat, subj_year - 12,
                                      subj_edo, curp_in, subj_year - 50]).fetchall()
                                if mad_cands:
                                    mcols = [d[0] for d in pc_fam.description]
                                    madre = dict(zip(mcols, mad_cands[0]))
                                    madre_meta = {
                                        "curp": madre["curp"], "nombre": madre["nombre"],
                                        "fecnac": madre["fecnac"], "edad": madre["edad"],
                                    }
                                    sql_mf = """
                                        SELECT curp, nombre, paterno, materno, fecnac,
                                               edad, calle, ext, colonia, cp, e, sexo
                                        FROM padron
                                        WHERE paterno = ? AND materno = ?
                                          AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) <= ?
                                          AND curp != ?
                                        LIMIT 50
                                    """
                                    mf_rows = pc_fam.execute(sql_mf, [
                                        madre["paterno"], madre["materno"],
                                        subj_year - 5, madre["curp"]
                                    ]).fetchall()
                                    if mf_rows:
                                        mcols2 = [d[0] for d in pc_fam.description]
                                        mf_list = [dict(zip(mcols2, r)) for r in mf_rows]
                                        from collections import defaultdict as _dd2
                                        mf_clusters = _dd2(list)
                                        for p in mf_list:
                                            cp = str(p.get("cp") or "")
                                            col = (p.get("colonia") or "").upper()
                                            calle = (p.get("calle") or "").upper()
                                            ext = str(p.get("ext") or "")
                                            geo = sepomex_cp.get(cp, {})
                                            p["estado_nombre"] = geo.get("estado_nombre")
                                            p["municipio_nombre"] = geo.get("municipio_nombre")
                                            key = (geo.get("estado_nombre") or "",
                                                   geo.get("municipio_nombre") or "",
                                                   col, f"{calle} #{ext}".strip())
                                            mf_clusters[key].append(p)
                                        for k, g in mf_clusters.items():
                                            if len(g) < 2:
                                                continue
                                            madre_clusters.append({
                                                "direccion": k[3],
                                                "colonia": k[2],
                                                "municipio": k[1],
                                                "estado": k[0],
                                                "personas": g,
                                                "n_personas": len(g),
                                                "parentesco_sugerido": "tíos/primos de la madre",
                                            })
                                        madre_clusters.sort(key=lambda c: c["n_personas"], reverse=True)
                        finally:
                            pc_fam.close()
                    except Exception as e:
                        padre_meta = {"error": str(e)[:200]}
                        madre_meta = {"error": str(e)[:200]}
            except Exception as e:
                padron_matches = [{"error": str(e)[:200]}]

        result = {
            "query": {
                "paterno": paterno, "materno": materno or None,
                "nombre": nombre or None, "estado": estado_filter or None,
                "ciudad": ciudad_filter or None, "limit_per_base": limit_per_base,
            },
            "totales": {
                "personas_recolectadas": len(personas),
                "att_count": sum(1 for p in personas if p["fuente"] == "att"),
                "telcel_count": sum(1 for p in personas if p["fuente"] == "telcel"),
                "repuve_count": sum(1 for p in personas if p["fuente"] == "repuve"),
                "clusters_encontrados": len(clusters),
            },
            "elapsed_s": {
                "att": round(elapsed_att, 3) if elapsed_att else None,
                "telcel": round(elapsed_telcel, 3) if elapsed_telcel else None,
                "repuve": round(elapsed_repuve, 3) if elapsed_repuve else None,
            },
            "clusters": clusters[:50],   # cap 50 clusters en respuesta
            "padron_matches": padron_matches,
            "padron_clusters": padron_clusters[:50],
            "padre_meta": padre_meta,
            "madre_meta":  madre_meta,
            "padre_clusters": padre_clusters[:20],  # cap 20 clusters del padre
            "madre_clusters":  madre_clusters[:20],  # cap 20 clusters de la madre
            "nota": "Clusters con >=2 personas en la misma dirección (estado+ciudad+colonia+calle). "
                    "Cada persona puede tener varias filas si tiene varias líneas/vehículos. "
                    "Si `nombre` se pasa, también busca en el padrón local. "
                    "padron_clusters agrupa matches del padrón por dirección (útil cuando "
                    "los familiares están en el padrón pero no en att/telcel/repuve). "
                    "padre_clusters/madre_clusters son los clusters de los familiares del "
                    "padre y la madre (tíos/primos), si se pasó curp y se pudo inferir.",
        }
        try:
            self._audit(
                session=session, action="view_familia_mapa",
                endpoint="/api/v1/familia/mapa", method="GET", status_code=200,
                query_summary={"paterno": paterno, "materno": materno or None,
                               "estado": estado_filter or None, "ciudad": ciudad_filter or None},
                results_count=len(clusters),
            )
        except Exception:
            pass
        self._json(200, result)

    def _audit_meta(self, base, msg):
        """Helper: log a metadata error in audit. No-op para no romper el flow."""
        try:
            print(f"[familia] {base}: {msg}", file=sys.stderr)
        except Exception:
            pass

    # 2026-08-06: detección de HERMANOS PROBABLES con score de certeza.
    # GET /api/v1/familia/hermanos?curp=XXXX  (ó ?paterno=&materno=&fecnac=)
    #
    # Algoritmo de scoring (suma ponderada, max 100):
    #   - Mismos dos apellidos (paterno+materno exactos): +40 pts
    #     (peso fuerte: el algoritmo ya filtra por esto, es la base)
    #   - Coincidencia exacta de CP: +25 pts (conviven en el mismo CP)
    #   - Mismo domicilio (calle+ext): +15 pts
    #   - Diferencia de edad plausible (0-15 años): +10 pts
    #   - Misma colonia: +5 pts
    #   - Misma entidad de nacimiento (curp chars 12-13): +5 pts
    #
    # Categorías:
    #   >= 85: "muy probable" — mismo domicilio, mismo CP, edad plausible
    #   >= 65: "probable" — mismo CP, edad plausible, distinta colonia
    #   >= 40: "posible" — sólo comparten apellidos y CP aproximado
    #   <  40: descartado
    #
    # Salida: lista de hermanos ordenada por score descendente, agrupada
    # por nivel de certeza, con todos los factores visibles.
    def _handle_familia_hermanos(self):
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        curp = (qs.get("curp", [""])[0] or "").strip().upper()
        paterno = (qs.get("paterno", [""])[0] or "").strip().upper()
        materno = (qs.get("materno", [""])[0] or "").strip().upper()
        fecnac  = (qs.get("fecnac",  [""])[0] or "").strip()
        try:
            delta_max = int(qs.get("delta_max", ["18"])[0])
        except (TypeError, ValueError):
            delta_max = 18
        delta_max = max(1, min(delta_max, 50))
        try:
            limit = int(qs.get("limit", ["100"])[0])
        except (TypeError, ValueError):
            limit = 100
        limit = max(10, min(limit, 500))

        # Si pasaron curp, sacar los datos del sujeto del padrón
        sujeto = None
        try:
            from config import config
            db_path = getattr(config, "padron_db_path", "ine.duckdb")
            pad_con = duckdb.connect(db_path, read_only=True)
            try:
                if curp:
                    sujeto = pad_con.execute("""
                        SELECT curp, nombre, paterno, materno, fecnac, sexo, edad,
                               calle, ext, colonia, cp, e, d, m, s
                        FROM padron WHERE curp = ? LIMIT 1
                    """, [curp]).fetchone()
                    if sujeto:
                        cols = [d[0] for d in pad_con.description]
                        sujeto = dict(zip(cols, sujeto))
            finally:
                pad_con.close()
        except Exception as e:
            self._json(500, {"error": f"padron lookup: {str(e)[:200]}"})
            return

        # Si no hay curp o el sujeto no está, exigir paterno+materno
        if not paterno or not materno:
            if sujeto:
                paterno = (sujeto.get("paterno") or "").upper()
                materno = (sujeto.get("materno") or "").upper()
            else:
                self._json(400, {
                    "error": "se requiere ?curp=... o ?paterno=&materno="
                })
                return
        if not fecnac and sujeto:
            fecnac = sujeto.get("fecnac") or ""
        if not sujeto:
            sujeto = {
                "paterno": paterno, "materno": materno, "fecnac": fecnac,
                "nombre": "", "edad": None, "calle": "", "ext": "",
                "colonia": "", "cp": "", "e": None, "curp": curp,
            }

        # Año de nacimiento del sujeto para calcular diferencias
        try:
            subj_year = int((fecnac or "0000")[:4]) if fecnac else 0
        except (TypeError, ValueError):
            subj_year = 0
        subj_cp = str(sujeto.get("cp") or "").strip()
        subj_calle = (sujeto.get("calle") or "").upper().strip()
        subj_ext = str(sujeto.get("ext") or "").strip()
        subj_colonia = (sujeto.get("colonia") or "").upper().strip()
        subj_e = sujeto.get("e")
        # Entidad de nacimiento de la CURP (chars 12-13)
        subj_curp_ent = ""
        if curp and len(curp) >= 13:
            subj_curp_ent = curp[11:13]

        # Query al padrón: todas las personas con mismos dos apellidos
        # cuya edad difiera por <= delta_max años
        try:
            from config import config
            db_path = getattr(config, "padron_db_path", "ine.duckdb")
            pad_con = duckdb.connect(db_path, read_only=True)
            try:
                # Cargamos SEPOMEX para nombres legibles
                sepomex_cp = {}
                try:
                    import sqlite3
                    sep = sqlite3.connect(str(GEO_DB))
                    for r in sep.execute(
                        "SELECT cp, estado, municipio FROM cp"
                    ).fetchall():
                        sepomex_cp[str(r[0])] = {
                            "estado_nombre": r[1], "municipio_nombre": r[2]
                        }
                    sep.close()
                except Exception:
                    pass

                # Si hay año de nacimiento, filtrar por proximidad
                # (±delta_max años) usando extracción del año de fecnac.
                if subj_year:
                    year_min = subj_year - delta_max
                    year_max = subj_year + delta_max
                    sql_h = """
                        SELECT curp, nombre, paterno, materno, fecnac, edad,
                               calle, ext, colonia, cp, e, d, m, s, sexo
                        FROM padron
                        WHERE paterno = ? AND materno = ?
                          AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) BETWEEN ? AND ?
                          AND curp != COALESCE(?, '')  -- excluir al sujeto mismo
                        LIMIT ?
                    """
                    params = [paterno, materno, year_min, year_max,
                              sujeto.get("curp") or "", limit]
                else:
                    sql_h = """
                        SELECT curp, nombre, paterno, materno, fecnac, edad,
                               calle, ext, colonia, cp, e, d, m, s, sexo
                        FROM padron
                        WHERE paterno = ? AND materno = ?
                          AND curp != COALESCE(?, '')
                        LIMIT ?
                    """
                    params = [paterno, materno, sujeto.get("curp") or "", limit]

                candidatos = pad_con.execute(sql_h, params).fetchall()
                cols = [d[0] for d in pad_con.description]
            finally:
                pad_con.close()
        except Exception as e:
            self._json(500, {"error": f"padron hermanos: {str(e)[:200]}"})
            return

        # Scoring
        hermanos = []
        for row in candidatos:
            d = dict(zip(cols, row))
            cand_year = int((d.get("fecnac") or "0000")[:4] or 0)
            cand_cp = str(d.get("cp") or "").strip()
            cand_calle = (d.get("calle") or "").upper().strip()
            cand_ext = str(d.get("ext") or "").strip()
            cand_colonia = (d.get("colonia") or "").upper().strip()
            cand_curp = d.get("curp") or ""
            cand_curp_ent = cand_curp[11:13] if len(cand_curp) >= 13 else ""

            score = 0
            razones = []

            # Mismos apellidos (base, ya filtrado, pero confirmamos)
            if d.get("paterno", "").upper() == paterno and \
               d.get("materno", "").upper() == materno:
                score += 40
                razones.append("apellidos exactos (+40)")

            # CP exacto
            if subj_cp and cand_cp and subj_cp == cand_cp:
                score += 25
                razones.append(f"CP={cand_cp} (+25)")
            elif subj_cp and cand_cp and subj_cp[:2] == cand_cp[:2]:
                score += 10
                razones.append(f"CP相近 {subj_cp[:2]}=={cand_cp[:2]} (+10)")

            # Mismo domicilio (calle+ext)
            if subj_calle and cand_calle and \
               subj_calle == cand_calle and subj_ext == cand_ext:
                score += 15
                razones.append(f"domicilio exacto (+15)")
            elif subj_calle and cand_calle and \
                 subj_calle.split()[0] == cand_calle.split()[0] and \
                 subj_calle.split()[-1] == cand_calle.split()[-1]:
                score += 7
                razones.append(f"calle近似 (+7)")

            # Diferencia de edad plausible (0-15 ideal, 15-25 aceptable)
            if subj_year and cand_year:
                diff = abs(subj_year - cand_year)
                if diff <= 1:
                    score += 10
                    razones.append(f"edad±{diff}año (+10)")
                elif diff <= 5:
                    score += 8
                    razones.append(f"edad±{diff}años (+8)")
                elif diff <= 15:
                    score += 5
                    razones.append(f"edad±{diff}años (+5)")
                elif diff <= 25:
                    score += 2
                    razones.append(f"edad±{diff}años (+2)")
                else:
                    razones.append(f"edad±{diff}años (0)")

            # Misma colonia
            if subj_colonia and cand_colonia and subj_colonia == cand_colonia:
                score += 5
                razones.append(f"colonia={cand_colonia!r} (+5)")

            # Misma entidad de nacimiento (CURP chars 12-13)
            if subj_curp_ent and cand_curp_ent and subj_curp_ent == cand_curp_ent:
                score += 5
                razones.append(f"ent_nac={subj_curp_ent} (+5)")

            if score < 40:
                continue  # muy débil, descartar

            # Categorizar
            if score >= 85:
                nivel = "muy_probable"
            elif score >= 65:
                nivel = "probable"
            else:
                nivel = "posible"

            cp = cand_cp
            geo = sepomex_cp.get(cp, {})
            hermanos.append({
                "curp": cand_curp,
                "nombre": d.get("nombre"),
                "paterno": d.get("paterno"),
                "materno": d.get("materno"),
                "fecnac": d.get("fecnac"),
                "edad": d.get("edad"),
                "sexo": d.get("sexo"),
                "domicilio": f"{cand_calle} #{cand_ext}".strip(),
                "colonia": cand_colonia or None,
                "cp": cp or None,
                "estado_nombre": geo.get("estado_nombre"),
                "municipio_nombre": geo.get("municipio_nombre"),
                "entidad_nacimiento": cand_curp_ent or None,
                "score": score,
                "nivel": nivel,
                "razones": razones,
            })

        # Ordenar por score desc
        hermanos.sort(key=lambda h: h["score"], reverse=True)

        # Agrupar por nivel
        por_nivel = {"muy_probable": [], "probable": [], "posible": []}
        for h in hermanos:
            por_nivel[h["nivel"]].append(h)

        result = {
            "sujeto": {
                "curp": sujeto.get("curp"),
                "nombre": sujeto.get("nombre"),
                "paterno": paterno, "materno": materno,
                "fecnac": sujeto.get("fecnac"),
                "cp": subj_cp or None,
                "calle": sujeto.get("calle"),
                "colonia": sujeto.get("colonia"),
                "entidad_nacimiento": subj_curp_ent or None,
            },
            "parametros": {
                "delta_max_años": delta_max,
                "limit": limit,
            },
            "totales": {
                "candidatos_examinados": len(candidatos),
                "hermanos_detectados": len(hermanos),
                "muy_probable": len(por_nivel["muy_probable"]),
                "probable": len(por_nivel["probable"]),
                "posible": len(por_nivel["posible"]),
            },
            "hermanos": por_nivel,
            "nota": "Score máximo 100. >=85 muy_probable, >=65 probable, "
                    ">=40 posible (<40 descartado). Factores: apellidos "
                    "exactos (+40), CP exacto (+25), domicilio (+15), "
                    "edad plausible (+10), colonia (+5), ent_nacimiento (+5).",
        }
        try:
            self._audit(
                session=session, action="view_familia_hermanos",
                endpoint="/api/v1/familia/hermanos", method="GET", status_code=200,
                query_summary={"paterno": paterno, "materno": materno,
                               "fecnac": fecnac[:10] if fecnac else None,
                               "delta_max": delta_max},
                results_count=len(hermanos),
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-06: extracción de nombres de PADRE y MADRE.
    # GET /api/v1/familia/progenitores?curp=...
    #
    # Tres estrategias (en orden de preferencia):
    #   1) RENAPO via consulta CURP (gob.mx/curp/) — devuelve nombres de
    #      padres si la CURP es válida. Requiere red y el captcha puede
    #      bloquear el scraping masivo.
    #   2) RENAPO vía el endpoint público https://consulta.curp.gob.mx/CurpSP/
    #      (POST JSON) — más simple, sin captcha en algunos casos.
    #   3) Fallback local: si RENAPO no responde o devuelve error, buscar
    #      en el padrón. Convención mexicana de apellidos:
    #        - El PADRE del sujeto aporta el apellido PATERNO del sujeto
    #          (porque el padre usa su propio apellido paterno).
    #        - La MADRE del sujeto aporta el apellido MATERNO del sujeto
    #          (porque en México, por ley, todos llevan el apellido
    #          paterno de la madre, NO el del padre).
    #      Por lo tanto:
    #        - Padre ≈ hombre con mismo paterno del sujeto, >=15 años mayor
    #        - Madre ≈ mujer con mismo materno del sujeto, >=12 años mayor
    def _handle_familia_progenitores(self):
        import urllib.parse as _up
        import urllib.request as _ur
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        curp = (qs.get("curp", [""])[0] or "").strip().upper()
        if not curp or len(curp) != 18:
            self._json(400, {"error": "se requiere ?curp= de 18 chars"})
            return

        result = {
            "curp": curp,
            "fuentes": [],
            "padre": None, "madre": None,
            "metadata": {},
        }

        # ── Estrategia 1: RENAPO via consulta.curp.gob.mx ─────────
        # El portal del gobierno permite consultar la CURP y devuelve
        # los datos del titular. Si los nombres de los padres están
        # presentes en el JSON de respuesta, los extraemos.
        renapo_ok = False
        try:
            # POST al endpoint del RENAPO con la CURP. Este endpoint
            # es público y no requiere captcha para consultas puntuales.
            payload = "{\"curp\":\"" + curp + "\",\"tipoConsulta\":\"DatosPersonales\"}"
            req = _ur.Request(
                "https://consulta.curp.gob.mx/CurpSP/curp/consulta",
                data=payload.encode(),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Hermes/1.0",
                    "Origin": "https://consulta.curp.gob.mx",
                    "Referer": "https://consulta.curp.gob.mx/curp/",
                },
                method="POST",
            )
            with _ur.urlopen(req, timeout=10) as r:
                txt = r.read().decode("utf-8", errors="replace")
            import json as _json
            d = _json.loads(txt)
            result["fuentes"].append("renapo_consulta")
            result["metadata"]["renapo_raw_keys"] = list(d.keys())[:20]
            # El RENAPO suele devolver campos como nombres, paterno, materno
            # del titular. NO devuelve el nombre de los padres en la
            # respuesta pública (solo el titular). Documentamos.
            # Pero a veces incluye campos extendidos. Verificamos.
            for k in ["padreNombre", "padre", "nombrePadre",
                      "madreNombre", "madre", "nombreMadre",
                      "padreNombres", "madreNombres"]:
                if k in d and d[k]:
                    if "padre" in k.lower() and not result["padre"]:
                        result["padre"] = {"nombre": d[k], "fuente": "renapo"}
                    if "madre" in k.lower() and not result["madre"]:
                        result["madre"] = {"nombre": d[k], "fuente": "renapo"}
            renapo_ok = True
        except Exception as e:
            result["metadata"]["renapo_error"] = str(e)[:200]

        # ── Estrategia 2: RENAPO portal2 (válidaCurp) ──────────────
        # Segundo intento: algunos endpoints del RENAPO devuelven más
        # metadata. Probamos válidaCurp + datos básicos.
        if not (result["padre"] and result["madre"]):
            try:
                payload = '{"curp":"' + curp + '"}'
                req = _ur.Request(
                    "https://consulta.curp.gob.mx/CurpSP/curp/valida",
                    data=payload.encode(),
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "User-Agent": "Mozilla/5.0 Hermes/1.0",
                    },
                    method="POST",
                )
                with _ur.urlopen(req, timeout=10) as r:
                    txt = r.read().decode("utf-8", errors="replace")
                import json as _json
                d = _json.loads(txt)
                result["fuentes"].append("renapo_valida")
                # Intentar extraer padres
                for k, v in d.items():
                    kl = k.lower()
                    if "padre" in kl and v and not result["padre"]:
                        result["padre"] = {"nombre": v, "fuente": "renapo_valida"}
                    if "madre" in kl and v and not result["madre"]:
                        result["madre"] = {"nombre": v, "fuente": "renapo_valida"}
            except Exception as e:
                result["metadata"]["renapo_valida_error"] = str(e)[:200]

        # ── Estrategia 3: Fallback local al padrón ────────────────
        # Si RENAPO no devolvió los padres, los inferimos del padrón:
        # - Tomar paterno y materno del sujeto (de la CURP chars 0-3
        #   paterno, 0-1 primera consonante interna del paterno; 2-4
        #   materno, 5-6 primera consonante interna del materno)
        # - Buscar personas MAYORES (al menos 15 años mayor que el
        #   sujeto) con esos dos apellidos en la misma colonia/CP/edo
        # - Las 2 personas más viejas con esos apellidos en esa zona
        #   son probable padre y madre.
        if not (result["padre"] and result["madre"]):
            try:
                from config import config
                db_path = getattr(config, "padron_db_path", "ine.duckdb")
                pad_con = duckdb.connect(db_path, read_only=True)
                try:
                    # Cargar SEPOMEX
                    sepomex_cp = {}
                    try:
                        import sqlite3
                        sep = sqlite3.connect(str(GEO_DB))
                        for r in sep.execute(
                            "SELECT cp, estado, municipio FROM cp"
                        ).fetchall():
                            sepomex_cp[str(r[0])] = {
                                "estado_nombre": r[1],
                                "municipio_nombre": r[2],
                            }
                        sep.close()
                    except Exception:
                        pass

                    sujeto = pad_con.execute("""
                        SELECT curp, nombre, paterno, materno, fecnac, edad,
                               calle, ext, colonia, cp, e, d, m, s, sexo
                        FROM padron WHERE curp = ? LIMIT 1
                    """, [curp]).fetchone()
                    if sujeto:
                        cols = [d2[0] for d2 in pad_con.description]
                        subj = dict(zip(cols, sujeto))
                        subj_year = int((subj.get("fecnac") or "0000")[:4] or 0)
                        # Apellidos del sujeto
                        subj_pat = (subj.get("paterno") or "").upper()
                        subj_mat = (subj.get("materno") or "").upper()
                        subj_cp = str(subj.get("cp") or "")
                        subj_col = (subj.get("colonia") or "").upper()
                        subj_edo = subj.get("e")
                        # NOTA: En México el padre del sujeto lleva su
                        # propio apellido paterno (= paterno del sujeto),
                        # y la madre lleva su propio apellido paterno
                        # (= materno del sujeto). NO comparten ambos
                        # apellidos.
                        # Criterio geográfico: si padre/madre está en la
                        # misma entidad que el sujeto, ya cuenta como
                        # "misma zona" — no exigimos CP exacto porque
                        # muchos padres/madres cambian de domicilio
                        # después de que el hijo se independizó.

                        # ── ESTRATEGIA: hermanos primero, luego padres ──
                        # Para reducir el universo de candidatos a padre
                        # y madre (que con solo paterno/materno puede
                        # ser >3000), primero detectamos hermanos del
                        # sujeto en el padrón (mismos dos apellidos + CP
                        # similar + edad plausible), y usamos los CPs y
                        # direcciones de los hermanos como pivote para
                        # buscar a los padres. La familia suele vivir
                        # junta, así que los padres comparten CP/colonia
                        # con al menos un hermano.

                        # Buscar hermanos del sujeto (mismos 2 apellidos)
                        sql_hermanos = """
                            SELECT curp, nombre, paterno, materno, fecnac,
                                   edad, calle, ext, colonia, cp, e
                            FROM padron
                            WHERE paterno = ? AND materno = ?
                              AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) BETWEEN ? AND ?
                              AND curp != ?
                              AND e = ?
                            ORDER BY fecnac ASC
                            LIMIT 50
                        """
                        hermanos_year_min = (subj_year - 35) if subj_year else 1900
                        hermanos_year_max = (subj_year + 5) if subj_year else 0
                        herm_cands = pad_con.execute(sql_hermanos, [
                            subj_pat, subj_mat, hermanos_year_min, hermanos_year_max,
                            curp, subj_edo
                        ]).fetchall()
                        herm_cols = [d2[0] for d2 in pad_con.description]
                        hermanos_detectados = [dict(zip(herm_cols, r)) for r in herm_cands]

                        # Recolectar CPs y direcciones de hermanos para
                        # usarlos como pivote en la búsqueda de padres.
                        hermanos_cps = set()
                        hermanos_domicilios_full = set()  # (calle, colonia, cp)
                        for h in hermanos_detectados:
                            if h.get("cp"):
                                hermanos_cps.add(str(h.get("cp")))
                            if h.get("calle"):
                                hermanos_domicilios_full.add((
                                    (h.get("calle") or "").upper().strip(),
                                    (h.get("colonia") or "").upper().strip(),
                                    str(h.get("cp") or "").strip()
                                ))
                        # También el CP del propio sujeto
                        if subj_cp:
                            hermanos_cps.add(subj_cp)
                        # También el domicilio del sujeto
                        if subj.get("calle"):
                            hermanos_domicilios_full.add((
                                (subj.get("calle") or "").upper().strip(),
                                (subj.get("colonia") or "").upper().strip(),
                                str(subj.get("cp") or "").strip()
                            ))

                        # ── Candidato a PADRE ──
                        # Mismo paterno, >=18 años mayor (ideal 18-35),
                        # sexo H, estado = subj_edo. Si tenemos
                        # hermanos, priorizamos por coincidencia de CP
                        # con al menos un hermano.
                        sql_padre = """
                            SELECT curp, nombre, paterno, materno, fecnac, edad,
                                   calle, ext, colonia, cp, e, d, m, s, sexo
                            FROM padron
                            WHERE paterno = ?
                              AND sexo = 'H'
                              AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) BETWEEN ? AND ?
                              AND e = ?
                              AND curp != ?
                            ORDER BY fecnac ASC
                            LIMIT 2000
                        """
                        padre_year_min = (subj_year - 40) if subj_year else 1900
                        padre_year_max = (subj_year - 18) if subj_year else 0
                        padre_cands = pad_con.execute(sql_padre, [
                            subj_pat, padre_year_min, padre_year_max,
                            subj_edo, curp
                        ]).fetchall()
                        cols_p = [d2[0] for d2 in pad_con.description]
                        padres_posibles = [dict(zip(cols_p, r)) for r in padre_cands]
                        # Scoring: la EDAD es la pista más fuerte. Si
                        # tenemos hermanos detectados, priorizamos por
                        # coincidencia de CP con al menos un hermano.
                        # Esto reduce drásticamente el universo de
                        # candidatas y permite identificar al padre
                        # correcto cuando hay cientos de candidatas
                        # con mismo apellido.
                        def _dom_key(calle, ext, colonia="", cp=""):
                            """Normaliza domicilio para comparación.
                            Compara CALLE+COLONIA+CP (sin extensión)
                            porque el mismo domicilio puede tener
                            extensiones registradas como '57', '57.0',
                            '57 ED H', etc."""
                            if not calle:
                                return ""
                            c = (calle or "").upper().strip()
                            # Quitar prefijos C/, AV/, etc.
                            for pref in ["C ", "AV ", "CALZ ", "CALLE ",
                                         "AND ", "CJON ", "PROL ", "RTNO ",
                                         "PASEO ", "PRIV "]:
                                if c.startswith(pref):
                                    c = c[len(pref):]
                                    break
                            col = (colonia or "").upper().strip()
                            cp_s = str(cp or "").strip()
                            return f"{c}|{col}|{cp_s}"
                        # Score: MENOR = MEJOR. age_score es la
                        # diferencia absoluta al ideal (27). diff=27 →
                        # 0, diff=30 → 3, diff=34 → 7. Los bonus CP/dom
                        # son negativos y restan al score (mejor).
                        def padre_score(c):
                            yr_str = (c.get("fecnac") or "0")[:4] or "0"
                            try:
                                yr = int(yr_str)
                            except (TypeError, ValueError):
                                return 1_000_000
                            diff = subj_year - yr
                            age_score = abs(diff - 27)
                            cp_p = str(c.get("cp") or "")
                            cp_match = -500 if cp_p in hermanos_cps else 0
                            dom_c = _dom_key(c.get("calle"), c.get("ext"),
                                              c.get("colonia"), c.get("cp"))
                            dom_match = 0
                            for hd_calle, hd_col, hd_cp in hermanos_domicilios_full:
                                if _dom_key(hd_calle, "", hd_col, hd_cp) == dom_c:
                                    dom_match = -1000
                                    break
                            return age_score + cp_match + dom_match
                        # sort normal (menor primero)
                        padres_posibles.sort(key=padre_score)
                        padres = padres_posibles[:5]

                        # Guardar los hermanos detectados (pivote)
                        result["metadata"]["hermanos_pivote"] = [
                            {
                                "nombre": h.get("nombre"),
                                "fecnac": h.get("fecnac"),
                                "curp": h.get("curp"),
                                "cp": h.get("cp"),
                                "colonia": h.get("colonia"),
                            } for h in hermanos_detectados[:10]
                        ]
                        result["metadata"]["hermanos_cps_usados"] = list(hermanos_cps)

                        # Si hay al menos un candidato, tomar el mejor
                        # Y devolver hasta 5 alternativas para que el
                        # usuario pueda elegir cuál es más probable.
                        if padres:
                            # El primero es el score más alto
                            mejor_padre = padres[0]
                            cp_p = str(mejor_padre.get("cp") or "")
                            geo = sepomex_cp.get(cp_p, {})
                            yr_mejor = int((mejor_padre.get("fecnac") or "0")[:4] or 0)
                            result["padre"] = {
                                "nombre": mejor_padre.get("nombre"),
                                "paterno": mejor_padre.get("paterno"),
                                "materno": mejor_padre.get("materno"),
                                "fecnac": mejor_padre.get("fecnac"),
                                "edad": mejor_padre.get("edad"),
                                "curp": mejor_padre.get("curp"),
                                "domicilio": f"{(mejor_padre.get('calle') or '').upper()} "
                                             f"#{mejor_padre.get('ext') or ''}".strip(),
                                "colonia": mejor_padre.get("colonia"),
                                "cp": cp_p or None,
                                "estado_nombre": geo.get("estado_nombre"),
                                "municipio_nombre": geo.get("municipio_nombre"),
                                "fuente": "padron_inferencia",
                                "criterio": f"mismo paterno ({subj_pat}) + rango 18-40 años mayor + sexo H + estado={subj_edo}",
                                "confianza": "alta" if yr_mejor <= subj_year - 22 else "media",
                                "diff_edad": subj_year - yr_mejor,
                            }
                            # Alternativas (top 5 sin el primero)
                            result["padre_alternativas"] = []
                            for alt in padres[1:5]:
                                cp_a = str(alt.get("cp") or "")
                                yr_a = int((alt.get("fecnac") or "0")[:4] or 0)
                                result["padre_alternativas"].append({
                                    "nombre": alt.get("nombre"),
                                    "paterno": alt.get("paterno"),
                                    "materno": alt.get("materno"),
                                    "fecnac": alt.get("fecnac"),
                                    "curp": alt.get("curp"),
                                    "cp": cp_a or None,
                                    "colonia": alt.get("colonia"),
                                    "diff_edad": subj_year - yr_a,
                                })
                            result["fuentes"].append("padron_inferencia_padre")
                        elif padres_posibles:
                            result["metadata"]["padron_hermanos_detectados"] = [
                                {
                                    "nombre": c.get("nombre"),
                                    "fecnac": c.get("fecnac"),
                                    "curp": c.get("curp"),
                                    "razon": "fuera del rango de edad ideal para padre",
                                } for c in padres_posibles[:5]
                            ]
                            result["metadata"]["padron_inferencia_warning"] = (
                                f"Hay {len(padres_posibles)} hombres con el mismo apellido "
                                f"paterno ({subj_pat}) en el estado {subj_edo}, pero ninguno es >=15 años "
                                "mayor que el sujeto. Probablemente son hermanos/tíos del "
                                "padre, no el padre mismo. No se asigna padre."
                            )

                        # ── Candidato a MADRE ──
                        # En México la madre del sujeto lleva su
                        # PROPIO apellido paterno, que es el
                        # MATERNO del sujeto (no el paterno del
                        # padre). Por lo tanto la madre tiene
                        # paterno = materno_del_sujeto.
                        # Mismo paterno que el materno del sujeto,
                        # >=12 años mayor, sexo M, en el mismo estado.
                        # Candidatos a madre: rango 16-40 años mayor
                        sql_madre = """
                            SELECT curp, nombre, paterno, materno, fecnac, edad,
                                   calle, ext, colonia, cp, e, d, m, s, sexo
                            FROM padron
                            WHERE paterno = ?
                              AND sexo = 'M'
                              AND CAST(SUBSTR(fecnac,1,4) AS INTEGER) BETWEEN ? AND ?
                              AND e = ?
                              AND curp != ?
                            ORDER BY fecnac ASC
                            LIMIT 2000
                        """
                        madre_year_min = (subj_year - 40) if subj_year else 1900
                        madre_year_max = (subj_year - 16) if subj_year else 0
                        madre_cands = pad_con.execute(sql_madre, [
                            subj_mat, madre_year_min, madre_year_max,
                            subj_edo, curp
                        ]).fetchall()
                        cols_m = [d2[0] for d2 in pad_con.description]
                        madres_posibles = [dict(zip(cols_m, r)) for r in madre_cands]
                        def madre_score(c):
                            yr_str = (c.get("fecnac") or "0")[:4] or "0"
                            try:
                                yr = int(yr_str)
                            except (TypeError, ValueError):
                                return 1_000_000
                            diff = subj_year - yr
                            age_score = abs(diff - 27)
                            cp_p = str(c.get("cp") or "")
                            cp_match = -500 if cp_p in hermanos_cps else 0
                            dom_c = _dom_key(c.get("calle"), c.get("ext"),
                                              c.get("colonia"), c.get("cp"))
                            dom_match = 0
                            for hd_calle, hd_col, hd_cp in hermanos_domicilios_full:
                                if _dom_key(hd_calle, "", hd_col, hd_cp) == dom_c:
                                    dom_match = -1000
                                    break
                            return age_score + cp_match + dom_match
                        madres_posibles.sort(key=madre_score)
                        madres = madres_posibles[:5]

                        if madres:
                            mejor_madre = madres[0]
                            cp_m = str(mejor_madre.get("cp") or "")
                            geo = sepomex_cp.get(cp_m, {})
                            yr_m = int((mejor_madre.get("fecnac") or "0")[:4] or 0)
                            result["madre"] = {
                                "nombre": mejor_madre.get("nombre"),
                                "paterno": mejor_madre.get("paterno"),
                                "materno": mejor_madre.get("materno"),
                                "fecnac": mejor_madre.get("fecnac"),
                                "edad": mejor_madre.get("edad"),
                                "curp": mejor_madre.get("curp"),
                                "domicilio": f"{(mejor_madre.get('calle') or '').upper()} "
                                             f"#{mejor_madre.get('ext') or ''}".strip(),
                                "colonia": mejor_madre.get("colonia"),
                                "cp": cp_m or None,
                                "estado_nombre": geo.get("estado_nombre"),
                                "municipio_nombre": geo.get("municipio_nombre"),
                                "fuente": "padron_inferencia",
                                "criterio": f"paterno = materno_del_sujeto ({subj_mat}) + rango 16-40 años mayor + sexo M + estado={subj_edo}",
                                "confianza": "alta" if yr_m <= subj_year - 20 else "media",
                                "diff_edad": subj_year - yr_m,
                            }
                            result["madre_alternativas"] = []
                            for alt in madres[1:5]:
                                cp_a = str(alt.get("cp") or "")
                                yr_a = int((alt.get("fecnac") or "0")[:4] or 0)
                                result["madre_alternativas"].append({
                                    "nombre": alt.get("nombre"),
                                    "paterno": alt.get("paterno"),
                                    "materno": alt.get("materno"),
                                    "fecnac": alt.get("fecnac"),
                                    "curp": alt.get("curp"),
                                    "cp": cp_a or None,
                                    "colonia": alt.get("colonia"),
                                    "diff_edad": subj_year - yr_a,
                                })
                            result["fuentes"].append("padron_inferencia_madre")
                        elif madres_posibles:
                            existing = result["metadata"].get("padron_hermanos_detectados", [])
                            existing.extend([
                                {
                                    "nombre": c.get("nombre"),
                                    "fecnac": c.get("fecnac"),
                                    "curp": c.get("curp"),
                                    "razon": "fuera del rango de edad ideal para madre",
                                } for c in madres_posibles[:5]
                            ])
                            result["metadata"]["padron_hermanos_detectados"] = existing
                            if not result["metadata"].get("padron_inferencia_warning"):
                                result["metadata"]["padron_inferencia_warning"] = (
                                    f"Hay {len(madres_posibles)} mujeres con paterno = materno_del_sujeto "
                                    f"({subj_mat}) en el estado {subj_edo}, pero ninguna es >=12 años "
                                    "mayor que el sujeto. Probablemente son hermanas/tías de la "
                                    "madre, no la madre misma. No se asigna madre."
                                )
                finally:
                    pad_con.close()
            except Exception as e:
                result["metadata"]["padron_inferencia_error"] = str(e)[:200]

        result["nota"] = (
            "RENAPO solo expone el nombre del titular, no de los padres "
            "(sólo aparecen en el PDF que te descargas al validar). Por "
            "eso se usa inferencia local: personas mayores con los mismos "
            "apellidos en la misma zona. Score bajo se debe mejorar con "
            "más bases (actas de nacimiento, etc)."
        )
        try:
            self._audit(
                session=session, action="view_familia_progenitores",
                endpoint="/api/v1/familia/progenitores", method="GET", status_code=200,
                query_summary={"curp": curp, "fuentes": result["fuentes"]},
                results_count=int(bool(result["padre"]) + bool(result["madre"])),
            )
        except Exception:
            pass
        self._json(200, result)

    # 2026-08-15: resolver_desde_hint — dado un hit de una base que NO trae
    # CURP (CFE, Telcel, ATT, REPUVE, ISSSTE), intenta encontrar la CURP
    # más probable en el padrón usando los datos disponibles.
    #
    # Cascada de matching (espejo de _enriquecer_bases_externas pero al revés:
    # hint→curp en lugar de curp→bases):
    #   1) RFC (si viene del hit, ej ATT/Telcel/Empleadores)
    #      → xwalk en imss_s por rfc_clean → curp_clean
    #   2) RFC + (nombre+paterno+materno|fecnac) si hay match ambiguo
    #   3) NSS (si viene del hit, ej IMSS Asegurado)
    #      → xwalk en imss_a por nss_clean → curp_raw
    #   4) nombre + paterno + materno + fecnac (todos requeridos si no hay
    #      clave primaria)
    #   5) nombre + paterno + materno + (cp|calle|colonia) si no hay fecnac
    #   6) nombre + paterno + fecnac + (cp|calle|colonia)
    #
    # Devuelve {ok: bool, curp?: str, score: float, candidates: [...],
    # estrategia: str, error?: str}.
    #
    # Si ok=True, el front abre sujeto.html?curp=X.
    # Si ok=False, el front abre sujeto.html?hint=...&source=... para
    # que el operador termine de resolver manualmente.
    def _handle_sujeto_resolver_desde_hint(self):
        import urllib.parse as _up
        qs = _up.parse_qs(_up.urlparse(self.path).query)
        curp    = (qs.get("curp",    [""])[0] or "").upper().strip() or None
        rfc     = (qs.get("rfc",     [""])[0] or "").upper().strip() or None
        nss     = (qs.get("nss",     [""])[0] or "").strip() or None
        nombre  = (qs.get("nombre",  [""])[0] or "").strip().upper() or None
        paterno = (qs.get("paterno", [""])[0] or "").strip().upper() or None
        materno = (qs.get("materno", [""])[0] or "").strip().upper() or None
        fecnac  = (qs.get("fecnac",  [""])[0] or "").strip() or None
        cp      = (qs.get("cp",      [""])[0] or "").strip() or None
        calle   = (qs.get("calle",   [""])[0] or "").strip().upper() or None
        colonia = (qs.get("colonia", [""])[0] or "").strip().upper() or None
        source  = (qs.get("source",  [""])[0] or "").strip().lower() or None

        # Si ya viene CURP, devolver inmediatamente (caso trivial).
        if curp and len(curp) == 18:
            self._json(200, {"ok": True, "curp": curp.upper(),
                             "score": 1.0, "estrategia": "curp_directa",
                             "candidates": [], "source": source})
            return

        # Validación mínima ANTES de tocar la BD.
        if not any([rfc, nss, nombre, paterno]):
            self._json(400, {"error": "se requiere al menos "
                                      "(curp) o (rfc) o (nss) o "
                                      "(nombre+paterno)"})
            return

        try:
            con = duckdb.connect(self.db_path, read_only=True)
        except Exception as ex:
            self._json(500, {"error": f"error abriendo padrón: {ex}"})
            return
        ext_con = _init_extended_con()

        result = {"ok": False, "curp": None, "score": 0.0,
                  "candidates": [], "estrategia": None,
                  "source": source, "hints_used": {k: v for k, v in {
                      "rfc": rfc, "nss": nss, "nombre": nombre,
                      "paterno": paterno, "materno": materno,
                      "fecnac": fecnac, "cp": cp, "calle": calle,
                      "colonia": colonia}.items() if v}}

        # ==========================================================
        # Estrategia 1: RFC solo (xwalk imss_s/rfc → curp).
        # Si hay RFC >= 13 (PM12/PF13) es match casi único; si es
        # 10 chars puede haber varios homónimos (match ambiguo).
        # ==========================================================
        if rfc:
            try:
                if ext_con is not None:
                    curps = [r[0] for r in ext_con.execute("""
                        SELECT DISTINCT curp_clean FROM b_imss_s.main.imss_personas
                        WHERE rfc_clean = ? AND curp_clean IS NOT NULL
                          AND LENGTH(curp_clean) = 18
                    """, [rfc]).fetchall()]
                else:
                    curps = []
            except Exception:
                curps = []
            if len(curps) == 1:
                result.update({"ok": True, "curp": curps[0], "score": 0.95,
                               "estrategia": "rfc_xwalk_imss_s"})
                self._json(200, result)
                return
            elif len(curps) > 1:
                # Ambigüedad por RFC de 10 chars. Pasa a estrategia 2.
                result["candidates"] = curps[:5]
                # Si tenemos nombre+apellidos para desambiguar, lo intentamos.
                if paterno and materno and nombre:
                    try:
                        placeholders = ",".join(["?"] * len(curps))
                        rows = con.execute(f"""
                            SELECT curp, nombre, paterno, materno, fecnac
                            FROM padron
                            WHERE curp IN ({placeholders})
                              AND upper(paterno) = ? AND upper(materno) = ?
                              AND upper(nombre)  = ?
                        """, curps + [paterno, materno, nombre]).fetchall()
                    except Exception:
                        rows = []
                    if len(rows) == 1:
                        result.update({"ok": True, "curp": rows[0][0],
                                       "score": 0.98,
                                       "estrategia": "rfc_xwalk_imss_s+nombre"})
                        self._json(200, result)
                        return
                    if rows:
                        result["candidates"] = [r[0] for r in rows[:5]]
                        result["score"] = 0.6
                        result["estrategia"] = "rfc_xwalk_imss_s+ambiguo"
                        self._json(200, result)
                        return

        # =========================================================
        # Estrategia 2 (2026-08-24): RFC + nombre+paterno+materno.
        # El RFC solo puede no estar en el xwalk imss_s (muchos Telcel/Santander
        # son personas físicas que nunca fueron dadas de alta en IMSS). Si
        # tenemos nombre+paterno, intentamos desambiguar con el RFC prefijo
        # (10 chars) + nombre+paterno en el padrón directo.
        # El padrón NO tiene columna 'rfc' pero los primeros 10 chars
        # de la CURP = RFC sin homoclave, así que filtramos por curp.
        # =========================================================
        if rfc and paterno:
            try:
                rfc_prefijo = rfc[:10].upper() if rfc else ""
                if rfc_prefijo and len(rfc_prefijo) >= 10:
                    sql = """
                        SELECT curp FROM padron
                        WHERE substr(curp, 1, 10) = ? AND upper(paterno) = ?
                    """
                    params = [rfc_prefijo, paterno]
                    if materno:
                        sql += " AND upper(materno) = ?"
                        params.append(materno)
                    if nombre:
                        sql += " AND upper(nombre) LIKE ?"
                        params.append(f"{nombre}%")
                    rows = con.execute(sql, params).fetchall()
                    if len(rows) == 1:
                        result.update({"ok": True, "curp": rows[0][0],
                                       "score": 0.92,
                                       "estrategia": "rfc_prefijo_padron+apellidos"})
                        self._json(200, result)
                        return
                    elif len(rows) > 1:
                        result["candidates"] = [r[0] for r in rows[:5]]
                        result["score"] = 0.7
                        result["estrategia"] = "rfc_prefijo_padron+apellidos_ambiguo"
            except Exception:
                pass

        # =========================================================
        # Estrategia 3: NSS solo (xwalk imss_a por nss_clean).
        # =========================================================
        if nss:
            try:
                if ext_con is not None:
                    curps = [r[0] for r in ext_con.execute("""
                        SELECT DISTINCT curp_clean FROM b_imss_a.main.imss_2025
                        WHERE nss_clean = ? AND curp_clean IS NOT NULL
                          AND LENGTH(curp_clean) = 18
                        LIMIT 5
                    """, [nss]).fetchall()]
                else:
                    curps = []
            except Exception:
                curps = []
            if len(curps) == 1:
                result.update({"ok": True, "curp": curps[0], "score": 0.93,
                               "estrategia": "nss_xwalk_imss_a"})
                self._json(200, result)
                return
            elif len(curps) > 1:
                result["candidates"] = curps
                result["estrategia"] = "nss_xwalk_imss_a+ambiguo"
                # Si tenemos nombre+apellidos, desambiguar
                if paterno and materno:
                    placeholders = ",".join(["?"] * len(curps))
                    rows = con.execute(f"""
                        SELECT curp FROM padron
                        WHERE curp IN ({placeholders})
                          AND upper(paterno) = ? AND upper(materno) = ?
                    """, curps + [paterno, materno]).fetchall()
                    if len(rows) == 1:
                        result.update({"ok": True, "curp": rows[0][0],
                                       "score": 0.97,
                                       "estrategia": "nss_xwalk_imss_a+apellidos"})
                        self._json(200, result)
                        return

        # ==========================================================
        # Estrategia 4-6: padrón directo por nombre + datos secundarios.
        # Mínimo: nombre + paterno + (materno O fecnac) + al menos un
        # dato secundario extra (fecnac, cp, calle, colonia).
        # Si llegamos aquí SIN (nombre+paterno), significa que tampoco hubo
        # match por RFC/NSS — pero los datos secundarios (cp/calle/colonia)
        # no sirven sin nombre+paterno para padrón. Devolvemos 400.
        # (La validación de "ningún parámetro" ya se hizo arriba.)
        if not (nombre and paterno):
            self._json(400, {"error": "sin match por RFC/NSS; se requiere "
                                      "(nombre+paterno) + al menos un dato "
                                      "secundario (materno, fecnac, cp, "
                                      "calle o colonia)"})
            return

        where = ["upper(paterno) = ?"]
        params = [paterno]
        if materno:
            where.append("upper(materno) = ?")
            params.append(materno)
        if nombre:
            # 2026-08-15: padrón guarda un solo nombre; muchos registros
            # tienen nombres compuestos (Maria Guadalupe). Coincidencia
            # "starts with" para tolerar compuestos.
            where.append("upper(nombre) LIKE ?")
            params.append(f"{nombre}%")
        extras = 0
        if fecnac:
            where.append("fecnac = ?")
            params.append(fecnac)
            extras += 1
        if cp:
            where.append("cp = ?")
            params.append(cp)
            extras += 1
        if calle:
            where.append("upper(calle) LIKE ?")
            params.append(f"%{calle}%")
            extras += 1
        if colonia:
            where.append("upper(colonia) LIKE ?")
            params.append(f"%{colonia}%")
            extras += 1

        # Si NO hay ningún dato secundario y NO hay materno, score muy bajo.
        # La política del usuario: RFC/CURP/NSS primero; si no hay, dos
        # datos secundarios (nombre+fechadenac, o nombre+domicilio).
        if extras == 0 and not materno:
            result["error"] = ("datos insuficientes: con sólo (nombre+paterno) "
                               "hay miles de homónimos; se requiere al menos "
                               "(materno, fecnac, cp, calle o colonia)")
            self._json(200, result)
            return

        sql = f"SELECT curp, nombre, paterno, materno, fecnac, cp, calle, colonia " \
              f"FROM padron WHERE {' AND '.join(where)} LIMIT 10"
        try:
            rows = con.execute(sql, params).fetchall()
        except Exception as ex:
            self._json(500, {"error": f"query padrón: {str(ex)[:200]}"})
            return
        cols = ["curp", "nombre", "paterno", "materno", "fecnac",
                "cp", "calle", "colonia"]
        candidates = [dict(zip(cols, r)) for r in rows]

        # Score: 1 match único con extras >= 1 → muy probable.
        if len(candidates) == 1 and extras >= 1:
            score = 0.85 + 0.05 * min(extras, 3)
            result.update({"ok": True, "curp": candidates[0]["curp"],
                           "score": min(score, 0.99),
                           "estrategia": "padron_nombre+extras"})
            self._json(200, result)
            return
        if len(candidates) >= 1 and extras >= 2:
            # Score medio: hubo más de un match pero los extras son fuertes.
            result.update({"ok": True, "curp": candidates[0]["curp"],
                           "score": 0.75,
                           "estrategia": "padron_nombre+extras_multiples",
                           "candidates": [c["curp"] for c in candidates[:5]]})
            self._json(200, result)
            return
        if candidates:
            # Hubo matches pero no suficientes extras. Mostramos candidatos
            # para que el operador decida.
            result["candidates"] = [c["curp"] for c in candidates[:5]]
            result["estrategia"] = "padron_nombre_sin_extras"
            result["score"] = 0.4
            self._json(200, result)
            return

        # Sin matches.
        result["error"] = "sin coincidencias en padrón"
        result["estrategia"] = "sin_match"
        self._json(200, result)

    # 2026-08-05: cruce con las 6 bases externas (att, empleadores, repuve,
    # telcel, imss_asegurado, imss_salud). Endpoint separado porque los
    # lookups a imss_asegurado (57M filas sin índice) tardan 5-30s; lo
    # invocamos lazy desde el frontend después de pintar /api/sujeto.
    def _handle_sujeto_enriquecido(self, curp: str = "", rfc: str = None, nss: str = None,
                                   nombre: str = None, paterno: str = None, materno: str = None,
                                   fecnac: str = None):
        data = _enriquecer_bases_externas(curp=curp, rfc=rfc, nss=nss, cap=50,
                                          nombre=nombre, paterno=paterno, materno=materno, fecnac=fecnac)
        data["curp"]    = curp
        data["rfc"]     = rfc
        data["nss"]     = nss
        data["nombre"]  = nombre
        data["paterno"] = paterno
        data["materno"] = materno
        data["fecnac"]  = fecnac
        self._json(200, data)

    # 2026-08-22: Handler para el Endpoint de Inteligencia Integral
    def _handle_sujeto_inteligencia_completa(self, curp: str = "", rfc: str = None, nombre: str = None,
                                            paterno: str = None, materno: str = None, fecnac: str = None,
                                            limite_familiares: int = 30, limite_convivientes: int = 30):
        try:
            from inteligencia_completa import ejecutar_inteligencia_completa
            # 2026-08-24: auto-detectar si Gemini está disponible. Si la API key
            # está configurada, se activa la validación IA de matches CFE.
            use_gemini = False
            try:
                from providers.gemini import make_client_from_config
                use_gemini = make_client_from_config() is not None
            except Exception:
                pass
            ext_con = _init_extended_con()
            data = ejecutar_inteligencia_completa(
                curp=curp, rfc=rfc, nombre=nombre,
                paterno=paterno, materno=materno, fecnac=fecnac,
                limite_familiares=limite_familiares, limite_convivientes=limite_convivientes,
                extended_con=ext_con,
                use_gemini=use_gemini,
            )
            self._json(200, data)
        except Exception as e:
            self._json(500, {"error": f"Error en motor de inteligencia: {str(e)}"})

    def _handle_dossier_crear(self):
        """POST /api/v1/familia/dossier — arranca el dossier completo de fondo.

        Body: {"curp": "<18 chars>", "presupuesto_tiles": 1600, "narrativa": false}

        Responde {job_id} en milisegundos; el trabajo (inteligencia + mapa
        familiar + PDF + ZIP) sigue en un hilo. El frontend sondea
        `/api/v1/familia/dossier/estado/<job_id>` y luego baja los archivos.
        """
        session = self._require_session()
        if not session:
            return
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            payload = json.loads(raw.decode("utf-8")) if raw.strip() else {}
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": f"JSON inválido: {e}"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "el cuerpo debe ser un objeto JSON"})
            return

        curp = (payload.get("curp") or "").upper().strip()
        if len(curp) != 18:
            self._json(400, {"error": "curp requerida (18 caracteres)"})
            return

        import dossier_jobs as jobs
        try:
            fn = _job_dossier(curp, {
                "presupuesto_tiles": payload.get("presupuesto_tiles"),
                "narrativa": bool(payload.get("narrativa")),
            })
            job_id = jobs.crear(f"Dossier de {curp}", fn, slug=curp)
        except Exception as e:
            self._json(500, {"error": f"no se pudo arrancar el dossier: {e}"})
            return

        self._audit(
            session=session, action="dossier_crear",
            endpoint="/api/v1/familia/dossier", method="POST",
            status_code=200, duration_ms=0,
            query_summary={"curp_prefix": curp[:4]},
        )
        self._json(200, {
            "job_id": job_id,
            "estado": "en_cola",
            "sondeo": f"/api/v1/familia/dossier/estado/{job_id}",
        })

    # 2026-08-24: Handlers para validación individual/unificada por entidad.
    # GET /api/v1/sujeto/validar/<entidad>?curp=...&rfc=...&telefono=...
    #   → consulta TODAS las bases de la entidad, deduplica resultados.
    # GET /api/v1/sujeto/validar/<entidad>/<base>?curp=...&rfc=...&telefono=...
    #   → consulta UNA sola base (alias, nombre de archivo o nombre de entidad).
    def _handle_sujeto_validar_entidad(self, entidad: str):
        """Endpoint unificado: busca en TODAS las bases de la entidad."""
        session = self._require_session()
        if not session:
            return
        from urllib.parse import parse_qs, urlparse
        url = urlparse(self.path)
        q = parse_qs(url.query)
        curp = (q.get("curp", [""])[0] or "").strip()
        rfc = (q.get("rfc", [""])[0] or "").strip()
        telefono = (q.get("telefono", [""])[0] or "").strip()
        limit = int(q.get("limit", ["50"])[0])
        try:
            data = _search_entity_bases(
                entidad, curp=curp, rfc=rfc, telefono=telefono, limit=limit)
            self._json(200, data)
        except Exception as e:
            # Sin esto la traza se perdía y el cliente sólo veía "ver logs"
            # sobre un log que no la tenía.
            import traceback; traceback.print_exc()
            self._json(500, {"error": str(e), "trace": "ver logs"})

    def _handle_sujeto_validar_base(self, entidad: str, base_alias: str):
        """Endpoint granular: busca en UNA sola base de la entidad."""
        session = self._require_session()
        if not session:
            return
        from urllib.parse import parse_qs, urlparse
        url = urlparse(self.path)
        q = parse_qs(url.query)
        curp = (q.get("curp", [""])[0] or "").strip()
        rfc = (q.get("rfc", [""])[0] or "").strip()
        telefono = (q.get("telefono", [""])[0] or "").strip()
        limit = int(q.get("limit", ["50"])[0])
        lookup = BASE_LOOKUP.get(base_alias)
        if not lookup:
            self._json(404, {
                "error": f"base no encontrada: {base_alias}",
                "entidad": entidad,
                "validas_para_entidad": list(ENTITY_TO_BASES.get(entidad, [])),
            })
            return
        ent_resolved, alias_resolved = lookup
        # Override temporal del mapeo de la entidad para que _search_entity_bases
        # consulte solo UNA base.
        original = ENTITY_TO_BASES.get(entidad, ())
        ENTITY_TO_BASES[entidad] = (alias_resolved,)
        try:
            data = _search_entity_bases(
                entidad, curp=curp, rfc=rfc, telefono=telefono, limit=limit)
            data["alias_resolved"] = alias_resolved
            self._json(200, data)
        except Exception as e:
            import traceback; traceback.print_exc()
            self._json(500, {"error": str(e)})
        finally:
            ENTITY_TO_BASES[entidad] = original

    # ==================== ENDPOINTS ADMIN ====================

    def _require_admin(self):
        """Devuelve session si es admin, o None (con respuesta de error ya
        enviada). Usar antes de cada handler admin.

        Se aceptan las dos marcas: la columna `users.is_admin` (la que ven el
        frontend y el panel para mostrar u ocultar la sección) y el nombre
        `admin` (única cuenta que la tenía antes de existir la columna; sin
        esto, renombrar o desmarcar esa cuenta deja el panel sin dueño).
        """
        session = self._require_session()
        if not session:
            return None
        if not (session.get("is_admin") or session.get("username") == "admin"):
            self._json(403, {"error": "solo admin puede acceder"})
            return None
        return session

    def _handle_admin_activity(self):
        """GET /api/admin/activity?username=...&action=...&since=...&limit=...&offset=..."""
        session = self._require_admin()
        if not session:
            return
        t0 = time.time()
        try:
            qs = parse_qs(urlparse(self.path).query)
            username = (qs.get("username", [""])[0] or "").strip() or None
            action = (qs.get("action", [""])[0] or "").strip() or None
            endpoint_like = (qs.get("endpoint", [""])[0] or "").strip() or None
            since_s = (qs.get("since", [""])[0] or "").strip()
            until_s = (qs.get("until", [""])[0] or "").strip()
            since = float(since_s) if since_s else None
            until = float(until_s) if until_s else None
            limit = min(int(qs.get("limit", [100])[0] or 100), 500)
            offset = max(int(qs.get("offset", [0])[0] or 0), 0)
        except (ValueError, TypeError) as e:
            self._json(400, {"error": f"parámetros inválidos: {e}"})
            return

        try:
            data = audit.get_activity(
                username=username, action=action, endpoint_like=endpoint_like,
                since=since, until=until, limit=limit, offset=offset,
            )
        except Exception as e:
            self._json(500, {"error": str(e)})
            return

        self._audit(
            session=session, action="admin_view",
            endpoint="/api/admin/activity", method="GET", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"filters": {"username": username, "action": action,
                                      "endpoint": endpoint_like,
                                      "since": since, "until": until},
                           "results": data["total"]},
        )
        self._json(200, {
            **data,
            "actions_known": audit.ACTIONS,
        })

    def _handle_admin_stats(self):
        """GET /api/admin/stats — estadísticas agregadas por usuario."""
        session = self._require_admin()
        if not session:
            return
        t0 = time.time()
        try:
            stats = audit.get_user_stats(days=30)
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        self._audit(
            session=session, action="admin_view",
            endpoint="/api/admin/stats", method="GET", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"days": 30, "users": len(stats)},
        )
        self._json(200, {
            "users": stats,
            "retention_days": audit.DEFAULT_RETENTION_DAYS,
            "actions_known": audit.ACTIONS,
        })

    def _handle_admin_users_list(self):
        """GET /api/admin/users — lista usuarios con estado is_active, is_admin."""
        session = self._require_admin()
        if not session:
            return
        t0 = time.time()
        try:
            users = auth.list_users_admin()
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        self._audit(
            session=session, action="admin_view",
            endpoint="/api/admin/users", method="GET", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"action": "list", "count": len(users)},
        )
        self._json(200, {"users": users})

    def _handle_admin_users_action(self):
        """POST /api/admin/users — acciones: disable, enable, set_admin,
        delete, reset_password. Body: {action, username, ...}"""
        session = self._require_admin()
        if not session:
            return
        t0 = time.time()
        body = self._read_json_body()
        action = (body.get("action") or "").strip()
        username = (body.get("username") or "").strip().lower()
        if not action or not username:
            self._json(400, {"error": "action y username requeridos"})
            return
        # no permitir acciones sobre sí mismo
        if username == session.get("username") and action in ("disable", "delete"):
            self._json(400, {"error": "no puedes deshabilitar/eliminar tu propia cuenta"})
            return

        try:
            if action == "disable":
                res = auth.set_user_active(username, False)
                audit_action = "user_disable"
            elif action == "enable":
                res = auth.set_user_active(username, True)
                audit_action = "user_enable"
            elif action == "set_admin":
                is_admin = bool(body.get("is_admin", True))
                res = auth.set_user_admin(username, is_admin)
                audit_action = "admin_set"
            elif action == "delete":
                res = auth.delete_user(username)
                audit_action = "user_delete"
            elif action == "reset_password":
                password = body.get("password") or ""
                if not password:
                    self._json(400, {"error": "password requerido"})
                    return
                res = auth.set_user_password(username, password)
                audit_action = "user_reset"
            elif action == "update_profile":
                # Correo (login), nombre visible y, opcionalmente, contraseña.
                with auth._db() as conn:
                    target = conn.execute(
                        "SELECT id FROM users WHERE username=?", (username,)
                    ).fetchone()
                if not target:
                    self._json(404, {"error": "usuario no encontrado"})
                    return
                res = auth.update_user_profile(
                    target["id"],
                    email=body.get("email"),
                    display_name=body.get("display_name"),
                )
                password = body.get("password") or ""
                if password:
                    auth.set_user_password(res["username"], password)
                    res["password_reset"] = True
                audit_action = "user_update"
            else:
                self._json(400, {"error": f"acción desconocida: {action}"})
                return
        except Exception as e:
            self._json(400, {"error": str(e)})
            return

        self._audit(
            session=session, action=audit_action,
            endpoint="/api/admin/users", method="POST", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"target_user": username, "sub_action": action},
        )
        self._json(200, {"ok": True, "action": action, "username": username, "result": res})

    def _handle_admin_subscriptions(self):
        """GET /api/admin/subscriptions — lista todas las suscripciones."""
        session = self._require_admin()
        if not session:
            return
        subs = auth.list_subscriptions_admin()
        self._json(200, {"subscriptions": subs})

    def _handle_admin_subscriptions_action(self):
        """POST /api/admin/subscriptions — actualizar o crear suscripción.
        Body: {subscription_id?, user_id?, plan?, status?, expires_at?}"""
        session = self._require_admin()
        if not session:
            return
        body = self._read_json_body()
        sub_id = body.get("subscription_id")
        user_id = body.get("user_id")

        if sub_id:
            # Actualizar existente
            result = auth.update_subscription_admin(
                subscription_id=int(sub_id),
                plan=body.get("plan"),
                status=body.get("status"),
                expires_at=body.get("expires_at"),
            )
            if result is None:
                self._json(404, {"error": "Suscripción no encontrada"})
                return
        elif user_id and body.get("plan"):
            # Crear nueva suscripción para usuario
            try:
                result = auth.create_subscription(
                    user_id=int(user_id),
                    plan=body["plan"],
                    ip=self._client_ip(),
                    ua=self._user_agent(),
                )
            except Exception as e:
                self._json(400, {"error": str(e)})
                return
        else:
            self._json(400, {"error": "subscription_id o (user_id + plan) requeridos"})
            return

        self._audit(
            session=session, action="admin_update_subscription",
            endpoint="/api/admin/subscriptions", method="POST", status_code=200,
            duration_ms=0,
            query_summary={"user_id": user_id, "plan": body.get("plan"), "status": body.get("status")},
        )
        self._json(200, {"ok": True, "result": result})

    def _handle_admin_konfio_pagos(self):
        """GET /api/admin/konfio/pagos — pagos declarados, pendientes primero."""
        session = self._require_admin()
        if not session:
            return
        qs = parse_qs(urlparse(self.path).query)
        status = (qs.get("status") or [None])[0]
        pagos = auth.listar_pagos_konfio(status=status, limit=300)
        self._json(200, {
            "pagos": pagos,
            "pendientes": sum(1 for p in pagos if p["status"] == "pendiente"),
        })

    def _handle_admin_konfio_pagos_action(self):
        """POST /api/admin/konfio/pagos — aprobar o rechazar un pago declarado.

        Aprobar es lo que activa/renueva el plan 30 días; rechazar exige motivo.
        """
        session = self._require_admin()
        if not session:
            return
        t0 = time.time()
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": "JSON inválido"})
            return
        pago_id = body.get("pago_id") or body.get("id")
        action = (body.get("action") or "").strip().lower()
        if not pago_id:
            self._json(400, {"error": "pago_id requerido"})
            return
        try:
            if action in ("aprobar", "aprobar_pago", "approve"):
                result = auth.aprobar_pago_konfio(
                    pago_id=int(pago_id),
                    revisado_por=session["username"],
                    notas=body.get("notas"),
                )
                accion = "konfio_pago_aprobado"
            elif action in ("rechazar", "rechazar_pago", "reject"):
                result = auth.rechazar_pago_konfio(
                    pago_id=int(pago_id),
                    revisado_por=session["username"],
                    notas=body.get("notas"),
                )
                accion = "konfio_pago_rechazado"
            else:
                self._json(400, {"error": "action debe ser 'aprobar' o 'rechazar'"})
                return
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        self._audit(
            session=session, action=accion,
            endpoint="/api/admin/konfio/pagos", method="POST", status_code=200,
            duration_ms=int((time.time() - t0) * 1000),
            query_summary={"pago_id": pago_id, "action": action,
                           "resultado": result.get("status")},
        )
        self._json(200, {"ok": True, "result": result})

    # ==================== PROVIDER KEYS PER-USUARIO ====================

    # Cache en memoria del health check por (username, provider, api_key_hash).
    # TTL 5 min: si el admin rotó la key, el cache se invalida porque cambió
    # el api_key_hash. Si la key sigue igual, no martillamos la API cada vez
    # que se abre el modal. Estructura: {(username, provider, hash): (ts, ok, detail)}
    _HEALTH_CACHE = {}
    _HEALTH_TTL_SEC = 300  # 5 minutos

    def _health_cache_key(self, username: str, provider: str, api_key: str) -> tuple:
        import hashlib
        h = hashlib.sha256((api_key or "").encode("utf-8")).hexdigest()[:16]
        return (username, provider, h)

    def _provider_health_check(self, provider: str, api_key: str) -> dict:
        """Prueba una API key contra el endpoint /health del provider.

        Returns: {"ok": bool, "detail": str}
        Nunca lanza excepción — devuelve ok=False con detalle.
        """
        try:
            if provider == "singula":
                from providers.singula import SingulaClient
                c = SingulaClient(api_key=api_key, timeout=15)
                h = c.health()
                return {"ok": bool(h.get("ok")), "detail": h}
            if provider == "apify":
                from providers.apify_osint import ApifyOSINTClient
                c = ApifyOSINTClient(api_key=api_key, timeout=15)
                h = c.health()
                return {"ok": bool(h.get("ok")), "detail": h}
            if provider == "tlaloc":
                from providers.tlaloc import TlalocClient
                # 2026-10-13: timeout 40, no 15. El sondeo de salud tarda ~14 s (consulta
                # real al SAT con un RFC malformado); y el sondeo anterior, que probaba la
                # ruta de «CURP no encontrada», se iba a >90 s. Con 15 s se cortaba a media
                # respuesta y la cuenta aparecía como «key_unreachable» estando bien.
                c = TlalocClient(api_key=api_key, timeout=40)
                h = c.health()
                return {"ok": bool(h.get("ok")), "detail": h}
            return {"ok": False, "detail": f"provider sin health check: {provider}"}
        except Exception as e:
            return {"ok": False, "detail": f"{type(e).__name__}: {e}"}

    def _check_provider_for_user(self, username: str, provider: str) -> dict:
        """Devuelve el estado de disponibilidad de un provider para un usuario.

        Lógica:
          1) Buscar key del usuario en user_provider_keys (cifrada).
          2) Si NO hay, fallback a la key global del .env.
          3) Si tampoco hay, available=False, reason="no_key".
          4) Si hay key, correr health check (con cache 5min).
             - ok=True  → available=True, reason="ok"
             - ok=False → available=False, reason="key_invalid" o "key_expired"

        Returns: {"provider": str, "available": bool, "reason": str,
                  "source": "user"|"global"|"none", "last_used": epoch|None,
                  "last_ok": epoch|None, "last_error": str|None}
        """
        from providers.provider_factory import resolve_api_key
        api_key, source = resolve_api_key(username, provider)
        result = {
            "provider": provider,
            "available": False,
            "reason": "no_key",
            "source": source,
        }
        if not api_key:
            return result
        # metadata de uso reciente (si el usuario tiene key per-usuario)
        try:
            keys = auth.list_provider_keys(username)
            for k in keys:
                if k["provider"] == provider:
                    result["last_used"] = k.get("last_used")
                    result["last_ok"] = k.get("last_ok")
                    result["last_error"] = k.get("last_error")
                    break
        except Exception:
            pass

        # health check con cache
        cache_key = self._health_cache_key(username, provider, api_key)
        cached = self._HEALTH_CACHE.get(cache_key)
        now = time.time()
        if cached and (now - cached[0]) < self._HEALTH_TTL_SEC:
            ok, detail = cached[1], cached[2]
        else:
            health = self._provider_health_check(provider, api_key)
            ok = bool(health.get("ok"))
            detail = health.get("detail")
            self._HEALTH_CACHE[cache_key] = (now, ok, detail)

        if ok:
            result["available"] = True
            result["reason"] = "ok"
            result["health_detail"] = detail
        else:
            result["available"] = False
            # distinguir entre key inválida y key expirada según el detail
            detail_str = str(detail or "").lower()
            if "401" in detail_str or "unauthorized" in detail_str or "invalid" in detail_str:
                result["reason"] = "key_invalid"
            elif "expired" in detail_str:
                result["reason"] = "key_expired"
            else:
                result["reason"] = "key_unreachable"
            result["health_detail"] = detail
        return result

    def _list_available_providers_for_user(self, username: str) -> list:
        """Devuelve SOLO los providers disponibles para el usuario.

        "Disponible" = tiene key (per-usuario o global) Y pasa health check.
        Cache del health check: 5 min.

        Lista de providers soportados: singula, apify, tlaloc.
        """
        out = []
        for provider in ("singula", "apify", "tlaloc"):
            out.append(self._check_provider_for_user(username, provider))
        return out

    def _handle_account_profile(self):
        """GET /api/account/profile — datos editables de la cuenta actual."""
        session = self._require_session()
        if not session:
            return
        try:
            perfil = auth.get_user_profile(session["user_id"])
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        if not perfil:
            self._json(404, {"error": "usuario no encontrado"})
            return
        self._json(200, {"ok": True, "user": perfil})

    def _handle_account_profile_update(self):
        """POST /api/account/profile — cambia correo (login) y/o nombre visible.

        Body: {email?, display_name?, current_password?}. El correo es el
        `username` de la cuenta, así que cambiarlo exige la contraseña actual.
        """
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": "JSON inválido"})
            return
        email = body.get("email")
        display_name = body.get("display_name")
        if email is None and display_name is None:
            self._json(400, {"error": "nada que actualizar"})
            return
        email_change = False
        if email is not None:
            email = str(email).strip().lower()
            if (not email or "@" not in email or len(email) > 190
                    or any(c.isspace() for c in email)):
                self._json(400, {"error": "Correo inválido"})
                return
            email_change = email != (session.get("username") or "").lower()
        if email_change and not auth.check_password(session["user_id"], body.get("current_password") or ""):
            self._json(400, {"error": "La contraseña actual no es correcta"})
            return
        try:
            perfil = auth.update_user_profile(
                session["user_id"], email=email, display_name=display_name
            )
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        self._audit(
            session=session, action="account_profile_update",
            endpoint="/api/account/profile", method="POST", status_code=200,
            duration_ms=0,
            query_summary={"email_changed": bool(email_change),
                           "display_name_changed": display_name is not None},
        )
        self._json(200, {"ok": True, "user": perfil, "email_changed": bool(email_change)})

    def _handle_account_password_change(self):
        """POST /api/account/password — cambio con la contraseña actual.

        Cierra las demás sesiones y conserva la que hizo el cambio.
        """
        session = self._require_session()
        if not session:
            return
        body = self._read_json_body()
        if "_error" in body:
            self._json(400, {"error": "JSON inválido"})
            return
        try:
            auth.change_own_password(
                session["user_id"],
                body.get("current_password") or "",
                body.get("new_password") or "",
            )
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        except Exception as e:
            self._json(500, {"error": str(e)})
            return
        cerradas = auth.delete_other_sessions(session["user_id"], self._get_session_token())
        self._audit(
            session=session, action="account_password_change",
            endpoint="/api/account/password", method="POST", status_code=200,
            duration_ms=0, query_summary={"other_sessions_closed": cerradas},
        )
        self._json(200, {"ok": True, "other_sessions_closed": cerradas})

    def _handle_account_provider_keys_available(self):
        """GET /api/account/provider-keys/available — solo providers que
        el usuario puede usar AHORA (key válida + health OK)."""
        session = self._require_session()
        if not session:
            return
        username = session["username"]
        providers = self._list_available_providers_for_user(username)
        # Solo devolver los disponibles
        available = [p for p in providers if p["available"]]
        # agregar también la lista enmascarada para mostrar al user
        user_keys = auth.list_provider_keys(username)
        masked_map = {k["provider"]: k["masked"] for k in user_keys}
        for p in available:
            p["masked"] = masked_map.get(p["provider"], f"({p['source']})")
        self._json(200, {"username": username, "providers": available})

    def _handle_account_provider_keys_list(self):
        """GET /api/account/provider-keys — lista keys del usuario actual."""
        session = self._require_session()
        if not session:
            return
        username = session["username"]
        keys = auth.list_provider_keys(username)
        self._json(200, {"username": username, "keys": keys})

    def _handle_account_provider_key_one(self, provider: str):
        """GET/PUT/DELETE /api/account/provider-keys/<provider>"""
        session = self._require_session()
        if not session:
            return
        username = session["username"]
        method = self.command.upper()
        try:
            if method == "GET":
                # mostrar enmascarada (consistente con list)
                keys = auth.list_provider_keys(username)
                match = [k for k in keys if k["provider"] == provider.lower()]
                if not match:
                    self._json(404, {"error": "no key configurada"})
                    return
                self._json(200, {"username": username, **match[0]})
                return
            if method == "PUT":
                body = self._read_json_body()
                api_key = (body.get("api_key") or "").strip()
                if not api_key:
                    self._json(400, {"error": "api_key requerida"})
                    return
                # validar provider
                try:
                    from providers.keyring import validate_provider
                    provider = validate_provider(provider)
                except ValueError as e:
                    self._json(400, {"error": str(e)})
                    return
                # health check (no bloquea el guardado si falla: el usuario
                # podría estar reconfigurando una key que aún no está activa
                # en el dashboard del provider; el guardado es éxito, el
                # health es advisory)
                health = self._provider_health_check(provider, api_key)
                try:
                    res = auth.set_provider_key(username, provider, api_key)
                except ValueError as e:
                    self._json(400, {"error": str(e)})
                    return
                self._audit(
                    session=session, action="provider_key_set",
                    endpoint=f"/api/account/provider-keys/{provider}",
                    method="PUT", status_code=200,
                    duration_ms=0,
                    query_summary={"provider": provider, "health_ok": health["ok"]},
                )
                self._json(200, {
                    "ok": True,
                    "saved": res,
                    "health": health,
                    "warning": None if health["ok"] else
                        "key guardada pero health check falló — verifica que esté activa"
                })
                return
            if method == "DELETE":
                try:
                    from providers.keyring import validate_provider
                    provider = validate_provider(provider)
                except ValueError as e:
                    self._json(400, {"error": str(e)})
                    return
                res = auth.delete_provider_key(username, provider)
                self._audit(
                    session=session, action="provider_key_delete",
                    endpoint=f"/api/account/provider-keys/{provider}",
                    method="DELETE", status_code=200,
                    duration_ms=0,
                    query_summary={"provider": provider, "was_set": res.get("deleted")},
                )
                self._json(200, {"ok": True, **res})
                return
            self._json(405, {"error": f"método no soportado: {method}"})
        except Exception as e:
            self._json(500, {"error": str(e)})

    def _handle_admin_user_provider_keys_available(self, target_username: str):
        """GET /api/admin/users/{user}/provider-keys/available — admin ve
        solo los providers que el usuario objetivo puede usar AHORA."""
        session = self._require_admin()
        if not session:
            return
        target_username = (target_username or "").strip().lower()
        if not target_username:
            self._json(400, {"error": "username requerido"})
            return
        if not auth._get_user_id(target_username):
            self._json(404, {"error": f"usuario no existe: {target_username}"})
            return
        providers = self._list_available_providers_for_user(target_username)
        available = [p for p in providers if p["available"]]
        # agregar máscara para los disponibles
        user_keys = auth.list_provider_keys(target_username)
        masked_map = {k["provider"]: k["masked"] for k in user_keys}
        for p in available:
            p["masked"] = masked_map.get(p["provider"], f"({p['source']})")
        self._json(200, {"username": target_username, "providers": available})

    def _handle_admin_user_provider_keys_list(self, target_username: str):
        """GET /api/admin/users/<username>/provider-keys — admin ve keys de otro user."""
        session = self._require_admin()
        if not session:
            return
        target_username = (target_username or "").strip().lower()
        if not target_username:
            self._json(400, {"error": "username requerido"})
            return
        if not auth._get_user_id(target_username):
            self._json(404, {"error": f"usuario no existe: {target_username}"})
            return
        keys = auth.list_provider_keys(target_username)
        self._json(200, {"username": target_username, "keys": keys})

    def _handle_admin_user_provider_key_one(self, target_username: str, provider: str):
        """PUT/DELETE /api/admin/users/<username>/provider-keys/<provider>
        Admin puede editar/borrar keys de otros usuarios."""
        session = self._require_admin()
        if not session:
            return
        target_username = (target_username or "").strip().lower()
        method = self.command.upper()
        if not auth._get_user_id(target_username):
            self._json(404, {"error": f"usuario no existe: {target_username}"})
            return
        try:
            from providers.keyring import validate_provider
            provider = validate_provider(provider)
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        try:
            if method == "PUT":
                body = self._read_json_body()
                api_key = (body.get("api_key") or "").strip()
                if not api_key:
                    self._json(400, {"error": "api_key requerida"})
                    return
                health = self._provider_health_check(provider, api_key)
                res = auth.set_provider_key(target_username, provider, api_key)
                self._audit(
                    session=session, action="admin_provider_key_set",
                    endpoint=f"/api/admin/users/{target_username}/provider-keys/{provider}",
                    method="PUT", status_code=200,
                    duration_ms=0,
                    query_summary={
                        "target_user": target_username,
                        "provider": provider,
                        "health_ok": health["ok"],
                    },
                )
                self._json(200, {
                    "ok": True,
                    "saved": res,
                    "health": health,
                    "warning": None if health["ok"] else
                        "key guardada pero health check falló — verifica que esté activa",
                })
                return
            if method == "DELETE":
                res = auth.delete_provider_key(target_username, provider)
                self._audit(
                    session=session, action="admin_provider_key_delete",
                    endpoint=f"/api/admin/users/{target_username}/provider-keys/{provider}",
                    method="DELETE", status_code=200,
                    duration_ms=0,
                    query_summary={
                        "target_user": target_username,
                        "provider": provider,
                        "was_set": res.get("deleted"),
                    },
                )
                self._json(200, {"ok": True, **res})
                return
            self._json(405, {"error": f"método no soportado: {method}"})
        except Exception as e:
            self._json(500, {"error": str(e)})

    def _handle_validar(self):
        """POST /api/validar — ejecuta UNA validación a petición, con query editable."""
        session = self._require_session()
        if not session:
            return
        username = session["username"]
        try:
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln) if ln else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            validation_id = payload.get("validation_id", "").strip()
            curp = payload.get("curp", "").upper().strip()
            query = payload.get("query", "").strip()
            sujeto = payload.get("sujeto", {})
            rfc = payload.get("rfc", "")

            # Catálogo: la vista de Búsquedas Externas pide la lista antes de
            # ejecutar nada. No consume cupo ni llama a ningún proveedor.
            if not validation_id and query == "list":
                defs = _build_validations(sujeto or {"curp": curp, "rfc": rfc})
                self._json(200, {"validations": defs})
                return

            if not validation_id:
                self._json(400, {"error": "falta validation_id"})
                return

            # --- Compuerta de plan y cupo -------------------------------------
            # Cada validación externa cuesta dinero real (Singula cobra por
            # consulta). El id lleva el proveedor: apify-* / singula-*.
            proveedor = validation_id.split("-", 1)[0]
            capacidad = {"apify": "osint", "singula": "singula"}.get(proveedor)
            if capacidad:
                limites = self._limites_plan(session)
                if limites is None:
                    self._json(403, {
                        "error": "Suscripción requerida",
                        "code": "NO_SUBSCRIPTION",
                    })
                    return
                if not limites.get(capacidad):
                    sub = auth.get_subscription(session["user_id"]) or {}
                    self._json(403, {
                        "error": "Tu plan no incluye esta búsqueda externa",
                        "code": "PLAN_FEATURE",
                        "capacidad": capacidad,
                        "plan_actual": sub.get("plan"),
                        "plan_requerido": "empresarial" if capacidad == "singula" else "profesional",
                    })
                    return
                if not self._es_admin(session):
                    cupo = auth.check_and_increment(session["user_id"], "rastreo")
                    if not cupo.get("allowed"):
                        self._json(429, {
                            "error": cupo.get("error") or "Cupo de rastreos agotado",
                            "code": "QUOTA_EXCEEDED",
                            "usage": cupo,
                        })
                        return

            result, cost = _run_validation(validation_id, curp, query, sujeto, rfc, username=username)
            resp = {
                "validation_id": validation_id,
                "query": query,
                "cost_mxn": cost,
                "result": result,
            }
            if capacidad:
                resp["rastreos"] = auth.get_usage(session["user_id"], "rastreo")
            self._json(200, resp)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json(500, {"error": str(e)})

    # 2026-08-24: dispatcher para /api/v1/sujeto/validar/<entidad>[/<base>].
    def _handle_validar_dispatch(self, url):
        """Parsea la URL y delega a _handle_sujeto_validar_entidad / _handle_sujeto_validar_base."""
        # url.path = /api/v1/sujeto/validar/<entidad>[/<base>]
        rest = url.path[len("/api/v1/sujeto/validar/"):]
        if not rest:
            self._json(400, {"error": "falta entidad en URL"})
            return
        parts = [p for p in rest.split("/") if p]
        entidad = parts[0]
        base_alias = parts[1] if len(parts) >= 2 else None
        if base_alias is None:
            self._handle_sujeto_validar_entidad(entidad)
        else:
            self._handle_sujeto_validar_base(entidad, base_alias)


# === helpers para /api/sujeto y /api/validar ==============================

def parse_fecnac(fecnac):
    """Convierte YYYY-MM-DD → day, month, year."""
    if fecnac:
        try:
            parts = str(fecnac).split("-")
            return {"day": parts[2], "month": parts[1], "year": parts[0]}
        except Exception:
            pass
    return {"day": "", "month": "", "year": ""}


def _ai_filter_matches(subject: dict, matches: list, fuente: str) -> dict:
    # Alias inmutable al original, sobrevive cualquier reasignación del
    # nombre en el módulo (e.g. cuando un test hace patch).
    return _ai_filter_matches_real(subject, matches, fuente)


def _ai_filter_matches_real(subject: dict, matches: list, fuente: str) -> dict:
    """Envía los matches de CFE/ISSSTE/etc a Ollama Cloud para que la IA determine
    cuáles corresponden al sujeto.

    Args:
        subject: dict con keys del sujeto: nombre, paterno, materno, curp, rfc,
                 fecnac, sexo, cp, estado. Solo se usan las presentes.
        matches: lista de dicts (las filas devueltas por el endpoint correspondiente).
                 Cada match debe tener al menos keys identificadoras.
        fuente: 'cfe' | 'issste' | 'att' | etc. Sirve para que la IA sepa qué
                campos analizar.

    Returns:
        dict con:
          - matches_filtrados: lista de matches originales + score + razon
          - confianza_global: 'alta' | 'media' | 'baja' | 'sin_datos'
          - resumen: texto corto de la IA
          - error: str si falló
          - skipped: bool si no se ejecutó (sin IA o matches vacíos)
    """
    if not matches:
        return {"matches_filtrados": [], "confianza_global": "sin_datos",
                "resumen": "Sin matches para analizar.", "skipped": True}
    try:
        from providers.ollama_cloud import OllamaCloudClient
    except Exception as e:
        return {"matches_filtrados": [], "confianza_global": "sin_datos",
                "resumen": f"OllamaCloudClient no disponible: {e}",
                "skipped": True, "error": str(e)}

    # Cargar API key desde config (que ya cargó .env) o env directo.
    api_key = None
    model = None
    try:
        from config import config
        api_key = getattr(config, "ollama_api_key", None) or os.getenv("OLLAMA_API_KEY")
        model = getattr(config, "ollama_model", None) or os.getenv("OLLAMA_MODEL", "deepseek-v4-pro")
    except Exception:
        api_key = os.getenv("OLLAMA_API_KEY")
        model = os.getenv("OLLAMA_MODEL", "deepseek-v4-pro")
    if not api_key:
        return {"matches_filtrados": [], "confianza_global": "sin_datos",
                "resumen": "OLLAMA_API_KEY no configurada",
                "skipped": True, "error": "no_api_key"}

    # Descripción del sujeto
    subj_lines = [f"Sujeto (target):"]
    for k in ["nombre", "nombres", "paterno", "materno", "curp", "rfc",
              "fecnac", "sexo", "cp", "estado"]:
        v = subject.get(k)
        if v:
            subj_lines.append(f"  - {k}: {v}")
    subj_str = "\n".join(subj_lines)

    # Lista compacta de matches (solo campos relevantes para CFE/ISSSTE)
    match_lines = []
    for i, m in enumerate(matches):
        keys = ["id", "paterno", "materno", "nombres", "nombre",
                "cargo", "nombramiento", "sexo", "sueldo", "ramo",
                "entidad", "estado", "modalidad", "sector",
                "nombre", "direccion", "colonia", "cp", "division",
                "num_servicio", "rfc"]
        parts = []
        for k in keys:
            v = m.get(k)
            if v is not None and v != "":
                parts.append(f"{k}={v}")
        match_lines.append(f"[{i}] " + " | ".join(parts))
    matches_str = "\n".join(match_lines)

    prompt = f"""Eres un analista KYC. Tu trabajo es determinar cuáles de los {len(matches)}
siguientes registros encontrados en {fuente.upper()} corresponden plausiblemente al sujeto objetivo.

SUJETO (target):
{subj_str}

REGISTROS ENCONTRADOS ({len(matches)} matches):
{matches_str}

INSTRUCCIONES:
1. Para CADA match (índice 0 a {len(matches)-1}), asigna un score 0.0-1.0 que representa
   la probabilidad de que sea el mismo individuo que el sujeto.
2. Da una razón corta (≤15 palabras) explicando el score.
3. Score >= 0.70 = coincidencia fuerte; 0.40-0.70 = dudoso; < 0.40 = NO es el sujeto.
4. confianza_global = "alta" si hay al menos un match con score >= 0.70; "media" si el mejor
   score está entre 0.40-0.69; "baja" si todos < 0.40.
5. resumen = frase corta (≤25 palabras) describiendo qué encontraste.

IMPORTANTE: responde SOLO con JSON válido (sin texto antes ni después, sin bloques markdown).
Estructura exacta:
{{"matches":[{{"index":0,"score":0.5,"razon":"texto"}},{{"index":1,"score":0.1,"razon":"texto"}}],"confianza_global":"baja","resumen":"texto"}}"""

    try:
        client = OllamaCloudClient(api_key=api_key, model=model, timeout=60)
        r = client.chat(
            messages=[
                {"role": "system",
                 "content": "Eres un analista KYC experto en matching de identidad."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=2048,
            format_json=True,
        )
        if r.get("error"):
            return {"matches_filtrados": matches, "confianza_global": "sin_datos",
                    "resumen": f"IA error: {r['error']}", "skipped": True,
                    "error": r["error"]}
        content = (r.get("message") or "").strip()
        # Extraer JSON (puede venir envuelto en ```json ... ```)
        if content.startswith("```"):
            # Buscar el bloque JSON dentro de los backticks
            m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
            if m:
                content = m.group(1)
            else:
                content = content.strip("`").replace("json", "", 1).strip()
        # Si empieza con texto antes del JSON, encontrar el primer {
        if not content.startswith("{"):
            i = content.find("{")
            if i >= 0:
                content = content[i:]
            j = content.rfind("}")
            if j >= 0:
                content = content[:j+1]
        try:
            data = json.loads(content)
        except Exception as e:
            return {"matches_filtrados": matches, "confianza_global": "sin_datos",
                    "resumen": f"IA no devolvió JSON válido: {e}",
                    "skipped": True, "error": str(e),
                    "raw_ai_response": content[:500]}

        # Enriquecer matches con score/razon
        ia_matches = data.get("matches", [])
        idx_map = {x.get("index"): x for x in ia_matches if isinstance(x, dict)}
        enriched = []
        for i, m in enumerate(matches):
            ia = idx_map.get(i, {})
            score = float(ia.get("score", 0) or 0)
            enriched.append({
                **m,
                "ai_score": round(score, 3),
                "ai_razon": str(ia.get("razon", ""))[:200],
                "ai_match": score >= 0.70,
            })

        confianza = data.get("confianza_global", "sin_datos")
        if confianza not in ("alta", "media", "baja", "sin_datos"):
            confianza = "sin_datos"
        return {
            "matches_filtrados": enriched,
            "confianza_global": confianza,
            "resumen": str(data.get("resumen", ""))[:500],
            "model": r.get("model"),
            "tokens_in": r.get("tokens_in"),
            "tokens_out": r.get("tokens_out"),
            "duration_ms": round(r.get("duration_ms", 0), 1),
            "skipped": False,
        }
    except Exception as e:
        return {"matches_filtrados": matches, "confianza_global": "sin_datos",
                "resumen": f"Exception: {e}", "skipped": True, "error": str(e)}


def _extract_checkid_str(node, key=None):
    """Extrae un valor string de un dict de CheckID, buscando por clave conocida."""
    if node is None:
        return None
    if isinstance(node, (str, int, float)):
        return str(node).strip() or None
    if isinstance(node, dict):
        # claves conocidas según API CheckID
        keys = []
        if key:
            keys.append(key)
        keys += ["nss", "codigoPostal", "regimenesFiscales", "emailContacto", "email",
                 "razonSocial", "rfc", "valor", "resultado"]
        for k in keys:
            if k in node:
                v = node[k]
                if isinstance(v, (str, int, float)):
                    s = str(v).strip()
                    if s:
                        return s
        # fallback: primer valor string no-vacío del dict
        for v in node.values():
            if isinstance(v, (str, int, float)):
                s = str(v).strip()
                if s:
                    return s
    return None


def get_checkid_client():
    from config import config
    if not hasattr(config, "_broker_clients"):
        config._broker_clients = {}
    if "checkid" not in config._broker_clients:
        from providers.checkid import CheckIdClient
        config._broker_clients["checkid"] = CheckIdClient(
            config.checkid_api_key,
            base_url=config.checkid_base_url,
        )
    return config._broker_clients["checkid"]


# === Guarda de créditos CheckID (fallback universal) =====================
# 2026-08-20: cuando un CURP no existe en el padrón, el sistema hace fallback
# automático a CheckID. Para no vaciar el saldo accidentalmente (cada Busqueda
# cuesta créditos), validamos SolicitudesRestantes antes de cada llamada y
# cacheamos la respuesta 60s para no martillar la API.
_CHECKID_CREDITS_CACHE = {"value": None, "ts": 0.0, "umbral": 5}


def _checkid_creditos_disponibles(umbral: int = 5, ttl_s: int = 60) -> bool:
    """Devuelve True si CheckID tiene al menos `umbral` créditos disponibles.

    Cachea el resultado por `ttl_s` segundos. Si no se puede consultar
    (sin api_key, error de red, etc.), devuelve False para proteger el saldo.
    """
    import time as _t
    from config import config
    if not config.checkid_api_key:
        return False
    now = _t.time()
    if (
        _CHECKID_CREDITS_CACHE["value"] is not None
        and (now - _CHECKID_CREDITS_CACHE["ts"]) < ttl_s
        and _CHECKID_CREDITS_CACHE["umbral"] == umbral
    ):
        return _CHECKID_CREDITS_CACHE["value"]
    try:
        cc = get_checkid_client()
        health = cc.health()
        ok = bool(health.get("ok"))
        # health.solicitudes_restantes viene como dict {"restantes": N, ...}
        # o como número directo según plan.
        restantes = None
        sr = health.get("solicitudes_restantes")
        if isinstance(sr, dict):
            restantes = sr.get("restantes") or sr.get("disponibles") or sr.get("total")
        elif isinstance(sr, (int, float)):
            restantes = sr
        disponible = ok and (restantes is None or restantes >= umbral)
        _CHECKID_CREDITS_CACHE.update({"value": disponible, "ts": now, "umbral": umbral})
        return disponible
    except Exception:
        _CHECKID_CREDITS_CACHE.update({"value": False, "ts": now, "umbral": umbral})
        return False


def _resolver_identidad_v2(curp: str, *, rfc_hint: str = "", nss_hint: str = "",
                           nombre: str = "", paterno: str = "", materno: str = "",
                           plan: str = "", validacion_previa: bool = False,
                           con_ext=None) -> "dict | None":
    """Compuerta v2: barrido local gratis -> escalada automática a ConsultaÚnica.

    Se usa cuando CheckID está pausado (CHECKID_ENABLED=false) para que los
    puntos que antes caían a CheckID obtengan RFC/NSS (y contacto de AFOR)
    del flujo local-primero. Devuelve un dict con la MISMA forma que
    `CheckIdClient.get_full` para no tocar a los consumidores (mismo esquema
    con "exitoso"/"rfc"/"nss"), o None si no hay nada que aportar.
    """
    from config import config
    from coherencia import fecnac_desde_curp
    import flujo_busqueda_v2 as _flujo

    # 1) Barrido local (gratis) de RFC/NSS por CURP.
    rfc_local, nss_local = "", ""
    fuentes_rfc, fuentes_nss = [], []
    if con_ext is not None:
        try:
            r = con_ext.execute(
                "SELECT rfc, nss FROM api.imss_salud_full WHERE curp = ? LIMIT 1",
                [curp],
            ).fetchall()
            if r:
                rfc_local = (r[0][0] or "").strip()
                nss_local = (r[0][1] or "").strip()
                if nss_local:
                    fuentes_nss.append("imss_salud")
                if rfc_local:
                    fuentes_rfc.append("imss_salud")
        except Exception:
            pass
    rfc_local = rfc_local or (rfc_hint or "").strip()
    nss_local = nss_local or (nss_hint or "").strip()

    # 2) Cache: si el perfil ya tiene cu_* con contacto, no se re-paga.
    cacheado = {}
    try:
        from perfil_completo_db import leer_perfil
        perfil = leer_perfil(con_ext, curp) if con_ext is not None else None
        if perfil:
            cu = perfil.get("cu_data") or {}
            if isinstance(cu, str):
                import json as _json
                cu = _json.loads(cu) if cu else {}
            cto = perfil.get("cu_contacto") or {}
            if isinstance(cto, str):
                import json as _json
                cto = _json.loads(cto) if cto else {}
            cacheado = {
                "afore": cu.get("afore", ""), "email": cto.get("email", ""),
                "telefono": cto.get("telefono", ""),
            }
            if not rfc_local:
                rfc_local = perfil.get("rfc") or ""
            if not nss_local:
                nss_local = perfil.get("nss") or ""
    except Exception:
        pass

    local = {
        "curp": curp, "nombre": nombre, "paterno": paterno, "materno": materno,
        "fecnac": fecnac_desde_curp(curp) or "",
        "en_padron": bool(nombre),
        "rfc": {"rfc": rfc_local, "rfc_fuentes": fuentes_rfc},
        "nss": {"nss": nss_local, "nss_fuentes": fuentes_nss},
        "afore": cacheado,
    }
    try:
        res = _flujo.resolver(
            local=local, plan=plan, validacion_previa=validacion_previa,
            mock=bool(getattr(config, "consultaunica_mock", False)),
        )
    except Exception:
        return None

    ui = _flujo.formatear_para_ui(res)
    if not any(ui["valores"].get(k) for k in ("rfc", "nss", "email", "telefono")):
        return None

    # Persistir lo que se pagó (no re-cobrar en la siguiente corrida).
    if res["costo_creditos"] > 0 and res["consultado"] and con_ext is not None:
        try:
            from perfil_completo_db import updatear_consultaunica
            updatear_consultaunica(
                con_ext, curp,
                {"nss": ui["valores"].get("nss", ""), "rfc": ui["valores"].get("rfc", ""),
                 "afore": ui["valores"].get("afore", "")},
                contacto=ui["contacto"], costo_creditos=res["costo_creditos"],
            )
        except Exception:
            pass

    # Forma compatible con CheckIdClient.get_full.
    return {
        "exitoso": True,
        "fuente": "consultaunica_v2",
        "rfc": ui["valores"].get("rfc") or None,
        "nss": ui["valores"].get("nss") or None,
        "afore": ui["valores"].get("afore") or None,
        "email": ui["contacto"].get("email") or None,
        "telefono": ui["contacto"].get("telefono") or None,
        "costo_creditos": ui["costo_creditos"],
        "consultado": [c["servicio"] for c in ui["consultado"]],
        "avisos": ui["avisos"],
    }


def _checkid_lookup(curp: str, rfc_hint: str = "") -> "dict | None":
    """Llama CheckID solo si hay créditos. Devuelve dict normalizado o None.

    None significa "no se consultó" (sin créditos / error). El caller debe
    distinguir None de un dict con exitoso=False (que sí se consultó y
    devolvió error de negocio).

    2026-10-08 (flujo v2): si CheckID está pausado (CHECKID_ENABLED=false),
    NO se llama al proveedor; en su lugar corre la compuerta local-primero
    sobre ConsultaÚnica. Así los tres puntos que caían a CheckID siguen
    obteniendo RFC/NSS/conacto sin gastar cuando el dato local ya es
    concluyente.
    """
    from config import config
    if not getattr(config, "checkid_enabled", False):
        try:
            con_ext = _init_extended_con()
        except Exception:
            con_ext = None
        return _resolver_identidad_v2(curp, rfc_hint=rfc_hint, con_ext=con_ext)

    if not _checkid_creditos_disponibles():
        return None
    try:
        cc = get_checkid_client()
        return cc.get_full(curp, rfc_hint)
    except Exception:
        return None


def get_singula_client(username: str = None):
    """Devuelve SingulaClient per-usuario (con fallback a global).

    Args:
        username: usuario autenticado. Si es None, usa solo la key global
                  (modo legacy para scripts sin auth).
    """
    from config import config
    if username:
        from providers.provider_factory import get_singula_client as _factory
        c = _factory(username)
        if c:
            return c
    # fallback global (legacy)
    if not hasattr(config, "_broker_clients"):
        config._broker_clients = {}
    if "singula" not in config._broker_clients:
        from providers.singula import SingulaClient
        config._broker_clients["singula"] = SingulaClient(
            config.singula_api_key,
            organization_id=config.singula_org_id,
            env=config.singula_env,
        )
    return config._broker_clients["singula"]


def get_tlaloc_client(username: str = None):
    """Devuelve TlalocClient per-usuario (con fallback a global)."""
    from config import config
    if username:
        from providers.provider_factory import get_tlaloc_client as _factory
        c = _factory(username)
        if c:
            return c
    # fallback global (legacy)
    if not hasattr(config, "_broker_clients"):
        config._broker_clients = {}
    if "tlaloc" not in config._broker_clients:
        from providers.tlaloc import TlalocClient
        config._broker_clients["tlaloc"] = TlalocClient(config.tlaloc_api_key)
    return config._broker_clients["tlaloc"]


def _generate_map_for_sujeto(sujeto: dict) -> tuple:
    """Genera un mapa estático (PNG base64) para la dirección del sujeto.

    Returns:
        (map_image_base64: str | None, map_location: dict | None)
    """
    import base64
    from report_generator import _build_direccion, geocode_address, generate_static_map

    direccion = _build_direccion(sujeto)
    cp = str(sujeto.get("cp", "")).strip()[:5]

    if not direccion or direccion == "—":
        return None, None

    # Intentar geocodificar dirección completa, luego solo CP
    geo = geocode_address(direccion, cp)
    if not geo and cp and cp != "00000":
        geo = geocode_address("", cp)

    if not geo:
        return None, None

    try:
        img_bytes = generate_static_map(geo["lat"], geo["lon"])
        img_b64 = base64.b64encode(img_bytes).decode("ascii")
        return img_b64, {**geo, "direccion": direccion}
    except Exception:
        return None, None


def _generate_map_for_cp(cp: str, source: str = "") -> tuple:
    """Genera un mapa estático para un CP específico (no del padrón).

    Útil cuando CheckID o Singula devuelven un CP distinto al del padrón.
    Returns:
        (map_image_base64: str | None, map_location: dict | None)
    """
    import base64
    from report_generator import geocode_address, generate_static_map

    cp = str(cp or "").strip().zfill(5)[:5]
    if not cp or cp == "00000":
        return None, None

    geo = geocode_address("", cp)
    if not geo:
        return None, None

    try:
        img_bytes = generate_static_map(geo["lat"], geo["lon"])
        img_b64 = base64.b64encode(img_bytes).decode("ascii")
        loc = {**geo, "direccion": f"CP {cp}", "source": source}
        return img_b64, loc
    except Exception:
        return None, None


def _collect_addresses_for_sujeto(sujeto: dict, enrichment: dict = None) -> list:
    """Recolecta TODAS las direcciones del sujeto en TODAS las bases.

    Cada elemento es un dict:
      {
        "titulo": "Domicilio Padrón" | "Domicilio CFE #1" | etc,
        "fuente": "padron" | "cfe" | "att" | "imss" | "telcel" | "repuve" | "sepomex" | "checkid",
        "direccion": texto,
        "cp": str (5 dígitos o ""),
        "metadata": {...},  # datos extra para identificación
      }

    Las direcciones REPUVE también se devuelven en `repuve_addresses` (segundo
    elemento de la tupla) para que el reporte las pinte como listado sin mapa.

    2026-08-13: extrae de:
      - padrón (sujeto directo)
      - cfe (todas las coincidencias de api.cfe_medidor por nombre)
      - att (api.att_persona por RFC)
      - telcel (api.telcel_lineas por RFC, todas las coincidencias)
      - imss (api.imss_asegurado por CURP, domicilio empresa)
      - repuve (api.repuve_de_persona por RFC)
      - empleadores (api.empleadores por RFC, dom_empresa)
      - sepomex (CP del padrón, fallback si no hay dirección)
      - checkid (CP del enriquecimiento)
    """
    addresses = []
    repuve_addresses = []  # 2026-08-20: listado REPUVE separado para sección 04d

    # 1. Padrón
    try:
        from report_generator import _build_direccion
        direccion = _build_direccion(sujeto)
        cp = str(sujeto.get("cp", "")).strip().zfill(5)[:5]
        if direccion and direccion != "—":
            addresses.append({
                "titulo": "Domicilio Padrón Electoral",
                "fuente": "padron",
                "direccion": direccion,
                "cp": cp,
                "metadata": {
                    "folio": sujeto.get("folio", ""),
                    "seccion": sujeto.get("seccion", ""),
                    "estado": sujeto.get("estado_nombre") or sujeto.get("estado", ""),
                },
            })
    except Exception:
        pass

    rfc = (sujeto.get("rfc") or "").strip().upper()
    curp = (sujeto.get("curp") or "").strip().upper()

    # 2. CFE: buscar por NOMBRE (más confiable que por RFC que no está en CFE)
    if rfc or curp or sujeto.get("nombre_completo"):
        try:
            from report_generator import _build_direccion
            con = _init_extended_con()
            if con is not None:
                # Buscar por nombre completo normalizado (upper, sin acentos opcionales)
                nombre_completo = sujeto.get("nombre_completo") or \
                    f"{sujeto.get('nombre', '')} {sujeto.get('paterno', '')} {sujeto.get('materno', '')}".strip()
                paterno = (sujeto.get("paterno") or "").upper().strip()
                # Estado del padrón para mejorar geocodificación (Nominatim
                # no geocodifica "AV LOPEZ MATEOS 799" sin estado).
                estado_padron = sujeto.get("estado_nombre") or sujeto.get("estado") or ""
                if paterno and len(paterno) >= 3:
                    # 2026-08-13: LIMIT 5 en lugar de 20 — las direcciones CFE
                    # son ruidosas y agregar el estado puede ayudar, pero
                    # 20+ por sujeto satura el reporte.
                    rows = con.execute("""
                        SELECT numero_servicio, division, zona_cod, zona_nom,
                               cp, nombre, direccion, calle_adicional_1,
                               calle_adicional_2, colonia, source_folder
                        FROM api.cfe_medidor
                        WHERE UPPER(nombre) LIKE ?
                        ORDER BY numero_servicio
                        LIMIT 5
                    """, [f"%{paterno}%"]).fetchall()
                    cols = ["num_servicio","division","zona_cod","zona_nom",
                            "cp","nombre","direccion","calle_adicional_1",
                            "calle_adicional_2","colonia","source_folder"]
                    for i, row in enumerate(rows, 1):
                        d = dict(zip(cols, row))
                        # Construir texto de dirección concatenando campos
                        addr_parts = [
                            d.get("direccion") or "",
                            d.get("calle_adicional_1") or "",
                            d.get("calle_adicional_2") or "",
                            d.get("colonia") or "",
                        ]
                        addr_str = ", ".join(p for p in addr_parts if p and p.strip())
                        # Agregar estado del padrón para ayudar a Nominatim
                        if estado_padron and addr_str:
                            addr_str = f"{addr_str}, {estado_padron}"
                        cp_cfe = (d.get("cp") or "").strip()
                        if addr_str:
                            addresses.append({
                                "titulo": f"Domicilio CFE #{i}",
                                "fuente": "cfe",
                                "direccion": addr_str,
                                "cp": cp_cfe,
                                "metadata": {
                                    "num_servicio": d.get("num_servicio", ""),
                                    "nombre_en_cfe": d.get("nombre", ""),
                                    "division": d.get("division", ""),
                                    "zona": f"{d.get('zona_cod', '')} {d.get('zona_nom', '')}".strip(),
                                    "source_folder": d.get("source_folder", ""),
                                },
                            })
        except Exception:
            pass

    # 3. ATT: buscar por RFC
    if rfc:
        try:
            con = _init_extended_con()
            if con is not None:
                rows = con.execute("""
                    SELECT rfc, direccion, num_exterior, num_interior,
                           colonia, municipio, estado
                    FROM api.att_persona
                    WHERE rfc = ? OR rfc = ? OR rfc = ?
                    LIMIT 10
                """, [rfc, rfc[:12] + "###" if len(rfc) == 13 else rfc, rfc[:10]]).fetchall()
                for i, row in enumerate(rows, 1):
                    addr_parts = [
                        row[1] or "",  # direccion
                        f"#{row[2] or ''}".replace("##", "#"),
                        (row[3] or ""),
                        row[4] or "",  # colonia
                        row[5] or "",  # municipio
                        row[6] or "",  # estado
                    ]
                    addr_str = ", ".join(p for p in addr_parts if p and p and p.strip() and p not in ("#",))
                    if addr_str:
                        addresses.append({
                            "titulo": f"Domicilio ATT #{i}",
                            "fuente": "att",
                            "direccion": addr_str,
                            "cp": "",
                            "metadata": {"rfc": row[0] or ""},
                        })
        except Exception:
            pass

    # 4. TELCEL: buscar por RFC, todas las líneas
    if rfc:
        try:
            con = _init_extended_con()
            if con is not None:
                rows = con.execute("""
                    SELECT rfc, telefono, domicilio, colonia, ciudad, estado, cp
                    FROM api.telcel_lineas
                    WHERE rfc = ? OR rfc = ?
                    LIMIT 20
                """, [rfc, rfc[:12] + "###" if len(rfc) == 13 else rfc]).fetchall()
                for i, row in enumerate(rows, 1):
                    addr_parts = [
                        row[2] or "",  # domicilio
                        row[3] or "",  # colonia
                        row[4] or "",  # ciudad
                        row[5] or "",  # estado (YA LO TIENE)
                        row[6] or "",  # cp
                    ]
                    addr_str = ", ".join(p for p in addr_parts if p and p.strip())
                    if addr_str:
                        addresses.append({
                            "titulo": f"Domicilio TELCEL #{i}",
                            "fuente": "telcel",
                            "direccion": addr_str,
                            "cp": (row[6] or "").strip(),
                            "metadata": {"rfc": row[0] or "", "telefono": row[1] or ""},
                        })
        except Exception:
            pass

    # 5. IMSS: buscar por CURP, domicilio de empresa (un titular puede tener varios patrones)
    if curp:
        try:
            con = _init_extended_con()
            if con is not None:
                rows = con.execute("""
                    SELECT curp, empresa_nombre, empresa_domicilio,
                           empresa_ciudad_estado, empresa_cp
                    FROM api.imss_asegurado
                    WHERE curp = ?
                    LIMIT 10
                """, [curp]).fetchall()
                for i, row in enumerate(rows, 1):
                    addr_parts = [
                        row[2] or "",  # empresa_domicilio
                        row[3] or "",  # empresa_ciudad_estado (YA TIENE ESTADO)
                    ]
                    addr_str = ", ".join(p for p in addr_parts if p and p.strip())
                    if addr_str:
                        addresses.append({
                            "titulo": f"Domicilio IMSS #{i}",
                            "fuente": "imss",
                            "direccion": addr_str,
                            "cp": (row[4] or "").strip(),
                            "metadata": {
                                "curp": row[0] or "",
                                "empresa_nombre": row[1] or "",
                            },
                        })
        except Exception:
            pass

    # 6. REPUVE: buscar por RFC — se separa en repuve_addresses
    # (listado sin mapa) en lugar de meterse a `addresses` con mapa
    # (Nominatim casi nunca geocodifica estas direcciones).
    if rfc:
        try:
            con = _init_extended_con()
            if con is not None:
                rows = con.execute("""
                    SELECT rfc, placa, marca, modelo, propietario, direccion_propietario
                    FROM api.repuve_de_persona
                    WHERE rfc = ? OR rfc = ? OR rfc = ?
                    LIMIT 10
                """, [rfc, rfc[:12] + "###" if len(rfc) == 13 else rfc, rfc[:10]]).fetchall()
                for i, row in enumerate(rows, 1):
                    repuve_addresses.append({
                        "titulo": f"Domicilio REPUVE #{i}",
                        "fuente": "repuve",
                        "direccion": row[5] or "",
                        "cp": "",
                        "metadata": {
                            "placa": row[1] or "",
                            "vehiculo": f"{row[2] or ''} {row[3] or ''}".strip(),
                            "propietario": row[4] or "",
                        },
                    })
        except Exception:
            pass

    # 7. EMPLEADORES: si el sujeto es patrón/empresa
    if rfc and len(rfc) == 12:  # RFC de persona moral
        try:
            con = _init_extended_con()
            if con is not None:
                rows = con.execute("""
                    SELECT rfc, razon_social, dom_calle, dom_ext, dom_int,
                           dom_colonia, dom_municipio, dom_entidad, dom_cp
                    FROM api.empleadores
                    WHERE rfc = ?
                    LIMIT 5
                """, [rfc]).fetchall()
                for i, row in enumerate(rows, 1):
                    addr_parts = [
                        row[2] or "",  # dom_calle
                        f"#{row[3] or ''}".replace("##", "#"),
                        row[4] or "",
                        row[5] or "",
                        row[6] or "",
                        row[7] or "",
                        row[8] or "",
                    ]
                    addr_str = ", ".join(p for p in addr_parts if p and p.strip() and p not in ("#",))
                    if addr_str:
                        addresses.append({
                            "titulo": f"Domicilio EMPLEADOR #{i}",
                            "fuente": "empleadores",
                            "direccion": addr_str,
                            "cp": (row[8] or "").strip(),
                            "metadata": {"rfc": row[0] or "", "razon_social": row[1] or ""},
                        })
        except Exception:
            pass

    # 8. CHECKID CP (si difiere del padrón)
    checkid_cp = ""
    try:
        checkid_data = (enrichment or {}).get("checkid", {}) if isinstance(enrichment, dict) else {}
        if isinstance(checkid_data, dict):
            chk_cp = _extract_checkid_str(checkid_data.get("codigo_postal"), "codigoPostal")
            if chk_cp:
                checkid_cp = str(chk_cp).strip().zfill(5)[:5]
                if checkid_cp and checkid_cp != "00000":
                    addresses.append({
                        "titulo": "CP registrado en SAT (CheckID)",
                        "fuente": "checkid",
                        "direccion": f"CP {checkid_cp}",
                        "cp": checkid_cp,
                        "metadata": {
                            "regimen_fiscal": str(checkid_data.get("regimen_fiscal", ""))[:80],
                            "razon_social": checkid_data.get("razon_social", ""),
                        },
                    })
    except Exception:
        pass

    # 9. SEPOMEX CP del padrón (fallback si no hay dirección geocodificable)
    cp_padron = (sujeto.get("cp") or "").strip()
    if cp_padron and cp_padron != "00000":
        try:
            sep_con = get_sepomex()
            mrow = sep_con.execute(
                "SELECT estado, municipio, colonia FROM cp WHERE cp=? LIMIT 3",
                (cp_padron.zfill(5),)
            ).fetchall()
            if mrow and not any(a["fuente"] == "padron" for a in addresses):
                # Solo si no se agregó padrón arriba
                for i, row in enumerate(mrow, 1):
                    addr_str = ", ".join(p for p in row if p)
                    addresses.append({
                        "titulo": f"SEPOMEX CP {cp_padron} #{i}",
                        "fuente": "sepomex",
                        "direccion": addr_str,
                        "cp": cp_padron,
                        "metadata": {},
                    })
        except Exception:
            pass

    return addresses, repuve_addresses


def _name_match_score(target_name: str, candidate_name: str) -> float:
    """Compara dos nombres y devuelve un score 0.0-1.0.

    2026-08-20: matcher determinístico para decidir qué direcciones van al
    mapa del reporte. Solo direcciones con score >= 0.95 (match casi
    perfecto) se mapean; el resto va al listado sin mapa (sección 04d).

    Estrategia:
      - Normaliza ambos nombres: uppercase, sin acentos, sin partículas
        comunes (DE, LA, LAS, LOS, DEL, Y, SAN, SANTA).
      - Compara sets de tokens (orden-independiente, sin duplicados).
      - Si los sets son idénticos → 1.0 (match exacto).
      - Si difieren en 1 token → 0.5.
      - Si difieren en 2+ tokens → 0.0.

    Es deliberadamente conservador: el usuario quiere 100% match, no IA.
    """
    import unicodedata

    def _norm(s):
        if not s:
            return ""
        s = unicodedata.normalize("NFD", s.upper())
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return s.strip()

    def _tokens(s):
        if not s:
            return set()
        STOP = {"DE", "LA", "LAS", "LOS", "DEL", "Y", "SAN", "SANTA",
                "VDA.", "VDA", "DE LA", "DE LOS", "DE LAS"}
        s_norm = _norm(s)
        all_tokens = [t for t in s_norm.split() if t]
        filtered = []
        i = 0
        while i < len(all_tokens):
            t = all_tokens[i]
            if i + 1 < len(all_tokens) and (t + " " + all_tokens[i+1]) in STOP:
                i += 2
                continue
            if t in STOP:
                i += 1
                continue
            filtered.append(t)
            i += 1
        return set(filtered)

    t_tokens = _tokens(target_name)
    c_tokens = _tokens(candidate_name)
    if not t_tokens or not c_tokens:
        return 0.0
    if t_tokens == c_tokens:
        return 1.0
    diff = t_tokens.symmetric_difference(c_tokens)
    if len(diff) == 0:
        return 1.0
    if len(diff) == 1:
        return 0.5
    return 0.0


def _name_match_100(target_name: str, candidate_name: str) -> bool:
    """Match 100% (con o sin partículas). True si los sets de tokens son idénticos."""
    return _name_match_score(target_name, candidate_name) >= 0.95


def _generate_maps_for_addresses(addresses: list, max_maps: int = 25,
                                  subject: dict = None) -> tuple:
    """Genera imagen PNG + geocoding para cada dirección.

    Args:
        addresses: lista de dicts de _collect_addresses_for_sujeto
        max_maps: máximo de mapas a generar (límite duro para reportes)
        subject: 2026-08-20: dict con datos del sujeto. Si se pasa, se filtra
            para que SOLO se mapeen direcciones cuyo titular coincida 100%
            con el nombre completo del sujeto (ignorando partículas). Las
            que no coincidan se mueven a `non_matched_addresses`.

    Returns:
        tupla (maps, non_matched_addresses):
          - maps: lista de dicts con image_b64, lat, lon, display_name, etc.
          - non_matched_addresses: direcciones descartadas por mismatch de
            nombre (o por fuente repuve). Se muestran como listado en 04d.

    2026-08-13: si Nominatim no puede geocodificar (calle muy específica
    o texto basura como "ELOTES FTE TEMPLO S JUAN"), intenta fallback
    CFE via _search_cfe_by_domicilio y agrega un bloque cfe_fallback con
    los num_servicio / rows encontrados. Eso preserva el "mapa" CFE de
    la integración pasada en el reporte IA.

    2026-08-20: agrega filtro de match 100% de nombre. Direcciones cuyo
    titular no coincide con el sujeto van al listado (no se geocodifican).
    """
    import base64
    import re
    from report_generator import geocode_address, generate_static_map

    def _parse_address_components(text: str) -> tuple:
        """Heurística: extraer calle, colonia, cp de un texto de dirección.

        "AV REFORMA 100 INT 5, COL CENTRO, CDMX, 06060" →
            ("AV REFORMA 100", "COL CENTRO", "06060")
        "PRIV ART 115 CONST 145, SERV RENOVADO, 1010, CENTRO" →
            ("PRIV ART 115 CONST 145", "", "")

        Estrategia:
          1) Split por coma
          2) CP al final si 5 dígitos
          3) Colonia = cualquier elemento que empiece con COL/FRACC/BARRIO/UNIDAD/EJIDO
          4) Calle = PRIMER componente (lo más probable de matchear CFE)
        """
        parts = [p.strip() for p in re.split(r"[,;]", text) if p.strip()]
        cp = ""
        # CP al final si es 5 dígitos
        if parts and re.fullmatch(r"\d{5}", parts[-1]):
            cp = parts[-1]
            parts = parts[:-1]

        # Colonia = cualquier elemento que parezca COL/FRACC/BARRIO/UNIDAD/EJIDO
        colonia = ""
        for i, p in enumerate(parts):
            if re.match(r"^(COL|FRACC|BARRIO|UNIDAD|EJIDO)\b", p, re.I):
                colonia = p
                parts = parts[:i] + parts[i+1:]  # removerlo de parts
                break

        # Calle = PRIMER componente (lo más probable de matchear CFE
        # por LIKE %calle%). Tags SERV/INT/NUEVO/RENOVADO no matchean porque
        # están en columnas distintas (calle_adicional_1/_2).
        calle = parts[0] if parts else ""

        # Agregar número si está en el segundo componente (ej "100")
        if len(parts) >= 2 and re.fullmatch(r"\d+\w*", parts[1]):
            calle = f"{calle} {parts[1]}"

        # 2026-10-13: el domicilio crudo trae el interior pegado y a veces ni una
        # coma («RIO SAN JOAQUIN 406 INT PISO 3 OFICINA 3»). Buscado así, el LIKE
        # contra CFE devolvía cero. Se recorta a calle+número y se completa la
        # colonia con la que corresponde al código postal (geo.db, sin red).
        try:
            from report_generator import limpiar_direccion
            limpio = limpiar_direccion(calle, cp)
            if limpio.get("calle"):
                calle = limpio["calle"] + (f" {limpio['num_ext']}" if limpio.get("num_ext") else "")
            if not colonia:
                colonia = limpio.get("colonia") or ""
            if not cp:
                cp = limpio.get("cp") or ""
        except Exception:
            pass

        return (calle, colonia, cp)

    out = []
    non_matched = []
    # 2026-08-20: nombre objetivo del sujeto para filtro de match.
    nombre_objetivo = ""
    if subject:
        nombre_objetivo = (
            subject.get("nombre_completo") or
            f"{subject.get('nombre', '')} {subject.get('paterno', '')} {subject.get('materno', '')}".strip()
        )
    for addr in addresses[:max_maps]:
        direccion = addr.get("direccion", "")
        cp = addr.get("cp", "")
        fuente = addr.get("fuente", "")

        # 2026-08-20: REPUVE omite el mapa. Sus direcciones son texto
        # libre del padrón vehicular y Nominatim casi nunca las geocodifica.
        # Van siempre al listado 04d.
        if fuente == "repuve":
            non_matched.append(addr)
            continue

        # 2026-08-20: filtro de match 100% de nombre. Solo se mapean
        # direcciones cuyo titular coincide exactamente con el nombre del
        # sujeto (ignorando partículas DE/LA/LOS/DEL/SAN/Y). El resto va
        # al listado 04d. Padrón y CheckID pasan siempre (son del sujeto).
        if nombre_objetivo and fuente not in ("padron", "checkid", "sepomex"):
            meta = addr.get("metadata", {}) or {}
            titular = (
                meta.get("nombre_en_cfe")
                or meta.get("propietario")
                or meta.get("nombre")
                or meta.get("nombres")  # ATT
                or meta.get("titular_nombre1")  # TELCEL
                or ""
            )
            # Si no hay nombre del titular en metadata, no geocodificar
            # (sería un dato inseguro).
            if titular and not _name_match_100(nombre_objetivo, titular):
                non_matched.append(addr)
                continue
        geo = geocode_address(direccion, cp)
        if not geo:
            # Si solo CP y no se pudo geocodificar, intentar fallback CP solo
            if cp and cp != "00000":
                geo = geocode_address("", cp)

        if geo:
            # Geocodificación exitosa → generar mapa
            try:
                img_bytes = generate_static_map(geo["lat"], geo["lon"])
                img_b64 = base64.b64encode(img_bytes).decode("ascii")
            except Exception:
                img_b64 = None
            out.append({
                **addr,
                "image_b64": img_b64,
                "lat": geo.get("lat"),
                "lon": geo.get("lon"),
                "display_name": geo.get("display_name", ""),
                "geocode_source": geo.get("source", "?"),
                "cfe_fallback": None,
            })
        else:
            # No geocodificó → intentar fallback CFE con componentes parseados
            calle_p, colonia_p, cp_p = _parse_address_components(direccion)
            # Si no se pudo extraer calle útil, no buscar
            if len(calle_p) < 3:
                out.append({
                    **addr,
                    "image_b64": None,
                    "lat": None,
                    "lon": None,
                    "display_name": "",
                    "geocode_source": None,
                    "cfe_fallback": None,
                    "geocode_failed": True,
                })
                continue

            cfe_result = _search_cfe_by_domicilio(
                calle=calle_p.upper(),
                colonia=colonia_p.upper() if colonia_p else "",
                cp=cp_p or cp,
                limit=10,
            )
            out.append({
                **addr,
                "image_b64": None,
                "lat": None,
                "lon": None,
                "display_name": "",
                "geocode_source": None,
                "geocode_failed": True,
                "cfe_fallback": cfe_result,  # dict con rows / count / query
            })

    # 2026-08-20: devolver tupla (maps, non_matched) para que el reporte
    # muestre las que no coinciden en el listado sin mapa (sección 04d).
    return out, non_matched


def _search_cfe_by_domicilio(calle: str = "", colonia: str = "", cp: str = "",
                              division: str = "", limit: int = 25) -> dict:
    """Lógica reusable de /api/v1/cfe/buscar_domicilio sin HTTP.

    2026-08-13: extracta de _handle_cfe_buscar_domicilio para uso desde
    _generate_maps_for_addresses cuando Nominatim no geocodifica.

    Args:
        calle, colonia, cp, division: filtros de búsqueda (ya uppercased)
        cp: ya viene zfilled; "00000" se considera ausente
        limit: máximo de rows (cap 100)

    Returns:
        dict con keys: query, rows, count, elapsed_s, truncated, found,
                       error, nota. SIEMPRE retorna dict (nunca None).
    """
    cp_norm = cp if cp and cp != "00000" else ""

    con = _init_extended_con()
    if con is None:
        return {
            "query": {"calle": calle or None, "colonia": colonia or None,
                      "cp": cp_norm or None, "division": division or None,
                      "limit": limit},
            "rows": [], "count": 0, "elapsed_s": None, "truncated": False,
            "found": False, "error": "extendido no inicializado",
            "nota": "Sin conexión a la DB extendida.",
        }

    # 2026-08-13: rechazar si no hay ningún filtro efectivo.
    # Antes WHERE "1=1" con LIMIT 25 devolvía filas random.
    if not (calle or colonia or cp_norm or division):
        return {
            "query": {"calle": calle or None, "colonia": colonia or None,
                      "cp": cp_norm or None, "division": division or None,
                      "limit": limit},
            "rows": [], "count": 0, "elapsed_s": None, "truncated": False,
            "found": False, "error": None,
            "nota": "Se requiere al menos uno: calle, colonia, cp.",
        }

    limit = max(1, min(limit, 100))
    import time

    def _consulta(c_calle, c_colonia, c_cp, c_division):
        where, params = [], []
        if c_calle:
            where.append("""(
            UPPER(TRIM(COALESCE(direccion, ''))) LIKE ? OR
            UPPER(TRIM(COALESCE(calle_adicional_1, ''))) LIKE ? OR
            UPPER(TRIM(COALESCE(calle_adicional_2, ''))) LIKE ?
        )""")
            params.extend([f"%{c_calle}%"] * 3)
        if c_colonia:
            where.append("UPPER(TRIM(COALESCE(colonia, ''))) LIKE ?")
            params.append(f"%{c_colonia}%")
        if c_cp:
            where.append("cp = ?")
            params.append(c_cp)
        if c_division:
            where.append("division = ?")
            params.append(c_division)
        if not where:
            return [], None
        where_sql = " AND ".join(where)
        params.append(limit)
        sql = f"""
            SELECT numero_servicio, division, zona_cod, zona_nom,
                   agencia_cod, agencia_nom,
                   cp, nombre, direccion, calle_adicional_1,
                   calle_adicional_2, colonia, source_folder
            FROM api.cfe_medidor
            WHERE {where_sql}
            LIMIT ?
        """
        t0 = time.time()
        res = con.execute(sql, params).fetchall()
        return res, time.time() - t0

    # 2026-10-13: el campo cp de la CFE viene vacío en la mayoría de los registros,
    # así que exigirlo devuelve cero aunque la calle exista; y el número pegado a la
    # calle puede no coincidir por formato. En vez de reportar «sin coincidencias»
    # se relajan los filtros por pasos y se dice cuál se relajó.
    intentos = [(calle, colonia, cp_norm, division)]
    if cp_norm:
        intentos.append((calle, colonia, "", division))
    if calle and re.search(r"\s\d", calle):
        intentos.append((re.split(r"\s+\d", calle)[0].strip(), colonia, "", division))
    if calle and len(calle.split()) > 1:
        intentos.append((calle.split()[0], colonia, "", division))

    rows, err, elapsed, relax = [], None, None, None
    for idx, (c1, c2, c3, c4) in enumerate(intentos):
        if not (c1 or c2 or c3 or c4):
            continue
        try:
            rows, elapsed = _consulta(c1, c2, c3, c4)
        except Exception as e:
            err = str(e)[:200]
            rows = []
        if rows:
            if idx:
                relax = {1: "se reintentó sin el código postal, que la CFE trae vacío",
                         2: "se reintentó sólo con el nombre de la calle, sin el número",
                         3: "se reintentó con la primera palabra de la calle"}.get(
                             idx, "se relajaron filtros")
            break

    cols = ["num_servicio","division","zona_cod","zona_nom",
            "agencia_cod","agencia_nom","cp","nombre",
            "direccion","calle_adicional_1","calle_adicional_2",
            "colonia","source_folder"]
    return {
        "query": {"calle": calle or None, "colonia": colonia or None,
                  "cp": cp_norm or None, "division": division or None,
                  "limit": limit, "relajado": relax},
        "rows": [dict(zip(cols, r)) for r in rows],
        "count": len(rows),
        "elapsed_s": round(elapsed, 3) if elapsed else None,
        "truncated": len(rows) >= limit,
        "found": bool(rows),
        "error": err,
        "nota": ("Búsqueda sobre 66M de filas; pasar cp es lo más eficiente. "
                 "Si count=0 probar con menos filtros."
                 + (f" En esta búsqueda {relax}." if relax else "")),
    }


def _find_sujeto(curp):
    """Busca sujeto por CURP exacta en el DuckDB."""
    from config import config
    db_path = getattr(config, "padron_db_path", "ine.duckdb")
    con = duckdb.connect(db_path, read_only=True)
    try:
        res = con.execute(
            "SELECT * FROM padron WHERE curp = ? LIMIT 1", [curp]
        ).fetchone()
        if not res:
            return None
        cols = [d[0] for d in con.description]
        return dict(zip(cols, res))
    finally:
        con.close()


def _enrich_singula_customer(sg, customer_id, sujeto, checkid_data=None,
                             tlaloc_curp=None, tlaloc_rfc=None,
                             sepomex=None, social_media=None,
                             rfc_sat=None) -> dict:
    """Enriquece el customer de Singula con TODOS los datos disponibles.

    Sources: padrón (INE), CheckID (SAT), Tlaloc (RENAPO/SAT), SEPOMEX,
    Apify (social media).

    Estrategia:
      - datameta oficial (PATCH /customer/{id}) SOLO con campos del schema
        CustomerDataMetaDTO: company, job_title, city, email, phone,
        address, nationality. La API MERGEA estos campos.
      - enrichment completo (padrón, checkid, tlaloc, sepomex, apify, etc.)
        en el store LOCAL (SQLite), porque la API los ignoraría.

    Returns: {"ok": bool, "enrichment": dict, "error": str|None}
    """
    if not customer_id:
        return {"ok": False, "error": "no customer_id"}
    try:
        from providers import singula_store

        enrichment = {}

        # 1) PADRÓN (INE) — datos demográficos base
        enrichment["padron"] = {
            "curp": sujeto.get("curp", ""),
            "estado": sujeto.get("estado_nombre", ""),
            "municipio": sujeto.get("municipio_nombre", ""),
            "cp": str(sujeto.get("cp", "")),
            "seccion": str(sujeto.get("seccion", "")),
            "fecha_nacimiento": sujeto.get("fecnac", ""),
            "sexo": sujeto.get("sexo", ""),
        }

        # 2) SEPOMEX — dirección completa desde el CP
        if sepomex:
            enrichment["sepomex"] = sepomex

        # 3) CHECKID — datos fiscales del SAT
        email_checkid = None
        if checkid_data and checkid_data.get("exitoso"):
            rfc_node = (checkid_data.get("raw") or {}).get("resultado", {}).get("rfc", {})
            email_checkid = rfc_node.get("emailContacto") or rfc_node.get("email")
            regimenes = _extract_checkid_str(
                checkid_data.get("regimen_fiscal"), "regimenesFiscales"
            ) if checkid_data.get("regimen_fiscal") else None
            enrichment["checkid"] = {
                "razon_social": checkid_data.get("razon_social", ""),
                "rfc": checkid_data.get("rfc", ""),
                "nss": _extract_checkid_str(checkid_data.get("nss"), "nss"),
                "codigo_postal": _extract_checkid_str(
                    checkid_data.get("codigo_postal"), "codigoPostal"
                ),
                "regimen_fiscal": regimenes,
                "estado_69_69b": checkid_data.get("estado_69_69b", ""),
                "email_contacto": email_checkid,
            }

        # 4) TLALOC — validación RENAPO + SAT
        tlaloc_section = {}
        if tlaloc_curp and isinstance(tlaloc_curp, dict) and not tlaloc_curp.get("error"):
            tlaloc_section["curp_renapo"] = {
                "valid": tlaloc_curp.get("valid"),
                "status": tlaloc_curp.get("status"),
                "entidad": tlaloc_curp.get("entidad"),
                "nacionalidad": tlaloc_curp.get("nacionalidad"),
                "doc_probatorio": tlaloc_curp.get("docProbatorio", {}),
            }
        if tlaloc_rfc and isinstance(tlaloc_rfc, dict) and not tlaloc_rfc.get("error"):
            tlaloc_section["rfc_sat"] = {
                "valid": tlaloc_rfc.get("valid"),
                "accept_cfdi": tlaloc_rfc.get("accept_cfdi"),
                "reason": tlaloc_rfc.get("reason"),
                "nombre_match": tlaloc_rfc.get("nombre_match"),
                "cp_match": tlaloc_rfc.get("cp_match"),
            }
        if tlaloc_section:
            enrichment["tlaloc"] = tlaloc_section

        # 5) APIFY — social media
        if social_media and isinstance(social_media, dict) and social_media.get("perfiles"):
            enrichment["apify_social"] = {
                "total_encontrados": social_media.get("total_encontrados", 0),
                "coincidencias_exactas": social_media.get("coincidencias_exactas", 0),
                "perfiles": social_media.get("perfiles", []),
            }

        # 6) metadata
        from datetime import datetime, timezone
        enrichment["enriched_at"] = datetime.now(timezone.utc).isoformat()
        enrichment["sources"] = [k for k in enrichment.keys() if k not in ("enriched_at",)]

        # 7) Construir datameta oficial con SOLO campos del schema
        # CustomerDataMetaDTO: company, job_title, city, email, phone,
        #                     address, nationality
        datameta_oficial = {}
        if email_checkid:
            datameta_oficial["email"] = email_checkid
        phone = sujeto.get("telefono", "")
        if phone:
            datameta_oficial["phone"] = phone
        if sepomex:
            # construir address completo
            addr_parts = []
            if sepomex.get("asentamiento"):
                addr_parts.append(sepomex["asentamiento"])
            if sepomex.get("cp"):
                addr_parts.append(f"CP {sepomex['cp']}")
            if sepomex.get("municipio"):
                addr_parts.append(sepomex["municipio"])
            if sepomex.get("estado"):
                addr_parts.append(sepomex["estado"])
            if addr_parts:
                datameta_oficial["address"] = ", ".join(addr_parts)
            if sepomex.get("municipio"):
                datameta_oficial["city"] = sepomex["municipio"]
        # nationality: usar la de Tlaloc si está disponible
        if tlaloc_curp and isinstance(tlaloc_curp, dict):
            nac = tlaloc_curp.get("nacionalidad")
            if nac and nac not in ("", None):
                datameta_oficial["nationality"] = "Mexicana" if nac == "MEX" else nac
        # company + job_title: dejarlos vacíos por ahora (no tenemos esos datos
        # del padrón ni de CheckID; el frontend los puede capturar manualmente)
        # datameta_oficial["company"] = ""
        # datameta_oficial["job_title"] = ""

        # 8) PATCH al customer de Singula con campos oficiales
        patch_fields = {}
        if rfc_sat and len(rfc_sat) >= 13:
            patch_fields["rfc"] = rfc_sat
        if datameta_oficial:
            patch_fields["datameta"] = datameta_oficial
        if patch_fields:
            try:
                sg.update_customer(customer_id, merge_datameta=False, **patch_fields)
            except Exception as e:
                # no abortar el enrichment si el PATCH falla
                enrichment.setdefault("patch_error", str(e))

        # 9) Guardar enrichment completo en store LOCAL
        singula_store.save_enrichment(
            customer_id=customer_id,
            curp=sujeto.get("curp", ""),
            enrichment=enrichment,
            custom_id=sujeto.get("curp"),
        )

        return {"ok": True, "enrichment": enrichment, "error": None}
    except Exception as e:
        return {"ok": False, "enrichment": {}, "error": str(e)}


def _lookup_cached_customer_by_curp(sg, curp: str,
                                    cache_max_age_days: int = 7,
                                    sujeto: dict = None) -> dict:
    """Intenta reusar un customer Singula cacheado localmente por CURP.

    Pasos (cada uno evita un cobro de crédito si tiene éxito):
      1. Busca en `singula_store` por CURP → customer_id local + enrichment cacheado.
      2. Verifica que el customer siga vivo en Singula (ensure_customer, GET barato).
      3. Trae validaciones cacheadas; purga las entradas con cached_at > TTL.
      4. Si la verificación falla (customer borrado/expirado en Singula), el
         store local queda inservible para esta CURP — el caller debe borrar
         la fila y crear uno nuevo.

    Devuelve dict:
      {
        "found": True/False,
        "customer_id": "cus_xxx" | None,
        "enrichment": {...} | None,        # listo para inyectar en singula.enrichment
        "validations_cache": {key: entry}, # sólo entries frescos (TTL aplicados)
        "validations_total": int,          # cuántos había antes del filtro TTL
        "validations_fresh": int,          # cuántos quedaron
        "stale_validations": [keys],       # cuáles quedaron stale (expiradas)
        "ensure_error": str | None,        # si el customer remoto ya no existe
        "store_purged": True/False,        # si tuvimos que borrar la fila local
      }
    """
    out = {
        "found": False,
        "customer_id": None,
        "enrichment": None,
        "validations_cache": {},
        "validations_total": 0,
        "validations_fresh": 0,
        "stale_validations": [],
        "ensure_error": None,
        "store_purged": False,
    }
    if not curp:
        return out
    try:
        from providers import singula_store
        from datetime import datetime, timezone, timedelta

        row = singula_store.get_all_for_curp(curp)
        if row and row.get("customer_id"):
            cid = row["customer_id"]
            out["customer_id"] = cid
            out["found"] = True
            out["enrichment"] = row.get("enrichment") or None
        else:
            # 2026-08-05: store local vacío → intentar resolver buscando en
            # Singula por nombre + verificación de CURP. Esto recupera el
            # caso clásico de "tengo customer creado pero no lo encuentro"
            # (key rotada, restart, DB reconstruida). Si Singula devuelve
            # un customer con la misma CURP, lo tratamos como encontrada y
            # persistimos la fila vacía en el store para próximas veces.
            try:
                # La búsqueda en Singula necesita nombre + apellidos. Si
                # están disponibles, los pasamos; si no, la búsqueda falla
                # silenciosamente y found=False (caller crea customer).
                # NOTA: el sujeto se pasa como dict a este helper desde
                # `_handle_sujeto`, donde está disponible. Para tests
                # directos, los strings vacíos son aceptables.
                remote = sg._search_customer_by_custom_id(
                    custom_id_anchor="",  # sin anchor de custom_id
                    curp=curp,
                    name=sujeto.get("nombre", "") if sujeto else "",
                    last_name=sujeto.get("paterno", "") if sujeto else "",
                    mothers_last_name=sujeto.get("materno", "") if sujeto else "",
                )
                if isinstance(remote, dict) and remote.get("id"):
                    remote_cid = remote["id"]
                    # Persistir en store local para no repetir la búsqueda
                    try:
                        singula_store.save_enrichment(
                            customer_id=remote_cid,
                            curp=curp.upper(),
                            enrichment={"_resolved_from_singula_search": True},
                            custom_id=remote.get("custom_id") or "",
                        )
                    except Exception:
                        pass
                    out["customer_id"] = remote_cid
                    out["found"] = True
                    out["enrichment"] = None  # no tenemos enrichment local
                    out["resolved_via"] = "singula_search_by_name"
            except Exception:
                # Falló la búsqueda remota — found sigue False, caller creará
                pass
            if not out["found"]:
                return out
            # Si llegamos aquí, found=True pero row era None → saltamos el
            # bloque de validations_cache (no tenemos local).
            out["validations_total"] = 0
            out["validations_fresh"] = 0
            return out

        raw_cache = row.get("validations_cache") or {}
        out["validations_total"] = len(raw_cache) if isinstance(raw_cache, dict) else 0

        # Filtrar entries por TTL — sólo "fresh" sobreviven
        fresh = {}
        stale = []
        now = datetime.now(timezone.utc)
        if isinstance(raw_cache, dict):
            for k, entry in raw_cache.items():
                if not isinstance(entry, dict):
                    stale.append(k)
                    continue
                ts = entry.get("cached_at")
                if not ts:
                    stale.append(k)
                    continue
                try:
                    dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
                    if (now - dt) < timedelta(days=cache_max_age_days):
                        fresh[k] = entry
                    else:
                        stale.append(k)
                except Exception:
                    stale.append(k)
        out["validations_cache"] = fresh
        out["validations_fresh"] = len(fresh)
        out["stale_validations"] = stale

        # Verificar con Singula que el customer sigue vivo
        try:
            guard = sg.ensure_customer(cid)
            if not guard.get("ok"):
                # Customer borrado/expirado en Singula — purgar store local
                out["ensure_error"] = guard.get("error") or "ensure_customer falló"
                try:
                    # delete row directamente (no hay helper de delete aún)
                    import sqlite3, os
                    db_path = os.path.join(
                        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "bases", "singula_cache.db",
                    )
                    con = sqlite3.connect(db_path)
                    try:
                        con.execute("DELETE FROM customers WHERE customer_id = ?", (cid,))
                        con.commit()
                    finally:
                        con.close()
                    out["store_purged"] = True
                except Exception:
                    pass
                out["found"] = False
                out["customer_id"] = None
                out["enrichment"] = None
                out["validations_cache"] = {}
                out["validations_fresh"] = 0
                return out
        except Exception as e:
            # No pudimos hablar con Singula — asumimos que el cache local es
            # válido y dejamos que el caller decida si continuar. NO marcamos
            # found=False porque el cache podría seguir siendo utilizable
            # cuando Singula vuelva a responder.
            out["ensure_error"] = f"ensure_customer excepción: {e}"
    except Exception as e:
        out["ensure_error"] = f"lookup excepción: {e}"
    return out


def _run_singula_validations(sg, customer_id, sujeto,
                              force_refresh: bool = False,
                              cache_max_age_days: int = 7) -> dict:
    """Ejecuta validaciones Singula automáticas con el perfil ya enriquecido.

    Reusa resultados del store LOCAL (SQLite) si no han expirado. Si no,
    ejecuta la consulta y guarda el resultado en el store.

    Devuelve dict con:
      - judicial, email_lookup, blacklist, intel_basic (resultados)
      - from_cache: dict {key: True} si se reusó del cache
      - executed: list de keys que se ejecutaron realmente
      - cache_persist_error: si no se pudo persistir el cache

    Si una validación falla, guarda el error pero no aborta las demás.
    """
    results = {"from_cache": {}, "executed": []}
    if not customer_id:
        return {"error": "no customer_id"}

    from providers import singula_store
    from datetime import datetime, timezone, timedelta

    # 1) leer cache local
    cache = {} if force_refresh else singula_store.get_validations(customer_id)

    def _is_fresh(entry: dict) -> bool:
        if not isinstance(entry, dict):
            return False
        ts = entry.get("cached_at")
        if not ts:
            return False
        try:
            dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
            now = datetime.now(timezone.utc)
            return (now - dt) < timedelta(days=cache_max_age_days)
        except Exception:
            return False

    # 2) ejecutar/reciclar cada validación
    # 2026-08-04: intel_basic removido de este loop — task_singula_intel (~línea 1611)
    # ya lo corre en el pool paralelo y se cobraba DOS veces por apertura.
    validation_keys = ["judicial", "email_lookup", "blacklist"]  # email_lookup sólo si hay email
    for vkey in validation_keys:
        # email_lookup sólo si hay email
        if vkey == "email_lookup":
            email = sujeto.get("email") or sujeto.get("email_checkid") or ""
            if not email:
                results[vkey] = {"skipped": "sin email"}
                continue

        if _is_fresh(cache.get(vkey)):
            # reusar del cache
            entry = dict(cache[vkey])
            entry.pop("cached_at", None)  # quitar metadata interna
            results[vkey] = entry
            results["from_cache"][vkey] = True
            continue

        # ejecutar
        try:
            if vkey == "judicial":
                data = sg.check_judicial(customer_id)
            elif vkey == "email_lookup":
                data = sg.email_lookup(customer_id)
            elif vkey == "blacklist":
                data = sg.check_blacklist(customer_id)
            elif vkey == "intel_basic":
                data = sg.intel_basic(customer_id)
            else:
                continue
            results[vkey] = data
            results["executed"].append(vkey)
        except Exception as e:
            results[vkey] = {"error": str(e)}

    # 3) persistir las que se ejecutaron
    for vkey in results["executed"]:
        try:
            singula_store.save_validation(
                customer_id=customer_id,
                validation_key=vkey,
                result=results[vkey],
            )
        except Exception as e:
            results.setdefault("cache_persist_error", str(e))

    return results


def _build_validations(sujeto):
    """Construye la lista de validaciones opcionales Apify + Singula."""
    rfc = sujeto.get("rfc", "")
    curp = sujeto.get("curp", "")
    nombre_completo = f"{sujeto.get('nombre','')} {sujeto.get('paterno','')} {sujeto.get('materno','')}".strip()
    email = sujeto.get("email", "")
    telefono = sujeto.get("telefono", "")

    validations = [
        {
            "id": "checkid-busqueda",
            "name": "CheckID — RFC, NSS, régimen, CP, 69/69B",
            "provider": "checkid",
            "description": "Consulta fiscal principal por CURP/RFC (se ejecuta automáticamente al cargar la ficha).",
            "cost_mxn": 0.0,
            "cost_label": "CheckID",
            "default_query": curp,
            "editable": False,
            "enabled": False,  # no aparece en modal; ya corre en /api/sujeto
        },
        {
            "id": "apify-osint-email",
            "name": "Apify — OSINT por email",
            "provider": "apify",
            "description": "Busca redes, registros y filtraciones asociadas al email de CheckID.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": email or "email@ejemplo.com",
            "editable": True,
            "enabled": bool(email),
        },
        {
            "id": "singula-judicial-persona",
            "name": "Antecedentes Judiciales (Persona)",
            "provider": "singula",
            "description": "Consulta antecedentes judiciales de la persona en Singula (KYB).",
            "default_query": curp,
            "editable": False,
            "enabled": bool(curp),
        },
        {
            "id": "singula-blacklist-kyb",
            "name": "Consulta Lista Negra",
            "provider": "singula",
            "description": "Consulta listas negras y PEP (KYB) en Singula.",
            "default_query": curp,
            "editable": False,
            "enabled": bool(curp),
        },
        # singula-validate-rfc ELIMINADA — CheckID ya hace esta validación
        # singula-identity-verification ELIMINADA — requiere subir foto del INE (no se hace solo con los datos)
        # singula-document-signature ELIMINADA — requiere URL del documento (no se hace solo con los datos)
        # singula-judicial-empresa ELIMINADA — el usuario la quitó explícitamente
        {
            "id": "singula-email-lookup",
            "name": "Email Lookup",
            "provider": "singula",
            "description": "Busca en qué plataformas está registrado un email.",
            "default_query": email or "email@ejemplo.com",
            "editable": True,
            "enabled": True,
        },
        {
            "id": "singula-phone-lookup",
            "name": "Phone Lookup",
            "provider": "singula",
            "description": "Valida teléfono: país, carrier, tipo de línea, región.",
            "default_query": telefono or "+525****0000",
            "editable": True,
            "enabled": True,
        },
        {
            "id": "singula-blacklist",
            "name": "Blacklist / PEP",
            "provider": "singula",
            "description": "Consulta listas negras y personas políticamente expuestas.",
            "default_query": nombre_completo,
            "editable": True,
            "enabled": bool(nombre_completo),
        },
        {
            "id": "singula-judicial",
            "name": "Antecedentes Judiciales",
            "provider": "singula",
            "description": "Busca antecedentes judiciales por nombre/CURP.",
            "default_query": nombre_completo,
            "editable": True,
            "enabled": bool(nombre_completo),
        },
        {
            "id": "singula-intel-basic",
            "name": "Inteligencia Digital Básica",
            "provider": "singula",
            "description": "Huella digital básica del customer.",
            "default_query": nombre_completo,
            "editable": True,
            "enabled": bool(curp),
        },
        {
            "id": "singula-intel-premium",
            "name": "Inteligencia Digital Premium",
            "provider": "singula",
            "description": "Dossier premium: LinkedIn, empresas, resumen narrativo.",
            "default_query": nombre_completo,
            "editable": True,
            "enabled": bool(curp),
        },
        {
            "id": "apify-instagram",
            "name": "Buscar en Instagram",
            "provider": "apify",
            "description": "Keyword search en Instagram por nombre completo; si el query no tiene espacios, lo trata como username.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": email or nombre_completo,
            "editable": True,
            "enabled": bool(email or nombre_completo),
        },
        {
            "id": "apify-tiktok",
            "name": "Buscar en TikTok",
            "provider": "apify",
            "description": "Scrapea perfil de TikTok dado un username (ej. charlidamelio). Si recibe nombre completo, usa la parte antes del espacio.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": (email.split("@")[0] if email else "").replace(".", "_").replace("+", "") or (nombre_completo.split()[0] if nombre_completo else ""),
            "editable": True,
            "enabled": bool(email or nombre_completo),
        },
        {
            "id": "apify-twitter",
            "name": "Buscar en Twitter/X",
            "provider": "apify",
            "description": "No hay actor directo confiable de Twitter/X; usa Google search para encontrar perfiles relacionados al query.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": email or nombre_completo,
            "editable": True,
            "enabled": bool(email or nombre_completo),
        },
        {
            "id": "apify-facebook",
            "name": "Buscar en Facebook",
            "provider": "apify",
            "description": "Busca perfiles públicos de Facebook por nombre completo.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": email or nombre_completo,
            "editable": True,
            "enabled": bool(email or nombre_completo),
        },
        {
            "id": "apify-youtube",
            "name": "Buscar en YouTube",
            "provider": "apify",
            "description": "Scrapea canal de YouTube dado un @username (sin @). Si recibe email, usa la parte local.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": (email.split("@")[0] if email else "").replace(".", "").replace("+", "") or (nombre_completo.split()[0] if nombre_completo else ""),
            "editable": True,
            "enabled": bool(email or nombre_completo),
        },
        {
            "id": "apify-contact-info",
            "name": "Contact info / web scraper",
            "provider": "apify",
            "description": "Extrae emails/teléfonos/redes de una o más URLs. El query debe ser URL(s) separadas por coma.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": f"https://www.google.com/search?q={quote(nombre_completo)}" if nombre_completo else "https://",
            "editable": True,
            "enabled": True,
        },
        {
            "id": "apify-social-media-finder",
            "name": "Social Media Finder (13 redes)",
            "provider": "apify",
            "description": "tri_angle/social-media-finder: busca perfiles en 13 redes sociales (IG, FB, LI, TT, X, YT, Twitch, Medium, Pinterest, Snapchat, Reddit, GitHub, Spotify) por nombre. Se ejecuta automáticamente al cargar el sujeto.",
            "cost_mxn": 0.0,
            "cost_label": "Apify free tier",
            "default_query": nombre_completo,
            "editable": False,
            "enabled": False,  # corre automático al cargar el sujeto
        },
    ]
    return validations


def _filter_exact_name_matches(candidates: list[dict], entity_name: str) -> list[dict]:
    """Filtra candidatos de social-media-finder: solo coincidencias exactas de nombre.

    Compara el nombre mostrado del perfil (displayName, name, fullName, title, username)
    contra el nombre completo de la entidad. Ignora mayúsculas/minúsculas y acentos.
    """
    import unicodedata

    def normalize(s: str) -> str:
        """Quita acentos, lower, strip."""
        if not s:
            return ""
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
        return " ".join(s.lower().split())

    target = normalize(entity_name)
    if not target:
        return []

    exact = []
    for c in candidates:
        # Campos donde puede aparecer el nombre del perfil
        display_name = (
            c.get("displayName") or c.get("name") or c.get("fullName") or
            c.get("title") or c.get("username") or c.get("profileName") or ""
        )
        if normalize(display_name) == target:
            exact.append(c)

    return exact


def _verify_social_profiles_with_ollama(candidates: list[dict], entity_name: str, official_website: str = "") -> list[dict]:
    """Verifica con Ollama si cada perfil social pertenece a la entidad.

    Usa el prompt definido por el usuario: compara nombre, insignia, bio, enlace,
    ubicación y datos consistentes. Solo marca is_official_candidate=true si hay
    coincidencia exacta o casi inequívoca Y al menos una señal independiente.

    Args:
        candidates: lista de perfiles devueltos por social-media-finder
        entity_name: nombre completo de la entidad buscada
        official_website: sitio web oficial (opcional)

    Returns:
        lista de dicts con is_official_candidate, confidence_score, reasons
    """
    if not candidates:
        return []

    try:
        from config import config
        api_key = config.ollama_api_key
        model = config.ollama_model
    except Exception:
        api_key = os.getenv("OLLAMA_API_KEY")
        model = os.getenv("OLLAMA_MODEL", "deepseek-v4-pro")

    if not api_key:
        return [{"candidate": c, "is_official_candidate": False,
                 "confidence_score": 0, "reasons": ["Ollama API key no configurada"],
                 "error": "no_api_key"} for c in candidates]

    import requests as req

    results = []
    for candidate in candidates:
        candidate_json = json.dumps(candidate, ensure_ascii=False, default=str)[:4000]

        prompt = (
            "Verifica si el perfil social pertenece oficialmente a la entidad indicada.\n"
            f"Entidad buscada: {entity_name}\n"
            f"Sitio oficial opcional: {official_website or 'no disponible'}\n"
            f"Candidato devuelto por Apify: {candidate_json}\n\n"
            "IMPORTANTE: inputProfileName es sólo el término de búsqueda y NO cuenta como nombre confirmado del perfil. "
            "No confundas un nombre parcial como 'Sebastian Mora' con 'Sebastian Vernis Mora'.\n\n"
            "Marca is_official_candidate=true sólo si el nombre mostrado del perfil coincide de forma exacta "
            "o casi inequívoca con la entidad Y existe al menos una señal independiente "
            "(insignia, bio, enlace, ubicación, cuenta oficial relacionada o datos consistentes).\n"
            "Una coincidencia parcial de nombre o un handle plausible por sí solos siempre deben ser false.\n"
            "El sitio web puede estar vacío, pero su ausencia no autoriza a marcar true.\n\n"
            "Devuelve SOLO JSON válido con:\n"
            '{"is_official_candidate": boolean, "confidence_score": 0.0-1.0, "reasons": ["razon1", "razon2"]}'
        )

        try:
            r = req.post(
                "https://ollama.com/api/chat",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "format": "json",
                },
                timeout=30,
            )
            if r.status_code == 200:
                data = r.json()
                content = data.get("message", {}).get("content", "{}")
                try:
                    ai_resp = json.loads(content)
                except json.JSONDecodeError:
                    import re as re_mod
                    m = re_mod.search(r"\{.*\}", content, re.DOTALL)
                    ai_resp = json.loads(m.group()) if m else {}
                results.append({
                    "candidate": candidate,
                    "is_official_candidate": ai_resp.get("is_official_candidate", False),
                    "confidence_score": ai_resp.get("confidence_score", 0),
                    "reasons": ai_resp.get("reasons", []),
                })
            else:
                results.append({
                    "candidate": candidate,
                    "is_official_candidate": False,
                    "confidence_score": 0,
                    "reasons": [f"Ollama HTTP {r.status_code}"],
                    "error": r.text[:200],
                })
        except Exception as e:
            results.append({
                "candidate": candidate,
                "is_official_candidate": False,
                "confidence_score": 0,
                "reasons": [str(e)],
                "error": str(e),
            })

    return results


def _run_validation(validation_id, curp, query, sujeto, rfc, username=None):
    """Ejecuta UNA validación. Devuelve (result, cost_mxn)."""
    validations = _build_validations(sujeto)
    v = next((x for x in validations if x["id"] == validation_id), None)
    if not v:
        return {"error": "validación no encontrada"}, 0

    provider = v["provider"]
    # 2026-08-04: defensivo — antes lanzaba KeyError si la entry no tenía cost_mxn.
    cost = v.get("cost_mxn", 0.0)
    nombre_completo = f"{sujeto.get('nombre','')} {sujeto.get('paterno','')} {sujeto.get('materno','')}".strip()

    if provider == "checkid":
        from config import config
        if not getattr(config, "checkid_enabled", False):
            # Flujo v2: CheckID pausado -> compuerta local-primero.
            try:
                con_ext = _init_extended_con()
            except Exception:
                con_ext = None
            r = _resolver_identidad_v2(
                curp, rfc_hint=rfc or "", nombre=sujeto.get("nombre", ""),
                paterno=sujeto.get("paterno", ""), materno=sujeto.get("materno", ""),
                con_ext=con_ext,
            )
            return (r or {"exitoso": False,
                          "error": "CheckID pausado y sin datos locales"}), 0
        try:
            cc = get_checkid_client()
            return cc.get_full(curp, rfc_hint=rfc or ""), cost
        except Exception as e:
            return {"error": str(e)}, cost

    if provider == "singula":
        sc = get_singula_client(username)
        # Idempotente: reusa customer existente via cache local
        customer_id = None
        customer = None
        create_error = None
        try:
            res = sc.get_or_create_customer(
                curp=curp,
                name=sujeto.get("nombre", ""),
                last_name=sujeto.get("paterno", ""),
                mothers_last_name=sujeto.get("materno", ""),
                email=query if validation_id == "singula-email-lookup" else sujeto.get("email", ""),
                phone=query if validation_id == "singula-phone-lookup" else sujeto.get("telefono", ""),
                rfc=rfc,
                gender=sujeto.get("sexo", "H"),
                birth_day=parse_fecnac(sujeto.get("fecnac")).get("day"),
                birth_month=parse_fecnac(sujeto.get("fecnac")).get("month"),
                birth_year=parse_fecnac(sujeto.get("fecnac")).get("year"),
            )
            customer_id = res.get("id")
            customer = res.get("customer") or {}
            # 2026-08-05: propagar el error real de la API en vez del
            # genérico "no se pudo crear customer". Antes el frontend
            # sólo veía el genérico y se perdía info clave (401 key
            # expirada, red, validación, etc).
            if isinstance(customer, dict) and customer.get("error"):
                create_error = customer.get("error")
        except Exception as e:
            customer_id = None
            customer = None
            create_error = f"excepción: {e}"

        def _err(reason: str):
            # Mensaje rico: causa real + razón del caller
            msg = reason
            if create_error:
                msg = f"{reason} | causa: {create_error}"
            return {"error": msg, "create_error": create_error}, cost

        try:
            if validation_id == "singula-judicial-persona":
                if customer_id:
                    return sc.check_judicial(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-blacklist-kyb":
                if customer_id:
                    return sc.check_blacklist(customer_id), cost
                return _err("no se pudo crear customer")
            # singula-identity-verification ELIMINADA — requiere subir foto del INE
            # singula-judicial-empresa ELIMINADA — quitada por el usuario
            # singula-document-signature ELIMINADA — requiere URL del documento
            # singula-validate-rfc ELIMINADA — CheckID ya valida el RFC ante el SAT
            if validation_id == "singula-email-lookup":
                if customer_id:
                    return sc.email_lookup(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-phone-lookup":
                if customer_id:
                    return sc.phone_lookup(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-blacklist":
                if customer_id:
                    return sc.check_blacklist(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-judicial":
                if customer_id:
                    return sc.check_judicial(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-intel-basic":
                if customer_id:
                    return sc.intel_basic(customer_id), cost
                return _err("no se pudo crear customer")
            if validation_id == "singula-intel-premium":
                if customer_id:
                    return sc.intel_premium(customer_id), cost
                return _err("no se pudo crear customer")
        except Exception as e:
            return {"error": str(e)}, cost

    if provider == "apify":
        try:
            from apify_broker import ApifyBroker
            from config import config
            broker = ApifyBroker(config.apify_token)
            parts = query.split(",")
            first = parts[0].strip()

            if validation_id == "apify-osint-email":
                # Dossier digital por email + nombre completo
                email = first if "@" in first else ""
                return broker.full_dossier(
                    email=email,
                    nombre=sujeto.get("nombre", ""),
                    paterno=sujeto.get("paterno", ""),
                    materno=sujeto.get("materno", ""),
                    max_results=10,
                ), cost

            if validation_id == "apify-instagram":
                # Buscar por username derivado del email (más determinante) o por nombre
                from osint_scorer import filtrar_resultados
                email_fiscal = sujeto.get("email") or sujeto.get("email_checkid") or first
                if "@" in first:
                    username = first.split("@")[0]
                    raw = broker.run_named("instagram-search-users", username, mode="enriched", max_items=50)
                else:
                    raw = broker.run_named("instagram-search-users", first, mode="enriched", max_items=50)
                return filtrar_resultados(raw, sujeto, email_fiscal, umbral=60, max_perfiles=5), cost

            if validation_id == "apify-tiktok":
                # username(s) → perfil; buscar por username del email primero
                from osint_scorer import filtrar_resultados
                email_fiscal = sujeto.get("email") or sujeto.get("email_checkid") or first
                if "@" in first:
                    usernames = [first.split("@")[0]]
                else:
                    usernames = [p.strip() for p in parts[:5] if p.strip()]
                raw = broker.run_named("tiktok-profile", usernames)
                return filtrar_resultados(raw, sujeto, email_fiscal, umbral=60, max_perfiles=5), cost

            if validation_id == "apify-twitter":
                # No hay actor directo de Twitter/X confiable; usamos Google search
                from osint_scorer import filtrar_resultados
                email_fiscal = sujeto.get("email") or sujeto.get("email_checkid") or first
                q = f"{first} twitter"
                raw = broker.run_named("google-search", q, limit=10)
                # adaptar resultados de google a formato perfil
                perfiles = []
                for item in raw:
                    if isinstance(item, dict) and not item.get("error"):
                        perfiles.append({
                            "plataforma": "twitter/x",
                            "url": item.get("url"),
                            "title": item.get("title"),
                            "description": item.get("description"),
                        })
                return filtrar_resultados(perfiles, sujeto, email_fiscal, umbral=60, max_perfiles=5), cost

            if validation_id == "apify-facebook":
                from osint_scorer import filtrar_resultados
                email_fiscal = sujeto.get("email") or sujeto.get("email_checkid") or first
                raw = broker.run_named("facebook-user-search", first, max_items=15)
                return filtrar_resultados(raw, sujeto, email_fiscal, umbral=60, max_perfiles=5), cost

            if validation_id == "apify-youtube":
                # Quitar @ si existe
                from osint_scorer import filtrar_resultados
                email_fiscal = sujeto.get("email") or sujeto.get("email_checkid") or first
                if "@" in first:
                    usernames = [first.split("@")[0]]
                else:
                    usernames = [p.strip().lstrip("@") for p in parts[:5] if p.strip()]
                raw = broker.run_named("youtube-channel", usernames)
                return filtrar_resultados(raw, sujeto, email_fiscal, umbral=60, max_perfiles=5), cost

            if validation_id == "apify-contact-info":
                urls = [p.strip() for p in parts[:3] if p.strip().startswith("http")]
                if not urls:
                    return {"error": "se requiere al menos una URL que empiece con http/https"}, cost
                return broker.run_named("contact-info-scraper", urls, max_depth=1, max_pages=10), cost

            if validation_id == "apify-social-media-finder":
                # Buscar perfiles en 13 redes sociales con tri_angle/social-media-finder
                # y verificar con Ollama si cada perfil pertenece a la entidad
                profile_names = [p.strip() for p in parts if p.strip()]
                if not profile_names:
                    profile_names = [nombre_completo] if nombre_completo else [query]
                raw = broker.find_social_media(profile_names)
                # Consolidar todos los candidatos de todas las búsquedas
                all_candidates = []
                for search_name, items in raw.items():
                    if isinstance(items, list):
                        for item in items:
                            if isinstance(item, dict) and not item.get("error"):
                                item["_search_name"] = search_name
                                all_candidates.append(item)
                # Verificar cada candidato con Ollama
                verified = _verify_social_profiles_with_ollama(
                    all_candidates,
                    entity_name=nombre_completo,
                    official_website=sujeto.get("website", ""),
                )
                return {
                    "total_candidates": len(all_candidates),
                    "verified": verified,
                    "raw": raw,
                }, cost

            if validation_id == "apify-osint-email":
                # Dossier digital por email + nombre completo, pero filtrado
                from osint_scorer import filtrar_resultados
                email = first if "@" in first else ""
                raw = broker.full_dossier(
                    email=email,
                    nombre=sujeto.get("nombre", ""),
                    paterno=sujeto.get("paterno", ""),
                    materno=sujeto.get("materno", ""),
                    max_results=10,
                )
                # full_dossier ya devuelve dict consolidado; extraer perfiles
                perfiles = raw.get("perfiles_consolidados", [])
                filtrado = filtrar_resultados(perfiles, sujeto, email, umbral=60, max_perfiles=10)
                # preservar metadata del dossier
                filtrado["metadata"] = raw.get("metadata", {})
                filtrado["duracion_seg"] = raw.get("duracion_seg", 0)
                filtrado["resultados_brutos"] = raw.get("resultados", {})
                return filtrado, cost
        except Exception as e:
            import traceback
            return {"error": str(e), "traceback": traceback.format_exc()}, cost

    return {"error": "proveedor desconocido"}, cost


# === main ==============================================================


# === BASES EXTERNAS (ATTACH READ_ONLY en una sesión in-memory por proceso) ===
# Estas vistas NO se persisten en el .duckdb principal: por diseño de DuckDB,
# los ATTACH son por-sesión. Se recrean en cada arranque del servidor.
# Agregar aquí nuevas bases cuando estén disponibles en /root/nuevas_bases/.
# 2026-08-05: habilitadas las 4 bases restantes del bundle `bases_consolidadas/`
#   - att              73 MB    1,048,575 filas  PK rfc_clean (PF13/PF10)
#   - empleadores      48 MB      161,933 filas  PK rfc_clean (PM12/PM10)
#   - repuve          218 MB    1,745,627 filas  PK rfc_clean (PF13/PM12/PF10/PM10)
#   - imss_asegurados  3.6 GB   57,760,242 filas PK curp_clean (PF18)
#   - imss_segmentac. 6.5 GB   23,803,445 filas PK curp_clean (PF18) [+ rfc_clean]
#   - telcel          2.1 GB    9,709,461 filas  PK rfc_clean (PF13/PM12/PF10/PM10)
EXTENDED_DBS = {
    # alias      ruta                                                    tabla principal
    "b_att":     (str(ROOT.parent / "bases" / "att_v1.duckdb"),                  "main.att"),
    "b_emp":     (str(ROOT.parent / "bases" / "empleadores_v1.duckdb"),          "main.empleadores"),
    "b_repuve":  (str(ROOT.parent / "bases" / "repuve_v1.duckdb"),               "main.repuve"),
    "b_imss_a":  (str(ROOT.parent / "bases" / "imss_asegurados_v1.duckdb"),      "main.imss_2025"),
    "b_imss_s":  (str(ROOT.parent / "bases" / "imss_segmentacion_v1.duckdb"),    "main.imss_personas"),
    "b_telcel":  (str(ROOT.parent / "bases" / "telcel_v1.duckdb"),               "main.telcel"),
    "b_cfe":     (str(ROOT.parent / "bases" / "cfe_v1.duckdb"),                  "main.medidores"),
    "b_fotos":   (str(ROOT.parent / "bases" / "fotos_v1.duckdb"),                "main.fotos"),
    # 2026-08-13: padrón de empleados del ISSSTE con sueldo, ramo,
    # entidad, modalidad, sector, estado. 2.7M filas. Sin RFC/CURP/dirección.
    "b_issste":  (str(ROOT.parent / "bases" / "issste_v1.duckdb"),               "main.empleados"),
    # 2026-08-22: telcel_2 — base adicional "telcel 46M.db" (44.6M filas, 15 cols
    # nativas: telefono, nombre, rfc, direccion, colonia, municipio, estado, cp,
    # cuenta, marca, modelo, imei, iccid, plan_actual, asesor). Materializada en
    # telcel_v3.duckdb con 50 cols + rfc_clean/rfc_len/rfc_kind + split
    # nombre1/nombre2 pre-aplicado. Esquema compatible con b_telcel (viejo).
    "b_telcel_2": (str(ROOT.parent / "bases" / "telcel_v3.duckdb"),     "main.telcel_46m_proc"),
    # 2026-08-22: bases bancarias + telcel adicionales materializadas desde
    # "nuevas a normalizar/". Todas comparten esquema main.personas (47 cols,
    # compatible con b_telcel). santander_4 excluido: verificado 100%
    # duplicado de hsbc_1 (871,716 RFCs idénticos).
    "b_telcel_1":    (str(ROOT.parent / "bases" / "telcel_v2.duckdb"),        "main.personas"),
    "b_telcel_mx":   (str(ROOT.parent / "bases" / "telcel_v4.duckdb"),  "main.personas"),
    "b_citibanamex": (str(ROOT.parent / "bases" / "citibanamex_v1.duckdb"),    "main.personas"),
    "b_banorte":     (str(ROOT.parent / "bases" / "banorte_v1.duckdb"),        "main.personas"),
    "b_hsbc_1":      (str(ROOT.parent / "bases" / "hsbc_v1.duckdb"),           "main.personas"),
    "b_hsbc_2":      (str(ROOT.parent / "bases" / "hsbc_v2.duckdb"),         "main.personas"),
    "b_santander_1": (str(ROOT.parent / "bases" / "santander_v1.duckdb"),    "main.personas"),
    "b_santander_2": (str(ROOT.parent / "bases" / "santander_v2.duckdb"),    "main.personas"),
    "b_santander_3": (str(ROOT.parent / "bases" / "santander_v3.duckdb"),    "main.personas"),
    "b_santander_5": (str(ROOT.parent / "bases" / "santander_v5.duckdb"),    "main.personas"),
    "b_santander_6": (str(ROOT.parent / "bases" / "santander_v6.duckdb"),    "main.personas"),
    "b_santander_7": (str(ROOT.parent / "bases" / "santander_v7.duckdb"),    "main.personas"),
    "b_bancoppel":   (str(ROOT.parent / "bases" / "bancoppel_v1.duckdb"),      "main.personas"),
    "b_amex":        (str(ROOT.parent / "bases" / "amex_v1.duckdb"),          "main.personas"),
    "b_bancomer":    (str(ROOT.parent / "bases" / "bancomer_v1.duckdb"),      "main.personas"),
    "b_clavijero":   (str(ROOT.parent / "bases" / "clavijero_v1.duckdb"),     "main.personas"),
    # 2026-08-22 (ronda 3): docentes EdoMex, COVID23 (identidad+clinico),
    # Hospital Angeles (23,331 pacientes extraidos de PDFs via regex).
    "b_docentes":    (str(ROOT.parent / "bases" / "docentes_v1.duckdb"),      "main.personas"),
    "b_covid23":     (str(ROOT.parent / "bases" / "covid_v1.duckdb"),       "main.personas"),
    "b_hospital_ang":(str(ROOT.parent / "bases" / "hospital_angeles_v1.duckdb"), "main.personas"),
    # 2026-12-24: bundle nuevo copiado a bases/ (INFONAVIT, Control Vehicular y
    # Visa). Esquemas propios, NO main.personas:
    #   - infonavit           6.1 GB  27,433,920 filas  RFC 99.9%, CURP 97.9%,
    #                         NSS 75.3%, celular 42.5% + celular_2 y nombre_ref
    #                         (persona de referencia) + dirección.
    #   - control-vehicular     5 MB      57,250 filas  CURP/RFC/teléfono/
    #                         dirección 100% + datos de salud del trámite.
    #   - visa                  9 MB     168,981 filas  nombre+apellido+dirección+
    #                         teléfono (sin CURP ni RFC: se busca por teléfono,
    #                         domicilio o nombre).
    # El cuarto archivo del bundle, `mexico.duckdb` (87,381,584 filas), resultó ser
    # el corte CRUDO del padrón ya integrado (mismo conteo, estado por estado, que
    # `padron.fuente='ine'`): no se attachea — duplicaría el padrón en cada barrido.
    "b_infonavit":        (str(ROOT.parent / "bases" / "infonavit.duckdb"),          "main.infonavit"),
    "b_control_vehicular":(str(ROOT.parent / "bases" / "control-vehicular.duckdb"),  "main.control"),
    "b_visa":             (str(ROOT.parent / "bases" / "visa.duckdb"),               "main.visa"),
}

# 2026-08-24: Mapeo de las bases de EXTENDED_DBS a entidades lógicas. Esto
# permite que los nuevos endpoints /api/v1/sujeto/validar/<entidad> unifiquen
# consultas sobre entidades con múltiples bases (santander 6, telcel 4, hsbc 2).
ENTITY_TO_BASES = {
    "att":             ("b_att",),
    "empleadores":     ("b_emp",),
    "repuve":          ("b_repuve",),
    "imss":            ("b_imss_a", "b_imss_s"),
    "imss-asegurados": ("b_imss_a",),
    "imss-segmentacion": ("b_imss_s",),
    "telcel":          ("b_telcel", "b_telcel_1", "b_telcel_2", "b_telcel_mx"),
    "cfe":             ("b_cfe",),
    "fotos":           ("b_fotos",),
    "issste":          ("b_issste",),
    "santander":       ("b_santander_1", "b_santander_2", "b_santander_3",
                        "b_santander_5", "b_santander_6", "b_santander_7"),
    "hsbc":            ("b_hsbc_1", "b_hsbc_2"),
    "citibanamex":     ("b_citibanamex",),
    "banorte":         ("b_banorte",),
    "bancomer":        ("b_bancomer",),
    "bancoppel":       ("b_bancoppel",),
    "amex":            ("b_amex",),
    "clavijero":       ("b_clavijero",),
    "docentes":        ("b_docentes",),
    "covid23":         ("b_covid23",),
    "hospital-angeles": ("b_hospital_ang",),
    # 2026-12-24: bundle nuevo (INFONAVIT, Control Vehicular, Visa).
    "infonavit":       ("b_infonavit",),
    "control-vehicular": ("b_control_vehicular",),
    "visa":            ("b_visa",),
}

# Alias inverso para que el endpoint granular acepte cualquiera de los
# identificadores visibles: nombre de entidad (santander), nombre de tabla
# (personas), nombre de archivo (santander_v1.duckdb) o alias interno
# (b_santander_1).
from pathlib import Path as _Path
BASE_LOOKUP = {}
for _entidad, _aliases in ENTITY_TO_BASES.items():
    for _alias in _aliases:
        BASE_LOOKUP[_alias] = (_entidad, _alias)
        ruta = EXTENDED_DBS.get(_alias, (None,))[0]
        if ruta:
            stem = _Path(ruta).stem
            BASE_LOOKUP[stem] = (_entidad, _alias)
            BASE_LOOKUP[stem.replace("_master", "")] = (_entidad, _alias)
    BASE_LOOKUP[_entidad] = (_entidad, _aliases[0])
    BASE_LOOKUP[_entidad.replace("-", "_")] = (_entidad, _aliases[0])

# Tablas principales (no todas las bases usan "main.personas"; algunas son
# específicas como main.medidores, main.imss_2025, etc).
TABLE_FOR_BASE = {alias: ext[1] for alias, ext in EXTENDED_DBS.items()}

_extended_con = None  # conexión DuckDB in-memory con ATTACH + vistas api.*
_extended_con_lock = threading.Lock()


def _init_extended_con():
    """Acceso a la conexión extendida (health-check + lock).

    Un error fatal de DuckDB invalida la conexión ENTERA hasta reiniciar el
    proceso («database has been invalidated»); antes esa conexión envenenada
    se seguía sirviendo y TODOS los endpoints de perfil/bases morían hasta un
    reinicio manual del contenedor. Ahora se detecta con un SELECT 1 y se
    reconstruye sola. El lock evita que dos requests en frío construyan dos
    motores a la vez sobre los mismos archivos.

    Devuelve un CURSOR, no la conexión compartida: DuckDB guarda el resultado
    de la última sentencia en la conexión, así que con dos peticiones a la vez
    el `fetchall()` de una puede devolver las filas de la otra (visto en
    producción: filas de `PRAGMA table_info` colándose en un lookup — columna
    'cid' y "'int' object has no attribute 'strip'"). El cursor comparte el
    catálogo pero aísla el resultado.
    """
    global _extended_con
    if _extended_con is not None:
        try:
            cur = _extended_con.cursor()
            cur.execute("SELECT 1")
            return cur
        except Exception:
            print("[!] conexión DuckDB invalidada por error fatal; se reconstruye", file=sys.stderr)
    with _extended_con_lock:
        # Doble chequeo: otro hilo pudo reconstruirla mientras esperábamos.
        if _extended_con is not None:
            try:
                cur = _extended_con.cursor()
                cur.execute("SELECT 1")
                return cur
            except Exception:
                _extended_con = None
        con = _construir_extended_con()
        _extended_con = con
        return con.cursor()


def _construir_extended_con():
    """Crea la conexión in-memory con ATTACH a las bases externas + schema api.*.

    Es idempotente: si las ATTACHs fallan, los warnings se imprimen pero el
    servidor arranca igual (sólo los endpoints /api/v1/persona/* devolverán
    error hasta que se restauren las bases).
    """
    global _extended_con
    con = duckdb.connect(":memory:")
    con.execute("SET autoinstall_known_extensions=true; SET autoload_known_extensions=true;")

    # ATTACH perfil_completo (base consolidada de sujetos mapeados organicamente)
    perfil_db_path = str(ROOT.parent / "bases" / "perfil_completo.duckdb")
    try:
        if os.path.exists(perfil_db_path):
            con.execute(f"ATTACH '{perfil_db_path}' AS b_perfil")
        else:
            print(f"[*] perfil_completo.duckdb aún no existe, se creará en la primera llamada", file=sys.stderr)
    except Exception as e:
        print(f"[!] no se pudo ATTACH perfil_completo: {e}", file=sys.stderr)

    attached = []
    for alias, (path, _main_tbl) in EXTENDED_DBS.items():
        if not os.path.exists(path):
            print(f"[!] base externa no encontrada (omitida): {alias} -> {path}", file=sys.stderr)
            continue
        try:
            con.execute(f"ATTACH '{path}' AS {alias} (READ_ONLY)")
            attached.append(alias)
        except Exception as e:
            print(f"[!] no se pudo ATTACH {alias} ({path}): {e}", file=sys.stderr)
    con.execute("CREATE SCHEMA IF NOT EXISTS api")
    # Las vistas usan prefijos b_att/b_emp; usan sólo las que se attachearon.
    if "b_att" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.att_persona AS
            SELECT
                a.rfc_clean        AS rfc,
                a.nombres          AS nombre_completo,
                a.nombre           AS nombres,
                a.pat              AS apellido_paterno,
                a.may              AS apellido_materno,
                a.tel1             AS telefono_fijo,
                a.celular          AS celular,
                a.direccion        AS direccion,
                a.interior         AS num_interior,
                a.exterior         AS num_exterior,
                a.colonia,
                a.municipio,
                a.estado,
                a.estado_origen,
                a.rfc_kind
            FROM b_att.main.att a
            WHERE a.rfc_kind IN ('PF10','PF13','PM12')
        """)
    if "b_emp" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.empleadores AS
            SELECT
                e.rfc_clean                       AS rfc,
                e."razonSocial"                   AS razon_social,
                e."nombreComercial"               AS nombre_comercial,
                e."numeroEmpleados"               AS num_empleados,
                e."descripcion"                   AS descripcion,
                e."correoElectronico"             AS correo,
                e."paginaWeb"                     AS web,
                e."nombreCompleto"                AS nombre_completo,
                e."contacto.cargo"                AS contacto_cargo,
                e."contacto.nombre"               AS contacto_nombre,
                e."contacto.primerApellido"       AS contacto_paterno,
                e."contacto.segundoApellido"      AS contacto_materno,
                e."contacto.telefono"             AS contacto_telefono,
                e."contacto.correoElectronico"    AS contacto_correo,
                e."contacto.extension"            AS contacto_extension,
                e."ubicacion.calle"               AS dom_calle,
                e."ubicacion.numero_exterior"     AS dom_ext,
                e."ubicacion.numero_interior"     AS dom_int,
                e."ubicacion.colonia"             AS dom_colonia,
                e."ubicacion.municipio"           AS dom_municipio,
                e."ubicacion.entidad"             AS dom_entidad,
                e."ubicacion.codigopostal"        AS dom_cp,
                e.rfc_kind
            FROM b_emp.main.empleadores e
            WHERE e.rfc_kind IN ('PM12','PF13','PF10','PM10')
        """)
    # === BUNDLE bases_consolidadas (4 nuevas bases, 2026-08-05) ===
    if "b_repuve" in attached:
        # Vehículos a nombre de una persona / empresa (PK rfc_clean del dueño/propietario).
        # Mostrar todas las variantes PF/PM con nombre + dirección limpios (nom_prop_fix, dir_prop_fix).
        con.execute("""
            CREATE OR REPLACE VIEW api.repuve_de_persona AS
            SELECT
                r.rfc_clean                AS rfc,
                r."PLACA"                  AS placa,
                r.NO_SERIE                 AS no_serie,
                r.MARCA                    AS marca,
                r.TIPO                     AS tipo,
                r.modelo_int               AS modelo,
                r.COLOR                    AS color,
                r.USO                      AS uso,
                r.nom_prop_fix             AS propietario,
                r.dir_prop_fix             AS direccion_propietario,
                r.TEL_PROP                 AS telefono_propietario,
                r.rfc_kind
            FROM b_repuve.main.repuve r
            WHERE r.rfc_kind IN ('PF13','PM12','PF10','PM10')
        """)
    if "b_imss_a" in attached:
        # Patrones IMSS donde aparece una persona (PK curp_clean).
        # cp5 se deriva del cp_bruto en el script de normalización; usarlo como filtro exacto.
        con.execute("""
            CREATE OR REPLACE VIEW api.imss_asegurado AS
            SELECT
                p.curp_clean           AS curp,
                p.nss_clean            AS nss,
                p.nombre               AS nombre_patron,
                p.registro_patron      AS registro_patron,
                p.nombre_patron        AS empresa_nombre,
                p.domicilio_patron     AS empresa_domicilio,
                p.ciudad_estado        AS empresa_ciudad_estado,
                p.cp5                  AS empresa_cp,
                p.empresa_giro         AS empresa_giro,
                p.sueldo_raw           AS sueldo,
                p.curp_kind,
                p.nss_clean
            FROM b_imss_a.main.imss_2025 p
            WHERE p.curp_kind = 'PF18'
        """)
    if "b_imss_s" in attached:
        # Segmentación de salud: diabetes / hipertensión / cáncer (PK curp_clean; rfc_clean opcional).
        # Sólo se proyectan columnas con valor no-nulo en cualquier segmento — el front las filtra.
        con.execute("""
            CREATE OR REPLACE VIEW api.imss_salud AS
            SELECT
                s.curp_clean                              AS curp,
                s.rfc_clean                               AS rfc,
                s.nss_clean                               AS nss,
                s.id_persona,
                s.edad,
                s.genero,
                s.ooad,
                s.unidad_medica,
                s.segmentacion_cancer_de_mama,
                s.segmentacion_cancer_de_prostata,
                s.segmentacion_diabetes_mellitus,
                s.segmento_hipertension,
                s.desc_enfermedad_diabetes,
                s.desc_enfermedad_hipertension,
                s.fecha_segmentacion,
                s.curp_kind,
                s.rfc_kind
            FROM b_imss_s.main.imss_personas s
            WHERE s.curp_kind = 'PF18'
        """)

    if "b_imss_a" in attached:
        # Vista full-detail con TODAS las 15 columnas de imss_asegurados_v1.duckdb (2026-08-05).
        # La vista legacy api.imss_asegurado (10 cols) omite `registro_patron` (PK
        # del patrón en el IMSS), `nss` raw, `curp` raw y `codigo_postal` raw.
        # Aquí las exponemos todas.
        con.execute("""
            CREATE OR REPLACE VIEW api.imss_asegurado_full AS
            SELECT
                p.curp_clean                                  AS curp,
                p.nss_clean                                   AS nss,
                p.nss                                         AS nss_raw,
                p.curp                                        AS curp_raw,
                p.registro_patron                             AS registro_patron,
                p.nombre                                      AS nombre_patron,
                p.nombre_patron                               AS empresa_nombre,
                p.domicilio_patron                            AS empresa_domicilio,
                p.ciudad_estado                               AS empresa_ciudad_estado,
                p.codigo_postal                               AS empresa_cp_raw,
                p.cp5                                         AS empresa_cp,
                p.empresa_giro                                AS empresa_giro,
                p.sueldo_raw                                  AS sueldo,
                p.curp_len                                    AS curp_len,
                p.curp_kind                                   AS curp_kind
            FROM b_imss_a.main.imss_2025 p
            WHERE p.curp_kind = 'PF18'
        """)

    if "b_imss_s" in attached:
        # Vista full-detail con TODAS las 61 columnas de imss_segmentacion_v1.duckdb (2026-08-05).
        # La vista legacy api.imss_salud (17 cols) omite region/col/porcentaje agregado_medico,
        # apellido_materno/paterno, convenio, correo_electronico, cve_* (delegacion, modalidad,
        # nivel_atencion, region, unidadmedica), desc_enfermedad_cama/cap, desc_nivel_atencion,
        # fecha_de_nacimiento, fecha_segmentacion, id_calidad/segmento*/ht/tipo_derechohabiente,
        # modalidad, personas/personas_2, prioridad*, rango_de_edad, razon_social, ref_celular,
        # registro_patronal, telefono, tipo_de_derechohabiente.
        # La _full expone todo (incluyendo los id_calidad, id_segmento*, etc.).
        con.execute("""
            CREATE OR REPLACE VIEW api.imss_salud_full AS
            SELECT
                s.curp_clean                                  AS curp,
                s.rfc_clean                                   AS rfc,
                s.nss_clean                                   AS nss,
                s.curp                                        AS curp_raw,
                s.nss                                         AS nss_raw,
                s.rfc                                         AS rfc_raw,
                s.id_persona,
                s.id_calidad,
                s.id_segmento,
                s.id_segmento_cama,
                s.id_segmento_cap,
                s.id_segmento_ht,
                s.id_tipo_derechohabiente,
                s.cve_delegacion,
                s.cve_modalidad,
                s.cve_nivel_atencion,
                s.cve_region,
                s.cve_unidadmedica,
                s.region,
                s.col                                         AS col_origen,
                s.porcentaje,
                s.porcentaje_ooad,
                s.porcentaje_unidad_medica,
                s.agregado_medico,
                s.personas,
                s.personas_2,
                s.prioridad,
                s.prioridad_cama,
                s.prioridad_cap,
                s.prioridad_ht,
                s.unidad_medica,
                s.ooad,
                s.modalidad,
                s.tipo_de_derechohabiente,
                s.desc_nivel_atencion,
                s.convenio,
                s.correo_electronico,
                s.ref_celular,
                s.telefono,
                s.nombre                                      AS nombre,
                s.apellido_paterno                            AS apellido_paterno,
                s.apellido_materno                            AS apellido_materno,
                s.rango_de_edad,
                s.edad,
                s.genero,
                s.fecha_de_nacimiento,
                s.fecha_segmentacion,
                s.segmentacion_cancer_de_mama,
                s.segmentacion_cancer_de_prostata,
                s.segmentacion_diabetes_mellitus,
                s.segmento_hipertension,
                s.desc_enfermedad_cama,
                s.desc_enfermedad_cap,
                s.desc_enfermedad_diabetes,
                s.desc_enfermedad_hipertension,
                s.registro_patronal,
                s.razon_social,
                s.curp_len                                    AS curp_len,
                s.curp_kind                                   AS curp_kind,
                s.rfc_kind                                    AS rfc_kind
            FROM b_imss_s.main.imss_personas s
            WHERE s.curp_kind = 'PF18'
        """)

    if "b_telcel" in attached:
        # Líneas activas Telcel (16 campos clave) — vista legacy mantenida
        # para compatibilidad con handlers existentes /api/v1/persona/rfc y
        # /api/v1/persona/curp.
        con.execute("""
            CREATE OR REPLACE VIEW api.telcel_lineas AS
            SELECT
                t.rfc_clean           AS rfc,
                t.telefono            AS telefono,
                t.plan_actual         AS plan,
                t.plan_orig           AS plan_origen,
                t.marca,
                t.modelo,
                t.esn,
                t.imei,
                t.iccid,
                t.st_tel              AS estado_linea,
                t.st_cta              AS estado_cuenta,
                t.fecha_activ         AS fecha_activacion,
                t.fecha_cancel        AS fecha_cancelacion,
                t.fecha_term          AS fecha_termino,
                t.nombre1             AS titular_nombre1,
                t.nombre2             AS titular_nombre2,
                t.domicilio,
                t.colonia             AS colonia,
                t.ciudad              AS ciudad,
                t.edo                 AS estado,
                t.cp,
                t.rfc_kind
            FROM b_telcel.main.telcel t
            WHERE t.rfc_kind IN ('PF13','PM12','PF10','PM10')
        """)
        # Vista full-detail con TODAS las 48 columnas de telcel_v1.duckdb.
        # 2026-08-05: expone cuenta, esn, imei, iccid, fechas, dirección titular,
        # plan orig/actual, asesor, adendum, renaut, archivo_origen, etc.
        # TRIM() en VARCHAR porque el CSV fuente trae padding con espacios.
        con.execute("""
            CREATE OR REPLACE VIEW api.telcel_lineas_full AS
            SELECT
                t.rfc_clean                                         AS rfc,
                TRIM(t.cuenta)                                      AS cuenta,
                TRIM(t.padre)                                       AS padre,
                TRIM(t.st_cta)                                      AS estado_cuenta,
                TRIM(t.st_cob)                                      AS estado_cobranza,
                TRIM(t.cls_crd)                                     AS clase_credito,
                TRIM(t.tipo)                                        AS tipo,
                TRIM(t.ciclo)                                       AS ciclo,
                TRIM(t.fecha_activ)                                 AS fecha_activacion,
                TRIM(t.fecha_cancel)                                AS fecha_cancelacion,
                TRIM(t.fecha_term)                                  AS fecha_termino,
                TRIM(t.plan_actual)                                 AS plan_actual,
                TRIM(t.plan_orig)                                   AS plan_origen,
                TRIM(t.telefono)                                    AS telefono,
                TRIM(t.st_tel)                                      AS estado_linea,
                TRIM(t.motivo)                                      AS motivo,
                TRIM(t.fecha_cel)                                   AS fecha_celular,
                TRIM(t.gsm_ind)                                     AS gsm_indicador,
                TRIM(t.marca)                                       AS marca,
                TRIM(t.modelo)                                      AS modelo,
                TRIM(t.dat_orig)                                    AS datos_origen,
                TRIM(t.dat_actual)                                  AS datos_actuales,
                TRIM(t.asesor)                                      AS asesor,
                TRIM(t.adendum)                                     AS adendum,
                TRIM(t.plazo)                                       AS plazo,
                TRIM(t.nombre1)                                     AS titular_nombre1,
                TRIM(t.nombre2)                                     AS titular_nombre2,
                TRIM(t.rfc)                                         AS rfc_original,
                TRIM(t.domicilio)                                   AS titular_domicilio,
                TRIM(t.numero)                                      AS titular_numero,
                TRIM(t.interior)                                    AS titular_interior,
                TRIM(t.colonia)                                     AS titular_colonia,
                TRIM(t.ciudad)                                      AS titular_ciudad,
                TRIM(t.edo)                                         AS titular_estado,
                TRIM(t.cp)                                          AS titular_cp,
                TRIM(t.tel_contacto)                                AS titular_tel_contacto,
                TRIM(t.esn)                                         AS esn,
                TRIM(t.imei)                                        AS imei,
                TRIM(t.iccid)                                       AS iccid,
                TRIM(t.fecha_plan)                                  AS fecha_plan,
                TRIM(t.fecha_eq)                                    AS fecha_equipo,
                TRIM(t.tp_rfc)                                      AS tipo_rfc,
                TRIM(t.tp_pago)                                     AS tipo_pago,
                TRIM(t.tc)                                          AS tc,
                TRIM(t.contacto1)                                   AS contacto1,
                TRIM(t.contacto2)                                   AS contacto2,
                TRIM(t.renaut)                                      AS renaut,
                t.archivo_origen                                    AS archivo_origen,
                t.rfc_len                                           AS rfc_len,
                t.rfc_kind                                          AS rfc_kind
            FROM b_telcel.main.telcel t
            WHERE t.rfc_kind IN ('PF13','PM12','PF10','PM10')
        """)
    if "b_telcel_2" in attached:
        # 2026-08-22: telcel_2 — base adicional "telcel 46M.db" (44.6M filas).
        # Mismo esquema que api.telcel_lineas_full (compatible).
        con.execute("""
            CREATE OR REPLACE VIEW api.telcel_2_lineas_full AS
            SELECT
                t.rfc_clean                                         AS rfc,
                TRIM(t.cuenta)                                      AS cuenta,
                CAST(NULL AS VARCHAR)                               AS padre,
                CAST(NULL AS VARCHAR)                               AS estado_cuenta,
                CAST(NULL AS VARCHAR)                               AS estado_cobranza,
                CAST(NULL AS VARCHAR)                               AS clase_credito,
                CAST(NULL AS VARCHAR)                               AS tipo,
                CAST(NULL AS VARCHAR)                               AS ciclo,
                CAST(NULL AS VARCHAR)                               AS fecha_activacion,
                CAST(NULL AS VARCHAR)                               AS fecha_cancelacion,
                CAST(NULL AS VARCHAR)                               AS fecha_termino,
                TRIM(t.plan_actual)                                 AS plan_actual,
                CAST(NULL AS VARCHAR)                               AS plan_origen,
                TRIM(t.telefono)                                    AS telefono,
                CAST(NULL AS VARCHAR)                               AS estado_linea,
                CAST(NULL AS VARCHAR)                               AS motivo,
                CAST(NULL AS VARCHAR)                               AS fecha_celular,
                CAST(NULL AS VARCHAR)                               AS gsm_indicador,
                TRIM(t.marca)                                       AS marca,
                TRIM(t.modelo)                                      AS modelo,
                CAST(NULL AS VARCHAR)                               AS datos_origen,
                CAST(NULL AS VARCHAR)                               AS datos_actuales,
                TRIM(t.asesor)                                      AS asesor,
                CAST(NULL AS VARCHAR)                               AS adendum,
                CAST(NULL AS VARCHAR)                               AS plazo,
                t.nombre1                                           AS titular_nombre1,
                t.nombre2                                           AS titular_nombre2,
                TRIM(t.rfc)                                         AS rfc_original,
                TRIM(t.domicilio)                                   AS titular_domicilio,
                CAST(NULL AS VARCHAR)                               AS titular_numero,
                CAST(NULL AS VARCHAR)                               AS titular_interior,
                TRIM(t.colonia)                                     AS titular_colonia,
                TRIM(t.ciudad)                                      AS titular_ciudad,
                TRIM(t.edo)                                         AS titular_estado,
                TRIM(t.cp)                                          AS titular_cp,
                CAST(NULL AS VARCHAR)                               AS titular_tel_contacto,
                CAST(NULL AS VARCHAR)                               AS esn,
                TRIM(t.imei)                                        AS imei,
                TRIM(t.iccid)                                       AS iccid,
                CAST(NULL AS VARCHAR)                               AS fecha_plan,
                CAST(NULL AS VARCHAR)                               AS fecha_equipo,
                CAST(NULL AS VARCHAR)                               AS tipo_rfc,
                CAST(NULL AS VARCHAR)                               AS tipo_pago,
                CAST(NULL AS VARCHAR)                               AS tc,
                CAST(NULL AS VARCHAR)                               AS contacto1,
                CAST(NULL AS VARCHAR)                               AS contacto2,
                CAST(NULL AS VARCHAR)                               AS renaut,
                t.archivo_origen                                    AS archivo_origen,
                t.rfc_len                                           AS rfc_len,
                t.rfc_kind                                          AS rfc_kind
            FROM b_telcel_2.telcel_46m_proc t
        """)
    # 2026-08-22: bases bancarias + telcel adicionales (todas comparten
    # esquema main.personas). Genero una view por cada una con el mismo
    # patrón de 46 cols (titular_* prefix) para consumo uniforme desde
    # los handlers. santander_4 excluido (duplicado exacto de hsbc_1).
    _nuevas_bases_personas = [
        ("b_telcel_1",    "telcel_1_lineas_full"),
        ("b_telcel_mx",   "telcel_mx_lineas_full"),
        ("b_citibanamex", "citibanamex_cuentas_full"),
        ("b_banorte",     "banorte_cuentas_full"),
        ("b_hsbc_1",      "hsbc_1_cuentas_full"),
        ("b_hsbc_2",      "hsbc_2_cuentas_full"),
        ("b_santander_1", "santander_1_cuentas_full"),
        ("b_santander_2", "santander_2_cuentas_full"),
        ("b_santander_3", "santander_3_cuentas_full"),
        ("b_santander_5", "santander_5_cuentas_full"),
        ("b_santander_6", "santander_6_cuentas_full"),
        ("b_santander_7", "santander_7_cuentas_full"),
        ("b_bancoppel",   "bancoppel_cuentas_full"),
        ("b_amex",        "amex_cuentas_full"),
        ("b_bancomer",    "bancomer_cuentas_full"),
        ("b_clavijero",   "clavijero_personas_full"),
        ("b_docentes",    "docentes_personas_full"),
        ("b_covid23",     "covid23_personas_full"),
        ("b_hospital_ang","hospital_angeles_personas_full"),
    ]
    for _alias, _view_name in _nuevas_bases_personas:
        if _alias in attached:
            # Detectar columnas disponibles en la tabla fuente
            try:
                _cols = {r[0] for r in con.execute(f"DESCRIBE {_alias}.main.personas").fetchall()}
            except Exception:
                _cols = set()
            def _col(name, alias='p'):
                """Devuelve TRIM(alias.name) si la columna existe, sino CAST(NULL AS VARCHAR)."""
                if name in _cols:
                    return f"TRIM({alias}.{name})"
                return "CAST(NULL AS VARCHAR)"
            def _col_raw(name, alias='p'):
                if name in _cols:
                    return f"{alias}.{name}"
                return "CAST(NULL AS VARCHAR)"
            def _col_rfc(alias='p'):
                if 'rfc' in _cols:
                    return f"UPPER(TRIM(REGEXP_REPLACE({alias}.rfc, '[^A-Za-z0-9]', '', 'g')))"
                return "CAST(NULL AS VARCHAR)"
            def _col_curp(alias='p'):
                if 'curp' in _cols:
                    return f"UPPER(TRIM({alias}.curp))"
                return "CAST(NULL AS VARCHAR)"
            con.execute(f"""
                CREATE OR REPLACE VIEW api.{_view_name} AS
                SELECT
                    {_col_rfc()}                                          AS rfc,
                    {_col_curp()}                                         AS curp,
                    {_col('cuenta')}                                      AS cuenta,
                    {_col('telefono')}                                    AS telefono,
                    {_col('marca')}                                       AS marca,
                    {_col('modelo')}                                      AS modelo,
                    {_col('asesor')}                                      AS asesor,
                    {_col_raw('nombre1')}                                 AS titular_nombre1,
                    {_col_raw('nombre2')}                                 AS titular_nombre2,
                    {_col('rfc')}                                         AS rfc_original,
                    {_col('domicilio')}                                   AS titular_domicilio,
                    {_col('numero')}                                      AS titular_numero,
                    {_col('interior')}                                    AS titular_interior,
                    {_col('colonia')}                                     AS titular_colonia,
                    {_col('ciudad')}                                      AS titular_ciudad,
                    {_col('edo')}                                         AS titular_estado,
                    {_col('cp')}                                          AS titular_cp,
                    {_col('imei')}                                        AS imei,
                    {_col('iccid')}                                       AS iccid,
                    '{_alias}'                                            AS archivo_origen
                FROM {_alias}.main.personas p
            """)
    if "b_cfe" in attached:
        # CFE medidores — 66M filas, 21 columnas con headers REALES (post-normalización).
        # 2026-08-13: el cfe_v1.duckdb que está en /root/proyecto_kyc/bases/ es la versión
        # NORMALIZADA (resultado de scripts/cfe_normalizer.py) con headers como
        # `division`, `zona_codigo`, `agencia_nombre`, `numero_servicio`, `direccion`,
        # `colonia`, `hilos`, etc. La versión vieja con headers col_1..col_19 está
        # archivada en /root/proyecto_kyc/_backups/parquet/cfe_fuente/ y
        # /root/proyecto_kyc/_backups/parquet/cfe_normalizado/ (parquet particionado
        # por región), pero ya NO se usa en runtime.
        #
        # La vista api.cfe_medidor ahora expone los headers finales. Como CFE no
        # tiene CURP/RFC, NO se une con el padrón; la búsqueda es por nombre+dirección
        # fuzzy en el handler /api/v1/cfe.
        con.execute("""
            CREATE OR REPLACE VIEW api.cfe_medidor AS
            SELECT
                m.division,
                m.zona_codigo        AS zona_cod,
                m.zona_nombre        AS zona_nom,
                m.zona_nombre_2,
                m.zona_nombre_3,
                m.agencia_codigo     AS agencia_cod,
                m.agencia_nombre     AS agencia_nom,
                m.agencia_nombre_2,
                m.agencia_nombre_3,
                m.codigo_medidor,
                m.numero_medidor,
                m.numero_servicio,            -- PK canónica (10-12 dígitos)
                -- 2026-08-13: cp extraído de calle_adicional_1 / direccion
                -- (~17% de las filas lo tienen; resto NULL). Es columna
                -- física en medidores, no calculada en cada query.
                m.cp,
                m.nombre,
                m.direccion,
                m.calle_adicional_1,
                m.calle_adicional_2,
                m.colonia,
                m.campo_adicional_1,
                m.hilos,
                m.__source_file      AS source_file,
                m.__source_folder    AS source_folder
            FROM b_cfe.main.medidores m
        """)
    if "b_issste" in attached:
        # 2026-08-13: padrón de empleados del ISSSTE (2.7M filas).
        # SIN RFC/CURP/dirección. Útil para confirmar employment en sector
        # público federal. Búsqueda por nombre+paterno+materno.
        con.execute("""
            CREATE OR REPLACE VIEW api.issste_empleado AS
            SELECT
                e.id,
                UPPER(TRIM(e.paterno))  AS paterno,
                UPPER(TRIM(e.materno))  AS materno,
                UPPER(TRIM(e.nombres))  AS nombres,
                e.cargo,
                e.sexo,
                e.sueldo,
                r.ramo,
                en.entidad,
                mo.modalidad,
                se.sector,
                es.estado
            FROM b_issste.main.empleados e
            LEFT JOIN b_issste.main.cat_ramos       r  ON e.ramo_id       = r.id
            LEFT JOIN b_issste.main.cat_entidades   en ON e.entidad_id    = en.id
            LEFT JOIN b_issste.main.cat_modalidades mo ON e.modalidad_id  = mo.id
            LEFT JOIN b_issste.main.cat_sectores    se ON e.sector_id     = se.id
            LEFT JOIN b_issste.main.cat_estados     es ON e.estado_id     = es.id
        """)
    if "b_att" in attached:
        # Vista full-detail con TODAS las 18 columnas de att_v1.duckdb (2026-08-05).
        # Equivalente a api.att_persona (14 cols) + rfc_original, rfc_len, archivo_origen.
        con.execute("""
            CREATE OR REPLACE VIEW api.att_persona_full AS
            SELECT
                a.rfc_clean                                      AS rfc,
                a.nombres                                        AS nombre_completo,
                a.nombre                                         AS nombres,
                a.pat                                            AS apellido_paterno,
                a.may                                            AS apellido_materno,
                a.tel1                                           AS telefono_fijo,
                a.celular                                        AS celular,
                a.direccion                                      AS direccion,
                a.interior                                       AS num_interior,
                a.exterior                                       AS num_exterior,
                a.colonia                                        AS colonia,
                a.municipio                                      AS municipio,
                a.estado                                         AS estado,
                a.estado_origen                                  AS estado_origen,
                a.rfc                                            AS rfc_original,
                a.rfc_len                                        AS rfc_len,
                a.archivo_origen                                 AS archivo_origen,
                a.rfc_kind                                       AS rfc_kind
            FROM b_att.main.att a
            WHERE a.rfc_kind IN ('PF10','PF13','PM12')
        """)

    # Vista agregada: cuántas filas por RFC en cada base.
    # Sólo bases donde la PK del lookup es rfc_clean (att, empleados, repuve, telcel)
    # y la de imss_s cuando el rfc es PF13/PF10/PM12/PM10.
    if any(a in attached for a in ("b_att","b_emp","b_repuve","b_telcel","b_imss_s",
                                   "b_infonavit","b_control_vehicular")):
        union_parts = []
        if "b_att" in attached:
            union_parts.append("""
                SELECT rfc_clean AS rfc, 'att' AS fuente, COUNT(*) AS n
                FROM b_att.main.att WHERE rfc_clean IS NOT NULL GROUP BY 1
            """)
        if "b_emp" in attached:
            union_parts.append("""
                SELECT rfc_clean, 'empleadores', COUNT(*)
                FROM b_emp.main.empleadores WHERE rfc_clean IS NOT NULL GROUP BY 1
            """)
        if "b_repuve" in attached:
            union_parts.append("""
                SELECT rfc_clean, 'repuve', COUNT(*)
                FROM b_repuve.main.repuve WHERE rfc_clean IS NOT NULL GROUP BY 1
            """)
        if "b_telcel" in attached:
            union_parts.append("""
                SELECT rfc_clean, 'telcel', COUNT(*)
                FROM b_telcel.main.telcel WHERE rfc_clean IS NOT NULL GROUP BY 1
            """)
        if "b_imss_s" in attached:
            # imss_s tiene tanto curp_clean como rfc_clean; lo incluimos por rfc sólo para PF/PM.
            union_parts.append("""
                SELECT rfc_clean, 'imss_segmentacion', COUNT(*)
                FROM b_imss_s.main.imss_personas
                WHERE rfc_clean IS NOT NULL AND rfc_kind IN ('PF13','PM12','PF10','PM10')
                GROUP BY 1
            """)
        # 2026-12-24: bundle nuevo — infonavit y control-vehicular traen RFC propio.
        if "b_infonavit" in attached:
            union_parts.append("""
                SELECT NULLIF(UPPER(TRIM(RFC)), '') AS rfc, 'infonavit' AS fuente, COUNT(*) AS n
                FROM b_infonavit.main.infonavit WHERE NULLIF(TRIM(RFC), '') IS NOT NULL GROUP BY 1
            """)
        if "b_control_vehicular" in attached:
            union_parts.append("""
                SELECT NULLIF(UPPER(TRIM(rfc)), '') AS rfc, 'control_vehicular' AS fuente, COUNT(*) AS n
                FROM b_control_vehicular.main.control WHERE NULLIF(TRIM(rfc), '') IS NOT NULL GROUP BY 1
            """)
        if union_parts:
            con.execute("CREATE OR REPLACE VIEW api.fuentes_por_rfc AS " + " UNION ALL ".join(union_parts))

    # 2026-08-22: view consolidada de TODAS las bases nuevas (bancarias +
    # telcel adicionales) para lookup uniforme por RFC en una sola query.
    _bancarias_views = [vn for (al, vn) in _nuevas_bases_personas if al in attached]
    if _bancarias_views:
        _union_bancarias = " UNION ALL ".join(
            f"SELECT *, '{vn}' AS vista_origen FROM api.{vn}" for vn in _bancarias_views
        )
        con.execute(f"CREATE OR REPLACE VIEW api.bancarias_todas AS {_union_bancarias}")

    if "b_imss_s" in attached:
        con.execute("""CREATE OR REPLACE VIEW api.imss_segmentacion AS
            SELECT
                s.curp_clean AS curp, s.nss AS nss, s.nombre AS nombre,
                s.apellido_paterno AS paterno, s.apellido_materno AS materno,
                s.fecha_de_nacimiento AS fecnac, s.genero AS sexo, s.edad AS edad,
                s.ooad AS ooad, s.unidad_medica AS unidad_medica,
                s.modalidad AS modalidad, s.tipo_de_derechohabiente AS tipo_derechohabiente,
                s.segmento_hipertension AS hipertension,
                s.segmentacion_diabetes_mellitus AS diabetes,
                s.segmentacion_cancer_de_mama AS cancer_mama,
                s.segmentacion_cancer_de_prostata AS cancer_prostata,
                s.rfc AS rfc, s.telefono AS telefono, s.ref_celular AS celular,
                s.correo_electronico AS correo, s.curp_kind
            FROM b_imss_s.main.imss_personas_valid s
            WHERE s.curp_kind = 'PF18'""")
    if "b_telcel" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.telcel_linea AS
            SELECT
                t.rfc_clean AS rfc, t.telefono, t.plan_actual AS plan,
                t.plan_orig AS plan_origen, t.marca, t.modelo, t.esn,
                t.imei, t.iccid, t.st_tel AS estado_linea,
                t.st_cta AS estado_cuenta, t.fecha_activ AS fecha_activacion,
                t.fecha_cancel AS fecha_cancelacion, t.fecha_term AS fecha_termino,
                t.nombre1 AS nombre1, t.nombre2 AS nombre2,
                t.domicilio, t.colonia, t.ciudad, t.edo AS estado, t.cp,
                t.rfc_kind
            FROM b_telcel.main.telcel t
            WHERE t.rfc_kind IN ('PF13','PM12','PF10','PM10')
        """)
    if "b_repuve" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.repuve_vehiculo AS
            SELECT
                r.rfc_clean AS rfc, r."PLACA" AS placa, r.NO_SERIE AS no_serie,
                r.MARCA AS marca, r.TIPO AS tipo, r.modelo_int AS modelo,
                r.COLOR AS color, r.USO AS uso,
                r.nom_prop_fix AS propietario, r.dir_prop_fix AS direccion_propietario,
                r.TEL_PROP AS telefono_propietario, r.rfc_kind
            FROM b_repuve.main.repuve r
            WHERE r.rfc_kind IN ('PF13','PM12','PF10','PM10')
        """)
    if "b_cfe" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.cfe_medidor_kyc AS
            SELECT
                m.numero_servicio, m.nombre, m.direccion, m.calle_adicional_1,
                m.calle_adicional_2, m.colonia, m.cp, m.division
            FROM b_cfe.main.medidores m
        """)

    # 2026-12-24: vistas normalizadas del bundle nuevo. Nombres de columna
    # deliberadamente `rfc`/`curp`/`telefono`/`celular` para que
    # `_build_where_adaptativo` las reconozca sin ramas nuevas.
    if "b_infonavit" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.infonavit_persona AS
            SELECT
                NULLIF(UPPER(TRIM(i.RFC)), '')    AS rfc,
                NULLIF(UPPER(TRIM(i.CURP)), '')   AS curp,
                NULLIF(TRIM(i.NSS), '')           AS nss,
                NULLIF(TRIM(i.NOMBRE), '')        AS nombre,
                NULLIF(TRIM(i.NOMBRE_REF), '')    AS nombre_ref,
                NULLIF(REGEXP_REPLACE(CAST(i.CELULAR AS VARCHAR), '[^0-9]', '', 'g'), '')   AS telefono,
                NULLIF(REGEXP_REPLACE(CAST(i.CELULAR_2 AS VARCHAR), '[^0-9]', '', 'g'), '') AS celular,
                NULLIF(TRIM(i.DIRECCION), '')     AS direccion,
                NULLIF(TRIM(i.CIUDAD), '')        AS ciudad
            FROM b_infonavit.main.infonavit i
        """)
    if "b_control_vehicular" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.control_vehicular_persona AS
            SELECT
                NULLIF(UPPER(TRIM(c.curp)), '')   AS curp,
                NULLIF(UPPER(TRIM(c.rfc)), '')    AS rfc,
                NULLIF(TRIM(c.nombre_ciudadano), '') AS nombre,
                NULLIF(TRIM(c.sexo), '')          AS sexo,
                NULLIF(TRIM(c.fecha_nacimiento), '') AS fecnac,
                NULLIF(REGEXP_REPLACE(CAST(c.telefono AS VARCHAR), '[^0-9]', '', 'g'), '') AS telefono,
                NULLIF(REGEXP_REPLACE(CAST(c."otroTelefono" AS VARCHAR), '[^0-9]', '', 'g'), '') AS celular,
                NULLIF(TRIM(c.direccion), '')     AS direccion,
                NULLIF(TRIM(c.localidad), '')     AS localidad,
                NULLIF(TRIM(c.limitacion_fisica), '') AS limitacion_fisica,
                NULLIF(TRIM(c.es_hipertenso), '') AS hipertension,
                NULLIF(TRIM(c.es_diabetico), '')  AS diabetes,
                NULLIF(TRIM(c.desc_agudeza_visual), '') AS agudeza_visual
            FROM b_control_vehicular.main.control c
        """)
    if "b_visa" in attached:
        con.execute("""
            CREATE OR REPLACE VIEW api.visa_persona AS
            SELECT
                NULLIF(TRIM(v.NOMBRE), '')        AS nombre,
                NULLIF(TRIM(v.APELLIDO), '')      AS apellido,
                NULLIF(TRIM(v.CALLE), '')         AS direccion,
                NULLIF(TRIM(v.COLONIA), '')       AS colonia,
                NULLIF(TRIM(v.DELEGACION), '')    AS delegacion,
                NULLIF(TRIM(v.CIUDAD_1), '')      AS ciudad,
                NULLIF(TRIM(v.ESTADO), '')        AS estado,
                NULLIF(TRIM(v.MUNICIPIO), '')     AS municipio,
                NULLIF(LPAD(REGEXP_REPLACE(CAST(v.CP AS VARCHAR), '[^0-9]', '', 'g'), 5, '0'), '00000') AS cp,
                NULLIF(REGEXP_REPLACE(CAST(v.TELEFONO AS VARCHAR), '[^0-9]', '', 'g'), '') AS telefono,
                NULLIF(TRIM(v.ID), '')            AS id_visa
            FROM b_visa.main.visa v
        """)

    _extended_con = con
    from perfil_completo_db import set_server_con, _migrar_cu
    set_server_con(con)
    # Migración aditiva de columnas de ConsultaÚnica (flujo v2) al arranque:
    # la conexión de producción llega ATTACHed, así que get_con()/lazy no corre.
    try:
        _migrar_cu(con)
    except Exception as e:
        print(f"[!] no se pudo migrar cu_*: {e}", file=sys.stderr)
    print(f"[*] Bases externas attacheadas ({len(attached)}): {', '.join(attached)}")
    return con


def _search_entity_bases(entidad: str, *, curp: str = "", rfc: str = "", telefono: str = "",
                          limit: int = 50) -> dict:
    """Busca en TODAS las bases de la entidad y devuelve resultados consolidados
    sin duplicados (deduplica por RFC cuando es posible).

    Args:
        entidad: clave en ENTITY_TO_BASES (ej. "santander", "telcel", "imss")
        curp, rfc, telefono: al menos uno debe estar presente
        limit: cap por base (no total)

    Returns:
        dict {
          "entidad": str,
          "bases_consultadas": [alias1, alias2, ...],
          "total_encontrado": int (post-dedup),
          "total_por_base": {alias: count, ...},
          "resultados": [row, row, ...]  # máximo 200 post-dedup
        }
    """
    if entidad not in ENTITY_TO_BASES:
        return {"error": f"entidad desconocida: {entidad}",
                "entidades_validas": sorted(ENTITY_TO_BASES.keys())}
    if not (curp or rfc or telefono):
        return {"error": "se requiere al menos uno: curp, rfc o telefono"}

    con = _init_extended_con()
    if con is None:
        return {"error": "extendido no inicializado"}
    # Cursor por petición: `con` se comparte entre hilos y DuckDB guarda el
    # resultado de la última sentencia EN la conexión, así que un
    # `con.execute(...).fetchall()` puede devolver las filas de otra petición
    # (visto: filas de `PRAGMA table_info` — de ahí una columna 'cid' y el
    # error "'int' object has no attribute 'strip'" al desalinearse las
    # columnas). Un cursor propio aísla el resultado.
    con = con.cursor()

    aliases = ENTITY_TO_BASES[entidad]
    # Para telcel+imss las bases tienen esquemas distintos. Las bases nuevas
    # (master) usan main.personas con rfc/curp/telefono. Las viejas (b_telcel,
    # b_imss_a, b_imss_s) usan sus propios esquemas. Construimos SQL específico
    # por alias.

    # Sanitizar inputs
    curp_clean = curp.upper().strip() if curp else ""
    rfc_clean = rfc.upper().strip() if rfc else ""
    rfc10 = rfc_clean[:10] if rfc_clean else ""
    telefono_clean = telefono.strip() if telefono else ""

    all_rows = []
    total_por_base = {}

    def _parse_addr_cols(row):
        """Convierte campos de domicilio del row a snake_case genérico."""
        # Bancarias master tienen campos titular_*
        out = {}
        for k, v in row.items():
            kl = k.lower()
            if kl.startswith("titular_") or kl in ("rfc", "curp", "cuenta", "telefono", "marca", "modelo"):
                out[kl] = v
        return out

    for alias in aliases:
        try:
            table_name = TABLE_FOR_BASE.get(alias)
            if not table_name:
                continue
            # Algunas bases no usan main.personas. Por alias:
            if alias == "b_att":
                # Tabla main.att: tiene rfc, tel1 y celular, pero NO curp (su
                # nombre va en nombres/pat/may). Antes se agregaba `curp = ?` sin
                # mirar: la consulta moría con Binder Error y la entidad att
                # devolvía error para cualquier sujeto.
                where, params = _build_where_att(con, f"{alias}.{table_name}",
                                                 curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {alias}.{table_name} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias == "b_emp":
                # Tabla main.empleadores — sin curp/rfc, solo rfc patron + nombre
                # Lo omitimos aquí: requiere nombre + razón social.
                continue
            elif alias == "b_repuve":
                # REPUVE: por nombre/placa; requiere query distinto
                continue
            elif alias == "b_cfe":
                # CFE: por nombre/direccion, requiere query distinto (no RFC/CURP)
                continue
            elif alias == "b_fotos":
                continue
            elif alias == "b_issste":
                continue
            elif alias in ("b_imss_a", "b_imss_s"):
                where, params = _build_where_imss(alias, curp_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {alias}.{table_name} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias == "b_telcel":
                # b_telcel.main.telcel — schema variable según la versión.
                qualified = f"{alias}.{table_name}"
                where, params = _build_where_adaptativo(con, qualified, curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {qualified} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias in ("b_telcel_1", "b_telcel_mx", "b_telcel_2"):
                # Master telcel: schema main.personas (47 cols) o telcel_46m_proc.
                # Las vistas api.*_lineas_full ya normalizan; usamos _adaptativo
                # porque algunas no tienen 'curp' pero sí 'rfc'.
                view_name = {
                    "b_telcel_1": "telcel_1_lineas_full",
                    "b_telcel_mx": "telcel_mx_lineas_full",
                    "b_telcel_2": "telcel_2_lineas_full",
                }.get(alias)
                if view_name:
                    qualified = f"api.{view_name}"
                else:
                    qualified = f"{alias}.{table_name}"
                where, params = _build_where_adaptativo(con, qualified, curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {qualified} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias in ("b_bancoppel", "b_amex", "b_bancomer", "b_clavijero",
                          "b_docentes", "b_covid23", "b_hospital_ang"):
                # Master varias: schema main.personas, vista api.<name>_full
                view_map = {
                    "b_bancoppel": "bancoppel_cuentas_full",
                    "b_amex": "amex_cuentas_full",
                    "b_bancomer": "bancomer_cuentas_full",
                    "b_clavijero": "clavijero_personas_full",
                    "b_docentes": "docentes_personas_full",
                    "b_covid23": "covid23_personas_full",
                    "b_hospital_ang": "hospital_angeles_personas_full",
                }
                view_name = view_map.get(alias)
                qualified = f"api.{view_name}" if view_name else f"{alias}.{table_name}"
                where, params = _build_where_adaptativo(con, qualified, curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {qualified} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias.startswith("b_santander_") or alias.startswith("b_hsbc_") \
                    or alias == "b_citibanamex" or alias == "b_banorte":
                # Master bancarias: vista api.<name>_full
                view_map = {
                    "b_santander_1": "santander_1_cuentas_full",
                    "b_santander_2": "santander_2_cuentas_full",
                    "b_santander_3": "santander_3_cuentas_full",
                    "b_santander_5": "santander_5_cuentas_full",
                    "b_santander_6": "santander_6_cuentas_full",
                    "b_santander_7": "santander_7_cuentas_full",
                    "b_hsbc_1": "hsbc_1_cuentas_full",
                    "b_hsbc_2": "hsbc_2_cuentas_full",
                    "b_citibanamex": "citibanamex_cuentas_full",
                    "b_banorte": "banorte_cuentas_full",
                }
                view_name = view_map.get(alias)
                qualified = f"api.{view_name}" if view_name else f"{alias}.{table_name}"
                where, params = _build_where_adaptativo(con, qualified, curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {qualified} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            elif alias in ("b_infonavit", "b_control_vehicular", "b_visa"):
                # 2026-12-24: bundle nuevo. Las vistas api.*_persona ya exponen
                # rfc/curp/telefono/celular normalizados, así que el WHERE
                # adaptativo sirve tal cual (visa sólo matchea por teléfono:
                # esa base no tiene CURP ni RFC).
                view_name = {
                    "b_infonavit": "infonavit_persona",
                    "b_control_vehicular": "control_vehicular_persona",
                    "b_visa": "visa_persona",
                }[alias]
                qualified = f"api.{view_name}"
                where, params = _build_where_adaptativo(con, qualified, curp_clean, rfc_clean, rfc10, telefono_clean)
                if where is None:
                    continue
                sql = f"SELECT * FROM {qualified} {where} LIMIT {limit}"
                _cur = con.execute(sql, params)
                rows = _cur.fetchall()
                cols = [d[0] for d in _cur.description] if rows else []
            else:
                continue
            # Convertir rows a dicts y etiquetar con la base
            for r in rows:
                if not cols:
                    cols = list(r.keys()) if hasattr(r, "keys") else []
                row_dict = dict(zip(cols, r)) if cols else {}
                row_dict["_base"] = alias
                all_rows.append(row_dict)
            total_por_base[alias] = len(rows)
        except Exception as e:
            total_por_base[alias] = f"error: {e}"

    # 2026-08-24: deduplicar por RFC + cuenta + telefono cuando sea posible.
    # Para entidades con múltiples bases (santander, hsbc, telcel), un mismo
    # cliente puede aparecer en 2-3 archivos con campos idénticos.
    seen = set()
    deduped = []
    for row in all_rows:
        # Clave de dedup: RFC + cuenta + telefono (cuando existan).
        # Los valores pueden venir de columnas numéricas (un CELULAR BIGINT, una
        # cuenta entera): str() antes de .strip(), o el endpoint entero revienta
        # con "'int' object has no attribute 'strip'" y sólo para ese sujeto.
        rfc_key = str(row.get("rfc") or row.get("rfc_original") or "").strip().upper()
        cta_key = str(row.get("cuenta") or "").strip()
        tel_key = str(row.get("telefono") or "").strip()
        if rfc_key:
            dkey = ("rfc", rfc_key, cta_key, tel_key)
        else:
            dkey = ("raw", tuple(sorted(str(v) for v in row.values())))
        if dkey in seen:
            continue
        seen.add(dkey)
        deduped.append(row)

    # Limitar respuesta final a 200 filas para no explotar el payload
    response_rows = deduped[:200]

    return {
        "entidad": entidad,
        "bases_consultadas": list(aliases),
        "bases_con_resultados": [a for a, c in total_por_base.items()
                                  if isinstance(c, int) and c > 0],
        "total_encontrado": len(deduped),
        "total_por_base": total_por_base,
        "deduplicados": len(all_rows) - len(deduped),
        "resultados": response_rows,
    }


def _build_where_bancaria(curp: str, rfc: str, rfc10: str, telefono: str):
    """Construye WHERE para tablas master (api.*_cuentas_full / api.*_personas_full).
    Las vistas ya normalizan: rfc (upper, sin chars especiales), curp (upper),
    cuenta, telefono.

    Importante: el WHERE se construye al vuelo según las columnas disponibles
    en el contexto del caller (algunas bases master no tienen curp). El caller
    puede pasar `available=set(...)` con los nombres de columnas lowercase que
    tiene la tabla/vista para filtrar las cláusulas inválidas.
    """
    clauses = []
    params = []
    # Si el caller no pasó available, asumimos las 4 (compat hacia atrás)
    if curp:
        clauses.append("(curp = ? OR curp LIKE ? || '%')")
        params.extend([curp, curp])
    if rfc10:
        clauses.append("(rfc = ? OR rfc LIKE ? || '%' OR curp LIKE ? || '%')")
        params.extend([rfc, rfc10, rfc10])
    if telefono:
        clauses.append("telefono = ?")
        params.append(telefono)
    if not clauses:
        return None, None
    return "WHERE " + " OR ".join(clauses), params


def _build_where_att(con, qualified_name: str, curp: str, rfc: str, rfc10: str, telefono: str):
    """b_att.main.att: rfc, tel1, celular (NO tiene curp).

    Las cláusulas se agregan sólo si la columna existe: la tabla no tiene curp y
    agregarla igual mataba la consulta entera con Binder Error.
    """
    cols = _get_columns(con, qualified_name)
    clauses = []
    params = []
    if rfc10 and ("rfc" in cols or "rfc_clean" in cols):
        rfc_col = "rfc_clean" if "rfc_clean" in cols else "rfc"
        clauses.append(f"({rfc_col} = ? OR {rfc_col} LIKE ? || '%')")
        params.extend([rfc, rfc10])
    if telefono:
        tel_cols = [c for c in ("tel1", "celular") if c in cols]
        if tel_cols:
            clauses.append("(" + " OR ".join(f"{c} = ?" for c in tel_cols) + ")")
            params.extend([telefono] * len(tel_cols))
    if curp and "curp" in cols:
        clauses.append("curp = ?")
        params.append(curp)
    if not clauses:
        return None, None
    return "WHERE " + " OR ".join(clauses), params


def _get_columns(con, qualified_name: str) -> set:
    """Devuelve el set de columnas (lowercase) de una tabla o vista."""
    try:
        rows = con.execute(f"PRAGMA table_info({qualified_name})").fetchall()
        return {r[1].lower() for r in rows} if rows else set()
    except Exception:
        # Si es una vista, PRAGMA table_info no funciona. Usamos DESCRIBE.
        try:
            rows = con.execute(f"DESCRIBE {qualified_name}").fetchall()
            return {r[0].lower() for r in rows} if rows else set()
        except Exception:
            return set()


def _build_where_adaptativo(con, qualified_name: str, curp: str, rfc: str,
                              rfc10: str, telefono: str):
    """Construye WHERE adaptándose a las columnas disponibles en la tabla/vista.

    Detecta qué columnas tiene y solo agrega cláusulas para las que existen.
    Esto evita errores 'column not found' en tablas que solo tienen RFC sin
    CURP (como telcel_master_v2).
    """
    cols = _get_columns(con, qualified_name)
    if not cols:
        return None, None
    clauses = []
    params = []
    # RFC (columna "rfc" puede no existir; intentar también "rfc_clean", "rfc10")
    if rfc10 and ("rfc" in cols or "rfc_clean" in cols or "rfc_limpio" in cols):
        rfc_col = "rfc" if "rfc" in cols else ("rfc_clean" if "rfc_clean" in cols else "rfc_limpio")
        clauses.append(f"({rfc_col} = ? OR {rfc_col} LIKE ? || '%')")
        params.extend([rfc, rfc10])
    # CURP
    if curp and ("curp" in cols or "curp_clean" in cols):
        # 2026-12-26: se prefiere la columna NORMALIZADA. Es la que llevan los
        # índices ART de estas bases y, además, la comparación contra la cruda
        # puede fallar por mayúsculas/espacios. Verificado contra la cruda con 20
        # claves por base en imss_asegurados y imss_segmentacion: mismo resultado.
        curp_col = "curp_clean" if "curp_clean" in cols else "curp"
        # Solo si es CURP completa (18 chars); si no, no buscar (muchas bases
        # tienen CURP truncada o vacía).
        if len(curp) == 18:
            clauses.append(f"{curp_col} = ?")
            params.append(curp)
        # Para telcel/rastreo: también probar match por primeros chars
        # (algunas CURPs están truncadas a 10 chars = RFC sin homoclave).
        # Lo hacemos abajo con LIKE si la columna acepta.
    # Teléfono (varias bases tienen "telefono" o "tel1"/"celular"/"tc")
    # 2026-08-24: match EXACTO. Las bases guardan teléfonos con padding
    # ("6643861456   ") y chars raros, así que normalizamos ambos lados con
    # REGEXP_REPLACE. Antes se usaba `telefono = ?` que fallaba si el input
    # venía limpio sin padding.
    # 2026-12-26: si la tabla trae columna normalizada (`telefono_clean`), se
    # consulta ESA con igualdad directa — es la que tiene índice ART. Envolver la
    # columna en REGEXP_REPLACE anula el índice: medido en telcel_v3 (44.6M), 2.25s
    # contra 0.17s, y el endpoint tardaba 26s. Verificado con 20 claves por base en
    # telcel_v2/v3/v4: idéntico resultado. La ruta con REGEXP_REPLACE se conserva
    # para las bases que no traen la columna normalizada.
    if telefono:
        tel_digits = re.sub(r"\D", "", telefono) or telefono.strip()
        # El OR viejo cubría `telefono` Y `tc` (el campo de 16 dígitos que casi
        # siempre viene en ceros, pero que en alguna fila trae el teléfono real:
        # 1 en telcel_v4). Por eso `tc_clean` va en la lista: sin él se perdía esa
        # fila al consultar solo la columna normalizada.
        clean_candidates = [c for c in ("telefono_clean", "tel_clean", "celular_clean", "tc_clean")
                            if c in cols]
        if clean_candidates:
            conds = " OR ".join(f"{c} = ?" for c in clean_candidates)
            clauses.append(f"({conds})")
            params.extend([tel_digits] * len(clean_candidates))
        else:
            tel_candidates = [c for c in ("telefono", "tel1", "celular", "tc") if c in cols]
            if tel_candidates:
                conds = " OR ".join(f"REGEXP_REPLACE(TRIM({c}), '[^0-9]', '', 'g') = ?" for c in tel_candidates)
                clauses.append(f"({conds})")
                for _ in tel_candidates:
                    params.append(tel_digits)
    if not clauses:
        return None, None
    return "WHERE " + " OR ".join(clauses), params


def _build_where_imss(alias: str, curp: str, rfc10: str, telefono: str):
    """b_imss_a: tabla imss_2025 con curp_clean, registro_patron.
    b_imss_s: tabla imss_personas con curp_clean, rfc_clean."""
    if alias == "b_imss_a":
        col = "curp_clean"
    else:
        col = "curp_clean"
    clauses = []
    params = []
    if curp:
        clauses.append(f"{col} = ?")
        params.append(curp)
    if rfc10 and alias == "b_imss_s":
        clauses.append("rfc_clean = ?")
        params.append(rfc10)
    if not clauses:
        return None, None
    return "WHERE " + " OR ".join(clauses), params


def _enriquecer_bases_externas(curp: str, rfc: str = None, nss: str = None, cap: int = 50,
                              nombre: str = None, paterno: str = None, materno: str = None,
                              fecnac: str = None) -> dict:
    """Cruza el sujeto contra las 6 bases externas attacheadas (2026-08-05).

    Lookups:
      - `b_imss_a.main.imss_2025` por `curp_clean` → patrones IMSS (curp-directo)
      - `b_imss_s.main.imss_personas` por `curp_clean` → segmentación salud (curp-directo)
      - `b_imss_s.main.imms_personas` por `curp_clean` → xwalk curp→rfc
      - `b_att.main.att` / `b_emp.main.empleadores` / `b_repuve.main.repuve`
        / `b_telcel.main.telcel` por `rfc_clean IN (...)` (vía xwalk)
      - Adicional: si se conoce NSS, ampliar el xwalk buscando rows de imss_a
        que coincidan por `nss_clean` (algunos sujetos sólo están en imss_a
        sin rfc en imss_s).

    Returns:
      dict con claves por base: `{imss_asegurado: {...}, imss_salud: {...},
      att: {...}, empleadores: {...}, repuve: {...}, telcel: {...},
      xwalk: {rfcs: [...], nss_rfcs: [...], nombre_rfcs: [...], error}, total_registros: int}`.

    Cada base trae `count`, `rows[]` (capado a `cap` por base para no
    explotar el payload) y `error` (None si OK).

    Lookup por nombre+fecnac (2026-08-06):
      Si tras los lookups por curp/rfc/nss NO se obtuvieron RFCs, intenta
      un fallback por `nombre + paterno + materno` (y `fecnac` cuando esté
      disponible) en att, telcel, repuve, imss_a, imss_s, emp. Cada
      lookup individual tiene un cap de 5s para no penalizar la carga del
      sujeto; los que excedan se reportan con `error="nombre_lookup_timeout"`.
    """
    out = {
        "cap": cap,
        "xwalk": {"rfcs": [], "nss_rfcs": [], "nombre_rfcs": [], "error": None},
        "imss_asegurado": {"rows": [], "count": 0, "total": 0, "error": None,
                           "cols": [
                               "curp","nss","nss_raw","curp_raw","registro_patron","nombre_patron",
                               "empresa_nombre","empresa_domicilio","empresa_ciudad_estado",
                               "empresa_cp_raw","empresa_cp","empresa_giro","sueldo",
                               "curp_len","curp_kind"]},
        "imss_salud": {"rows": [], "count": 0, "total": 0, "error": None,
                       "cols": [
                           "curp","rfc","nss","curp_raw","nss_raw","rfc_raw",
                           "id_persona","id_calidad","id_segmento","id_segmento_cama",
                           "id_segmento_cap","id_segmento_ht","id_tipo_derechohabiente",
                           "cve_delegacion","cve_modalidad","cve_nivel_atencion","cve_region",
                           "cve_unidadmedica","region","col_origen","porcentaje",
                           "porcentaje_ooad","porcentaje_unidad_medica","agregado_medico",
                           "personas","personas_2","prioridad","prioridad_cama","prioridad_cap",
                           "prioridad_ht","unidad_medica","ooad","modalidad",
                           "tipo_de_derechohabiente","desc_nivel_atencion","convenio",
                           "correo_electronico","ref_celular","telefono","nombre",
                           "apellido_paterno","apellido_materno","rango_de_edad","edad",
                           "genero","fecha_de_nacimiento","fecha_segmentacion",
                           "segmentacion_cancer_de_mama","segmentacion_cancer_de_prostata",
                           "segmentacion_diabetes_mellitus","segmento_hipertension",
                           "desc_enfermedad_cama","desc_enfermedad_cap",
                           "desc_enfermedad_diabetes","desc_enfermedad_hipertension",
                           "registro_patronal","razon_social","curp_len","curp_kind",
                           "rfc_kind"]},
        "att": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
        "empleadores": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
        "repuve": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
        "telcel": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
        # 2026-08-22: telcel_2 — base adicional (44.6M filas). Solo se
        # consulta si la v1 no devolvió nada (evita duplicación cuando
        # el mismo RFC aparece en ambas fuentes). Mismas cols que telcel.
        "telcel_2": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
        # 2026-08-22: consolidado de las 15 bases nuevas (bancarias + telcel
        # adicionales) via view api.bancarias_todas. Un solo lookup por RFC.
        "bancarias_nuevas": {"rows": [], "count": 0, "total": 0, "error": None, "cols": None},
    }

    con = _init_extended_con()
    if con is None:
        out["xwalk"]["error"] = "extendido no inicializado"
        return out

    # 2026-08-06: detectar qué bases están attacheadas desde las vistas del
    # schema `api`. Si una vista existe, la base está attacheada.
    try:
        _vistas = {r[0] for r in con.execute(
            "SELECT view_name FROM duckdb_views() WHERE schema_name='api'"
        ).fetchall()}
    except Exception:
        _vistas = set()
    attached = {
        "b_att":    "att_persona" in _vistas,
        "b_emp":    "empleadores" in _vistas,
        "b_repuve": "repuve_de_persona" in _vistas,
        "b_imss_a": "imss_asegurado_full" in _vistas,
        "b_imss_s": "imss_salud_full" in _vistas,
        "b_telcel": "telcel_lineas_full" in _vistas,
        # 2026-08-22: telcel_2 — base adicional (44.6M filas)
        "b_telcel_2": "telcel_2_lineas_full" in _vistas,
        # 2026-08-22 (ronda 3): hospital_angeles (via view generica)
        "b_hospital_ang": "hospital_angeles_personas_full" in _vistas,
    }
    if not any(attached.values()):
        attached = {  # fallback: intentar todo
            "b_att": True, "b_emp": True, "b_repuve": True,
            "b_imss_a": True, "b_imss_s": True, "b_telcel": True,
            "b_telcel_2": True,
        }

    try:
        # 1) imss_asegurado por curp — DIRECTO pero CAP a 3s (es lookup lento).
        # b_imss_a tiene 57.7M filas sin índice en curp_clean; un lookup puntual
        # tarda 5-30s. Para no penalizar cada apertura de sujeto, devolvemos
        # sólo el total + las primeras 2 filas (las más rápidas de proyectar).
        try:
            t_a = time.time()
            out["imss_asegurado"]["total"] = con.execute(
                "SELECT COUNT(*) FROM api.imss_asegurado_full WHERE curp = ?", [curp]
            ).fetchone()[0]
            if time.time() - t_a > 3.0:
                out["imss_asegurado"]["error"] = "count_timeout (>3s)"
            else:
                rows = con.execute("""
                    SELECT curp, nss, nss_raw, curp_raw, registro_patron, nombre_patron,
                           empresa_nombre, empresa_domicilio, empresa_ciudad_estado,
                           empresa_cp_raw, empresa_cp, empresa_giro, sueldo,
                           curp_len, curp_kind
                    FROM api.imss_asegurado_full
                    WHERE curp = ? LIMIT ?
                """, [curp, min(cap, 2)]).fetchall()
                out["imss_asegurado"]["rows"] = [
                    dict(zip(out["imss_asegurado"]["cols"], r)) for r in rows
                ]
                out["imss_asegurado"]["count"] = len(rows)
        except duckdb.Error as e:
            out["imss_asegurado"]["error"] = str(e)[:200]

        # 2) imss_salud por curp — directo
        try:
            out["imss_salud"]["total"] = con.execute(
                "SELECT COUNT(*) FROM api.imss_salud_full WHERE curp = ?", [curp]
            ).fetchone()[0]
            rows = con.execute(
                "SELECT * FROM api.imss_salud_full WHERE curp = ? LIMIT ?", [curp, cap]
            ).fetchall()
            out["imss_salud"]["rows"] = [
                dict(zip(out["imss_salud"]["cols"], r)) for r in rows
            ]
            out["imss_salud"]["count"] = len(rows)
        except duckdb.Error as e:
            out["imss_salud"]["error"] = str(e)[:200]

        # 3) xwalk curp→rfc (de imss_s) + curp→rfc (de imss_a si hay NSS)
        try:
            rfcs = [r[0] for r in con.execute("""
                SELECT DISTINCT rfc_clean FROM b_imss_s.main.imss_personas
                WHERE curp_clean = ? AND rfc_clean IS NOT NULL
                  AND rfc_kind IN ('PF13','PM12','PF10','PM10')
            """, [curp]).fetchall()]
        except duckdb.Error as e:
            rfcs = []
            out["xwalk"]["error"] = f"xwalk imss_s: {str(e)[:120]}"

        # Si nos pasan un RFC explícito (de CheckID o local), sumarlo.
        if rfc and rfc not in rfcs:
            rfcs.append(rfc)

        # Si nos pasan NSS, buscar RFCs adicionales por NSS en imss_a.
        # Útil cuando el sujeto no aparece en imss_s pero sí en imss_a.
        nss_rfcs = []
        if nss:
            try:
                nss_rfcs = [r[0] for r in con.execute("""
                    SELECT DISTINCT registro_patron FROM b_imss_a.main.imss_2025
                    WHERE nss_clean = ? AND registro_patron IS NOT NULL
                      AND curp_kind='PF18'
                    LIMIT 10
                """, [nss]).fetchall()]
            except duckdb.Error:
                pass

        out["xwalk"]["rfcs"] = rfcs
        out["xwalk"]["nss_rfcs"] = nss_rfcs

        # 4) Bases RFC-keyed con WHERE rfc IN (...)
        if rfcs:
            ph = ",".join(["?"] * len(rfcs))

            # att_persona_full (18 cols)
            try:
                out["att"]["total"] = con.execute(
                    f"SELECT COUNT(*) FROM api.att_persona_full WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                if out["att"]["total"]:
                    rows = con.execute(f"SELECT * FROM api.att_persona_full WHERE rfc IN ({ph}) LIMIT ?",
                                       rfcs + [cap]).fetchall()
                    cols = [d[0] for d in con.execute("SELECT * FROM api.att_persona_full LIMIT 0").description]
                    out["att"]["cols"] = cols
                    out["att"]["rows"] = [dict(zip(cols, r)) for r in rows]
                    out["att"]["count"] = len(rows)
            except duckdb.Error as e:
                out["att"]["error"] = str(e)[:200]

            # empleadores
            try:
                out["empleadores"]["total"] = con.execute(
                    f"SELECT COUNT(*) FROM api.empleadores WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                if out["empleadores"]["total"]:
                    rows = con.execute(f"""
                        SELECT rfc, razon_social, nombre_comercial, num_empleados,
                               dom_calle, dom_ext, dom_int, dom_colonia, dom_municipio,
                               dom_entidad, dom_cp, rfc_kind
                        FROM api.empleadores WHERE rfc IN ({ph}) LIMIT ?
                    """, rfcs + [cap]).fetchall()
                    cols = ["rfc","razon_social","nombre_comercial","num_empleados",
                            "dom_calle","dom_ext","dom_int","dom_colonia","dom_municipio",
                            "dom_entidad","dom_cp","rfc_kind"]
                    out["empleadores"]["cols"] = cols
                    out["empleadores"]["rows"] = [dict(zip(cols, r)) for r in rows]
                    out["empleadores"]["count"] = len(rows)
            except duckdb.Error as e:
                out["empleadores"]["error"] = str(e)[:200]

            # repuve
            try:
                out["repuve"]["total"] = con.execute(
                    f"SELECT COUNT(*) FROM api.repuve_de_persona WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                if out["repuve"]["total"]:
                    rows = con.execute(f"""
                        SELECT rfc, placa, no_serie, marca, modelo, color, uso,
                               propietario, direccion_propietario, telefono_propietario, rfc_kind
                        FROM api.repuve_de_persona WHERE rfc IN ({ph}) LIMIT ?
                    """, rfcs + [cap]).fetchall()
                    cols = ["rfc","placa","no_serie","marca","modelo","color","uso",
                            "propietario","direccion_propietario","telefono_propietario","rfc_kind"]
                    out["repuve"]["cols"] = cols
                    out["repuve"]["rows"] = [dict(zip(cols, r)) for r in rows]
                    out["repuve"]["count"] = len(rows)
            except duckdb.Error as e:
                out["repuve"]["error"] = str(e)[:200]

            # telcel_lineas_full (las 48 cols, capadas)
            try:
                out["telcel"]["total"] = con.execute(
                    f"SELECT COUNT(*) FROM api.telcel_lineas_full WHERE rfc IN ({ph})", rfcs
                ).fetchone()[0]
                if out["telcel"]["total"]:
                    rows = con.execute(f"""
                        SELECT cuenta, telefono, plan_actual, marca, modelo,
                               estado_linea, titular_nombre1, titular_nombre2,
                               titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                               fecha_activacion, fecha_cancelacion,
                               esn, imei, iccid, archivo_origen, rfc_kind
                        FROM api.telcel_lineas_full
                        WHERE rfc IN ({ph})
                        ORDER BY fecha_activacion DESC NULLS LAST, cuenta
                        LIMIT ?
                    """, rfcs + [cap]).fetchall()
                    cols = ["cuenta","telefono","plan_actual","marca","modelo",
                            "estado_linea","titular_nombre1","titular_nombre2",
                            "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                            "fecha_activacion","fecha_cancelacion",
                            "esn","imei","iccid","archivo_origen","rfc_kind"]
                    out["telcel"]["cols"] = cols
                    out["telcel"]["rows"] = [dict(zip(cols, r)) for r in rows]
                    out["telcel"]["count"] = len(rows)
            except duckdb.Error as e:
                out["telcel"]["error"] = str(e)[:200]

            # 2026-08-22: telcel_2 — solo si telcel v1 no devolvió nada
            # (evita duplicar resultados cuando el RFC existe en ambas).
            # 44.6M filas adicionales con mejor cobertura de líneas
            # (telcel 46M.db). Mismas cols que telcel.
            if attached.get("b_telcel_2") and not out["telcel"]["total"]:
                try:
                    out["telcel_2"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.telcel_2_lineas_full WHERE rfc IN ({ph})", rfcs
                    ).fetchone()[0]
                    if out["telcel_2"]["total"]:
                        rows = con.execute(f"""
                            SELECT cuenta, telefono, plan_actual, marca, modelo,
                                   estado_linea, titular_nombre1, titular_nombre2,
                                   titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                                   fecha_activacion,
                                   esn, imei, iccid, archivo_origen, rfc_kind
                            FROM api.telcel_2_lineas_full
                            WHERE rfc IN ({ph})
                            LIMIT ?
                        """, rfcs + [cap]).fetchall()
                        cols = ["cuenta","telefono","plan_actual","marca","modelo",
                                "estado_linea","titular_nombre1","titular_nombre2",
                                "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                                "fecha_activacion",
                                "esn","imei","iccid","archivo_origen","rfc_kind"]
                        out["telcel_2"]["cols"] = cols
                        out["telcel_2"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["telcel_2"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["telcel_2"]["error"] = str(e)[:200]

            # 2026-08-22: bancarias_nuevas — lookup por RFC en las 15 bases
            # nuevas (bancarias + telcel adicionales) via view consolidada
            # api.bancarias_todas. Siempre se consulta (no es fallback,
            # es información complementaria: cuentas bancarias no están
            # en ninguna otra base).
            if rfcs:
                try:
                    _has_banc = con.execute("""
                        SELECT COUNT(*) FROM duckdb_views()
                        WHERE schema_name='api' AND view_name='bancarias_todas'
                    """).fetchone()[0] > 0
                    if _has_banc:
                        out["bancarias_nuevas"]["total"] = con.execute(
                            f"SELECT COUNT(*) FROM api.bancarias_todas WHERE rfc IN ({ph})", rfcs
                        ).fetchone()[0]
                        if out["bancarias_nuevas"]["total"]:
                            rows = con.execute(f"""
                                SELECT rfc, cuenta, telefono, marca, modelo, asesor,
                                       titular_nombre1, titular_nombre2, rfc_original,
                                       titular_domicilio, titular_colonia, titular_ciudad,
                                       titular_estado, titular_cp, imei, iccid, archivo_origen
                                FROM api.bancarias_todas
                                WHERE rfc IN ({ph})
                                LIMIT ?
                            """, rfcs + [cap]).fetchall()
                            cols = ["rfc","cuenta","telefono","marca","modelo","asesor",
                                    "titular_nombre1","titular_nombre2","rfc_original",
                                    "titular_domicilio","titular_colonia","titular_ciudad",
                                    "titular_estado","titular_cp","imei","iccid","archivo_origen"]
                            out["bancarias_nuevas"]["cols"] = cols
                            out["bancarias_nuevas"]["rows"] = [dict(zip(cols, r)) for r in rows]
                            out["bancarias_nuevas"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["bancarias_nuevas"]["error"] = str(e)[:200]

        # 2026-08-22 (ronda 3): lookup por CURP en bancarias_todas
        # (docentes, covid23, clavijero tienen CURP pero no siempre RFC).
        # Fuera del bloque `if rfcs:` porque debe correr aunque no haya
        # RFCs (ej. sujeto sin RFC, solo con CURP).
        if curp and not out["bancarias_nuevas"]["total"]:
            try:
                _has_banc_c = con.execute("""
                    SELECT COUNT(*) FROM duckdb_views()
                    WHERE schema_name='api' AND view_name='bancarias_todas'
                """).fetchone()[0] > 0
                if _has_banc_c:
                    _curp_up = curp.strip().upper()
                    out["bancarias_nuevas"]["total"] = con.execute(
                        "SELECT COUNT(*) FROM api.bancarias_todas WHERE curp = ?", [_curp_up]
                    ).fetchone()[0]
                    if out["bancarias_nuevas"]["total"]:
                        rows = con.execute("""
                            SELECT rfc, cuenta, telefono, marca, modelo, asesor,
                                   titular_nombre1, titular_nombre2, rfc_original,
                                   titular_domicilio, titular_colonia, titular_ciudad,
                                   titular_estado, titular_cp, imei, iccid, archivo_origen
                            FROM api.bancarias_todas
                            WHERE curp = ?
                            LIMIT ?
                        """, [_curp_up, cap]).fetchall()
                        cols = ["rfc","cuenta","telefono","marca","modelo","asesor",
                                "titular_nombre1","titular_nombre2","rfc_original",
                                "titular_domicilio","titular_colonia","titular_ciudad",
                                "titular_estado","titular_cp","imei","iccid","archivo_origen"]
                        out["bancarias_nuevas"]["cols"] = cols
                        out["bancarias_nuevas"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["bancarias_nuevas"]["count"] = len(rows)
            except duckdb.Error as e:
                out["bancarias_nuevas"]["error"] = f"curp_lookup: {str(e)[:150]}"

        # Si tenemos RFCs del NSS pero NO del CURP-xwalk, intentar también.
        if not rfcs and nss_rfcs:
            ph2 = ",".join(["?"] * len(nss_rfcs))
            # mini lookup solo en telcel y att (los más probables)
            for base_alias, view, in out:
                pass

        # ===== 5) Fallback por nombre+fecnac (2026-08-06) =====
        # Si tras los lookups por curp/rfc/nss seguimos sin RFCs, intentar
        # matchear por nombre completo (paterno + materno + nombres) y, si
        # se provee, fecha de nacimiento. Solo se intenta cuando tenemos
        # al menos paterno+materno (sin eso el match sería ambiguo).
        nombre_rfcs = []
        _paterno = (paterno or "").strip().upper()
        _materno = (materno or "").strip().upper()
        _nombre  = (nombre or "").strip().upper()
        _fecnac  = (fecnac or "").strip()  # YYYY-MM-DD o YYYYMMDD

        if not rfcs and _paterno and _materno:
            # Cada lookup corre con un cap de 5s. Si se pasa del cap, aborta
            # y reporta el error específico, sin afectar al resto.
            # En att, telcel, imss_a, repuve, imss_s, emp se intenta match
            # por paterno + materno; el nombre se usa como filtro secundario
            # (LIKE %x% en nombre1 o nombres) cuando está disponible.
            # fecnac sólo aplica a imss_s (única base con fecha_de_nacimiento).

            def _nombre_lookup(label, sql, params, out_attr):
                """Ejecuta un lookup por nombre con cap de 5s y vuelca los rows al out[base].

                La SQL debe empezar con 'SELECT <cols> FROM ...'; este helper
                la envuelve automáticamente en un SELECT COUNT(*) para el
                conteo total y le agrega LIMIT ? para los rows.
                """
                t0 = time.time()
                try:
                    # Total: contar todo lo que matchea (sin LIMIT)
                    n_row = con.execute(
                        f"SELECT COUNT(*) FROM ({sql})", params
                    ).fetchone()
                    n = int(n_row[0]) if n_row and n_row[0] is not None else 0
                    if time.time() - t0 > 5.0:
                        out[out_attr]["error"] = "nombre_lookup_timeout (>5s)"
                        return 0
                    if n == 0:
                        return 0
                    # Rows: agregar LIMIT
                    rows = con.execute(f"{sql} LIMIT ?", params + [cap]).fetchall()
                    if time.time() - t0 > 5.0:
                        out[out_attr]["error"] = "nombre_lookup_timeout (>5s)"
                        return n
                    cols = [d[0] for d in con.description]
                    out[out_attr]["cols"] = cols
                    out[out_attr]["rows"] = [dict(zip(cols, r)) for r in rows]
                    out[out_attr]["count"] = len(rows)
                    out[out_attr]["total"] = n
                    return n
                except duckdb.Error as e:
                    out[out_attr]["error"] = f"nombre_lookup_err: {str(e)[:120]}"
                    return 0
                except Exception as e:
                    out[out_attr]["error"] = f"nombre_lookup_exc: {str(e)[:120]}"
                    return 0

            # 2026-08-22 (ronda 3): hospital_angeles — solo tiene
            # nombre1(nombres)+nombre2(apellidos), sin RFC/CURP.
            # Match por nombre (paterno+materno+nombre) contra
            # api.hospital_angeles_personas_full (si existe).
            if attached.get("b_hospital_ang"):
                sql = """
                    SELECT h.* FROM api.hospital_angeles_personas_full h
                    WHERE UPPER(TRIM(COALESCE(h.titular_nombre2,''))) LIKE '%' || ? || '%'
                      AND UPPER(TRIM(COALESCE(h.titular_nombre2,''))) LIKE '%' || ? || '%'
                      AND (? = '' OR UPPER(TRIM(COALESCE(h.titular_nombre1,''))) LIKE '%' || ? || '%')
                """
                params_h = [_paterno, _materno, _nombre, _nombre]
                _nombre_lookup("hospital_angeles", sql, params_h, "bancarias_nuevas")

            # att: paterno + materno; nombre LIKE %x% sobre nombres o nombre
            if attached.get("b_att") and not out["att"]["total"]:
                sql = """
                    SELECT a.* FROM b_att.main.att a
                    WHERE UPPER(TRIM(COALESCE(a.pat,''))) = ?
                      AND UPPER(TRIM(COALESCE(a.may,''))) = ?
                      AND (? = '' OR UPPER(COALESCE(a.nombres,a.nombre,'')) LIKE '%' || ? || '%')
                      AND a.rfc_kind IN ('PF13','PF10','PM12','PM10')
                """
                _nombre_lookup("att", sql, [_paterno, _materno, _nombre, _nombre], "att")

            # telcel: nombre2 suele traer "PATERNO MATERNO"; nombre1 es el/los nombres
            if attached.get("b_telcel") and not out["telcel"]["total"]:
                sql = """
                    SELECT t.* FROM b_telcel.main.telcel t
                    WHERE UPPER(TRIM(COALESCE(t.nombre2,''))) LIKE '%' || ? || '%'
                      AND UPPER(TRIM(COALESCE(t.nombre2,''))) LIKE '%' || ? || '%'
                      AND (? = '' OR UPPER(TRIM(COALESCE(t.nombre1,''))) LIKE '%' || ? || '%')
                      AND t.rfc_kind IN ('PF13','PM12','PF10','PM10')
                """
                _nombre_lookup("telcel", sql, [_paterno, _materno, _nombre, _nombre], "telcel")

            # 2026-08-22: telcel_2 — base adicional (44.6M filas). Mismo
            # patrón que telcel v1 pero consulta b_telcel_2. Solo si v1
            # no devolvió nada y telcel_2 no se pobló ya.
            if attached.get("b_telcel_2") and not out["telcel"]["total"] and not out["telcel_2"]["total"]:
                sql = """
                    SELECT t.* FROM b_telcel_2.telcel_46m_proc t
                    WHERE UPPER(TRIM(COALESCE(t.nombre2,''))) LIKE '%' || ? || '%'
                      AND UPPER(TRIM(COALESCE(t.nombre2,''))) LIKE '%' || ? || '%'
                      AND (? = '' OR UPPER(TRIM(COALESCE(t.nombre1,''))) LIKE '%' || ? || '%')
                """
                _nombre_lookup("telcel_2", sql, [_paterno, _materno, _nombre, _nombre], "telcel_2")

            # repuve: nom_prop_fix viene con la forma "APELLIDO1 APELLIDO2 NOMBRES"
            if attached.get("b_repuve") and not out["repuve"]["total"]:
                sql = """
                    SELECT r.* FROM b_repuve.main.repuve r
                    WHERE UPPER(COALESCE(r.nom_prop_fix,'')) LIKE '%' || ? || '%'
                      AND UPPER(COALESCE(r.nom_prop_fix,'')) LIKE '%' || ? || '%'
                      AND r.rfc_kind IN ('PF13','PM12','PF10','PM10')
                """
                _nombre_lookup("repuve", sql, [_paterno, _materno], "repuve")

            # imss_a: nombre trae "PATERNO MATERNO NOMBRES" (formato del IMSS)
            if attached.get("b_imss_a") and not out["imss_asegurado"]["total"]:
                sql = """
                    SELECT i.* FROM b_imss_a.main.imss_2025 i
                    WHERE UPPER(COALESCE(i.nombre,'')) LIKE '%' || ? || '%'
                      AND UPPER(COALESCE(i.nombre,'')) LIKE '%' || ? || '%'
                      AND (? = '' OR UPPER(COALESCE(i.nombre,'')) LIKE '%' || ? || '%')
                      AND i.curp_kind = 'PF18'
                """
                _nombre_lookup("imss_a", sql, [_paterno, _materno, _nombre, _nombre], "imss_asegurado")

            # imss_s: tiene apellido_paterno / apellido_materno / nombre
            # separados, y fecha_de_nacimiento (DATE) — match más preciso.
            # 2026-08-06: fecha_de_nacimiento es DATE, así que casteamos a VARCHAR
            # con strftime para poder compararla con el string que recibimos.
            if attached.get("b_imss_s") and not out["imss_salud"]["total"]:
                if _fecnac:
                    _fecnac_norm = _fecnac.replace("-", "").replace("/", "")
                    # _fecnac_norm puede ser YYYYMMDD o YYYY-MM-DD
                    if len(_fecnac_norm) == 8:
                        _fecnac_dash = f"{_fecnac_norm[:4]}-{_fecnac_norm[4:6]}-{_fecnac_norm[6:8]}"
                    else:
                        _fecnac_dash = _fecnac_norm
                    sql = """
                        SELECT s.* FROM b_imss_s.main.imss_personas s
                        WHERE UPPER(TRIM(COALESCE(s.apellido_paterno,''))) = ?
                          AND UPPER(TRIM(COALESCE(s.apellido_materno,''))) = ?
                          AND (? = '' OR UPPER(TRIM(COALESCE(s.nombre,''))) LIKE '%' || ? || '%')
                          AND CAST(s.fecha_de_nacimiento AS VARCHAR) = ?
                          AND s.curp_kind = 'PF18'
                    """
                    _nombre_lookup("imss_s", sql, [_paterno, _materno, _nombre, _nombre, _fecnac_dash], "imss_salud")
                else:
                    sql = """
                        SELECT s.* FROM b_imss_s.main.imss_personas s
                        WHERE UPPER(TRIM(COALESCE(s.apellido_paterno,''))) = ?
                          AND UPPER(TRIM(COALESCE(s.apellido_materno,''))) = ?
                          AND (? = '' OR UPPER(TRIM(COALESCE(s.nombre,''))) LIKE '%' || ? || '%')
                          AND s.curp_kind = 'PF18'
                    """
                    _nombre_lookup("imss_s", sql, [_paterno, _materno, _nombre, _nombre], "imss_salud")

            # emp: nombreCompleto y razonSocial (PF10/13 contacto, PM12 empresa)
            if attached.get("b_emp") and not out["empleadores"]["total"]:
                sql = """
                    SELECT e.* FROM b_emp.main.empleadores e
                    WHERE (
                        (e.rfc_kind='PM12' AND UPPER(COALESCE(e."razonSocial",'')) LIKE '%' || ? || '%')
                        OR (e.rfc_kind IN ('PF13','PF10') AND UPPER(COALESCE(e."nombreCompleto",'')) LIKE '%' || ? || '%')
                    )
                      AND UPPER(COALESCE(e."primerApellido",'')) = ?
                      AND UPPER(COALESCE(e."segundoApellido",'')) = ?
                """
                _nombre_lookup("emp", sql, [_nombre, _nombre, _paterno, _materno], "empleadores")

            # Si obtuvimos RFCs vía nombre, agregarlos a rfcs y re-popular las bases
            # que no se consultaron por nombre. Esto es importante porque la base
            # ya está poblada por nombre, pero queremos que las BASES que se
            # consultaron con esos RFCs también queden en el resultado (caso típico:
            # encontré la persona en imss_s por nombre, ahora traigo su telcel/att).
            for base_key, view_lookup in [
                ("att", "api.att_persona_full"),
                ("telcel", "api.telcel_lineas_full"),
                ("repuve", "api.repuve_de_persona"),
                ("empleadores", "api.empleadores"),
            ]:
                # Solo aplicar si no se pobló ya por nombre
                if out[base_key]["total"] == 0 and base_key in ("telcel", "att", "repuve", "empleadores"):
                    pass  # ya intentado por nombre arriba

            # Extraer RFCs únicos de los rows que se hayan obtenido por nombre
            # y re-consultar las bases que matchean por RFC.
            for base_key, rfc_col in [("att", "rfc_clean"), ("telcel", "rfc_clean"),
                                       ("repuve", "rfc_clean"), ("imss_salud", "rfc_clean"),
                                       ("imss_asegurado", None), ("empleadores", "rfc_clean")]:
                rows = out[base_key].get("rows", [])
                for row in rows:
                    val = row.get(rfc_col) if rfc_col else None
                    if val and val not in nombre_rfcs:
                        nombre_rfcs.append(val)
            nombre_rfcs = list(dict.fromkeys(nombre_rfcs))[:50]  # dedup + cap

        out["xwalk"]["nombre_rfcs"] = nombre_rfcs

        # Si obtuvimos RFCs sólo por nombre, re-popular las bases que matchean
        # por RFC (att, telcel, repuve, empleadores) que no se hayan poblado ya
        # por nombre. Esto es lo que cierra el ciclo: encontré la persona en
        # imss_s por nombre, ahora traigo su telcel/att/repuve por RFC.
        if nombre_rfcs and (not rfcs):
            ph_n = ",".join(["?"] * len(nombre_rfcs))
            # telcel
            if not out["telcel"]["total"] and "b_telcel" in attached:
                try:
                    out["telcel"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.telcel_lineas_full WHERE rfc IN ({ph_n})", nombre_rfcs
                    ).fetchone()[0]
                    if out["telcel"]["total"]:
                        rows = con.execute(f"""
                            SELECT cuenta, telefono, plan_actual, marca, modelo,
                                   estado_linea, titular_nombre1, titular_nombre2,
                                   titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                                   fecha_activacion, fecha_cancelacion,
                                   esn, imei, iccid, archivo_origen, rfc_kind
                            FROM api.telcel_lineas_full
                            WHERE rfc IN ({ph_n})
                            ORDER BY fecha_activacion DESC NULLS LAST, cuenta
                            LIMIT ?
                        """, nombre_rfcs + [cap]).fetchall()
                        cols = ["cuenta","telefono","plan_actual","marca","modelo",
                                "estado_linea","titular_nombre1","titular_nombre2",
                                "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                                "fecha_activacion","fecha_cancelacion",
                                "esn","imei","iccid","archivo_origen","rfc_kind"]
                        out["telcel"]["cols"] = cols
                        out["telcel"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["telcel"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["telcel"]["error"] = f"post_nombre_rfc: {str(e)[:120]}"
            # 2026-08-22: telcel_2 — solo si telcel v1 no devolvió nada.
            # IMPORTANTE: el sujeto se buscó por nombre y se encontraron RFCs
            # en otras bases. Aquí cerramos el ciclo para telcel_2 también.
            if not out["telcel_2"]["total"] and "b_telcel_2" in attached and not out["telcel"]["total"]:
                try:
                    out["telcel_2"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.telcel_2_lineas_full WHERE rfc IN ({ph_n})", nombre_rfcs
                    ).fetchone()[0]
                    if out["telcel_2"]["total"]:
                        rows = con.execute(f"""
                            SELECT cuenta, telefono, plan_actual, marca, modelo,
                                   estado_linea, titular_nombre1, titular_nombre2,
                                   titular_domicilio, titular_ciudad, titular_estado, titular_cp,
                                   fecha_activacion,
                                   esn, imei, iccid, archivo_origen, rfc_kind
                            FROM api.telcel_2_lineas_full
                            WHERE rfc IN ({ph_n})
                            LIMIT ?
                        """, nombre_rfcs + [cap]).fetchall()
                        cols = ["cuenta","telefono","plan_actual","marca","modelo",
                                "estado_linea","titular_nombre1","titular_nombre2",
                                "titular_domicilio","titular_ciudad","titular_estado","titular_cp",
                                "fecha_activacion",
                                "esn","imei","iccid","archivo_origen","rfc_kind"]
                        out["telcel_2"]["cols"] = cols
                        out["telcel_2"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["telcel_2"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["telcel_2"]["error"] = f"post_nombre_rfc_v2: {str(e)[:120]}"
            # 2026-08-22: bancarias_nuevas post-nombre-rfc (mismo patrón)
            if not out["bancarias_nuevas"]["total"] and nombre_rfcs:
                try:
                    _has_banc2 = con.execute("""
                        SELECT COUNT(*) FROM duckdb_views()
                        WHERE schema_name='api' AND view_name='bancarias_todas'
                    """).fetchone()[0] > 0
                    if _has_banc2:
                        out["bancarias_nuevas"]["total"] = con.execute(
                            f"SELECT COUNT(*) FROM api.bancarias_todas WHERE rfc IN ({ph_n})", nombre_rfcs
                        ).fetchone()[0]
                        if out["bancarias_nuevas"]["total"]:
                            rows = con.execute(f"""
                                SELECT rfc, cuenta, telefono, marca, modelo, asesor,
                                       titular_nombre1, titular_nombre2, rfc_original,
                                       titular_domicilio, titular_colonia, titular_ciudad,
                                       titular_estado, titular_cp, imei, iccid, archivo_origen
                                FROM api.bancarias_todas
                                WHERE rfc IN ({ph_n})
                                LIMIT ?
                            """, nombre_rfcs + [cap]).fetchall()
                            cols = ["rfc","cuenta","telefono","marca","modelo","asesor",
                                    "titular_nombre1","titular_nombre2","rfc_original",
                                    "titular_domicilio","titular_colonia","titular_ciudad",
                                    "titular_estado","titular_cp","imei","iccid","archivo_origen"]
                            out["bancarias_nuevas"]["cols"] = cols
                            out["bancarias_nuevas"]["rows"] = [dict(zip(cols, r)) for r in rows]
                            out["bancarias_nuevas"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["bancarias_nuevas"]["error"] = f"post_nombre_rfc: {str(e)[:120]}"
            # att
            if not out["att"]["total"] and "b_att" in attached:
                try:
                    out["att"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.att_persona_full WHERE rfc IN ({ph_n})", nombre_rfcs
                    ).fetchone()[0]
                    if out["att"]["total"]:
                        rows = con.execute(f"SELECT * FROM api.att_persona_full WHERE rfc IN ({ph_n}) LIMIT ?",
                                           nombre_rfcs + [cap]).fetchall()
                        cols = [d[0] for d in con.execute("SELECT * FROM api.att_persona_full LIMIT 0").description]
                        out["att"]["cols"] = cols
                        out["att"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["att"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["att"]["error"] = f"post_nombre_rfc: {str(e)[:120]}"
            # repuve
            if not out["repuve"]["total"] and "b_repuve" in attached:
                try:
                    out["repuve"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.repuve_de_persona WHERE rfc IN ({ph_n})", nombre_rfcs
                    ).fetchone()[0]
                    if out["repuve"]["total"]:
                        rows = con.execute(f"""
                            SELECT rfc, placa, no_serie, marca, modelo, color, uso,
                                   propietario, direccion_propietario, telefono_propietario, rfc_kind
                            FROM api.repuve_de_persona WHERE rfc IN ({ph_n}) LIMIT ?
                        """, nombre_rfcs + [cap]).fetchall()
                        cols = ["rfc","placa","no_serie","marca","modelo","color","uso",
                                "propietario","direccion_propietario","telefono_propietario","rfc_kind"]
                        out["repuve"]["cols"] = cols
                        out["repuve"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["repuve"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["repuve"]["error"] = f"post_nombre_rfc: {str(e)[:120]}"
            # empleadores
            if not out["empleadores"]["total"] and "b_emp" in attached:
                try:
                    out["empleadores"]["total"] = con.execute(
                        f"SELECT COUNT(*) FROM api.empleadores WHERE rfc IN ({ph_n})", nombre_rfcs
                    ).fetchone()[0]
                    if out["empleadores"]["total"]:
                        rows = con.execute(f"""
                            SELECT rfc, razon_social, nombre_comercial, num_empleados,
                                   dom_calle, dom_ext, dom_int, dom_colonia, dom_municipio,
                                   dom_entidad, dom_cp, rfc_kind
                            FROM api.empleadores WHERE rfc IN ({ph_n}) LIMIT ?
                        """, nombre_rfcs + [cap]).fetchall()
                        cols = ["rfc","razon_social","nombre_comercial","num_empleados",
                                "dom_calle","dom_ext","dom_int","dom_colonia","dom_municipio",
                                "dom_entidad","dom_cp","rfc_kind"]
                        out["empleadores"]["cols"] = cols
                        out["empleadores"]["rows"] = [dict(zip(cols, r)) for r in rows]
                        out["empleadores"]["count"] = len(rows)
                except duckdb.Error as e:
                    out["empleadores"]["error"] = f"post_nombre_rfc: {str(e)[:120]}"
            # imss_a (no se consultó por nombre por el alto costo; aquí lo intentamos
            # por RFC si el sujeto fue encontrado en imss_s por nombre)
            if not out["imss_asegurado"]["total"] and "b_imss_s" in attached:
                # Reusar curps de imss_s.rows si hay
                curps = list({r.get("curp") for r in out["imss_salud"].get("rows", []) if r.get("curp")})
                if curps:
                    ph_c = ",".join(["?"] * len(curps))
                    try:
                        out["imss_asegurado"]["total"] = con.execute(
                            f"SELECT COUNT(*) FROM api.imss_asegurado_full WHERE curp IN ({ph_c})", curps
                        ).fetchone()[0]
                        if out["imss_asegurado"]["total"]:
                            rows = con.execute(f"""
                                SELECT curp, nss, nss_raw, curp_raw, registro_patron, nombre_patron,
                                       empresa_nombre, empresa_domicilio, empresa_ciudad_estado,
                                       empresa_cp_raw, empresa_cp, empresa_giro, sueldo,
                                       curp_len, curp_kind
                                FROM api.imss_asegurado_full
                                WHERE curp IN ({ph_c}) LIMIT ?
                            """, curps + [cap]).fetchall()
                            out["imss_asegurado"]["cols"] = [
                                "curp","nss","nss_raw","curp_raw","registro_patron","nombre_patron",
                                "empresa_nombre","empresa_domicilio","empresa_ciudad_estado",
                                "empresa_cp_raw","empresa_cp","empresa_giro","sueldo",
                                "curp_len","curp_kind"]
                            out["imss_asegurado"]["rows"] = [dict(zip(out["imss_asegurado"]["cols"], r)) for r in rows]
                            out["imss_asegurado"]["count"] = len(rows)
                    except duckdb.Error as e:
                        out["imss_asegurado"]["error"] = f"post_nombre_curp: {str(e)[:120]}"

        out["total_registros"] = (
            int(out["imss_asegurado"]["total"] or 0)
            + int(out["imss_salud"]["total"] or 0)
            + int(out["att"]["total"] or 0)
            + int(out["empleadores"]["total"] or 0)
            + int(out["repuve"]["total"] or 0)
            + int(out["telcel"]["total"] or 0)
            + int(out["telcel_2"]["total"] or 0)
            + int(out["bancarias_nuevas"]["total"] or 0)
        )
    except Exception as e:
        out["error"] = str(e)[:200]

    return out


def main():
    ap = argparse.ArgumentParser(description="Servidor API para padrón INE 2018")
    ap.add_argument("--db", default=str(ROOT.parent / "bases" / "padron_v1.duckdb"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--html", default=str(ROOT.parent / "frontend" / "buscar.html"))
    args = ap.parse_args()

    if not os.path.exists(args.db):
        print(f"ERROR: DB no existe: {args.db}", file=sys.stderr)
        sys.exit(1)

    print(f"[*] DB: {args.db}")
    Handler.db = DB(args.db)
    Handler.html_path = Path(args.html)
    Handler.db_path = args.db
    # Inicializar conexión in-memory con bases externas (idempotente)
    _init_extended_con()
    print(f"[*] DB: {args.db}")
    print(f"[*] Sirviendo en http://{args.host}:{args.port}")
    print(f"[*] Endpoints: /api/total /api/estados /api/curp/<curp> /api/search")
    print(f"[*]             /api/v1/persona/rfc/<rfc>  /api/v1/persona/rfc/<rfc>/todo")
    print(f"[*] Total padrón: {Handler.db.total():,}")

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Cerrando...")
        srv.shutdown()
    finally:
        try:
            srv.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
