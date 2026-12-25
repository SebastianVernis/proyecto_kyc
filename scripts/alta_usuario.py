#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alta de usuario de la plataforma (argos-osint):

    python scripts/alta_usuario.py <usuario> <password> [plan]

Hace lo que hace un alta administrativa hecha a mano:
  1. crea (o re-encola la contraseña de) el usuario con el hash con sal del proyecto;
  2. lo mete como 'member' en el inquilino plataforma-encuentra;
  3. le deja una suscripción ACTIVA — sin ella el backend responde 403 en cada búsqueda;
  4. registra la transacción con provider 'alta-manual' y monto 0, para que NO se
     confunda con un cobro real en los reportes de ingresos.

Verifica al final contra la API viva (login por HTTP) e imprime sólo booleanos,
nunca la contraseña ni el hash.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request

sys.path.insert(0, "/mnt/disco2/projects/kyc/proyecto_kyc/backend")
import auth  # noqa: E402

API = "http://127.0.0.1:8765"
PLAN_DIAS = 365


def alta(usuario: str, password: str, plan: str = "corporativo") -> dict:
    usuario = usuario.strip().lower()
    if plan not in auth.PLAN_LIMITS:
        raise SystemExit(f"plan inválido: {plan} (usa {'/'.join(auth.PLAN_LIMITS)})")
    uid = auth.set_user_password(usuario, password)["user_id"]
    ahora = time.time()
    with auth._db() as con:
        tenant = con.execute("SELECT id FROM tenants ORDER BY id LIMIT 1").fetchone()
        if tenant:
            con.execute(
                "INSERT OR IGNORE INTO tenants_users (tenant_id, user_id, rol, joined_at) "
                "VALUES (?, ?, 'member', ?)", (tenant["id"], uid, ahora))
        previa = con.execute(
            "SELECT id FROM subscriptions WHERE user_id=? AND status='active' ORDER BY expires_at DESC LIMIT 1",
            (uid,)).fetchone()
        if previa:
            con.execute("UPDATE subscriptions SET status='expired' WHERE id=?", (previa["id"],))
        expira = ahora + PLAN_DIAS * 86400
        con.execute(
            "INSERT INTO subscriptions (user_id, plan, status, started_at, expires_at, created_at) "
            "VALUES (?, ?, 'active', ?, ?, ?)", (uid, plan, ahora, expira, ahora))
        sid = con.execute("SELECT id FROM subscriptions WHERE user_id=? ORDER BY id DESC LIMIT 1",
                          (uid,)).fetchone()["id"]
        tx_hash = hashlib.sha256(f"{uid}:{plan}:alta-manual:{ahora}".encode()).hexdigest()
        con.execute(
            "INSERT INTO transactions (user_id, subscription_id, plan, amount, currency, provider, "
            "provider_tx_id, tx_hash, status, ip_address, created_at, approved_at) "
            "VALUES (?, ?, ?, 0, 'USD', 'alta-manual', ?, ?, 'approved', '127.0.0.1', ?, ?)",
            (uid, sid, plan, f"alta-manual-{uid}", tx_hash, ahora, ahora))
        con.commit()
    return {"user_id": uid, "username": usuario, "plan": plan,
            "expira": time.strftime("%Y-%m-%d", time.localtime(expira)), "subscription_id": sid}


def verifica(usuario: str, password: str) -> dict:
    """Login real contra la API viva + comprobación del plan. No imprime secretos."""
    cuerpo = json.dumps({"username": usuario, "password": password}).encode()
    req = urllib.request.Request(f"{API}/api/auth/login/password", data=cuerpo,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            datos = json.loads(r.read().decode())
            token = datos.get("token")
            ok_login = bool(token) and r.status == 200
    except Exception as e:
        return {"login_http": False, "error": type(e).__name__ + ": " + str(e)[:120]}
    salida = {"login_http": ok_login}
    if ok_login:
        req2 = urllib.request.Request(f"{API}/api/usage", headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req2, timeout=20) as r2:
                uso = json.loads(r2.read().decode())
            salida["usage"] = {k: (v if not isinstance(v, dict) else
                                   {kk: vv for kk, vv in v.items() if kk in ("limit", "unlimited", "remaining")})
                               for k, v in uso.items() if k in ("plan", "busquedas", "rastreos", "osint", "suscripcion", "estado")}
        except Exception as e:
            salida["usage_error"] = type(e).__name__ + ": " + str(e)[:100]
    return salida


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    u, pw = sys.argv[1], sys.argv[2]
    plan = sys.argv[3] if len(sys.argv) > 3 else "corporativo"
    info = alta(u, pw, plan)
    print("alta:", info)
    print("verificación:", json.dumps(verifica(u, pw), ensure_ascii=False))
