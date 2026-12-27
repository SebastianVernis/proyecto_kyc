#!/usr/bin/env python3
"""
f16_fiscal_segsocial.py — Información FISCAL y de SEGURIDAD SOCIAL con el proveedor del proyecto
(ConsultaÚnica / v3), que es el que sustituye a CheckID (apagado y sin créditos).

Servicios (1 crédito cada uno):
  · rfc_search      -> RFC completo ante Hacienda reconstruido desde nombre + fecha de nacimiento  [FISCAL]
  · nss_lookup      -> Número de Seguro Social por CURP                                            [SEG. SOCIAL]
  · afore_details   -> AFORE y medios de contacto registrados                                      [SEG. SOCIAL]
  · ifetel_lookup   -> operador y ciudad de registro de una línea telefónica                       [VINCULACIÓN]

Salida: f16_fiscal_segsocial.json   (lee el saldo ANTES y DESPUÉS para probar el gasto)
"""
import json, os, sys

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
OUT = os.path.join(HERE, "f16_fiscal_segsocial.json")
CURP = "HEFJ670314MOCRLN01"
RFC_LOCAL = "HEFJ670314"
NOMBRE, PATERNO, MATERNO, FECNAC = "JANETH ILIANA", "HERRERA", "FLORES", "1967-03-14"
TELEFONOS = ["9515579981", "9512273474"]
EMAIL = os.environ.get("KYC_EMAIL", "operaciones@proyecto-kyc.mx")
sys.path.insert(0, BACKEND)

env = {}
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

from providers.consultaunica import ConsultaUnicaClient  # noqa: E402

cu = ConsultaUnicaClient(env.get("CONSULTAUNICA_API_KEY"), mock=bool(env.get("CONSULTAUNICA_MOCK") == "true"))
R = {"proveedor": "ConsultaÚnica v3 (sustituye a CheckID)", "sujeto": {
        "curp": CURP, "rfc_local": RFC_LOCAL, "nombre": f"{NOMBRE} {PATERNO} {MATERNO}", "fecnac": FECNAC},
     "resultados": {}}

def saldo():
    try:
        return cu.creditos_restantes()
    except Exception as e:
        return f"error: {str(e)[:120]}"

s0 = saldo()
print(f"créditos antes: {s0}", flush=True)
R["creditos_antes"] = s0

def corre(etiqueta, fn, *a, **k):
    print(f"-> {etiqueta} …", flush=True)
    try:
        res = fn(*a, **k)
    except Exception as e:
        res = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    ok = res.get("ok") if isinstance(res, dict) else None
    print(f"   {etiqueta}: ok={ok} {json.dumps({k2: v for k2, v in (res or {}).items() if k2 != 'raw'}, ensure_ascii=False, default=str)[:280]}", flush=True)
    R["resultados"][etiqueta] = res
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
    return res

# ---- FISCAL ----
corre("fiscal_rfc_search (SAT)", cu.rfc_search, NOMBRE, PATERNO, MATERNO, FECNAC)
if RFC_LOCAL:
    corre("fiscal_rfc_validation (SAT)", cu.rfc_validate, RFC_LOCAL)

# ---- SEGURIDAD SOCIAL ----
corre("segsocial_nss (IMSS)", cu.nss_lookup, CURP, user_email=EMAIL, enviar_email=False)
corre("segsocial_afore", cu.afore_details, CURP)

# ---- VINCULACIÓN DE LÍNEAS ----
for tel in TELEFONOS:
    corre(f"ifetel_{tel}", cu.ifetel_lookup, tel)

s1 = saldo()
print(f"\ncréditos después: {s1}   (gastados: {s0 - s1 if isinstance(s0, int) and isinstance(s1, int) else '?'})", flush=True)
R["creditos_despues"] = s1
R["gastados"] = (s0 - s1) if isinstance(s0, int) and isinstance(s1, int) else None
json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1, default=str)
print("JSON ->", OUT, flush=True)
