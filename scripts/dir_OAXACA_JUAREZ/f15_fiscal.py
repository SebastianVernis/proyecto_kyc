#!/usr/bin/env python3
"""
f15_fiscal.py — Información FISCAL con el proveedor del proyecto (CheckID / Canicalabs):
RFC, régimen fiscal, CP fiscal, NSS y listas 69/69B.
Regla de la casa: primero se LEE EL SALDO (gratis) y solo se consulta si hay créditos.
Salida: f15_fiscal.json
"""
import json, os, sys

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
OUT = os.path.join(HERE, "f15_fiscal.json")
CURP = "HEFJ670314MOCRLN01"
RFC = "HEFJ670314"
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from providers.checkid import CheckIdClient  # noqa: E402

R = {"sujeto": {"curp": CURP, "rfc": RFC, "nombre": "JANETH ILIANA HERRERA FLORES"},
     "proveedor": "CheckID (Canicalabs) — consulta fiscal mexicana",
     "checkid_enabled_en_config": env.get("CHECKID_ENABLED"), "pasos": {}}

c = CheckIdClient(env.get("CHECKID_API_KEY"),
                  base_url=env.get("CHECKID_BASE_URL") or "https://www.checkid.mx/api")

def creditos(resp):
    """Saca un entero de créditos de la respuesta de SolicitudesRestantes, sin suponer forma."""
    def busca(o):
        if isinstance(o, bool):          # bool es subclase de int: no confundir "exitoso" con créditos
            return None
        if isinstance(o, (int, float)):
            return int(o)
        if isinstance(o, str) and o.strip().isdigit():
            return int(o)
        if isinstance(o, dict):
            for k in ("restantes", "solicitudes", "creditos", "creditosRestantes", "cantidad", "total"):
                if k in o:
                    v = busca(o[k])
                    if v is not None:
                        return v
            for v in o.values():
                r = busca(v)
                if r is not None:
                    return r
        if isinstance(o, list):
            for v in o:
                r = busca(v)
                if r is not None:
                    return r
        return None
    return busca(resp)

print("-> leyendo saldo CheckID (no consume créditos) …", flush=True)
try:
    saldo = c.solicitudes_restantes()
    R["pasos"]["saldo"] = saldo
    print("   saldo:", json.dumps(saldo, ensure_ascii=False)[:300], flush=True)
except Exception as e:
    saldo = None
    R["pasos"]["saldo_error"] = str(e)[:300]
    print("   saldo: ERROR ->", str(e)[:200], flush=True)

n = creditos(saldo) if saldo else None
R["creditos_leidos"] = n
print(f"   créditos interpretados: {n}", flush=True)

if n and n > 0:
    print("-> consultando /Busqueda (CURP + RFC) …", flush=True)
    try:
        R["pasos"]["consulta"] = c.get_full(CURP, RFC)
    except Exception as e:
        R["pasos"]["consulta_error"] = str(e)[:400]
    try:
        R["pasos"]["por_rfc"] = c.busqueda_por_rfc(RFC)
    except Exception as e:
        R["pasos"]["por_rfc_error"] = str(e)[:300]
else:
    R["pasos"]["consulta"] = ("NO EJECUTADA: sin créditos legibles o saldo en cero"
                             if saldo is not None else "NO EJECUTADA: no se pudo leer el saldo")

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("\nJSON ->", OUT, flush=True)
if isinstance(R["pasos"].get("consulta"), dict):
    q = R["pasos"]["consulta"]
    for k in ("exitoso", "codigo_error", "error", "rfc", "razon_social", "rfc_valido",
              "nss", "codigo_postal", "regimen_fiscal", "estado_69_69b", "busqueda_por"):
        if k in q:
            print(f"   {k}: {json.dumps(q[k], ensure_ascii=False)[:200]}")
