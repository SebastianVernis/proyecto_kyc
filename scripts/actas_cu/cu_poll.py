#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sondea el estado de las tres solicitudes de acta hasta que resuelvan."""
import json
import sys
import time

sys.path.insert(0, "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/actas_cu")
import requests
from cu_actas import BASE, headers

UUIDS = {
    "nacimiento · ANA GABRIELA (reintento)":
        "184df0ac-5360-4925-990c-95d6f507da9c",
}

pendientes = dict(UUIDS)
for intento in range(1, 16):
    print(f"\n===== intento {intento} ({time.strftime('%H:%M:%S')}) =====", flush=True)
    for etq in list(pendientes):
        u = pendientes[etq]
        try:
            r = requests.get(f"{BASE}/actas/{u}", headers=headers(), timeout=45)
            cuerpo = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"raw": r.text[:200]}
        except Exception as e:
            print(f"  {etq}\n     EXCEPCIÓN {type(e).__name__}: {str(e)[:120]}", flush=True)
            continue
        est = cuerpo.get("status") or cuerpo.get("estado") or "?"
        print(f"  {etq}\n     HTTP {r.status_code} · status={est}", flush=True)
        if est and est.lower() not in ("pending", "pendiente", "in_progress", "processing", "queued"):
            print("     RESULTADO:", json.dumps(cuerpo, ensure_ascii=False)[:2500], flush=True)
            del pendientes[etq]
    if not pendientes:
        print("\nTODAS RESUELTAS", flush=True)
        break
    time.sleep(25)
else:
    print("\nquedan pendientes:", list(pendientes), flush=True)
