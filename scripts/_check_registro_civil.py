"""¿Hay algo de Registro Civil en el corpus? ¿Algún campo de estado civil, cónyuge o
matrimonio? Se inspecciona el inventario completo de columnas y se busca en las bases.
"""
import json
import re

import duckdb

INV = json.load(open("/mnt/disco2/projects/kyc/proyecto_kyc/scripts/inventario_bases.json"))
PAT = re.compile(r"(acta|nacim|matrim|conyug|espos|estado.?civil|divorc|viud|registro.?civil|"
                 r"oficialia|libro|foja|partida|hijo|padre|madre|tutor|curp_cony|conyuge)", re.I)

print("=== columnas del corpus que suenan a Registro Civil / estado civil / parentesco")
encontradas = {}
for base, v in INV.items():
    for t in v["tablas"]:
        for c in t["columnas"]:
            if PAT.search(c):
                encontradas.setdefault(c.lower(), set()).add(base)
for c in sorted(encontradas):
    print(f"  {c:<30} {len(encontradas[c])} bases  ej: {sorted(encontradas[c])[:2]}")

print("\n=== ¿alguna base se llama de registro civil?")
print("  ", [b for b in INV if PAT.search(b)] or "ninguna")

print("\n=== 'hijo'/'padre'/'madre' dentro de las bases: ¿son columnas o parte del nombre?")
for base, v in INV.items():
    for t in v["tablas"]:
        hit = [c for c in t["columnas"] if re.search(r"(hijo|padre|madre)", c, re.I)]
        if hit:
            print(f"  {base}::{t['tabla']} -> {hit}")

# ¿el padrón o alguna base traen estado civil? se prueba el padrón y una bancaria
print("\n=== prueba directa: ¿existe algún campo de estado civil en padrón o en un banco?")
for base, tab in (("padron.duckdb", "padron"), ("banorte_master.duckdb", "personas"),
                  ("telcel_master_v2.duckdb", "telcel_46m_proc")):
    try:
        con = duckdb.connect(f"/mnt/disco2/projects/kyc/proyecto_kyc/bases/{base}", read_only=True)
        cols = [r[0] for r in con.execute(f'describe "{tab}"').fetchall()]
        print(f"  {base}::{tab} -> {cols}")
        con.close()
    except Exception as e:
        print(f"  {base} ERROR {str(e)[:80]}")
