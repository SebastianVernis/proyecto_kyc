#!/usr/bin/env python3
"""
f6c_huella.py — Huella de las candidatas ILIANA HERRERA en Oaxaca.
Arregla telcel (esquemas distintos), filtra CFE a Oaxaca, saca hogar y telefonos.
"""
import duckdb, os, json, time
BASES = "/mnt/disco2/projects/kyc/proyecto_kyc/bases"
HERE  = os.path.dirname(os.path.abspath(__file__))
LOG   = os.path.join(HERE, "f6c_huella.log")
def log(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); open(LOG, "a").write(m + "\n")
if os.path.exists(LOG): os.remove(LOG)
t0 = time.time()
R = {}

def run(archivo, sql, etiq):
    try:
        c = duckdb.connect(os.path.join(BASES, archivo), read_only=True)
        cur = c.execute(sql); cols = [d[0] for d in cur.description]; rows = cur.fetchall(); c.close()
        log(f"   {etiq:50} {len(rows):>6,}")
        return [dict(zip(cols, r)) for r in rows]
    except Exception as e:
        log(f"   {etiq:50} ERROR {str(e)[:90]}"); return []

def qs(names):
    return ", ".join('"' + n + '"' for n in names)

TELS   = ["9515579981", "9512273474", "9511447540", "9512051612"]
RFC10  = "HEFJ670314"
TEL_SQL = "(" + ",".join("'" + t + "'" for t in TELS) + ")"

# ---------- 1. telcel: esquemas reales ----------
log("=== 1. TELCEL (esquemas por base) ===")
TELBASES = [("telcel.duckdb", "telcel", "telcel v1"),
            ("telcel_master_v2.duckdb", "telcel_46m_proc", "telcel 46m"),
            ("telcel_mexico_master.duckdb", "personas", "telcel mx"),
            ("telcel1_master.duckdb", "personas", "telcel1")]
R["telcel"] = []
for a, t, etiq in TELBASES:
    c = duckdb.connect(os.path.join(BASES, a), read_only=True)
    cols = [r[0] for r in c.execute('describe "' + t + '"').fetchall()]; c.close()
    low = {x.lower(): x for x in cols}
    if "nombre1" not in low:
        log(f"   {etiq}: sin columna nombre1 -> se omite"); continue
    sel = [low[k] for k in ("nombre1","nombre2","rfc","curp","domicilio","numero","interior",
                            "colonia","ciudad","edo","cp","telefono","tel_contacto") if k in low]
    n1 = low["nombre1"]
    expr = ('upper(coalesce("' + n1 + '",\'\')||\' \'||coalesce("' + low["nombre2"] + '",\'\'))'
            if "nombre2" in low else 'upper("' + n1 + '")')
    conds = []
    if "cp" in low:
        conds.append('lpad(regexp_replace(cast("' + low["cp"] + '" as varchar),\'[^0-9]\',\'\',\'g\'),5,\'0\') like \'68%\'')
    if "rfc" in low:
        conds.append('upper("' + low["rfc"] + '") like \'' + RFC10 + '%\'')
    if not conds:
        log(f"   {etiq}: sin CP ni RFC -> se omite"); continue
    sql = ("select " + qs(sel) + " from \"" + t + "\" where " + expr + " like '%ILIANA%' and " + expr +
           " like '%HERRERA%' and (" + " or ".join(conds) + ")")
    filas = run(a, sql, etiq + " [ILIANA HERRERA en 68xxx o RFC " + RFC10 + "]")
    if filas: R["telcel"].append({"base": a, "filas": filas})

# ---------- 2. CFE en Oaxaca ----------
log("\n=== 2. CFE — titulares ILIANA+HERRERA en Oaxaca ===")
R["cfe_oaxaca"] = run("cfe.duckdb", """
 select nombre, direccion, colonia, cp, zona_nombre, numero_servicio, agencia_nombre
 from medidores
 where upper(nombre) like '%HERRERA%'
   and regexp_matches(upper(nombre), '(^|[^A-Z])ILIANA([^A-Z]|$)')
   and (upper(coalesce(zona_nombre,'') || ' ' || coalesce(agencia_nombre,'')) like '%OAXACA%'
        or lpad(regexp_replace(cast(cp as varchar),'[^0-9]','','g'),5,'0') like '68%')""",
 "CFE titulares ILIANA HERRERA en Oaxaca")

# ---------- 3. HOGAR de las candidatas ----------
log("\n=== 3. Hogar de las candidatas (padron) ===")
R["hogares"] = []
for nombre, consec in [("JANETH ILIANA", "26850472"), ("ILIANA IRAIS", "98662253"), ("ILIANA DE JESUS", "97937480")]:
    filas = run("padron.duckdb",
        "select nombre,paterno,materno,fecnac,sexo,calle,int,ext,colonia,cp,consec,curp "
        "from padron where consec='" + consec + "'",
        "hogar consec " + consec + " (" + nombre + ")")
    R["hogares"].append({"candidata": nombre, "consec": consec, "filas": filas})

# ---------- 4. Los telefonos de JANETH ILIANA en todo el corpus ----------
log("\n=== 4. Telefonos de JANETH ILIANA en el corpus ===")
R["telefonos"] = []
TELSRC = [("telcel.duckdb", None, "telcel v1"), ("telcel_master_v2.duckdb", None, "telcel 46m"),
          ("telcel_mexico_master.duckdb", "personas", "telcel mx"), ("telcel1_master.duckdb", "personas", "telcel1"),
          ("att.duckdb", "att", "att"), ("banorte_master.duckdb", "personas", "banorte"),
          ("citibanamex_master.duckdb", "personas", "citibanamex"), ("hsbc_master.duckdb", "personas", "hsbc"),
          ("bancomer_master.duckdb", "personas", "bancomer"), ("amex_master.duckdb", "personas", "amex")]
for a, t, etiq in TELSRC:
    try:
        c = duckdb.connect(os.path.join(BASES, a), read_only=True)
        tabs = [r[1] for r in c.execute("select schema_name,table_name from duckdb_tables()").fetchall() if r[0] == "main"]
        t_use = t if (t and t in tabs) else tabs[0]
        cols = [r[0] for r in c.execute('describe "' + t_use + '"').fetchall()]; c.close()
        low = {x.lower(): x for x in cols}
        telcols = [low[k] for k in ("telefono","tel1","celular","tel_contacto","contacto1","contacto2") if k in low]
        if not telcols:
            log(f"   {etiq:16} sin columnas de telefono"); continue
        ors = " or ".join(
            "regexp_replace(coalesce(cast(\"" + x + "\" as varchar),''),'[^0-9]','','g') in " + TEL_SQL
            for x in telcols)
        sel = [low[k] for k in ("nombre1","nombre2","nombres","pat","may","rfc","domicilio",
                                "colonia","ciudad","edo","cp") if k in low] or [telcols[0]]
        filas = run(a, "select " + qs(sel) + " from \"" + t_use + "\" where " + ors, etiq + " [telefonos]")
        if filas: R["telefonos"].append({"base": a, "filas": filas})
    except Exception as e:
        log(f"   {etiq:16} ERROR {str(e)[:70]}")

# ---------- 5. RFC en bancos ----------
log("\n=== 5. RFC " + RFC10 + " en bancos ===")
R["rfc_bancos"] = []
for a, etiq in [("banorte_master.duckdb","banorte"), ("citibanamex_master.duckdb","citibanamex"),
                ("hsbc_master.duckdb","hsbc"), ("bancomer_master.duckdb","bancomer"),
                ("amex_master.duckdb","amex"), ("santander_1_master.duckdb","santander1"),
                ("santander_3_master.duckdb","santander3")]:
    f = run(a, "select * from personas where upper(rfc) like '" + RFC10 + "%'", etiq + " [RFC]")
    if f: R["rfc_bancos"].append({"base": a, "filas": f})

R["segundos"] = round(time.time() - t0, 1)
json.dump(R, open(os.path.join(HERE, "f6c_huella.json"), "w"), ensure_ascii=False, indent=1, default=str)
log(f"\n[FIN] {time.time()-t0:.1f}s")
