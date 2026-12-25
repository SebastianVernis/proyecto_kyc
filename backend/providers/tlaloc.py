#!/usr/bin/env python3
"""tlaloc.py — Cliente Tlaloc (validación CURP ante RENAPO).

Documentación: https://www.tlaloc.sh/es/services/curp.html
Tier gratis: sandbox sin API key
Tier pago: $0.50 MXN / consulta

Endpoint principal:
  GET https://api.tlaloc.sh/mx/v1/curp?curp={curp}
  Headers: Authorization: Bearer tlmx_xxxx
"""

from __future__ import annotations

from typing import Any

from .base import BaseProvider, ProviderError, normalize_curp


def _parsear_claves(valor: str) -> list:
    """Separa una o varias llaves.

    El usuario carga 10 claves de Tlaloc para irlas rotando; en el `.env` viajan en una
    sola variable separadas por comas (o espacios, punto y coma, saltos de línea), porque
    repetir `TLALOC_API_KEY=` sólo conserva la última. Se deduplican y se descartan
    fragmentos vacíos o demasiado cortos para ser una llave.
    """
    import re as _re
    if not valor:
        return []
    vistas, salida = set(), []
    for parte in _re.split(r"[,\s;]+", valor.strip()):
        parte = parte.strip()
        if parte and parte not in vistas and len(parte) >= 8:
            vistas.add(parte)
            salida.append(parte)
    return salida


class TlalocClient(BaseProvider):
    """Cliente para validación de CURP contra RENAPO vía Tlaloc.

    Soporta VARIAS llaves con rotación: al recibir una llave rechazada (401/403) o una
    cuenta sin saldo (402) pasa a la siguiente y repite la consulta, de modo que las 10
    llaves cargadas se consumen una tras otra sin intervención. La rotación vive en el
    proceso: el cliente se cachea por usuario en el servidor, así que la posición se
    conserva entre llamadas; un reinicio sólo reintenta la primera una vez.
    """

    def __init__(self, api_key: str = None, timeout: int = 60):
        self._claves = _parsear_claves(api_key)
        self._idx = 0
        self._agotadas = set()  # índices con 401/402/403 vistos en este proceso
        super().__init__(
            name="tlaloc",
            api_key=self._claves[0] if self._claves else api_key,
            base_url="https://api.tlaloc.sh/mx/v1",
            timeout=timeout,
            retries=0,  # Tlaloc es lento pero no queremos reintentar
        )

    def clave_activa(self) -> str:
        """Número (1-based) de la llave en uso, para trazas — nunca la llave misma."""
        return f"{self._idx + 1}/{len(self._claves)}" if self._claves else "0/0"

    def _request(self, method: str, path: str, params: dict = None,
                 data: dict = None, json: dict = None):
        if len(self._claves) <= 1:
            return super()._request(method, path, params=params, data=data, json=json)

        pendientes = [i for i in range(len(self._claves)) if i not in self._agotadas]
        if not pendientes:
            # Todas agotadas: se reintenta desde la actual por si alguna ya se recargó.
            self._agotadas.clear()
            pendientes = list(range(len(self._claves)))
        pendientes.sort(key=lambda i: (i - self._idx) % len(self._claves))

        ultimo = None
        for i in pendientes:
            self._idx = i
            self.session.headers["Authorization"] = f"Bearer {self._claves[i]}"
            try:
                return super()._request(method, path, params=params, data=data, json=json)
            except ProviderError as e:
                if e.status in (401, 402, 403):
                    self._agotadas.add(i)
                    ultimo = e
                    import sys as _sys
                    print(f"[tlaloc] llave {i + 1}/{len(self._claves)} sin servicio "
                          f"(HTTP {e.status}); rota a la siguiente", file=_sys.stderr)
                    continue
                raise
        raise ultimo or ProviderError("tlaloc", "sin llaves utilizables")

    def validate_curp(self, curp: str) -> dict:
        """Valida una CURP contra RENAPO.

        Returns:
            dict con datos de RENAPO o dict con error.
            {
                "valid": bool,
                "curp": str,
                "nombres": str,
                "primerApellido": str,
                "segundoApellido": str,
                "sexo": str,
                "fechaNacimiento": str,
                "nacionalidad": str,
                "entidad": str,
                "docProbatorio": dict,
                "raw": dict,
            }
        """
        curp_clean = normalize_curp(curp)
        if len(curp_clean) != 18:
            raise ProviderError("tlaloc", f"CURP inválida (longitud {len(curp_clean)})")

        try:
            r = self._get("/curp", params={"curp": curp_clean})
        except ProviderError as e:
            if e.status == 404:
                return {"valid": False, "curp": curp_clean, "error": "no encontrada en RENAPO"}
            raise

        if not isinstance(r, dict):
            raise ProviderError("tlaloc", f"respuesta no es JSON: {type(r)}")

        return {
            "valid": r.get("statusCurp") in ("RCN", "RBC", "ACT"),
            "status": r.get("statusCurp"),
            "curp": r.get("curp", curp_clean),
            "nombres": r.get("nombres", ""),
            "primerApellido": r.get("primerApellido", ""),
            "segundoApellido": r.get("segundoApellido", ""),
            "sexo": r.get("sexo", ""),
            "fechaNacimiento": r.get("fechaNacimiento", ""),
            "nacionalidad": r.get("nacionalidad", ""),
            "entidad": r.get("entidad", ""),
            "claveEntidad": r.get("claveEntidad", ""),
            "docProbatorio": r.get("datosDocProbatorio", {}),
            "raw": r,
        }

    def validate_rfc(self, rfc: str, *, nombre: str = None,
                     codigo_postal: str = None) -> dict:
        """Valida un RFC contra el SAT (no es cálculo local: consulta en vivo).

        Documentación: https://www.tlaloc.sh/es/services/rfc.html

        Args:
            rfc: 12 o 13 caracteres
            nombre: opcional, valida nombre_razon_social contra el SAT
            codigo_postal: opcional, valida CP contra el SAT (3 validaciones
                que aplica el SAT al timbrar CFDI 4.0)

        Returns:
            {
                "valid": bool,            # RFC existe en padrón del SAT
                "accept_cfdi": bool,      # RFC es susceptible de recibir facturas
                "reason": str,            # mensaje del SAT
                "rfc": str,               # RFC normalizado
                "nombre_match": bool,     # si se proporcionó nombre
                "cp_match": bool,         # si se proporcionó CP
                "raw": dict,
            }
        """
        rfc_clean = rfc.strip().upper()
        if len(rfc_clean) not in (12, 13):
            raise ProviderError("tlaloc", f"RFC inválido (longitud {len(rfc_clean)})")

        params = {"rfc": rfc_clean}
        if nombre:
            params["nombre_razon_social"] = nombre.strip().upper()
        if codigo_postal:
            params["codigo_postal"] = codigo_postal.strip()

        try:
            r = self._get("/rfc", params=params)
        except ProviderError as e:
            if e.status == 404:
                return {"valid": False, "rfc": rfc_clean,
                        "accept_cfdi": False,
                        "reason": "RFC no encontrado en el SAT",
                        "error": "no existe en padrón"}
            raise

        if not isinstance(r, dict):
            raise ProviderError("tlaloc", f"respuesta no es JSON: {type(r)}")

        result = {
            "valid": bool(r.get("valid", False)),
            "accept_cfdi": bool(r.get("accept_cfdi", False)),
            "reason": r.get("reason", ""),
            "rfc": rfc_clean,
            "raw": r,
        }
        # verificar match de nombre y CP
        if nombre and "nombre_razon_social" in r:
            result["nombre_input"] = nombre.strip().upper()
            result["nombre_match"] = r["nombre_razon_social"] == nombre.strip().upper()
        if codigo_postal and "codigo_postal" in r:
            result["cp_input"] = codigo_postal.strip()
            result["cp_match"] = r["codigo_postal"] == codigo_postal.strip()
        return result

    def health(self) -> dict:
        """Verifica que la API key funcione y que la cuenta tenga saldo.

        2026-10-13 (2ª corrección): se sondea `/rfc` con un RFC de estructura inválida.
        Cualquier JSON de respuesta prueba llave y saldo, el proveedor contesta en ~14 s
        —y sin gastar la consulta de una persona real—, mientras que la ruta de «CURP no
        encontrada» del sondeo anterior se iba a más de 90 s porque el proveedor busca
        exhaustivamente antes de decir que no existe. Ese sondeo lento dejaba la
        integración en rojo con la cuenta en verde.
        """
        try:
            r = self._get("/rfc", params={"rfc": "AAAA000000XXX"})
            return {"ok": True, "respuesta": r}
        except ProviderError as e:
            msg = str(e)
            if "402" in msg or "Insufficient balance" in msg:
                return {"ok": False, "error": "Tlaloc sin saldo: la cuenta necesita recarga (HTTP 402)"}
            if "401" in msg or "403" in msg:
                return {"ok": False, "error": "Tlaloc rechazó la llave (HTTP 401/403)"}
            if "404" in msg:
                return {"ok": False, "error": f"endpoint de Tlaloc no encontrado: {msg[:120]}"}
            return {"ok": False, "error": msg[:200]}


# === helper de integración con config ===

def make_client_from_config() -> "TlalocClient | None":
    """Crea un cliente Tlaloc desde config.py. None si no hay API key."""
    try:
        from config import config
        if not config.tlaloc_api_key:
            return None
        return TlalocClient(config.tlaloc_api_key)
    except Exception:
        return None
