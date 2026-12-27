#!/usr/bin/env python3
"""
f1_conteo_domicilio.py
Cuenta, en todo el corpus `bases/`, los registros cuya DIRECCIÓN cae en el
municipio Oaxaca de Juárez (Oaxaca) — el domicilio que corresponde a la
coordenada 17.0606, -96.7254.

- Catalogo de CPs: geo.db -> tabla `cp` (municipio = 'Oaxaca de Juárez').
- Por cada base DuckDB: enumera tablas con duckdb_tables(), detecta columnas
  de CP / ciudad / domicilio y cuenta coincidencias.
Salida: f1_conteo.json  (un registro por base+tabla con n y la columna usada)
"""
import duckdb, sqlite3, json, os, time, re, sys, unicodedata

BASES = "/mnt/disco2/projects/kyc/proyecto_kyc/bases"
OUT   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "f1_conteo.json")
LOG   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "f1_conteo.log")

def log(*a):
    m = " ".join(str(x) for x in a)
    print(m, flush=True)
    with open(LOG, "a") as f:
        f.write(m + "\n")

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).upper()

# ---------- 1. universo de CPs de Oaxaca de Juárez ----------
con = sqlite3.connect(f"file:{BASES}/geo.db?mode=ro", uri=True)
rows = con.execute("select distinct cp, colonia from cp where municipio like 'Oaxaca de Ju%'").fetchall()
CPS = sorted({r[0] for r in rows})
log(f"[CP] municipio 'Oaxaca de Juárez': {len(CPS)} CPs distintos, {len(rows)} pares CP-colonia")
log(f"[CP] rango: {CPS[0]} .. {CPS[-1]}")
log(f"[CP] lista: {','.join(CPS)}")

# ---------- 2. inventario de bases ----------
files = sorted(f for f in os.listdir(BASES) if f.endswith((".duckdb", ".db")))
files = [f for f in files if not os.path.islink(os.path.join(BASES, f))]
log(f"\n[INV] {len(files)} archivos duckdb/db (sin symlinks)")

CP_SET = "(" + ",".join(f"'{c}'" for c in CPS) + ")"

res = {"coordenada": "17.0606,-96.7254", "municipio": "Oaxaca de Juárez, Oaxaca",
       "cps": CPS, "bases": []}
t0 = time.time()

for f in files:
    path = os.path.join(BASES, f)
    entry = {"archivo": f, "tablas": [], "error": None}
    try:
        con = duckdb.connect(path, read_only=True)
        tabs = con.execute("select schema_name, table_name from duckdb_tables()").fetchall()
        if not tabs:
            log(f"\n== {f}: SIN TABLAS (duckdb_tables vacío)")
            con.close(); res["bases"].append(entry); continue
        log(f"\n== {f}: {len(tabs)} tabla(s)")
        for sch, tab in tabs:
            q = f'"{sch}"."{tab}"'
            try:
                cols = [r[0] for r in con.execute(f"describe {q}").fetchall()]
            except Exception as e:
                entry["tablas"].append({"esquema": sch, "tabla": tab, "error": f"describe: {e}"})
                continue
            low = {c.lower(): c for c in cols}
            cpcol = next((low[c] for c in low if c in
                          ("cp", "codigo_postal", "cp5", "codigo_postal_patron", "zip")), None)
            tinfo = {"esquema": sch, "tabla": tab, "cols": len(cols), "cp_col": cpcol}
            ts = time.time()
            try:
                n_tot = con.execute(f"select count(*) from {q}").fetchone()[0]
                tinfo["filas_totales"] = n_tot
            except Exception as e:
                tinfo["error_total"] = str(e); n_tot = None

            if cpcol:
                try:
                    sql = (f"select count(*) from {q} "
                           f"where lpad(regexp_replace(cast(\"{cpcol}\" as varchar),'[^0-9]','','g'),5,'0') in {CP_SET}")
                    n = con.execute(sql).fetchone()[0]
                    tinfo["n_domicilio"] = n
                    tinfo["via"] = f"cp:{cpcol}"
                    log(f"   {sch}.{tab}: total={n_tot:,}  domicilio={n:,}  (por {cpcol})  {time.time()-ts:.1f}s")
                except Exception as e:
                    tinfo["error_cp"] = str(e)
                    log(f"   {sch}.{tab}: ERROR cp -> {e}")
            else:
                # sin columna de CP: buscar en colonia/ciudad/edo/domicilio
                cand = [low[c] for c in low if any(k in c for k in
                        ("colonia", "ciudad", "municipio", "estado", "edo", "domicilio"))]
                if cand:
                    ors = " or ".join(f"upper(cast(\"{c}\" as varchar)) like '%OAXACA%'" for c in cand)
                    try:
                        n = con.execute(f"select count(*) from {q} where {ors}").fetchone()[0]
                        tinfo["n_domicilio"] = n
                        tinfo["via"] = "texto:" + ",".join(cand)
                        log(f"   {sch}.{tab}: total={n_tot:,}  'OAXACA'={n:,}  (cols {cand})  {time.time()-ts:.1f}s")
                    except Exception as e:
                        tinfo["error_txt"] = str(e)
                else:
                    log(f"   {sch}.{tab}: total={n_tot:,}  sin columnas de dirección")
                    tinfo["via"] = "sin_direccion"
            entry["tablas"].append(tinfo)
        con.close()
    except Exception as e:
        entry["error"] = str(e)
        log(f"!! {f}: {e}")
    res["bases"].append(entry)
    with open(OUT, "w") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)

res["segundos"] = round(time.time() - t0, 1)
with open(OUT, "w") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=1)
log(f"\n[FIN] {time.time()-t0:.1f}s -> {OUT}")
