#!/usr/bin/env python3
"""
f3_consolidado.py
Une los CSV de ./out/, valida CURP, deduplica por CURP y produce:
  PERSONAS_OAXACA_JUAREZ.csv   un registro por CURP (con fuentes)
  SIN_CURP_OAXACA_JUAREZ.csv   registros sin CURP
  f3_resumen.json              estadisticas
"""
import duckdb, os, json, time

HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out")
LOG=os.path.join(HERE,"f3_consolidado.log")
def log(*a):
    m=" ".join(str(x) for x in a); print(m,flush=True); open(LOG,"a").write(m+"\n")
if os.path.exists(LOG): os.remove(LOG)
t0=time.time()

GLOB = os.path.join(OUT,"*.csv")
con = duckdb.connect()
con.execute(f"""create view todos as
  select * from read_csv_auto('{GLOB}', union_by_name=true, all_varchar=true, ignore_errors=true)""")
cols=[r[0] for r in con.execute("describe todos").fetchall()]
log(f"[cols] {cols}")
n_tot = con.execute("select count(*) from todos").fetchone()[0]
log(f"[total] {n_tot:,} registros de las 21 fuentes")

CURP_RE = "'^[A-Z][A-Z][A-Z][A-Z][0-9][0-9][0-9][0-9][0-9][0-9][HM][A-Z][A-Z][A-Z][A-Z][A-Z][A-Z0-9][0-9]$'"
con.execute(f"""create view norm as
 select *,
        upper(trim(coalesce(curp,''))) as curp_u,
        case when regexp_matches(upper(trim(coalesce(curp,''))), {CURP_RE}) then 1 else 0 end as curp_ok
 from todos""")

n_ok  = con.execute("select count(*) from norm where curp_ok=1").fetchone()[0]
n_bad = con.execute("select count(*) from norm where curp_ok=0 and curp_u<>''").fetchone()[0]
n_nul = con.execute("select count(*) from norm where curp_u=''").fetchone()[0]
d_ok  = con.execute("select count(distinct curp_u) from norm where curp_ok=1").fetchone()[0]
log(f"[curp] validos={n_ok:,} ({d_ok:,} CURP distintos) | malformados={n_bad:,} | vacios={n_nul:,}")

# ---- consolidado por CURP ----
con.execute(f"""
create table cons as
with r as (
  select *,
    ( (case when nombre_completo is not null and nombre_completo<>'' then 1 else 0 end)
    + (case when domicilio       is not null and domicilio<>''       then 1 else 0 end)
    + (case when colonia         is not null and colonia<>''         then 1 else 0 end)
    + (case when cp              is not null and cp<>''              then 1 else 0 end)
    + (case when telefono        is not null and telefono<>''        then 1 else 0 end)
    + (case when rfc             is not null and rfc<>''             then 1 else 0 end) ) as completo
  from norm where curp_ok=1
),
q as (
  select *, row_number() over (partition by curp_u order by completo desc, telefono desc) as rn
  from r
)
select curp_u as curp,
       max(nombre_completo) filter (rn=1) as nombre_completo,
       max(domicilio)       filter (rn=1) as domicilio,
       max(num_ext_int)     filter (rn=1) as num_ext_int,
       max(colonia)         filter (rn=1) as colonia,
       max(cp)              filter (rn=1) as cp,
       max(telefono)        filter (rn=1) as telefono,
       max(rfc)             filter (rn=1) as rfc,
       count(*) as n_registros,
       string_agg(distinct base, ' | ') as fuentes,
       count(distinct base) as n_bases
from q group by curp_u
""")
d_cons = con.execute("select count(*) from cons").fetchone()[0]
log(f"[consolidado] {d_cons:,} personas distintas por CURP")

p1 = os.path.join(HERE,"PERSONAS_OAXACA_JUAREZ.csv")
con.execute(f"COPY (select * from cons order by nombre_completo) TO '{p1}' (HEADER, DELIMITER ',')")
log(f"  -> {os.path.basename(p1)}")

# ---- sin CURP ----
p2 = os.path.join(HERE,"SIN_CURP_OAXACA_JUAREZ.csv")
con.execute(f"""COPY (select tipo_fuente, base, nombre_completo, domicilio, num_ext_int,
                         colonia, cp, telefono, rfc
                  from norm where curp_ok=0 order by base, nombre_completo)
                TO '{p2}' (HEADER, DELIMITER ',')""")
log(f"  -> {os.path.basename(p2)}  ({n_bad+n_nul:,} filas)")

# ---- estadisticas ----
def top(q, n=15): return con.execute(q).fetchall()
stats = {
 "coordenada":"17.0606,-96.7254","municipio":"Oaxaca de Juárez, Oaxaca",
 "registros_totales": n_tot,
 "curp_validos": n_ok, "curp_distintos": d_ok,
 "curp_malformados": n_bad, "curp_vacios": n_nul,
 "personas_consolidadas": d_cons,
 "por_base": [dict(zip(["base","filas","curp","sin_curp"],
   r)) for r in top("""select base, count(*) filas,
       count(distinct case when curp_ok=1 then curp_u end) curp,
       sum(case when curp_ok=0 then 1 else 0 end) sin_curp
     from norm group by base order by 2 desc""", 40)],
 "por_tipo": top("select tipo_fuente, count(*) from norm group by 1 order by 2 desc"),
 "top_colonias": top("""select colonia, count(*) from norm
     where colonia is not null and colonia<>'' group by 1 order by 2 desc limit 25"""),
 "top_cp": top("select cp, count(*) from norm where cp is not null group by 1 order by 2 desc limit 25"),
 "multi_fuente": top("""select n_bases, count(*) from cons group by 1 order by 1 desc""" ),
 "segundos": round(time.time()-t0,1)
}
json.dump(stats, open(os.path.join(HERE,"f3_resumen.json"),"w"), ensure_ascii=False, indent=1)
log("[FIN] "+json.dumps({k:v for k,v in stats.items() if k in ('registros_totales','curp_distintos','personas_consolidadas','segundos')}, ensure_ascii=False))
print("\n== POR BASE ==")
for r in stats["por_base"]:
    print(f"  {r['base']:36} filas={r['filas']:>8,}  curp={r['curp']:>8,}  sin_curp={r['sin_curp']:>7,}")
print("\n== POR TIPO ==")
for r in stats["por_tipo"]: print(f"  {r[0]:14} {r[1]:>9,}")
print("\n== MULTI-FUENTE (personas por nº de bases) ==")
for r in stats["multi_fuente"]: print(f"  {r[0]} base(s): {r[1]:,}")
print("\n== TOP COLONIAS ==")
for r in stats["top_colonias"][:15]: print(f"  {str(r[0])[:38]:40} {r[1]:>7,}")
print("\n== TOP CP ==")
for r in stats["top_cp"][:15]: print(f"  {r[0]:>7} {r[1]:>7,}")
