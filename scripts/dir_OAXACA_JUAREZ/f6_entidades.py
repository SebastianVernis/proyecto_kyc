#!/usr/bin/env python3
"""
f6_entidades.py — Busca en el corpus las entidades del caso "El Blog del Capo"
  · llana Herrera / ILIANA HERRERA (admin y propietaria de la pagina)
  · patron HERRERA dentro de los CP del dossier (68043, 68050)
  · Uzeir Rustamoff / Rustamov (claim IPDefamation)
  · paginas homonimas "La Molienda"
NO cruza nada con el expediente HECN020726KU3 (caso distinto).
"""
import duckdb, os, json, re, time
BASES="/mnt/disco2/projects/kyc/proyecto_kyc/bases"
HERE=os.path.dirname(os.path.abspath(__file__))
LOG=os.path.join(HERE,"f6_entidades.log")
def log(*a):
    m=" ".join(str(x) for x in a); print(m,flush=True); open(LOG,"a").write(m+"\n")
if os.path.exists(LOG): os.remove(LOG)
t0=time.time()
R={"caso":"El Blog del Capo (independiente de HECN020726KU3)","hallazgos":{}}

# ---------- A. nombres dentro de los subconjuntos del dossier ----------
log("=== A. Nombres en los CP del dossier (68043 / 68050) ===")
con=duckdb.connect()
con.execute(f"create view n as select * from read_csv_auto('{HERE}/PERSONAS_OAXACA_JUAREZ_norm.csv', all_varchar=true, union_by_name=true)")
for cp in ("68043","68050"):
    tot=con.execute(f"select count(*) from n where cp='{cp}'").fetchone()[0]
    herr=con.execute(f"select count(*) from n where cp='{cp}' and upper(nombre) like '%HERRERA%'").fetchone()[0]
    llana=con.execute(f"select count(*) from n where cp='{cp}' and (upper(nombre) like '%ILIANA%' or upper(nombre) like '%LLANA%')").fetchone()[0]
    log(f"   CP {cp}: {tot:,} registros | con HERRERA={herr} | con ILIANA/LLANA={llana}")
    R["hallazgos"][f"cp_{cp}"]={"registros":tot,"herrera":herr,"iliana":llana}

# ---------- B. ILIANA HERRERA en el municipio y en el estado ----------
log("\n=== B. Búsqueda 'ILIANA HERRERA' ===")
NOMRE = r"(^|[^A-Z])ILIANA([^A-Z]|$)"
def sweep(archivo, tabla, expr, extra_where, etiqueta, curpcol=None):
    try:
        c=duckdb.connect(os.path.join(BASES,archivo), read_only=True)
        cols=[r[0] for r in c.execute(f'describe "{tabla}"').fetchall()]
        low={x.lower():x for x in cols}
        sql=(f'select count(*) from "{tabla}" where {extra_where} '
             f'and regexp_matches(upper(concat_ws(\' \',{expr})), \'{NOMRE}\') '
             f'and upper(concat_ws(\' \',{expr})) like \'%HERRERA%\'')
        n=c.execute(sql).fetchone()[0]
        log(f"   {etiqueta:42} {n:,}")
        c.close(); return n
    except Exception as e:
        log(f"   {etiqueta:42} ERROR {e}"); return None

n1 = sweep("padron.duckdb","padron","nombre,paterno,materno",
           "lpad(regexp_replace(cast(cp as varchar),'[^0-9]','','g'),5,'0') in ('68043','68050')",
           "padron (CP 68043+68050)")
n2 = sweep("padron.duckdb","padron","nombre,paterno,materno","1=1","padron (todo el pais)")
R["hallazgos"]["iliana_herrera"]={"padron_cp_dossier":n1,"padron_nacional":n2}

# detalle nacional si hay pocos
if n2 and n2>0:
    c=duckdb.connect(os.path.join(BASES,"padron.duckdb"), read_only=True)
    rows=c.execute("""select nombre,paterno,materno,fecnac,sexo,calle,ext,colonia,cp,nac,curp
                      from padron where regexp_matches(upper(nombre),'(^|[^A-Z])ILIANA([^A-Z]|$)')
                      and upper(concat_ws(' ',nombre,paterno,materno)) like '%HERRERA%'
                      order by cp limit 60""").fetchall()
    R["hallazgos"]["iliana_herrera_detalle"]=[dict(zip(
        ["nombre","paterno","materno","fecnac","sexo","calle","ext","colonia","cp","nac","curp"],r)) for r in rows]
    log(f"   -> detalle: {len(rows)} filas")
    c.close()

# ---------- C. mismo apellido en el corpus telco/banca/covid/cfe/att ----------
log("\n=== C. 'HERRERA' + ILIANA en otras fuentes ===")
otras=[("covid23_master.duckdb","covid_clinico","NOMBRE,APEPATER,APEMATER","1=1","covid clinico"),
       ("covid23_master.duckdb","personas","nombre1,nombre2","1=1","covid personas"),
       ("telcel_master_v2.duckdb","telcel_46m_proc","nombre1,nombre2","1=1","telcel 46m"),
       ("telcel_mexico_master.duckdb","personas","nombre1,nombre2","1=1","telcel mx"),
       ("telcel.duckdb","telcel","nombre1,nombre2","1=1","telcel v1"),
       ("banorte_master.duckdb","personas","nombre1,nombre2","1=1","banorte"),
       ("citibanamex_master.duckdb","personas","nombre1,nombre2","1=1","citibanamex"),
       ("hsbc_master.duckdb","personas","nombre1,nombre2","1=1","hsbc"),
       ("att.duckdb","att","nombres,pat,may","1=1","att"),
       ("cfe.duckdb","medidores","nombre","1=1","cfe titulares")]
res_c={}
for a,t,e,w,etiq in otras:
    res_c[etiq]=sweep(a,t,e,w,etiq)
R["hallazgos"]["iliana_herrera_otras_fuentes"]=res_c

# ---------- D. Rustamoff ----------
log("\n=== D. Uzeir Rustamoff / Rustamov ===")
def sweep_tok(archivo,tabla,expr,tok,etiq):
    try:
        c=duckdb.connect(os.path.join(BASES,archivo), read_only=True)
        n=c.execute(f'select count(*) from "{tabla}" where upper(concat_ws(\' \',{expr})) like \'%{tok}%\'').fetchone()[0]
        log(f"   {etiq:42} {tok:12} {n:,}"); c.close(); return n
    except Exception as e:
        log(f"   {etiq:42} ERROR {e}"); return None
R["hallazgos"]["rustamoff"]={
  "padron": sweep_tok("padron.duckdb","padron","nombre,paterno,materno","RUSTAM","padron"),
  "imss_seg": sweep_tok("imss_segmentacion.duckdb","imss_personas","apellido_paterno,apellido_materno,nombre","RUSTAM","imss segmentacion"),
  "covid": sweep_tok("covid23_master.duckdb","covid_clinico","NOMBRE,APEPATER,APEMATER","RUSTAM","covid clinico"),
}
# ---------- E. "La Molienda" ----------
log("\n=== E. 'MOLIENDA' como titular (CFE / patron) ===")
R["hallazgos"]["la_molienda"]={
  "cfe": sweep_tok("cfe.duckdb","medidores","nombre","MOLIENDA","cfe titulares"),
  "imss_patron": sweep_tok("imss_asegurados.duckdb","imss_2025","nombre_patron","MOLIENDA","imss patron"),
}
R["segundos"]=round(time.time()-t0,1)
json.dump(R, open(os.path.join(HERE,"f6_entidades.json"),"w"), ensure_ascii=False, indent=1)
log(f"\n[FIN] {time.time()-t0:.1f}s")
