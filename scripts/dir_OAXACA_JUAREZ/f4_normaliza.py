#!/usr/bin/env python3
"""
f4_normaliza.py — normaliza CP/colonia, estima personas sin CURP y produce
los cortes geograficos finos (incluidos los 3 CP del dossier: 68043, 68044, 68050).
"""
import duckdb, os, json, time
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out")
LOG=os.path.join(HERE,"f4_normaliza.log")
def log(*a):
    m=" ".join(str(x) for x in a); print(m,flush=True); open(LOG,"a").write(m+"\n")
if os.path.exists(LOG): os.remove(LOG)
t0=time.time()
con=duckdb.connect()
con.execute(f"""create view todos as
 select * from read_csv_auto('{os.path.join(OUT,"*.csv")}', union_by_name=true, all_varchar=true, ignore_errors=true)""")

con.execute("""
create view n as
select *,
  nullif(lpad(regexp_replace(coalesce(cp,''),'[^0-9]','','g'),5,'0'),'00000') as cp5,
  nullif(upper(trim(regexp_replace(
      regexp_replace(coalesce(colonia,''),
        '^(COL|COL\\.|FRACC|FRACC\\.|BARRIO|BAR\\.|PJE|PJE\\.|AND\\.|ANDADOR|SECC|SECC\\.|UNIDAD|U\\.H\\.|U H|COLONIA)\\s*',''),
      '\\s+',' ','g'))),'') as col_n,
  upper(trim(regexp_replace(coalesce(nombre_completo,''),'\\s+',' ','g'))) as nom_n,
  case when regexp_matches(upper(trim(coalesce(curp,''))),
       '^[A-Z][A-Z][A-Z][A-Z][0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$') then upper(trim(curp)) end as curp_v
from todos""")

# --- universos de personas ---
d_padron = con.execute("select count(distinct curp_v) from n where base='padron' and curp_v is not null").fetchone()[0]
con.execute("create table cp_pad as select distinct curp_v from n where base='padron' and curp_v is not null")
d_covid  = con.execute("select count(distinct curp_v) from n where base like 'covid%' and curp_v is not null").fetchone()[0]
d_covid_nuevos = con.execute("select count(distinct n.curp_v) from n where base like 'covid%' and n.curp_v is not null and n.curp_v not in (select curp_v from cp_pad)").fetchone()[0]
d_total_curp = con.execute("select count(distinct curp_v) from n where curp_v is not null").fetchone()[0]

# personas sin CURP: identidad aproximada = nombre normalizado + colonia normalizada
d_sin_curp_ident = con.execute("""
 select count(*) from (select distinct nom_n, col_n from n
  where curp_v is null and nom_n<>'' )""").fetchone()[0]
d_sin_curp_tel = con.execute("""
 select count(*) from (select distinct nom_n from n
  where curp_v is null and nom_n<>'' and tipo_fuente in ('telco','banco','cfe_titular'))""").fetchone()[0]

# --- cortes por los 3 CP del dossier ---
CP3 = ['68043','68044','68050']
por_cp3 = con.execute(f"""select cp5, count(*) filas, count(distinct curp_v) curp,
       count(distinct nom_n) nombres from n where cp5 in ('68043','68044','68050') group by 1 order by 2 desc""").fetchall()
cp3_detalle = con.execute(f"""select cp5, base, count(*) from n
       where cp5 in ('68043','68044','68050') group by 1,2 order by 1,3 desc""").fetchall()

# --- distribucion territorial ---
top_col = con.execute("""select col_n, count(*) from n where col_n is not null
   group by 1 order by 2 desc limit 30""").fetchall()
top_cp  = con.execute("select cp5, count(*) from n where cp5 is not null group by 1 order by 2 desc limit 30").fetchall()
n_col   = con.execute("select count(distinct col_n) from n where col_n is not null").fetchone()[0]
n_cp    = con.execute("select count(distinct cp5) from n where cp5 is not null").fetchone()[0]

# --- multi-fuente por persona (curp) ---
multi = con.execute("""select nb, count(*) from (
   select curp_v, count(distinct base) nb from n where curp_v is not null group by 1)
   group by 1 order by 1 desc""").fetchall()

# --- export normalizado ---
con.execute(f"""COPY (select cp5 as cp, col_n as colonia, curp_v as curp, nom_n as nombre,
   domicilio, num_ext_int, telefono, rfc, base, tipo_fuente
 from n where cp5 is not null order by col_n, nombre)
 TO '{os.path.join(HERE,"PERSONAS_OAXACA_JUAREZ_norm.csv")}' (HEADER, DELIMITER ',')""")

R = {"coordenada":"17.0606,-96.7254","registros":con.execute("select count(*) from n").fetchone()[0],
     "personas_curp_distintas":d_total_curp,
     "padron_curp":d_padron,"covid_curp":d_covid,"covid_curp_nuevos_vs_padron":d_covid_nuevos,
     "sin_curp_identidades_aprox":d_sin_curp_ident,
     "sin_curp_nombres_distintos_telco_banco_cfe":d_sin_curp_tel,
     "colonias_distintas":n_col,"cp_distintos":n_cp,
     "cp3_dossier":{"68043":None,"68044":None,"68050":None},
     "por_cp3":[{"cp":r[0],"filas":r[1],"curp":r[2],"nombres":r[3]} for r in por_cp3],
     "cp3_detalle":[{"cp":r[0],"base":r[1],"filas":r[2]} for r in cp3_detalle],
     "top_colonias":[{"colonia":r[0],"n":r[1]} for r in top_col],
     "top_cp":[{"cp":r[0],"n":r[1]} for r in top_cp],
     "multi_fuente_curp":[{"bases":r[0],"personas":r[1]} for r in multi],
     "segundos":round(time.time()-t0,1)}
for r in por_cp3: R["cp3_dossier"][r[0]] = {"filas":r[1],"curp":r[2],"nombres":r[3]}
json.dump(R, open(os.path.join(HERE,"f4_resumen.json"),"w"), ensure_ascii=False, indent=1)

log(f"[registros] {R['registros']:,}")
log(f"[personas con CURP] {d_total_curp:,}  (padron {d_padron:,} + covid nuevos {d_covid_nuevos:,})")
log(f"[sin CURP] identidades aprox (nombre+colonia)={d_sin_curp_ident:,} | nombres distintos telco/banco/cfe={d_sin_curp_tel:,}")
log(f"[territorio] {n_cp} CPs, {n_col} colonias distintas")
log("\n== LOS 3 CP DEL DOSSIER ==")
for x in R["por_cp3"]:
    log(f"   CP {x['cp']}: {x['filas']:,} registros | {x['curp']:,} CURP | {x['nombres']:,} nombres distintos")
log("\n== TOP COLONIAS (normalizadas) ==")
for x in R["top_colonias"][:20]: log(f"   {str(x['colonia'])[:38]:40} {x['n']:>7,}")
log("\n== MULTI-FUENTE (personas por nº de bases) ==")
for x in R["multi_fuente_curp"]: log(f"   {x['bases']} base(s): {x['personas']:,}")
log(f"\n[FIN] {time.time()-t0:.1f}s")
