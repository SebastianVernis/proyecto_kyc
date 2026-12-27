#!/usr/bin/env python3
"""f2b_att.py — extrae att por municipio (no tiene columna de CP)."""
import duckdb, os
BASES="/mnt/disco2/projects/kyc/proyecto_kyc/bases"
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,"out"); os.makedirs(OUT,exist_ok=True)
dest=os.path.join(OUT,"att__att.csv")
con=duckdb.connect(os.path.join(BASES,"att.duckdb"), read_only=True)
Q="""select 'telco' as tipo_fuente,
       'att' as base,
       NULL as curp,
       concat_ws(' ', cast(nombres as varchar), cast(pat as varchar), cast(may as varchar)) as nombre_completo,
       cast(direccion as varchar) as domicilio,
       concat_ws(' ', cast(exterior as varchar), cast(interior as varchar)) as num_ext_int,
       cast(colonia as varchar) as colonia,
       NULL as cp,
       coalesce(cast(celular as varchar), cast(tel1 as varchar)) as telefono,
       cast(rfc as varchar) as rfc,
       cast(municipio as varchar) as municipio,
       cast(estado as varchar) as estado,
       cast(estado_origen as varchar) as estado_origen
from att
where upper(municipio) like '%OAXACA%' and upper(municipio) like '%JUAREZ%'
order by 4"""
con.execute(f"COPY ({Q}) TO '{dest}' (HEADER, DELIMITER ',')")
n=con.execute("select count(*) from att where upper(municipio) like '%OAXACA%' and upper(municipio) like '%JUAREZ%'").fetchone()[0]
print(f"att: {n:,} filas -> {dest}")
