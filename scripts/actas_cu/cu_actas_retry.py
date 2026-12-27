#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reintento automático de las actas de Consulta Única (Registro Civil).

Estado en actas_estado.json: por (curp, tipo, conFolio) guarda uuid en curso,
resultado final y la ruta del PDF si se obtuvo.

Reglas:
  * nunca reenvía una solicitud que ya se completó con éxito;
  * una solicitud `failed` se vuelve a intentar (el cobro se revierte);
  * máximo 5 en vuelo (límite del servicio), una por corrida y por acta;
  * no imprime la API key.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cu_actas import BASE, headers  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
ESTADO = os.path.join(AQUI, "actas_estado.json")
PDF_DIR = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes/actas"

SUJETOS = [
    ("nacimiento", "DESA860222MSLLSN09", "DELGADO_SOSA_Y_AVILA_ANA_GABRIELA"),
    ("nacimiento", "HUCF790103HOCRRR08", "HUERTA_CERECEDO_FERNANDO"),
    ("matrimonio", "DESA860222MSLLSN09", "DELGADO_SOSA_Y_AVILA_ANA_GABRIELA"),
]


def estado_carga() -> dict:
    if os.path.exists(ESTADO):
        try:
            return json.load(open(ESTADO))
        except Exception:
            pass
    return {}


def estado_guarda(e: dict) -> None:
    json.dump(e, open(ESTADO, "w"), ensure_ascii=False, indent=1)


def clave(tipo: str, curp: str) -> str:
    return f"{tipo}:{curp}"


def corre() -> None:
    est = estado_carga()
    os.makedirs(PDF_DIR, exist_ok=True)
    hechas, pendientes, fallos = [], [], []
    for tipo, curp, etiqueta in SUJETOS:
        k = clave(tipo, curp)
        reg = est.get(k, {})
        if reg.get("status") == "completed" and reg.get("pdf"):
            hechas.append(f"{etiqueta} ({tipo})")
            continue
        # 1) ¿hay una solicitud en curso? se consulta antes de reenviar
        uuid_ = reg.get("uuid")
        if not uuid_:
            try:
                r = requests.post(f"{BASE}/actas",
                                  json={"curp": curp, "actaType": tipo, "conFolio": False},
                                  headers=headers(), timeout=60)
                if r.status_code >= 400:
                    # Se registra también el fallo al ENVIAR: antes esta rama sólo
                    # apuntaba el mensaje en pantalla y el estado del archivo se
                    # quedaba congelado en el último intento que sí llegó a fallar,
                    # como si no se hubiera intentado nada después.
                    reg.update({"status": "submit_error", "uuid": "",
                                "error": f"HTTP {r.status_code} {r.text[:120]}",
                                "ultimo_intento": time.strftime("%Y-%m-%d %H:%M:%S")})
                    est[k] = reg
                    estado_guarda(est)
                    fallos.append(f"{etiqueta} ({tipo}): submit HTTP {r.status_code} {r.text[:120]}")
                    continue
                uuid_ = r.json().get("uuid", "")
                reg = {"uuid": uuid_, "status": "pending"}
                est[k] = reg
                estado_guarda(est)
            except Exception as e:
                reg.update({"status": "submit_error", "uuid": "",
                            "error": f"{type(e).__name__}: {str(e)[:110]}",
                            "ultimo_intento": time.strftime("%Y-%m-%d %H:%M:%S")})
                est[k] = reg
                estado_guarda(est)
                fallos.append(f"{etiqueta} ({tipo}): {type(e).__name__} {str(e)[:90]}")
                continue
        # 2) sondear hasta ~4 minutos
        for _ in range(12):
            try:
                r = requests.get(f"{BASE}/actas/{uuid_}", headers=headers(), timeout=45)
                cuerpo = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            except Exception as e:
                fallos.append(f"{etiqueta} ({tipo}): sondeo {type(e).__name__}")
                break
            st = (cuerpo.get("status") or "").lower()
            if st == "completed":
                pdf_b64 = cuerpo.get("pdfBase64") or ""
                ruta = ""
                if pdf_b64:
                    ruta = os.path.join(PDF_DIR, f"ACTA_{tipo.upper()}_{etiqueta}.pdf")
                    with open(ruta, "wb") as fh:
                        fh.write(base64.b64decode(pdf_b64))
                reg.update({"status": "completed", "pdf": ruta,
                            "completado": time.strftime("%Y-%m-%d %H:%M:%S")})
                est[k] = reg
                estado_guarda(est)
                hechas.append(f"{etiqueta} ({tipo}) → {ruta}")
                break
            if st == "failed":
                # el cobro se revierte: se marca para reintentar en la próxima corrida
                reg.update({"status": "failed", "uuid": "", "error": cuerpo.get("errorMessage", "")[:160],
                            "ultimo_intento": time.strftime("%Y-%m-%d %H:%M:%S")})
                est[k] = reg
                estado_guarda(est)
                fallos.append(f"{etiqueta} ({tipo}): failed — {cuerpo.get('errorMessage','')[:90]}")
                break
            time.sleep(20)
        else:
            pendientes.append(f"{etiqueta} ({tipo})")

    print("RESUMEN DE LA CORRIDA")
    print("  conseguidas :", hechas or "ninguna")
    print("  fallidas    :", fallos or "ninguna")
    print("  en curso    :", pendientes or "ninguna")
    try:
        r = requests.get(f"{BASE}/user-stats", headers=headers(), timeout=30)
        print("  créditos    :", r.json().get("remainingCredits"))
    except Exception:
        pass


if __name__ == "__main__":
    corre()
