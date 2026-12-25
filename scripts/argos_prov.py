#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Consulta DIRECTA a los proveedores externos, sin pasar por la plataforma.

Uso:
    python scripts/argos_prov.py saldo
    python scripts/argos_prov.py curp    <CURP>
    python scripts/argos_prov.py rfc     <RFC> [nombre] [codigo_postal]
    python scripts/argos_prov.py afore   <CURP>
    python scripts/argos_prov.py nss     <CURP>
    python scripts/argos_prov.py checkid <CURP o RFC>
    python scripts/argos_prov.py solicitudes

Las llaves se leen del entorno del perfil y, si el proceso del gateway venía de antes de
que existieran, del archivo del perfil (mismo criterio que scripts/argos_api.py). Tlaloc
admite VARIAS llaves separadas por comas y rota sola al agotarse una. Las llaves nunca se
imprimen: este script sólo muestra los resultados de las consultas.
"""
from __future__ import annotations

import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "backend"))

ENV_PERFIL = os.path.expanduser("~/.hermes/profiles/argos/.env")


def _leer(clave: str) -> str:
    """Valor de una llave, en orden: entorno → archivo del perfil → `.env` del proyecto.

    El tercer sitio permite que cargar una llave una sola vez (en `backend/.env`, que es
    donde el usuario las administra) sirva a la vez a la plataforma y a esta vía directa,
    sin copias ni avisos. El script usa los valores para consultar; nunca los imprime.
    """
    valor = os.environ.get(clave, "").strip()
    if valor:
        return valor
    for ruta in (ENV_PERFIL, os.path.join(RAIZ, "backend", ".env")):
        try:
            for linea in open(ruta):
                linea = linea.strip()
                if "=" in linea and not linea.startswith("#"):
                    k, _, v = linea.partition("=")
                    if k.strip() == clave:
                        v = v.strip()
                        if v:
                            return v
        except Exception:
            continue
    return ""


def _tlaloc(timeout: int = 90):
    from providers.tlaloc import TlalocClient
    return TlalocClient(_leer("TLALOC_API_KEY"), timeout=timeout)


def _cu():
    from providers.consultaunica import ConsultaUnicaClient
    return ConsultaUnicaClient(api_key=_leer("CONSULTAUNICA_API_KEY"))


def _checkid():
    from providers.checkid import CheckIdClient
    return CheckIdClient(api_key=_leer("CHECKID_API_KEY"))


def _mostrar(etiqueta: str, dato) -> None:
    print(f"=== {etiqueta}")
    try:
        print(json.dumps(dato, ensure_ascii=False, indent=1, default=str)[:8000])
    except Exception:
        print(str(dato)[:8000])


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    orden = sys.argv[1].lower()
    args = sys.argv[2:]

    if orden == "saldo":
        tl = _tlaloc(timeout=40)
        _mostrar("Tlaloc (salud)", tl.health())
        print(f"llave de Tlaloc en uso: {tl.clave_activa()}")
        try:
            _mostrar("Consulta Única (créditos restantes)", _cu().creditos_restantes())
        except Exception as e:
            _mostrar("Consulta Única", f"{type(e).__name__}: {e}")
        return

    if orden == "curp" and args:
        _mostrar(f"CURP {args[0]} (RENAPO vía Tlaloc)", _tlaloc().validate_curp(args[0]))
        return

    if orden == "rfc" and args:
        nombre = args[1] if len(args) > 1 else None
        cp = args[2] if len(args) > 2 else None
        _mostrar(f"RFC {args[0]} (SAT vía Tlaloc)",
                 _tlaloc().validate_rfc(args[0], nombre=nombre, codigo_postal=cp))
        return

    if orden == "afore" and args:
        _mostrar(f"AFORE de {args[0]} (Consulta Única)", _cu().afore_details(args[0]))
        return

    if orden == "nss" and args:
        _mostrar(f"NSS de {args[0]} (Consulta Única)", _cu().nss_lookup(args[0]))
        return

    if orden == "checkid" and args:
        termino = args[0].strip().upper()
        ck = _checkid()
        if len(termino) == 18:
            _mostrar(f"CheckID por CURP {termino}", ck.busqueda_por_curp(termino))
        elif len(termino) in (12, 13):
            _mostrar(f"CheckID por RFC {termino}", ck.busqueda_por_rfc(termino))
        else:
            _mostrar(f"CheckID por término {termino}", ck.busqueda(termino))
        return

    if orden == "rfc_buscar" and len(args) >= 4:
        # Busca el RFC en el SAT desde nombre + fecha (Consulta Unica, 1 credito).
        nombre, paterno, materno, fecnac = args[0], args[1], args[2], args[3]
        cu = _cu()
        print(f"creditos antes: {cu.creditos_restantes()}")
        _mostrar(f"RFC por nombre {nombre} {paterno} {materno} {fecnac}",
                 cu.rfc_search(nombre, paterno, materno, fecnac))
        print(f"creditos despues: {cu.creditos_restantes()}")
        return

    if orden == "acta" and len(args) >= 2:
        cu = _cu()
        print(f"creditos antes: {cu.creditos_restantes()}")
        _mostrar(f"Acta {args[1]} de {args[0]} (solicitud)", cu.acta_submit(args[0], acta_type=args[1]))
        print(f"creditos despues: {cu.creditos_restantes()}")
        return

    if orden == "acta_estado" and args:
        _mostrar(f"Acta {args[0]} (estado)", _cu().acta_status(args[0]))
        return

    if orden == "solicitudes":
        _mostrar("CheckID (solicitudes restantes)", _checkid().solicitudes_restantes())
        return

    print(__doc__)
    sys.exit(1)


if __name__ == "__main__":
    main()
