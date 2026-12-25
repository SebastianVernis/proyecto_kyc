#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cliente de la API de la plataforma (Argos OSINT) para el agente interno.

Uso:
    python scripts/argos_api.py GET  /api/v1/health/bases
    python scripts/argos_api.py POST /api/v1/sujeto/mapear '{"curp":"XXXX..."}'
    python scripts/argos_api.py GET  /api/account/provider-keys/available

La sesión se abre con la cuenta de servicio del agente
(ARGOS_API_USER / ARGOS_API_PASS, inyectadas por entorno). Las llaves de las
integraciones externas (CheckID, Tlaloc, Singula, Apify, Consulta Única…) NO viajan
al agente: las resuelve el servidor para esa cuenta, primero las suyas y si no las
globales de la plataforma. Este script nunca imprime la contraseña ni el token.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("ARGOS_API_BASE", "http://127.0.0.1:8765").rstrip("/")


def _credenciales() -> tuple[str, str, str]:
    """Usuario, contraseña y base de la API.

    Se leen del entorno (lo normal: el perfil las inyecta al arrancar). Si el proceso
    del gateway venía de antes de que existieran, se completan desde el archivo del
    perfil del agente, para no obligar a reiniciar la puerta de mensajería cada vez que
    se rota una credencial. El agente nunca ve estos valores: los usa el script.
    """
    usuario = os.environ.get("ARGOS_API_USER", "").strip()
    clave = os.environ.get("ARGOS_API_PASS", "").strip()
    base = os.environ.get("ARGOS_API_BASE", "").strip()
    if not (usuario and clave):
        ruta = os.path.expanduser("~/.hermes/profiles/argos/.env")
        try:
            for linea in open(ruta):
                linea = linea.strip()
                if "=" in linea and not linea.startswith("#"):
                    k, _, v = linea.partition("=")
                    k, v = k.strip(), v.strip()
                    if k == "ARGOS_API_USER" and not usuario:
                        usuario = v
                    elif k == "ARGOS_API_PASS" and not clave:
                        clave = v
                    elif k == "ARGOS_API_BASE" and not base:
                        base = v
        except Exception:
            pass
    return usuario, clave, (base or BASE)


def abrir_sesion() -> str:
    usuario, clave, base = _credenciales()
    if not (usuario and clave):
        sys.exit("sin credenciales de servicio: faltan ARGOS_API_USER / ARGOS_API_PASS")
    cuerpo = json.dumps({"username": usuario, "password": clave}).encode()
    req = urllib.request.Request(f"{base}/api/auth/login/password", data=cuerpo,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        token = json.loads(r.read().decode()).get("token", "")
    if not token:
        sys.exit("la plataforma no devolvió sesión")
    return token


def llamar(metodo: str, ruta: str, cuerpo: dict | None = None) -> None:
    token = abrir_sesion()
    _, _, base = _credenciales()
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(
        f"{base}{ruta}", data=datos, method=metodo.upper(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            salida, codigo = r.read().decode(), r.status
    except urllib.error.HTTPError as e:
        salida, codigo = e.read().decode(), e.code
    except Exception as e:
        print(f"sin respuesta del servidor: {type(e).__name__}: {str(e)[:160]}")
        sys.exit(1)
    print(f"HTTP {codigo}")
    try:
        print(json.dumps(json.loads(salida), ensure_ascii=False, indent=1)[:30000])
    except Exception:
        print(salida[:30000])


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    cuerpo = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    llamar(sys.argv[1], sys.argv[2], cuerpo)
