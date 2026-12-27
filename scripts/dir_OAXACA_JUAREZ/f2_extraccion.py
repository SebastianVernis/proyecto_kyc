#!/usr/bin/env python3
"""
f2_extraccion.py
Extrae TODOS los registros de personas cuyo domicilio cae en el municipio
Oaxaca de Juárez (63 CPs, 296 colonias) — el area de la coordenada
17.0606, -96.7254.

Salida (en ./out/):
  <fuente>.csv                por cada base (columnas homologadas)
  PERSONAS_OAXACA_JUAREZ.csv  consolidado, deduplicado por CURP
  SIN_CURP_OAXACA_JUAREZ.csv  registros sin CURP (no deduplicables)
  f2_resumen.json             conteos y metadatos
"""
import duckdb, sqlite3, os, json, time

BASES = "/mnt/disco2/projects/kyc/proyecto_kyc/bases"
HERE  = os.path.dirname(os.path.abspath(__file__))
OUT   = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
LOG   = os.path.join(HERE, "f2_extraccion.log")

def log(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True)
    open(LOG, "a").write(m + "\n")

# ---------- CPs objetivo ----------
con = sqlite3.connect(f"file:{BASES}/geo.db?mode=ro", uri=True)
CPS = sorted({r[0] for r in con.execute("select distinct cp from cp where municipio like 'Oaxaca de Ju%'")})
SET = "(" + ",".join(f"'{c}'" for c in CPS) + ")"
CPEXPR = lambda col: f"lpad(regexp_replace(cast(\"{col}\" as varchar),'[^0-9]','','g'),5,'0') in {SET}"
log(f"[CP] {len(CPS)} CPs objetivo")

# ---------- especificacion de fuentes ----------
# (archivo, esquema, tabla, tipo, nombre_expr, curp, calle/numeros, colonia, cp, tel, rfc)
S = lambda f, s, t, kind, **kw: dict(archivo=f, esquema=s, tabla=t, kind=kind, **kw)

BANK = [("banorte_master.duckdb","banorte"),("citibanamex_master.duckdb","citibanamex"),
        ("hsbc_master.duckdb","hsbc"),("hsbc_2_master.duckdb","hsbc2"),
        ("bancomer_master.duckdb","bancomer"),("amex_master.duckdb","amex"),
        ("santander_1_master.duckdb","santander1"),("santander_2_master.duckdb","santander2"),
        ("santander_3_master.duckdb","santander3"),("santander_5_master.duckdb","santander5"),
        ("santander_6_master.duckdb","santander6"),("santander_7_master.duckdb","santander7")]

TELCO = [("telcel.duckdb","telcel"),("telcel_master_v2.duckdb","telcel46m"),
         ("telcel_mexico_master.duckdb","telcel_mx"),("telcel1_master.duckdb","telcel1")]

FUENTES = [
  S("padron.duckdb","main","padron","padron",
    nom=["nombre","paterno","materno"], curp="curp", calle="calle",
    nums=["ext","int"], col="colonia", cp="cp", tel=None, rfc=None),
  S("covid23_master.duckdb","main","covid_clinico","covid",
    nom=["NOMBRE","APEPATER","APEMATER"], curp="CURP", calle="DOMICILIO",
    nums=None, col=None, cp="CP", tel="TELEFONO", rfc=None, extra=["EDAD","SEXO","ENTIDAD","FECNACI"]),
  S("covid23_master.duckdb","main","personas","covid_personas",
    nom=["nombre1","nombre2"], curp="curp", calle="domicilio",
    nums=["numero","interior"], col="colonia", cp="cp", tel="telefono", rfc="rfc"),
]
for f, tag in TELCO:
    FUENTES.append(S(f,"main",None,"telco",  # tabla se resuelve automaticamente
        nom=["nombre1","nombre2"], curp="curp", calle="domicilio",
        nums=["numero","interior"], col="colonia", cp="cp", tel="telefono", rfc="rfc"))
for f, tag in BANK:
    FUENTES.append(S(f,"main","personas","banco",
        nom=["nombre1","nombre2"], curp="curp", calle="domicilio",
        nums=["numero","interior"], col="colonia", cp="cp", tel="telefono", rfc="rfc"))
FUENTES.append(S("att.duckdb","main","att","telco",
    nom=["nombres","pat","may"], curp=None, calle="direccion",
    nums=["exterior","interior"], col="colonia", cp=None, tel="celular", rfc="rfc",
    extra=["municipio","estado","estado_origen"]))
FUENTES.append(S("cfe.duckdb","main","medidores","cfe_titular",
    nom=["nombre"], curp=None, calle="direccion", nums=None,
    col="colonia", cp="cp", tel=None, rfc=None, extra=["zona_nombre","numero_servicio","agencia_nombre"]))

def pick(cols, cand):
    if not cand: return None
    low = {c.lower(): c for c in cols}
    for x in cand:
        if x.lower() in low: return low[x.lower()]
    return None

def run_source(spec):
    path = os.path.join(BASES, spec["archivo"])
    con = duckdb.connect(path, read_only=True)
    tabs = con.execute("select schema_name, table_name from duckdb_tables()").fetchall()
    if spec["tabla"]:
        cand = [(s,t) for s,t in tabs if s==spec["esquema"] and t.lower()==spec["tabla"].lower()]
    else:  # telco: primera tabla que tenga 'curp'
        cand = []
        for s,t in tabs:
            if s!="main": continue
            try:
                cc=[r[0] for r in con.execute(f'describe "{s}"."{t}"').fetchall()]
            except Exception: continue
            if any(c.lower()=="curp" for c in cc) or any(c.lower()=="telefono" for c in cc):
                cand.append((s,t)); break
    if not cand:
        log(f"  !! {spec['archivo']}: tabla no encontrada {spec['tabla']}"); return None
    sch, tab = cand[0]
    q = f'"{sch}"."{tab}"'
    cols = [r[0] for r in con.execute(f"describe {q}").fetchall()]

    nomc  = [pick(cols,[c]) for c in spec["nom"]]
    nomc  = [c for c in nomc if c]
    curpc = pick(cols,[spec["curp"]] if spec["curp"] else [])
    calc  = pick(cols,[spec["calle"]] if spec["calle"] else [])
    nums  = [pick(cols,[c]) for c in (spec["nums"] or [])]
    nums  = [c for c in nums if c]
    colc  = pick(cols,[spec["col"]] if spec["col"] else [])
    cpc   = pick(cols,[spec["cp"]] if spec["cp"] else [])
    telc  = pick(cols,[spec["tel"]] if spec["tel"] else [])
    rfcc  = pick(cols,[spec["rfc"]] if spec["rfc"] else [])
    ext   = [pick(cols,[c]) for c in spec.get("extra",[])]
    ext   = [c for c in ext if c]

    if not cpc:
        log(f"  ?? {spec['archivo']}.{tab}: sin columna de CP -> se omite"); con.close(); return None

    sel = []
    sel.append("'" + spec["kind"] + "' as tipo_fuente")
    sel.append("'" + spec["archivo"].replace('.duckdb','') + "' as base")
    sel.append(f'"{curpc}" as curp' if curpc else "NULL as curp")
    sel.append(("concat_ws(' ', " + ", ".join(f'cast("{c}" as varchar)' for c in nomc) + ") as nombre_completo") if nomc else "NULL as nombre_completo")
    sel.append(f'"{calc}" as domicilio' if calc else "NULL as domicilio")
    if nums:
        sel.append("concat_ws(' ', " + ", ".join(f'cast("{c}" as varchar)' for c in nums) + ") as num_ext_int")
    else: sel.append("NULL as num_ext_int")
    sel.append(f'"{colc}" as colonia' if colc else "NULL as colonia")
    sel.append(f'cast("{cpc}" as varchar) as cp')
    sel.append(f'cast("{telc}" as varchar) as telefono' if telc else "NULL as telefono")
    sel.append(f'"{rfcc}" as rfc' if rfcc else "NULL as rfc")
    for c in ext: sel.append(f'cast("{c}" as varchar) as "extra_{c.lower().replace(".","_")}"')

    dest = os.path.join(OUT, f"{spec['archivo'].replace('.duckdb','')}__{tab}.csv")
    sql = (f"COPY (SELECT {', '.join(sel)} FROM {q} WHERE {CPEXPR(cpc)} ORDER BY 4) "
           f"TO '{dest}' (HEADER, DELIMITER ',')")
    t0=time.time()
    try:
        con.execute(sql)
        n = con.execute(f"select count(*) from {q} where {CPEXPR(cpc)}").fetchone()[0]
        log(f"  OK {spec['archivo']}.{tab}: {n:,} filas -> {os.path.basename(dest)}  ({time.time()-t0:.1f}s)")
    except Exception as e:
        log(f"  !! {spec['archivo']}.{tab}: {e}"); n=None
    con.close()
    return {"archivo":spec["archivo"],"tabla":tab,"tipo":spec["kind"],"filas":n,"csv":os.path.basename(dest)}

# ---------- ejecucion ----------
if os.path.exists(LOG): os.remove(LOG)
res={"coordenada":"17.0606,-96.7254","municipio":"Oaxaca de Juárez","cps":CPS,"fuentes":[]}
t0=time.time()
for spec in FUENTES:
    log(f"-- {spec['archivo']} [{spec['kind']}]")
    try:
        r=run_source(spec)
        if r: res["fuentes"].append(r)
    except Exception as e:
        log(f"  !! {spec['archivo']}: {e}")
res["segundos_extraccion"]=round(time.time()-t0,1)
json.dump(res, open(os.path.join(HERE,"f2_resumen.json"),"w"), ensure_ascii=False, indent=1)
log(f"[FIN extraccion] {time.time()-t0:.1f}s")
