#!/usr/bin/env python3
"""
f6b_entidades_oaxaca.py — Afina la busqueda de entidades del caso a OAXACA.
ILIANA HERRERA (admin de la pagina) y Uzeir Rustamoff, con domicilio/telefono.
"""
import duckdb, os, json, time
BASES="/mnt/disco2/projects/kyc/proyecto_kyc/bases"
HERE=os.path.dirname(os.path.abspath(__file__))
LOG=os.path.join(HERE,"f6b_oaxaca.log")
def log(*a):
    m=" ".join(str(x) for x in a); print(m,flush=True); open(LOG,"a").write(m+"\n")
if os.path.exists(LOG): os.remove(LOG)
t0=time.time()
R={}

def q(archivo, sql, etiqueta, limit=None):
    try:
        c=duckdb.connect(os.path.join(BASES,archivo), read_only=True)
        cur=c.execute(sql)
        cols=[d[0] for d in cur.description]
        rows=cur.fetchall()
        c.close()
        if limit: rows=rows[:limit]
        log(f"   {etiqueta:46} {len(rows):>6,} filas")
        return cols, rows
    except Exception as e:
        log(f"   {etiqueta:46} ERROR {e}"); return [], []

CURP = "'^[A-Z][A-Z][A-Z][A-Z][0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'"
ILIA = r"(^|[^A-Z])ILIANA([^A-Z]|$)"
HERR = "HERRERA"

# ---------- 1. PADRON: ILIANA HERRERA ----------
log("=== 1. PADRON — ILIANA HERRERA ===")
cols,rows = q("padron.duckdb", f"""
 select nombre,paterno,materno,fecnac,sexo,calle,int,ext,colonia,cp,nac,curp,consec
 from padron
 where regexp_matches(upper(nombre),'{ILIA}')
   and upper(concat_ws(' ',nombre,paterno,materno)) like '%{HERR}%'
   and (nac=20 or lpad(regexp_replace(cast(cp as varchar),'[^0-9]','','g'),5,'0') like '68%')
 order by cp""", "padron ILIANA HERRERA en Oaxaca")
R["padron_iliana_herrera_oaxaca"]={"cols":cols,"filas":[dict(zip(cols,r)) for r in rows]}

# ---------- 2. COVID ----------
log("\n=== 2. COVID — ILIANA HERRERA en Oaxaca ===")
cols,rows = q("covid23_master.duckdb", f"""
 select NOMBRE,APEPATER,APEMATER,CURP,SEXO,FECNACI,EDAD,ENTIDAD,DOMICILIO,CP,TELEFONO
 from covid_clinico
 where regexp_matches(upper(NOMBRE),'{ILIA}')
   and upper(concat_ws(' ',NOMBRE,APEPATER,APEMATER)) like '%{HERR}%'
   and (upper(ENTIDAD) like '%OAXACA%' or lpad(regexp_replace(cast(CP as varchar),'[^0-9]','','g'),5,'0') like '68%')""",
 "covid ILIANA HERRERA Oaxaca")
R["covid_iliana_herrera_oaxaca"]={"cols":cols,"filas":[dict(zip(cols,r)) for r in rows]}

# ---------- 3. TELCO + BANCA ----------
log("\n=== 3. TELCO / BANCA — ILIANA HERRERA con domicilio en 68xxx ===")
TEL=[("telcel.duckdb","telcel","telcel v1"),("telcel_master_v2.duckdb","telcel_46m_proc","telcel 46m"),
     ("telcel_mexico_master.duckdb","personas","telcel mx"),("telcel1_master.duckdb","personas","telcel1"),
     ("banorte_master.duckdb","personas","banorte"),("citibanamex_master.duckdb","personas","citibanamex"),
     ("hsbc_master.duckdb","personas","hsbc"),("bancomer_master.duckdb","personas","bancomer"),
     ("amex_master.duckdb","personas","amex")]
R["telco_banca"]=[]
for a,t,etiq in TEL:
    for scope,where in (("68xxx","lpad(regexp_replace(cast(cp as varchar),'[^0-9]','','g'),5,'0') like '68%'"),
                         ("Oaxaca-edo","upper(coalesce(ciudad,'')||' '||coalesce(edo,'')) like '%OAXACA%'")):
        cols,rows = q(a, f"""
          select nombre1,nombre2,rfc,curp,domicilio,numero,interior,colonia,ciudad,edo,cp,telefono,tel_contacto
          from "{t}"
          where regexp_matches(upper(nombre1||' '||coalesce(nombre2,'')),'{ILIA}')
            and upper(nombre1||' '||coalesce(nombre2,'')) like '%{HERR}%'
            and {where}""", f"{etiq} [{scope}]")
        if rows: R["telco_banca"].append({"base":a,"tabla":t,"scope":scope,"cols":cols,
                                         "filas":[dict(zip(cols,r)) for r in rows]})

# ---------- 4. CFE (titular) ----------
log("\n=== 4. CFE — titular HERRERA ... ILIANA ===")
cols,rows = q("cfe.duckdb", f"""
 select nombre,direccion,colonia,cp,zona_nombre,numero_servicio,agencia_nombre
 from medidores
 where upper(nombre) like '%{HERR}%' and regexp_matches(upper(nombre),'{ILIA}')""",
 "cfe titular HERRERA+ILIANA")
R["cfe_titular"]={"cols":cols,"filas":[dict(zip(cols,r)) for r in rows]}

# ---------- 5. ATT ----------
log("\n=== 5. ATT — ILIANA HERRERA ===")
cols,rows = q("att.duckdb", f"""
 select nombres,pat,may,rfc,tel1,celular,direccion,exterior,interior,colonia,municipio,estado
 from att
 where regexp_matches(upper(nombres||' '||coalesce(pat,'')||' '||coalesce(may,'')),'{ILIA}')
   and upper(nombres||' '||coalesce(pat,'')||' '||coalesce(may,'')) like '%{HERR}%'""",
 "att ILIANA HERRERA (nacional)")
R["att"]={"cols":cols,"filas":[dict(zip(cols,r)) for r in rows]}

# ---------- 6. Rustamoff ----------
log("\n=== 6. RUSTAMOFF / RUSTAMOV ===")
R["rustamoff"]=[]
for a,t,expr,etiq in [("padron.duckdb","padron","nombre,paterno,materno","padron"),
                      ("imss_segmentacion.duckdb","imss_personas","apellido_paterno,apellido_materno,nombre","imss_seg"),
                      ("covid23_master.duckdb","covid_clinico","NOMBRE,APEPATER,APEMATER","covid")]:
    cols,rows=q(a, f'select * from "{t}" where upper(concat_ws(\' \',{expr})) like \'%RUSTAM%\' limit 40', etiq)
    R["rustamoff"].append({"base":a,"tabla":t,"filas":[dict(zip(cols,r)) for r in rows]})

R["segundos"]=round(time.time()-t0,1)
json.dump(R, open(os.path.join(HERE,"f6b_entidades_oaxaca.json"),"w"), ensure_ascii=False, indent=1, default=str)
log(f"\n[FIN] {time.time()-t0:.1f}s")
