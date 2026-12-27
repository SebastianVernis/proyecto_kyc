#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Consulta Única — estado de la cuenta y solicitud de actas del Registro Civil.

La llave NO se imprime nunca: se toma del entorno o del contenedor y se usa
sólo en memoria. Uso:
    python cu_actas.py saldo
    python cu_actas.py acta <curp> <nacimiento|matrimonio|defuncion|divorcio>
    python cu_actas.py estado <uuid>
"""
from __future__ import annotations

import json
import subprocess
import sys

import requests

BASE = "https://api.consultaunica.mx/v3"


def llave() -> str:
    import os
    k = os.environ.get("CONSULTAUNICA_API_KEY") or ""
    if not k:
        out = subprocess.run(
            ["docker", "inspect", "kyc-backend", "--format", "{{range .Config.Env}}{{println .}}{{end}}"],
            capture_output=True, text=True).stdout
        for line in out.splitlines():
            if line.startswith("CONSULTAUNICA_API_KEY="):
                k = line.split("=", 1)[1].strip()
                break
    if not k:
        sys.exit("no se encontró CONSULTAUNICA_API_KEY ni en el entorno ni en el contenedor")
    return k


def headers() -> dict:
    return {"x-api-key": llave(), "Content-Type": "application/json"}


def saldo() -> None:
    r = requests.get(f"{BASE}/user-stats", headers=headers(), timeout=30)
    print("HTTP", r.status_code)
    try:
        d = r.json()
        print("respuesta:", json.dumps(d, ensure_ascii=False)[:400])
        print("créditos restantes:", d.get("remainingCredits"))
    except Exception:
        print("cuerpo:", r.text[:400])


def acta(curp: str, tipo: str) -> None:
    payload = {"curp": curp.strip().upper(), "actaType": tipo, "conFolio": False}
    r = requests.post(f"{BASE}/actas", json=payload, headers=headers(), timeout=60)
    print("HTTP", r.status_code)
    print("respuesta:", json.dumps(r.json(), ensure_ascii=False)[:700] if r.headers.get("content-type", "").startswith("application/json") else r.text[:400])


def estado(uuid: str) -> None:
    r = requests.get(f"{BASE}/actas/{uuid}", headers=headers(), timeout=60)
    print("HTTP", r.status_code)
    try:
        print(json.dumps(r.json(), ensure_ascii=False)[:1200])
    except Exception:
        print(r.text[:600])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "saldo"
    if cmd == "saldo":
        saldo()
    elif cmd == "acta":
        acta(sys.argv[2], sys.argv[3])
    elif cmd == "estado":
        estado(sys.argv[2])
    else:
        sys.exit("uso: saldo | acta <curp> <tipo> | estado <uuid>")
