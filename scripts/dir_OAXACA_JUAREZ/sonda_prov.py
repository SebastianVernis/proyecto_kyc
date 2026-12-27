#!/usr/bin/env python3
"""sonda_prov.py — salud y SALDO de los proveedores (sin gastar). Se ejecuta dentro del contenedor."""
import json
out = {}
try:
    from config import config
    out["checkid_enabled"] = getattr(config, "checkid_enabled", None)
    out["consultaunica_mock"] = getattr(config, "consultaunica_mock", None)
    out["tiene_apify_token"] = bool(getattr(config, "apify_token", None))
    out["tiene_checkid_key"] = bool(getattr(config, "checkid_api_key", None))
    out["tiene_consultaunica_key"] = bool(getattr(config, "consultaunica_api_key", None))
except Exception as e:
    out["config_err"] = str(e)[:200]

try:
    from config import config
    from providers.checkid import CheckIdClient
    c = CheckIdClient(config.checkid_api_key, base_url=config.checkid_base_url)
    try:
        out["checkid_health"] = c.health()
    except Exception as e:
        out["checkid_health_err"] = str(e)[:200]
    try:
        out["checkid_restantes_raw"] = c.solicitudes_restantes()
    except Exception as e:
        out["checkid_restantes_err"] = str(e)[:200]
except Exception as e:
    out["checkid_client_err"] = str(e)[:200]

try:
    from providers.apify_osint import make_client_from_config
    a = make_client_from_config()
    out["apify_health"] = a.health() if a else "sin cliente (falta token)"
except Exception as e:
    out["apify_health_err"] = str(e)[:200]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
