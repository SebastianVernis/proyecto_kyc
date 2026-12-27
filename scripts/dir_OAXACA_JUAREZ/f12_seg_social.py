#!/usr/bin/env python3
"""
f12_seg_social.py — Seguridad social (IMSS + ISSSTE) del sujeto, con las herramientas del corpus.
Sujeto: JANETH ILIANA HERRERA FLORES · CURP HEFJ670314MOCRLN01 · RFC HEFJ670314
Salida: f12_seg_social.json
"""
import json, os, time
import duckdb

HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
BASES = "/mnt/disco2/projects/kyc/proyecto_kyc/bases"
CURP = "HEFJ670314MOCRLN01"
RFC = "HEFJ670314"
OUT = os.path.join(HERE, "f12_seg_social.json")
R = {"sujeto": {"curp": CURP, "rfc": RFC, "nombre": "JANETH ILIANA HERRERA FLORES"}, "bases": {}}

def con(path):
    return duckdb.connect(path, read_only=True)

def tablas(c, etiqueta):
    return c.execute("select schema_name, table_name from duckdb_tables()").fetchall()

def dump(archivo, etiqueta, sql, params=(), limit=400):
    t0 = time.time()
    path = os.path.join(BASES, archivo)
    try:
        c = con(path)
    except Exception as e:
        print(f"[{etiqueta}] no se pudo abrir: {str(e)[:90]}", flush=True)
        return {"archivo": archivo, "etiqueta": etiqueta, "error": str(e)[:200], "n": 0, "filas": []}
    try:
        cur = c.execute(sql, params)
        cols = [d[0] for d in cur.description]
        filas = [dict(zip(cols, r)) for r in cur.fetchall()][:limit]
    except Exception as e:
        print(f"[{etiqueta}] error SQL: {str(e)[:140]}", flush=True)
        return {"archivo": archivo, "etiqueta": etiqueta, "error": str(e)[:200], "n": 0, "filas": []}
    finally:
        c.close()
    for f in filas:
        for k, v in list(f.items()):
            if isinstance(v, (bytes, bytearray)):
                f[k] = f"<{len(v)} bytes>"
    seg = round(time.time() - t0, 1)
    print(f"[{etiqueta}] {len(filas)} fila(s) en {seg}s", flush=True)
    return {"archivo": archivo, "etiqueta": etiqueta, "n": len(filas), "filas": filas, "seg": seg}

# ---------- inventario ----------
for b in ("imss_segmentacion.duckdb", "imss_asegurados.duckdb", "issste.duckdb"):
    try:
        c = con(os.path.join(BASES, b))
        t = tablas(c, b)
        print(f"== {b}: tablas -> {t}", flush=True)
        R["bases"].setdefault(b, {})["tablas"] = [list(x) for x in t]
        c.close()
    except Exception as e:
        print(f"== {b}: {str(e)[:80]}", flush=True)

R["bases"].setdefault("imss_segmentacion.duckdb", {})["consultas"] = {}
for tb in ("imss_personas", "imss_personas_valid"):
    R["bases"]["imss_segmentacion.duckdb"]["consultas"][f"curp:{tb}"] = dump(
        "imss_segmentacion.duckdb", f"segm.curp.{tb}",
        f'select * from {tb} where upper(trim(curp)) = ?', (CURP,))
    R["bases"]["imss_segmentacion.duckdb"]["consultas"][f"rfc:{tb}"] = dump(
        "imss_segmentacion.duckdb", f"segm.rfc.{tb}",
        f"select * from {tb} where upper(trim(rfc)) like ?", (RFC + "%",))
    R["bases"]["imss_segmentacion.duckdb"]["consultas"][f"nombre:{tb}"] = dump(
        "imss_segmentacion.duckdb", f"segm.nombre.{tb}",
        f"""select * from {tb} where regexp_matches(upper(apellido_paterno), '(^|[^A-Z])HERRERA')
             and regexp_matches(upper(apellido_materno), '(^|[^A-Z])FLORES')
             and regexp_matches(upper(nombre), 'JANETH|ILIANA')""")

R["bases"].setdefault("imss_asegurados.duckdb", {})["consultas"] = {}
for tb in ("imss_2025", "imss_valid"):
    R["bases"]["imss_asegurados.duckdb"]["consultas"][f"curp:{tb}"] = dump(
        "imss_asegurados.duckdb", f"aseg.curp.{tb}",
        f'select * from {tb} where upper(trim(curp)) = ?', (CURP,))
    R["bases"]["imss_asegurados.duckdb"]["consultas"][f"nombre:{tb}"] = dump(
        "imss_asegurados.duckdb", f"aseg.nombre.{tb}",
        f"""select * from {tb} where upper(nombre) like '%HERRERA FLORES JANETH%'
             or (upper(nombre) like '%HERRERA%FLORES%' and upper(nombre) like '%JANETH%')""")

R["bases"].setdefault("issste.duckdb", {})["consultas"] = {}
R["bases"]["issste.duckdb"]["consultas"]["nombre"] = dump(
    "issste.duckdb", "issste.nombre",
    """select * from empleados where regexp_matches(upper(paterno), '(^|[^A-Z])HERRERA')
       and regexp_matches(upper(materno), '(^|[^A-Z])FLORES')""")

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
resumen = {}
for b, d in R["bases"].items():
    if "consultas" in d:
        resumen[b] = {k: v["n"] for k, v in d["consultas"].items()}
print("RESUMEN:", json.dumps(resumen, ensure_ascii=False, indent=1))
