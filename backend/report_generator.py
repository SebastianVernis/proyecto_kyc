#!/usr/bin/env python3
"""report_generator.py — Genera reportes HTML premium con CheckID, Tlaloc, Singula, Apify y Redes Sociales.

Estructura:
  1. Portada (RFC, nombre, fecha, logo)
  2. Resumen ejecutivo (narrativa AI)
  3. Datos personales (padrón)
  4. Mapa de ubicación (sección completa con dirección y coordenadas)
  5. Identidad oficial (Tlaloc RENAPO)
  6. Situación fiscal y laboral (CheckID SAT/IMSS)
  7. Situación fiscal adicional (Singula SAT, fallback)
  8. Redes sociales (Social Media Finder — automático, solo coincidencias exactas)
  9. Observaciones, conclusiones y fuentes

Estilos: tipografía editorial, paleta corporativa oscura, tablas premium.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime
from typing import Any, Optional


REPORT_CSS = """
@page {
  size: letter;
  margin: 14mm 15mm 14mm 15mm;
  @bottom-center {
    content: "ARGOS OSINT · Confidential · Página " counter(page) " de " counter(pages);
    font-size: 7.5pt;
    color: #9ca3af;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
}
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  margin: 0; padding: 0;
  /* Blanco, no gris: una sección corta no llena la hoja, y con fondo gris el
     sobrante se veía como un recuadro vacío al final de la página. */
  color: #1a1d24; background: #ffffff;
  font-size: 10pt; line-height: 1.45;
}
.cover {
  height: 100vh; display: flex; flex-direction: column;
  background: linear-gradient(135deg, #0f1115 0%, #1a1d24 60%, #232730 100%);
  color: #e6e8ec; padding: 36px 44px; page-break-after: always;
  position: relative;
}
.cover::after {
  content: ""; position: absolute; bottom: 0; left: 0; right: 0; height: 6px;
  background: linear-gradient(90deg, #4f8cff 0%, #6ee7b7 50%, #facc15 100%);
}
.cover .brand {
  display: flex; align-items: center; gap: 12px;
  border-bottom: 1px solid #2c313c; padding-bottom: 14px; margin-bottom: 24px;
}
.cover .brand-mark {
  width: 38px; height: 38px; border-radius: 8px;
  background: linear-gradient(135deg, #4f8cff 0%, #6ee7b7 100%);
  display: flex; align-items: center; justify-content: center;
  font-weight: 700; font-size: 17px; color: #0f1115;
}
.cover .brand-name { font-size: 15px; font-weight: 600; letter-spacing: 0.5px; }
/* Lockup de marca embebido en base64: el dossier se comparte fuera del servidor y
   una ruta relativa llegaría rota. El alto se fija para que no dependa del original. */
.cover .brand-logo { height: 30px; width: auto; display: block; }
.cover .brand-sub { font-size: 10px; color: #8a93a6; margin-top: 2px; }
.cover .doc-type {
  font-size: 10px; color: #6ee7b7; text-transform: uppercase;
  letter-spacing: 2px; margin-top: auto; margin-bottom: 6px;
}
.cover h1 {
  font-size: 32px; font-weight: 700; margin: 0 0 4px 0;
  letter-spacing: -0.5px; line-height: 1.1;
}
.cover .subject {
  font-size: 14px; color: #8a93a6; margin-bottom: 24px;
}
.cover .meta-grid {
  display: grid; grid-template-columns: 1fr 1fr; gap: 14px 20px;
  background: rgba(255,255,255,0.04); padding: 16px 20px; border-radius: 10px;
  border: 1px solid #2c313c;
}
.cover .meta-grid .k {
  font-size: 9px; color: #8a93a6; text-transform: uppercase; letter-spacing: 1px;
}
.cover .meta-grid .v { font-size: 12px; color: #e6e8ec; font-weight: 500; margin-top: 2px; }
.cover .footer {
  font-size: 9px; color: #8a93a6; margin-top: 24px;
  display: flex; justify-content: space-between; align-items: center;
}
.cover .confidential {
  background: #ef4444; color: #fff; padding: 3px 8px; border-radius: 4px;
  font-size: 8px; font-weight: 600; letter-spacing: 1.5px;
}
.page {
  background: #fff; padding: 24px 34px; margin: 0;
  page-break-after: always;
  box-shadow: 0 0 0 1px #e5e7eb;
}
.page h2 {
  font-size: 20px; font-weight: 700; color: #0f1115; margin: 0 0 4px 0;
  border-bottom: 3px solid #4f8cff; padding-bottom: 8px;
  display: flex; align-items: center; gap: 10px;
}
.page h2 .badge {
  background: #4f8cff; color: #fff; padding: 2px 7px; border-radius: 4px;
  font-size: 9px; font-weight: 600; letter-spacing: 0.5px;
}
.page h2 .num {
  background: #0f1115; color: #6ee7b7; padding: 2px 7px; border-radius: 4px;
  font-size: 10px; font-weight: 700;
}
.page h3 {
  font-size: 13px; font-weight: 600; color: #1a1d24; margin: 14px 0 6px 0;
  text-transform: uppercase; letter-spacing: 0.5px;
}
.narrative {
  font-size: 11px; line-height: 1.6; color: #1a1d24;
  background: #f8fafc; padding: 16px 20px; border-left: 4px solid #4f8cff;
  border-radius: 0 8px 8px 0; margin: 10px 0;
}
.narrative p { margin: 0 0 8px 0; }
.narrative p:last-child { margin-bottom: 0; }
table {
  width: 100%; border-collapse: collapse; margin: 8px 0;
  background: #fff; border: 1px solid #e5e7eb; border-radius: 6px;
  overflow: hidden; font-size: 10pt;
}
th {
  background: #0f1115; color: #e6e8ec; padding: 8px 12px;
  text-align: left; font-weight: 600; font-size: 9pt;
  text-transform: uppercase; letter-spacing: 0.5px;
}
td { padding: 7px 12px; border-bottom: 1px solid #f3f4f6; vertical-align: top; }
tr:nth-child(even) td { background: #fafbfc; }
tr:last-child td { border-bottom: none; }
td.k { color: #6b7280; font-weight: 500; width: 32%; }
td.v { color: #1a1d24; font-weight: 500; }
.alert {
  padding: 10px 14px; border-radius: 6px; margin: 8px 0;
  font-size: 10px; display: flex; gap: 8px; align-items: start;
}
.alert-warn { background: #fef3c7; border-left: 3px solid #f59e0b; color: #92400e; }
.alert-ok { background: #d1fae5; border-left: 3px solid #10b981; color: #065f46; }
.alert-err { background: #fee2e2; border-left: 3px solid #ef4444; color: #991b1b; }
.alert-info { background: #dbeafe; border-left: 3px solid #3b82f6; color: #1e40af; }
.cfe-fallback-table {
  width: 100%; border-collapse: collapse; margin: 8px 0 0;
  font-size: 9px;
}
.cfe-fallback-table th, .cfe-fallback-table td {
  padding: 4px 6px; border-bottom: 1px solid #e5e7eb;
  text-align: left;
}
.cfe-fallback-table th {
  background: #f3f4f6; font-weight: 600;
}
.cfe-fallback-table .hint {
  font-size: 8px; color: #6b7280; margin-top: 4px;
}
.alert strong { font-weight: 700; }
.network-grid {
  display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 8px 0;
}

/* 2026-08-20: sección 04d — listado REPUVE sin mapa */
ul.repuve-list { list-style: none; padding: 0; margin: 8px 0 0; }
li.repuve-item {
  background: #fafafa;
  border: 1px solid #e5e7eb;
  border-left: 4px solid #6366f1;
  border-radius: 6px;
  padding: 10px 14px;
  margin-bottom: 8px;
  font-size: 10pt;
}
.repuve-vehiculo { font-size: 10.5pt; margin-bottom: 4px; }
.repuve-vehiculo strong { color: #1f2937; }
.repuve-direccion { color: #374151; margin: 2px 0; }
.repuve-propietario { color: #6b7280; font-size: 9pt; margin-top: 2px; }
.network-card {
  background: #f8fafc; border: 1px solid #e5e7eb; border-radius: 8px;
  padding: 10px 12px; border-left: 3px solid #4f8cff;
}
.network-card .plat {
  font-size: 10px; font-weight: 700; color: #1a1d24;
  text-transform: uppercase; letter-spacing: 0.5px;
}
.network-card .url {
  font-size: 9px; color: #4f8cff; word-break: break-all; margin-top: 3px;
  text-decoration: none;
}
.network-card .name { font-size: 9px; color: #6b7280; margin-top: 2px; }
.network-card .bio { font-size: 8px; color: #9ca3af; margin-top: 2px; font-style: italic; }
.network-card .followers { font-size: 8px; color: #10b981; margin-top: 2px; font-weight: 600; }
.section-intro {
  font-size: 10px; color: #6b7280; font-style: italic;
  margin: 0 0 10px 0; line-height: 1.5;
}
.tag {
  display: inline-block; background: #e5e7eb; color: #1a1d24;
  padding: 2px 7px; border-radius: 10px; font-size: 8px;
  font-weight: 600; margin-right: 3px; text-transform: uppercase;
  letter-spacing: 0.3px;
}
.tag.fiscal { background: #fef3c7; color: #92400e; }
.tag.id { background: #dbeafe; color: #1e40af; }
.tag.social { background: #fce7f3; color: #9d174d; }
.tag.pad { background: #e0e7ff; color: #3730a3; }
.tag.checkid { background: #10b981; color: #ffffff; }
.tag.black { background: #1f2937; color: #f9fafb; }
.sources-list {
  list-style: none; padding: 0; margin: 6px 0;
  display: grid; grid-template-columns: 1fr 1fr; gap: 5px;
}
.sources-list li {
  background: #f8fafc; padding: 6px 10px; border-radius: 4px;
  font-size: 9px; color: #4b5563; border: 1px solid #f3f4f6;
}
.sources-list li strong { color: #1a1d24; }
.kpi-row {
  display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; margin: 10px 0;
}
.kpi {
  background: #0f1115; color: #e6e8ec; padding: 12px 14px;
  border-radius: 8px; border-left: 3px solid #6ee7b7;
}
.kpi .kpi-k {
  font-size: 8px; color: #8a93a6; text-transform: uppercase; letter-spacing: 1px;
}
.kpi .kpi-v {
  font-size: 16px; font-weight: 700; color: #6ee7b7; margin-top: 3px;
}
.kpi.amber { border-left-color: #facc15; }
.kpi.amber .kpi-v { color: #facc15; }
.kpi.red { border-left-color: #ef4444; }
.kpi.red .kpi-v { color: #ef4444; }

/* === Mapa (sección completa) === */
.map-section {
  margin: 0;
}
.map-address-block {
  background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 8px;
  padding: 14px 18px; margin-bottom: 12px;
}
.map-address-block .addr-line {
  font-size: 11px; color: #1a1d24; margin-bottom: 3px;
}
.map-address-block .addr-line:last-child { margin-bottom: 0; }
.map-address-block .addr-label {
  font-size: 8px; color: #6b7280; text-transform: uppercase; letter-spacing: 0.5px;
  margin-right: 6px;
}
.map-address-block .addr-value {
  font-weight: 600; color: #0f1115;
}
.map-coords {
  font-size: 9px; color: #6b7280; margin-top: 6px;
  font-family: monospace;
}
.map-container {
  margin: 12px 0;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  overflow: hidden;
  background: #f8fafc;
}
.map-container img {
  width: 100%;
  height: auto;
  display: block;
}
.map-caption {
  font-size: 8.5px; color: #6b7280; padding: 6px 10px;
  background: #f8fafc; border-top: 1px solid #e5e7eb;
  text-align: center;
}
.map-marker-row {
  display: flex; gap: 8px; align-items: center;
  margin-bottom: 8px; font-size: 9px; color: #6b7280;
}
.map-marker-row .pin {
  width: 10px; height: 10px; border-radius: 50%;
  background: #ef4444; flex-shrink: 0;
}
.map-meta {
  list-style: none;
  padding: 8px 12px;
  margin: 8px 0;
  background: #f8fafc;
  border-left: 3px solid #6366f1;
  border-radius: 4px;
  font-size: 9.5pt;
}
.map-meta li {
  padding: 2px 0;
  color: #1f2937;
}
.source-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 8.5pt;
  font-weight: 600;
  text-transform: uppercase;
  vertical-align: middle;
  margin-left: 4px;
}
.source-local { background: #10b981; color: #fff; }
.source-public { background: #3b82f6; color: #fff; }
.fuente-tag {
  background: #6366f1;
  color: #fff;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 8.5pt;
  margin-left: 6px;
}
.badge.fuente-padron,
.badge.fuente-cfe,
.badge.fuente-att,
.badge.fuente-telcel,
.badge.fuente-imss,
.badge.fuente-repuve,
.badge.fuente-empleadores,
.badge.fuente-sepomex,
.badge.fuente-checkid {
  background: #6366f1;
  color: #fff;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 9pt;
  margin-right: 4px;
}

/* ===== Alcance, límites y método (2026-10-13) ===== */
/* Píldoras de estado: hacen visible de un golpe qué fuente trajo datos, cuál no
   aportó nada y cuál simplemente no cubre a la persona. */
.pill {
  display: inline-block; padding: 2px 8px; border-radius: 999px;
  font-size: 8pt; font-weight: 600; letter-spacing: .3px; white-space: nowrap;
}
.pill-ok { background: #d1fae5; color: #065f46; }
.pill-none { background: #f9fafb; color: #6b7280; border: 1px solid #e5e7eb; }
.pill-nada { background: #e5e7eb; color: #374151; }
.pill-gap { background: #fef3c7; color: #92400e; }
.pill-fail { background: #fee2e2; color: #991b1b; }
.pill-inf { background: #e0e7ff; color: #3730a3; }

/* Cifras alineadas a la derecha y con ancho fijo: en una columna de cantidades el
   ojo compara mal cuando los dígitos no se apilan. */
th.num, td.num {
  text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap;
}

ul.limites { margin: 6px 0 10px 0; padding-left: 20px; font-size: 10pt; line-height: 1.5; }
ul.limites li { margin-bottom: 6px; }
ul.limites li strong { color: #0f1115; }

@media print {
  .page { box-shadow: none; }
  table, tr, .alert, .narrative, .network-card, .repuve-vehiculo { page-break-inside: avoid; }
  h2, h3 { page-break-after: avoid; }
  /* La portada se dimensiona con 100vh, que en papel puede dejar una hoja en
     blanco: en impresión se fija una altura que cabe en la caja de la página. */
  .cover { height: 246mm; }
  a { color: inherit; text-decoration: none; }
}
"""


_LOGO_URI: Optional[str] = None


def _logo_data_uri(nombre: str = "argos-osint_horizontal_mono-blanco.png") -> str:
    """Marca ARGOS OSINT embebida como data URI.

    Va embebida y no enlazada para que el dossier y su PDF viajen autocontenidos: el
    archivo se comparte fuera del servidor y un <img> con ruta relativa llegaría roto.
    """
    global _LOGO_URI
    if _LOGO_URI is None:
        import base64
        from pathlib import Path as _P
        candidatas = [
            _P("/app/frontend/assets") / nombre,                       # dentro del contenedor
            _P(__file__).resolve().parent.parent / "frontend" / "assets" / nombre,
        ]
        _LOGO_URI = ""
        for ruta in candidatas:
            try:
                _LOGO_URI = "data:image/png;base64," + base64.b64encode(ruta.read_bytes()).decode()
                break
            except Exception:
                continue
    return _LOGO_URI


def _esc(s: Any) -> str:
    """Escapa HTML."""
    if s is None:
        return "—"
    s = str(s)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&#39;"))


def _fmt_dict(d: dict) -> str:
    """Formatea un dict anidado como tabla HTML de dos columnas."""
    if not d:
        return ""
    rows = ""
    for k, v in d.items():
        if v is None or v == "":
            continue
        val = _esc(v)
        if isinstance(v, (list, dict)):
            val = f"<pre style='font-size:9px;white-space:pre-wrap;'>{_esc(json.dumps(v, ensure_ascii=False, default=str))}</pre>"
        rows += f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{val}</td></tr>"
    return f"<table>{rows}</table>" if rows else ""


def _nl2p(text: str) -> str:
    """Convierte saltos de línea en <p>."""
    if not text:
        return "<p>—</p>"
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    return "".join(f"<p>{_esc(p)}</p>" for p in paragraphs)


def _build_direccion(sujeto: dict) -> str:
    """Construye dirección legible desde datos del padrón.

    Usa el layout canónico de normalizar_direccion (tipos de vialidad y
    asentamiento expandidos, municipio resuelto desde claves INE); si el
    normalizador no produce nada, cae al armado manual original.
    """
    try:
        import normalizar_direccion as N
        canon = N.normalizar_direccion(
            calle=sujeto.get("calle"), ext=sujeto.get("ext"),
            int_=sujeto.get("interior") or sujeto.get("int"),
            colonia=sujeto.get("colonia"), cp=sujeto.get("cp"),
            municipio=sujeto.get("municipio_nombre"),
            entidad=sujeto.get("estado_nombre"),
            e=sujeto.get("e"), m=sujeto.get("m"),
        )
        if canon.get("direccion_completa"):
            return canon["direccion_completa"]
    except Exception:
        pass
    partes = []
    calle = (sujeto.get("calle") or "").strip()
    ext = str(sujeto.get("ext") or "").strip()
    interior = str(sujeto.get("interior") or "").strip()

    if calle:
        num = ext or "S/N"
        partes.append(f"{calle} {num}")
        if interior:
            partes.append(f"Int. {interior}")
    colonia = (sujeto.get("colonia") or "").strip()
    if colonia:
        partes.append(colonia)
    municipio = (sujeto.get("municipio_nombre") or "").strip()
    if municipio:
        partes.append(municipio)
    estado = (sujeto.get("estado_nombre") or "").strip()
    if estado:
        partes.append(estado)
    cp = str(sujeto.get("cp") or "").strip()
    if cp and cp != "00000":
        partes.append(f"CP {cp[:5]}")
    return ", ".join(partes) if partes else "—"


def _resumen_sin_ia(subject_data: dict, inteligencia_data: dict | None) -> str:
    """Resumen ejecutivo determinista, sin modelo de lenguaje.

    Existe porque el hueco de la narrativa IA no puede quedar en blanco: el PDF
    se entrega igual y un recuadro vacío se lee como «el reporte falló». Aquí se
    redacta con los datos que sí llegaron.
    """
    nombre = (subject_data.get("nombre_completo")
              or " ".join(p for p in (subject_data.get("nombre"),
                                      subject_data.get("paterno"),
                                      subject_data.get("materno")) if p).strip()
              or "El sujeto")
    datos = []
    if subject_data.get("curp"):
        datos.append("CURP " + str(subject_data["curp"]))
    if subject_data.get("rfc"):
        datos.append("RFC " + str(subject_data["rfc"]))
    dom = _build_direccion(subject_data)
    if dom:
        datos.append("domicilio " + dom)

    partes = []
    parrafo = f"<p><b>{_esc(nombre)}</b> quedó identificado en el Padrón Electoral Federal (INE)"
    if datos:
        parrafo += ", con " + _esc(", ".join(datos))
    parrafo += (". En la tabla «Estado de las Fuentes» de abajo aparece qué se consultó: "
                "una fuente marcada como «No consultado» simplemente no se ejecutó en esta "
                "corrida — no es un hallazgo negativo sobre el sujeto.</p>")
    partes.append(parrafo)

    intel = inteligencia_data if isinstance(inteligencia_data, dict) else {}
    if intel.get("dossier_sujetos"):
        d = intel.get("dictamen_conclusivo") or {}
        partes.append(
            "<p><b>Motor de inteligencia relacional.</b> Se auditaron "
            f"{intel.get('total_sujetos_auditados', 0)} sujetos: "
            f"{intel.get('total_familiares_consanguineos', 0)} del núcleo consanguíneo, "
            f"{intel.get('total_convivientes_inmueble', 0)} convivientes del mismo predio, "
            f"{intel.get('total_vecinos_misma_calle', 0)} vecinos de la misma vialidad y "
            f"{len(intel.get('servicios_cfe_inmueble') or [])} suministros CFE en el domicilio "
            "declarado. El desglose, con la evidencia de cada vínculo, está en la sección 08b.</p>")
        dictamen = " · ".join(_esc(str(v)) for v in (
            d.get("estatus_identidad"), d.get("nivel_riesgo_kyc"),
            d.get("alertas_fiscales_69_69b")) if v)
        if dictamen:
            partes.append("<p><b>Dictamen.</b> " + dictamen + "</p>")
    else:
        partes.append("<p><b>Este expediente no incluye el análisis relacional.</b> Para que "
                      "lleve el cruce de domicilio, parentesco y CFE (sección 08b), genere el "
                      "dossier completo desde el expediente del sujeto: ese paso es el que "
                      "ejecuta el motor.</p>")
    return "".join(partes)


def _render_inteligencia_section(data):
    """Renderiza la sección 'Inteligencia Integral' del reporte.

    Incluye:
    - Dictamen conclusivo (estatus de identidad, nivel de riesgo, alertas fiscales)
    - Mapeo domicilio CFE (servicios + matches contra padrón)
    - Convivientes del domicilio (mismo calle + CP + número exterior)
    - Familiares consanguíneos (patronímica biparental en Padrón INE)
    - Vecinos del mismo vialidad + CP
    - Apellido compartido (tíos lejanos, entidad completa)

    Si `data` es None o tiene un error, devuelve cadena vacía (sin sección).
    """
    if not data or not isinstance(data, dict):
        return ""
    if "error" in data and "dossier_sujetos" not in data:
        # Motor de IA falló. Mostrar aviso discreto.
        return f"""
<section class="page">
  <h2><span class="num">08b</span> Inteligencia Integral</h2>
  <p class="section-intro">No se pudo ejecutar el motor de inteligencia integral en este momento: <em>{_esc(str(data['error'])[:200])}</em></p>
</section>
"""
    dictamen = data.get("dictamen_conclusivo", {}) or {}
    servicios_cfe = data.get("servicios_cfe_inmueble", []) or []
    dossier = data.get("dossier_sujetos", []) or []
    totales = {
        "familiares": data.get("total_familiares_consanguineos", 0),
        "convivientes": data.get("total_convivientes_inmueble", 0),
        "vecinos": data.get("total_vecinos_misma_calle", 0),
        "apellido": data.get("total_apellido_compartido", 0),
    }

    # 1. Bloque de dictamen
    dictamen_html = f"""
<div class="kv">
  <div><div class="k">Identidad</div><div class="v">{_esc(dictamen.get('estatus_identidad') or '—')}</div></div>
  <div><div class="k">Nivel de Riesgo KYC</div><div class="v"><b>{_esc(dictamen.get('nivel_riesgo_kyc') or '—')}</b></div></div>
  <div><div class="k">Alertas Fiscales 69/69-B</div><div class="v">{_esc(dictamen.get('alertas_fiscales_69_69b') or '—')}</div></div>
  <div><div class="k">Dinámica Relacional</div><div class="v">{_esc(dictamen.get('dinamica_relacional') or '—')}</div></div>
</div>
"""

    # 2. Mapeo CFE (los servicios con su tipo de relación)
    cfe_rows = ""
    for s in servicios_cfe:
        tipo = s.get("tipo_relacion_titular") or "sin_match"
        score = s.get("score_match_titular") or 0.0
        curp_rel = s.get("titular_curp_relacionado") or "—"
        nombre_rel = s.get("titular_nombre_relacionado") or ""
        detalle = s.get("detalle_match_titular") or ""
        # Color según score
        if score >= 0.80:
            color = "#4ade80"  # verde
        elif score >= 0.50:
            color = "#facc15"  # amarillo
        else:
            color = "#94a3b8"  # gris
        cfe_rows += f"""
<tr>
  <td><span style="font-family:monospace;font-size:11px">{_esc(s.get('numero_servicio') or '')}</span></td>
  <td>{_esc(s.get('titular') or '—')}<br><small style="color:#64748b">{_esc(s.get('direccion') or '')}, {_esc(s.get('colonia') or '')}, CP {_esc(s.get('cp') or '')}</small></td>
  <td><span style="color:{color};font-weight:bold">{_esc(tipo)}</span> <span style="color:#94a3b8;font-size:10px">(score {score:.2f})</span></td>
  <td>{_esc(nombre_rel or '—')}<br><small style="font-family:monospace;color:#94a3b8">{_esc(curp_rel)}</small></td>
  <td><small style="color:#94a3b8">{_esc(detalle[:150] or '')}</small></td>
</tr>
"""

    cfe_section_html = ""
    if servicios_cfe:
        cfe_section_html = f"""
<h3>Mapeo Domicilio → CFE → Parentesco</h3>
<p class="section-intro">{len(servicios_cfe)} servicio(s) CFE detectado(s) en el domicilio del sujeto. Se contrastó cada titular CFE contra Padrón INE (sujeto central + familiares consanguíneos + convivientes del domicilio + vecinos de la vialidad + personas con apellido compartido en la entidad).</p>
<table style="width:100%;border-collapse:collapse;font-size:11px;margin-top:8px">
  <thead>
    <tr style="background:#1e293b;color:#f1f5f9;text-align:left">
      <th style="padding:6px"># Servicio</th>
      <th style="padding:6px">Titular CFE</th>
      <th style="padding:6px">Relación con sujeto</th>
      <th style="padding:6px">Match encontrado</th>
      <th style="padding:6px">Detalle</th>
    </tr>
  </thead>
  <tbody>{cfe_rows}</tbody>
</table>
"""

    # 3. Convivientes y Familiares del padrón (dossier)
    def render_sujetes(rows, titulo, icono):
        if not rows:
            return ""
        items = ""
        for s in rows[:15]:  # cap a 15 por página
            idt = s.get("identidad", {}) or {}
            dictamen_s = (s.get("dictamen_analitico") or "")[:300]
            items += f"""
<div style="border:1px solid #334155;border-radius:6px;padding:10px;margin-bottom:8px;background:#0f172a">
  <div><strong>{_esc(idt.get('nombre_completo') or idt.get('curp') or s.get('id') or '—')}</strong>
    {('<span style="font-family:monospace;color:#64748b;font-size:11px;margin-left:6px">' + _esc(idt.get('curp')) + '</span>') if idt.get('curp') else ''}
    <span style="float:right;background:#1e293b;color:#38bdf8;font-size:10px;padding:2px 6px;border-radius:4px">{_esc(s.get('categoria') or '')}</span>
  </div>
  <div style="color:#94a3b8;font-size:11px;margin-top:4px">{_esc(idt.get('calle') or '')} #{_esc(idt.get('ext') or '')}, {_esc(idt.get('colonia') or '')}, CP {_esc(idt.get('cp') or '')}, {_esc(idt.get('estado') or '')}</div>
  {('<div style="color:#cbd5e1;font-size:11px;margin-top:4px;font-style:italic"><b>Origen:</b> ' + _esc(s.get('relacion_origen') or '') + '</div>') if s.get('relacion_origen') else ''}
  {('<div style="color:#cbd5e1;font-size:11px;margin-top:4px;background:#1e293b;padding:6px 8px;border-left:3px solid #0284c7;border-radius:3px">' + _esc(dictamen_s) + '</div>') if dictamen_s else ''}
</div>
"""
        if len(rows) > 15:
            items += f'<div style="color:#94a3b8;font-size:11px;font-style:italic;margin-bottom:12px">... y {len(rows) - 15} más.</div>'
        return f"""
<h3>{icono} {titulo} ({len(rows)})</h3>
{items}
"""

    convivientes_rows = [s for s in dossier if (s.get("categoria") or "").startswith("Conviviente")]
    familiares_rows = [s for s in dossier if (s.get("categoria") or "").startswith("Núcleo")]
    vecinos_rows = [s for s in dossier if (s.get("categoria") or "").startswith("Vecino")]
    apellido_rows = [s for s in dossier if (s.get("categoria") or "").startswith("Apellido")]
    cfe_dossier_rows = [s for s in dossier if (s.get("categoria") or "").startswith("Titular")]

    return f"""
<section class="page">
  <h2><span class="num">08b</span> Inteligencia Integral — Domicilio, Parentesco y Banca</h2>
  <p class="section-intro">Análisis cruzado del sujeto contra Padrón Electoral Federal (INE), servicios CFE en el domicilio y bases bancarias/telefónicas. Identifica convivientes del predio, familiares consanguíneos (mismo biparental en el padrón), vecinos del vialidad, y titulares de servicios públicos/privados que coinciden con el sujeto o sus allegados.</p>

  <h3>Dictamen de Inteligencia</h3>
  {dictamen_html}

  {cfe_section_html}

  {render_sujetes(convivientes_rows, "Convivientes del Domicilio", "🏠")}
  {render_sujetes(familiares_rows, "Familiares Consanguíneos (Padrón INE)", "🧬")}
  {render_sujetes(vecinos_rows, "Vecinos de la Misma Vialidad", "🏘️")}
  {render_sujetes(apellido_rows, "Apellido Compartido (Entidad)", "👥")}
  {render_sujetes(cfe_dossier_rows, "Titulares de Suministro CFE", "⚡")}
</section>
"""


def _pill(estado: str) -> str:
    """Píldora de estado para la tabla de presencia por fuente."""
    mapa = {
        "con_datos": ("pill-ok", "con datos"),
        "sin_resultado": ("pill-nada", "sin resultado"),
        "sin_cobertura": ("pill-gap", "sin cobertura"),
        "fallida": ("pill-fail", "consulta fallida"),
        "no_consultada": ("pill-none", "no consultada"),
        "inferido": ("pill-inf", "inferido"),
        "aproximado": ("pill-gap", "aproximado"),
    }
    cls, txt = mapa.get(estado, ("pill-none", estado))
    return f'<span class="pill {cls}">{txt}</span>'


def _estado_fuente(dato: dict | None) -> str:
    """Clasifica el resultado de una fuente externa a partir de lo que ella misma dice."""
    if not isinstance(dato, dict) or not dato:
        return "no_consultada"
    for clave in ("error", "err", "mensaje_error"):
        if dato.get(clave):
            return "fallida"
    if any(dato.get(k) for k in ("exitoso", "valid", "ok", "found", "encontrado")):
        return "con_datos"
    return "sin_resultado"


def _render_alcance_y_limites(subject_data: dict, enrichment: dict,
                              extra_maps: Optional[list] = None,
                              non_matched_addresses: Optional[list] = None,
                              repuve_addresses: Optional[list] = None,
                              actas_anexos: Optional[list] = None,
                              inteligencia_data: Optional[dict] = None) -> str:
    """Sección de alcance: qué fuente devolvió algo y cuál no, qué es inferido o
    aproximado, qué límites tienen las fuentes y qué cerraría cada hueco.

    Antes de esta sección el dossier decía «Limitaciones del Reporte» con un párrafo
    idéntico en todos los documentos, así que un cero por falta de cobertura se leía
    igual que un cero por inexistencia.
    """
    enrichment = enrichment or {}
    extra_maps = extra_maps or []
    non_matched_addresses = non_matched_addresses or []
    repuve_addresses = repuve_addresses or []
    actas_anexos = actas_anexos or []
    intel = inteligencia_data or {}

    # ── 1. Presencia por fuente, calculada con lo que devolvió cada una ──
    filas = []

    def agrega(fuente, que_busca, estado, nota):
        filas.append((fuente, que_busca, _pill(estado), nota))

    tiene_padron = bool(subject_data.get("nombre_completo") or subject_data.get("curp"))
    agrega("Padrón electoral (INE)", "Identidad, domicilio, sección y clave de elector",
           "con_datos" if tiene_padron else "sin_resultado",
           "Registro base del expediente: 88.4M de filas, consulta local")

    agrega("CheckID", "SAT (RFC, régimen fiscal) e IMSS (NSS, patrón)",
           _estado_fuente(enrichment.get("checkid")),
           "Consulta externa al momento de generar el dossier")

    agrega("Tlaloc", "RENAPO: validación de CURP",
           _estado_fuente(enrichment.get("tlaloc_curp")) if enrichment.get("tlaloc_curp")
           else _estado_fuente(enrichment.get("tlaloc_rfc")),
           "Consulta externa")

    agrega("Singula", "RFC validado, antecedentes, PEP y blacklist",
           _estado_fuente(enrichment.get("singula")),
           "Consulta externa, perfil por CURP")

    issste = enrichment.get("issste") or {}
    n_issste = issste.get("count") if isinstance(issste, dict) else None
    agrega("ISSSTE", "Padrón de empleados federales (2.7M)",
           ("con_datos" if (n_issste or 0) > 0 else
            "fallida" if issste.get("error") else
            "sin_resultado" if issste else "no_consultada"),
           "Sin RFC ni CURP en la base: se busca por nombre y apellidos")

    sm = enrichment.get("social_media") or {}
    n_sm = sm.get("total_encontrados") or 0
    agrega("Redes sociales (Apify)", "Presencia pública en 13 redes",
           ("con_datos" if n_sm else "fallida" if sm.get("error") else
            "sin_resultado" if sm else "no_consultada"),
           "Coincidencia exacta de nombre: no verifica identidad")

    # 2026-12-24: bundle INFONAVIT / Control Vehicular / Visa. Se busca por CURP,
    # RFC, NSS y teléfono; Visa no trae CURP ni RFC, así que ahí la coincidencia
    # es por teléfono y no prueba identidad por sí sola.
    def _fuente_local(clave: str, que_busca: str, nota: str):
        dato = enrichment.get(clave) or {}
        n = dato.get("total") or dato.get("count") or 0
        agrega(clave.replace("_", " ").title(), que_busca,
               ("con_datos" if n else
                "fallida" if dato.get("error") else
                "sin_resultado" if dato else "no_consultada"),
               nota)

    _fuente_local(
        "infonavit", "Crédito de vivienda: RFC, CURP, NSS, teléfono propio y de referencia, domicilio",
        "27.4M registros; el domicilio y el segundo teléfono vienen en ~17% de las filas")
    _fuente_local(
        "control_vehicular", "Trámite de licencia: CURP, RFC, teléfonos, domicilio y datos de salud declarados",
        "57 mil registros; los datos de salud son declaración del trámite, no diagnóstico")
    _fuente_local(
        "visa", "Solicitudes de visa: nombre, domicilio y teléfono",
        "169 mil registros sin CURP ni RFC: se busca por teléfono y la coincidencia no prueba identidad")

    servicios = intel.get("servicios_cfe_inmueble") or []
    cfe_fallback = [m for m in extra_maps if (m.get("cfe_fallback") or {}).get("rows")]
    agrega("CFE", "Suministros eléctricos a nombre del sujeto o del inmueble",
           "con_datos" if (servicios or cfe_fallback) else "sin_resultado",
           "El código postal viene vacío en la mayoría de sus registros: se busca por zona y calle")

    agrega("REPUVE", "Vehículos registrados a su nombre",
           "con_datos" if repuve_addresses else "sin_resultado",
           "No tiene columna de código postal: se busca por propietario o municipio")

    agrega("Registro Civil", "Actas de nacimiento y matrimonio",
           "con_datos" if actas_anexos else "no_consultada",
           "Depende de un proveedor externo; si no responde, no hay dato (anexo de actas)")

    # Lista nominal 2018: es el único caso de «sin cobertura» del corpus y conviene
    # verlo en la tabla, porque un cero ahí NO significa que la persona no exista.
    # El corpus sólo trae 33 entidades; la clave `e` del padrón sigue el orden
    # alfabético de entidades (1 AGU … 32 ZAC).
    ENTIDADES_2018 = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 16, 18, 19, 24, 25, 26, 27, 28, 29, 30, 31, 32}
    try:
        e_clave = int(str(subject_data.get("e", "")).strip() or 0)
    except (TypeError, ValueError):
        e_clave = 0
    if e_clave:
        cubierta = e_clave in ENTIDADES_2018
        agrega("Lista nominal INE 2018", "Segunda fuente electoral por entidad",
               "no_consultada" if cubierta else "sin_cobertura",
               "El corpus la trae para 33 entidades" + ("" if cubierta else
               "; la entidad de residencia del sujeto no está entre ellas, así que su ausencia "
               "aquí no cuenta como indicio"))

    # ── 2. Domicilios: cuántos ubicados, cuántos sólo a nivel colonia y cuántos no ──
    total_dom = len(extra_maps) + len(non_matched_addresses)
    con_calle = len([m for m in extra_maps if m.get("lat") and (m.get("precision") or "calle") == "calle"])
    aprox = len([m for m in extra_maps if m.get("lat") and m.get("precision") == "colonia"])
    sin_mapa = len(non_matched_addresses)

    # ── 3. Límites conocidos de las fuentes (verificados en el corpus) ──
    limites = [
        "El padrón electoral <strong>no expone parentesco</strong>: todo vínculo familiar de este "
        "dossier es <em>inferido</em> por apellidos, domicilio compartido o teléfono en común, y así "
        "se marca en su sección.",
        "La lista nominal de 2018 cubre 33 esquemas estatales y <strong>no incluye Oaxaca</strong>: "
        "para un sujeto de esa entidad no existe segunda fuente electoral.",
        "La base de la CFE guarda el <strong>código postal vacío</strong> en la mayoría de sus "
        "registros y no trae fechas de alta ni de baja: una titularidad no se puede fechar.",
        "Los perfiles de redes sociales son <strong>coincidencias de nombre</strong>, no verificación "
        "de identidad; su ausencia no implica que la persona no exista en esas redes.",
        "Las bases son una <strong>fotografía</strong> sin fecha de corte uniforme: los datos pueden "
        "haber cambiado después de su captura.",
        "Las actas del Registro Civil y las validaciones externas (CheckID, Tlaloc, Singula) dependen "
        "de servicios de terceros: cuando no responden, este informe lo dice en lugar de omitirlo.",
    ]

    # ── 4. Qué cerraría cada hueco abierto ──
    cierres = []
    if sin_mapa:
        cierres.append(f"{sin_mapa} domicilio(s) no se pudieron ubicar: un recibo de luz o de agua "
                       f"del inmueble confirmaría la dirección y el número de servicio.")
    if aprox:
        cierres.append(f"{aprox} domicilio(s) quedaron ubicados sólo a nivel colonia: el número "
                       f"exterior exacto los llevaría a precisión de calle.")
    if not (n_issste or 0):
        cierres.append("No se localizó registro laboral: con el número de seguridad social o el "
                       "nombre del patrón se puede confirmar o descartar.")
    if not n_sm:
        cierres.append("No se localizaron perfiles sociales por nombre: un correo o un teléfono "
                       "del sujeto permiten la búsqueda por identificador.")
    if not actas_anexos:
        cierres.append("No hay actas anexadas: con la CURP y la entidad de registro se solicita el "
                       "acta de nacimiento y se confirman los vínculos que hoy van inferidos.")
    if not cierres:
        cierres.append("No quedaron huecos abiertos de los que este corpus pueda dar cuenta.")

    filas_html = "".join(
        f"<tr><td><strong>{_esc(f)}</strong></td><td>{_esc(q)}</td><td>{p}</td><td>{_esc(n)}</td></tr>"
        for f, q, p, n in filas)

    return f"""
<section class="page">
  <h2><span class="num">11</span> Alcance y Límites de la Evidencia</h2>
  <p class="section-intro">Qué devolvió cada fuente para <strong>este</strong> sujeto, qué dato es
  documentado y qué es inferido o aproximado, y qué no puede responder el corpus. Un «sin resultado»
  aquí significa que la fuente se consultó y no aportó nada; «sin cobertura» significa que la fuente
  no alcanza a esta persona y por tanto su ausencia no cuenta como indicio.</p>

  <h3>Presencia por fuente</h3>
  <table>
    <tr><th>Fuente</th><th>Qué aporta</th><th>Estado</th><th>Nota de la fuente</th></tr>
    {filas_html}
  </table>

  <h3>Domicilios y precisión de la ubicación</h3>
  <table>
    <tr><th>Concepto</th><th class="num">Cantidad</th><th>Lectura</th></tr>
    <tr><td>Domicilios recabados de todas las bases</td><td class="num">{total_dom}</td>
        <td>Padrón, banca, telefonía, CFE, laboral y vehicular</td></tr>
    <tr><td>Ubicados con precisión de calle</td><td class="num">{con_calle}</td>
        <td>Punto exacto sobre la vialidad</td></tr>
    <tr><td class="k">Ubicados sólo a nivel colonia</td><td class="num">{aprox}</td>
        <td>{_pill("aproximado")} referencia del centroide de la colonia, no del inmueble</td></tr>
    <tr><td>Sin ubicación posible</td><td class="num">{sin_mapa}</td>
        <td>Listados con su motivo en el anexo 04d: es un límite de las fuentes, no un dato faltante</td></tr>
  </table>

  <h3>Límites conocidos de las fuentes</h3>
  <ul class="limites">{''.join(f'<li>{t}</li>' for t in limites)}</ul>

  <h3>Qué cerraría cada hueco</h3>
  <ul class="limites">{''.join(f'<li>{t}</li>' for t in cierres)}</ul>
</section>
"""


def _render_nota_metodologica(subject_data: dict, enrichment: dict,
                              extra_maps: Optional[list] = None) -> str:
    """Cómo se buscó. Sin esto el lector no puede juzgar el alcance ni reproducirlo."""
    enrichment = enrichment or {}
    extra_maps = extra_maps or []
    geo_local = len([m for m in extra_maps if m.get("geocode_source") == "local"])
    geo_pub = len([m for m in extra_maps if m.get("geocode_source") == "public"])
    pasos = [
        "Corpus local de 90 bases y 149 tablas (≈888.7 millones de filas), consultadas "
        "<strong>siempre en lectura</strong>: ninguna búsqueda escribe en las fuentes.",
        "El sujeto se localiza primero en el padrón electoral, que es el único registro que trae "
        "identidad y domicilio juntos; de ahí salen su CURP y su clave de elector.",
        "Con el identificador en mano, el barrido se repite <strong>por identificador exacto</strong> "
        "(CURP, RFC, NSS) sobre todas las tablas, y por <strong>nombre compuesto</strong> como palabra "
        "completa: nunca con comodines, para que «Nogal» no caiga dentro de «Nogales» ni «Tobías» "
        "dentro de «Tovías».",
        "Los homónimos se descartan exigiendo el par de apellidos en la misma fila y en columnas de "
        "nombre de persona: los apellidos que aparecen en una dirección, una colonia o una razón "
        "social no cuentan como identidad.",
        "La CFE se consulta <strong>por zona y calle</strong>, nunca por colonia ni código postal, "
        "porque su campo de CP viene vacío y su nombre de titular llega truncado.",
        "Los domicilios se limpian antes de geocodificar: se separan calle, número e interior, y la "
        "colonia se resuelve con el código postal contra las tablas locales de asentamientos.",
        f"La geocodificación usa el servicio local primero y el público después ({geo_local} por la "
        f"vía local, {geo_pub} por la pública), respetando el límite de una consulta por segundo, con "
        "reintento y caché; la precisión obtenida (calle o colonia) se declara en el mapa.",
        "Las validaciones externas (CheckID, Tlaloc, Singula, Apify) se ejecutan al momento de generar "
        "el dossier y su respuesta se cita tal cual, incluido su error cuando lo hubo.",
        "Cada dato lleva la fuente que lo devolvió, y lo que no se pudo obtener se declara en la "
        "sección 11 en lugar de omitirse: un hueco explicado vale más que un dato sin origen.",
    ]
    return f"""
<section class="page">
  <h2><span class="num">12</span> Nota Metodológica</h2>
  <p class="section-intro">Cómo se hizo esta búsqueda, para que el alcance pueda juzgarse y la
  búsqueda pueda repetirse.</p>
  <ul class="limites">{''.join(f'<li>{t}</li>' for t in pasos)}</ul>
</section>
"""


def generate_subject_html(subject_data: dict, narrative: str = "",
                          enrichment: Optional[dict] = None,
                          map_image_base64: Optional[str] = None,
                          map_location: Optional[dict] = None,
                          checkid_map_image_base64: Optional[str] = None,
                          checkid_map_location: Optional[dict] = None,
                          checkid_cp: str = "",
                          extra_maps: Optional[list] = None,
                          repuve_addresses: Optional[list] = None,
                          non_matched_addresses: Optional[list] = None,
                          inteligencia_data: Optional[dict] = None,
                          actas_anexos: Optional[list] = None) -> str:
    """Genera el reporte HTML completo de un sujeto.

    Args:
        subject_data: datos del padrón (nombre, curp, rfc, etc.)
        narrative: texto narrativo generado por AI
        enrichment: dict con datos de Tlaloc, Singula, Apify, CheckID, social_media
        map_image_base64: imagen PNG del mapa en base64 (data URI) — padrón
        map_location: dict con {lat, lon, display_name, direccion} — padrón
        checkid_map_image_base64: mapa del CP que devuelve CheckID
        checkid_map_location: ubicación del CP de CheckID
        checkid_cp: CP que devuelve CheckID (para encabezado de la sección)
        extra_maps: lista de mapas adicionales de _generate_maps_for_addresses,
            cada uno con {titulo, fuente, direccion, cp, image_b64, lat, lon,
            display_name, geocode_source, metadata}. Cada uno se muestra en su
            propia sub-sección.
        repuve_addresses: 2026-08-20: direcciones REPUVE que NO se geocodifican
            (Nominatim no las resuelve bien); se muestran como listado sin mapa
            en sección 04d para que igual aparezcan en el reporte.
        non_matched_addresses: 2026-08-20: direcciones de CFE/ATT/TELCEL/etc.
            cuyo titular NO coincide 100% con el nombre del sujeto. Se muestran
            en la sección 04d junto con las REPUVE.
        actas_anexos: 2026-09-11: lista de actas ya obtenidas para el CURP
            del sujeto, cada una con {uuid, acta_type, con_folio, created_at,
            status, r2_key, r2_url}. Sólo `status='completed'` con r2_url
            genera anexos.
    """
    enrichment = enrichment or {}
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    nombre = _esc(subject_data.get("nombre_completo") or
                  f"{subject_data.get('nombre', '')} {subject_data.get('paterno', '')} {subject_data.get('materno', '')}".strip())
    curp = _esc(subject_data.get("curp", "—"))
    rfc = _esc(subject_data.get("rfc", "—"))
    folio = _esc(subject_data.get("folio", "—"))
    seccion = _esc(subject_data.get("seccion", "—"))

    # Fuentes
    checkid = enrichment.get("checkid", {}) or {}
    tlaloc_curp = enrichment.get("tlaloc_curp", {}) or {}
    tlaloc_rfc = enrichment.get("tlaloc_rfc", {}) or {}
    fiscal = enrichment.get("fiscal", {}) or {}
    social = enrichment.get("social", {}) or {}
    social_media = enrichment.get("social_media", {}) or {}

    checkid_ok = bool(checkid.get("exitoso"))
    tlaloc_ok = bool(tlaloc_curp.get("valid"))
    fiscal_ok = bool(fiscal.get("datos_identidad")) or tlaloc_ok

    # Redes sociales: usar social_media (nuevo, automático) o fallback a social (viejo)
    sm_perfiles = social_media.get("perfiles", []) if isinstance(social_media, dict) else []
    sm_total = social_media.get("total_encontrados", 0)
    sm_exactas = social_media.get("coincidencias_exactas", len(sm_perfiles))
    sm_error = social_media.get("error", "") if isinstance(social_media, dict) else ""
    if not sm_perfiles and isinstance(social, dict):
        # Fallback al viejo formato
        sm_perfiles = social.get("redes", [])
        sm_total = len(sm_perfiles)
        sm_exactas = len(sm_perfiles)

    # ===== PÁGINA 1: PORTADA =====
    cover = f"""
<section class="cover">
  <div class="brand">
    <img class="brand-logo" src="{_logo_data_uri()}" alt="ARGOS OSINT">
    <div>
      <div class="brand-sub">Plataforma de Verificación de Identidad · Padrón Nacional</div>
    </div>
  </div>
  <div class="doc-type">Reporte de Verificación</div>
  <h1>{nombre}</h1>
  <div class="subject">
    <span class="confidential">CONFIDENCIAL</span>
    &nbsp;&nbsp;ID interno: ARGOS-{curp[:8] if curp != '—' else 'N/A'}-{datetime.now().strftime('%Y%m%d')}
  </div>
  <div class="meta-grid">
    <div><div class="k">CURP</div><div class="v">{curp}</div></div>
    <div><div class="k">RFC</div><div class="v">{rfc}</div></div>
    <div><div class="k">Folio Nacional</div><div class="v">{folio}</div></div>
    <div><div class="k">Sección Electoral</div><div class="v">{seccion}</div></div>
    <div><div class="k">Fecha de Consulta</div><div class="v">{fecha}</div></div>
    <div><div class="k">Tipo de Reporte</div><div class="v">Verificación Integral</div></div>
  </div>
  <div class="footer">
    <div>© {datetime.now().year} Argos OSINT · Todos los datos provienen de fuentes oficiales verificables</div>
  </div>
</section>
"""

    # ===== PÁGINA 2: RESUMEN EJECUTIVO =====
    checkid_kpi = ""
    if checkid_ok:
        checkid_kpi = f"""
  <tr><td><span class="tag checkid">CheckID (SAT/IMSS)</span></td><td><strong>Verificado</strong></td><td>RFC {checkid.get('rfc', '—')}, NSS {checkid.get('nss', '—')}, régimen {str(checkid.get('regimen_fiscal', '—'))[:40]}...</td></tr>"""

    sm_kpi = ""
    if sm_perfiles:
        sm_kpi = f"""
  <tr><td><span class="tag social">Social Media Finder</span></td><td><strong>{sm_exactas} perfiles</strong></td><td>{sm_exactas} coincidencias exactas de {sm_total} candidatos en 13 redes sociales</td></tr>"""
    elif sm_error:
        sm_kpi = f"""
  <tr><td><span class="tag social">Social Media Finder</span></td><td><strong>Error</strong></td><td>{_esc(sm_error)}</td></tr>"""
    else:
        sm_kpi = """
  <tr><td><span class="tag social">Social Media Finder</span></td><td><strong>Sin resultados</strong></td><td>No se encontraron coincidencias exactas de nombre</td></tr>"""

    summary_kpis = f"""
<table>
  <tr><th>Fuente</th><th>Estado</th><th>Detalle</th></tr>
  <tr><td><span class="tag pad">Padrón INE 2018</span></td><td><strong>Verificado</strong></td><td>{_esc(subject_data.get('nombre', '—'))} {_esc(subject_data.get('paterno', '—'))} {_esc(subject_data.get('materno', '—'))}</td></tr>
  <tr><td><span class="tag id">Tlaloc (RENAPO)</span></td><td>{'Verificado' if tlaloc_ok else 'No consultado'}</td><td>{'CURP validado contra RENAPO' if tlaloc_ok else 'Pendiente de validación'}</td></tr>
  {checkid_kpi}
  <tr><td><span class="tag fiscal">Singula (SAT)</span></td><td>{'Verificado' if fiscal.get('datos_fiscales', {}).get('rfc_singula') else 'No consultado'}</td><td>{'RFC validado ante el SAT' if fiscal.get('datos_fiscales', {}).get('rfc_singula') else 'Pendiente'}</td></tr>
  {sm_kpi}
</table>
"""

    # Resumen ejecutivo. La narrativa con IA es opcional (y depende de un
    # proveedor externo): cuando no la hay, el hueco NO se deja con un
    # "modelo none" ni con un recuadro vacío — se compone un resumen
    # determinista con los datos que SÍ llegaron, empezando por el dictamen
    # del motor relacional cuando está disponible.
    if narrative:
        intro_narrativa = (
            "Síntesis narrativa generada con IA (modelo "
            + _esc(subject_data.get("_modelo_ia") or "sin identificar")
            + ") a partir de los datos recolectados en el padrón, fuentes "
            "oficiales (RENAPO/SAT/IMSS vía CheckID) y redes sociales."
        )
        cuerpo_narrativa = _nl2p(narrative)
    else:
        intro_narrativa = (
            "Resumen construido SIN modelo de lenguaje: sólo datos duros del "
            "padrón, las fuentes oficiales que sí respondieron y el motor de "
            "inteligencia relacional."
        )
        cuerpo_narrativa = _resumen_sin_ia(subject_data, inteligencia_data)

    narrative_html = f"""
<section class="page">
  <h2><span class="num">02</span> Resumen Ejecutivo</h2>
  <p class="section-intro">{intro_narrativa}</p>
  <div class="narrative">
    {cuerpo_narrativa}
  </div>
  <h3>Estado de las Fuentes</h3>
  {summary_kpis}
</section>
"""

    # ===== PÁGINA 3: DATOS DEL PADRÓN =====
    padron_fields = [
        ("Nombre", subject_data.get("nombre")),
        ("Apellido Paterno", subject_data.get("paterno")),
        ("Apellido Materno", subject_data.get("materno")),
        ("Fecha de Nacimiento", subject_data.get("fecnac")),
        ("Sexo", subject_data.get("sexo")),
        ("Estado", subject_data.get("estado_nombre") or subject_data.get("estado")),
        ("Municipio", subject_data.get("municipio_nombre") or subject_data.get("municipio")),
        ("Localidad", subject_data.get("localidad")),
        ("Sección", subject_data.get("seccion")),
        ("Manzana", subject_data.get("mza")),
        ("Calle", subject_data.get("calle")),
        ("Número Exterior", subject_data.get("ext")),
        ("Número Interior", subject_data.get("interior")),
        ("Colonia", subject_data.get("colonia")),
        ("Código Postal", subject_data.get("cp")),
        ("Folio Nacional", subject_data.get("folio")),
        ("Clave de Elector", subject_data.get("clave")),
        ("OCR", subject_data.get("ocr")),
        ("CIC", subject_data.get("cic")),
        ("Año de Registro", subject_data.get("anio_reg")),
    ]
    padron_rows = "".join(
        f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{_esc(v)}</td></tr>"
        for k, v in padron_fields
    )

    padron_html = f"""
<section class="page">
  <h2><span class="num">03</span> Datos del Padrón Electoral <span class="badge">LOCAL</span></h2>
  <p class="section-intro">Datos obtenidos del padrón electoral federal (INE 2018), base nacional con 88,402,547 registros.</p>
  <table>
    <tr><th>Campo</th><th>Valor</th></tr>
    {padron_rows}
  </table>
</section>
"""

    # ===== PÁGINA 4: MAPA DE UBICACIÓN (SECCIÓN COMPLETA) =====
    direccion = _build_direccion(subject_data)
    map_html = ""
    if map_image_base64:
        map_display = map_location.get("display_name", "") if map_location else ""
        map_lat = map_location.get("lat", "") if map_location else ""
        map_lon = map_location.get("lon", "") if map_location else ""
        coords_str = f"{map_lat}, {map_lon}" if map_lat and map_lon else ""

        # Desglosar dirección en líneas
        addr_parts = direccion.split(", ")
        addr_lines = "".join(
            f'<div class="addr-line"><span class="addr-label">Dirección:</span><span class="addr-value">{_esc(p)}</span></div>'
            for p in addr_parts
        ) if addr_parts else f'<div class="addr-line"><span class="addr-value">{_esc(direccion)}</span></div>'

        map_html = f"""
<section class="page map-section">
  <h2><span class="num">04</span> Mapa de Ubicación <span class="badge">GEO</span></h2>
  <p class="section-intro">Geolocalización de la dirección registrada en el padrón electoral. Datos geocodificados vía OpenStreetMap/Nominatim.</p>

  <div class="map-address-block">
    {addr_lines}
    {f'<div class="map-coords">📍 Coordenadas: {_esc(coords_str)}</div>' if coords_str else ''}
  </div>

  <div class="map-container">
    <img src="data:image/png;base64,{map_image_base64}" alt="Mapa de ubicación" />
    <div class="map-caption">{_esc(map_display or direccion)}</div>
  </div>

  <h3>Nota Metodológica</h3>
  <p class="section-intro">La ubicación mostrada corresponde a la dirección registrada en el padrón electoral. La precisión depende de la calidad de los datos de dirección y de la geocodificación de OpenStreetMap. Pueden existir variaciones de hasta 50 metros en zonas urbanas densas o rurales con nomenclatura no estandarizada.</p>
</section>
"""
    else:
        map_html = f"""
<section class="page map-section">
  <h2><span class="num">04</span> Mapa de Ubicación <span class="badge">GEO</span></h2>
  <p class="section-intro">Geolocalización de la dirección registrada en el padrón electoral.</p>
  <div class="map-address-block">
    <div class="addr-line"><span class="addr-label">Dirección:</span><span class="addr-value">{_esc(direccion)}</span></div>
  </div>
  <div class="alert alert-info"><strong>ℹ</strong> No se pudo generar el mapa estático. La dirección puede estar incompleta o no ser geocodificable.</div>
</section>
"""

    # ===== PÁGINA 4B: MAPA CP CHECKID (si difiere del padrón) =====
    padron_cp = str(subject_data.get("cp", "")).strip().zfill(5)[:5]
    checkid_map_html = ""
    if checkid_map_image_base64 and checkid_cp and checkid_cp != padron_cp:
        chk_display = checkid_map_location.get("display_name", "") if checkid_map_location else ""
        chk_lat = checkid_map_location.get("lat", "") if checkid_map_location else ""
        chk_lon = checkid_map_location.get("lon", "") if checkid_map_location else ""
        coords_str = f"{chk_lat}, {chk_lon}" if chk_lat and chk_lon else ""
        checkid_map_html = f"""
<section class="page map-section">
  <h2><span class="num">04b</span> Mapa CP CheckID <span class="badge">CHECKID</span></h2>
  <p class="section-intro">El código postal devuelto por CheckID (SAT) difiere del registrado en el padrón electoral. Esto puede indicar un cambio de domicilio fiscal, una dirección declarada distinta para efectos fiscales, o una discrepancia entre fuentes.</p>
  <div class="map-address-block">
    <div class="addr-line"><span class="addr-label">CP Padrón:</span><span class="addr-value">{_esc(padron_cp or "—")}</span></div>
    <div class="addr-line"><span class="addr-label">CP CheckID (SAT):</span><span class="addr-value"><strong>{_esc(checkid_cp)}</strong></span></div>
    {f'<div class="map-coords">📍 Coordenadas: {_esc(coords_str)}</div>' if coords_str else ''}
  </div>
  <div class="map-container">
    <img src="data:image/png;base64,{checkid_map_image_base64}" alt="Mapa CP CheckID" />
    <div class="map-caption">{_esc(chk_display or f"CP {checkid_cp}")}</div>
  </div>
  <h3>Nota Metodológica</h3>
  <p class="section-intro">Esta ubicación corresponde al código postal devuelto por CheckID/SAT, geocodificado vía OpenStreetMap. La diferencia con el CP del padrón puede ser relevante para validación fiscal, laboral o de cumplimiento normativo.</p>
</section>
"""
    elif checkid_cp and checkid_cp == padron_cp and checkid_map_image_base64:
        # Si los CPs son iguales pero tenemos mapa, mostrar una nota
        checkid_map_html = f"""
<section class="page map-section">
  <h2><span class="num">04b</span> Verificación CP CheckID <span class="badge">CHECKID</span></h2>
  <p class="section-intro">El código postal devuelto por CheckID/SAT coincide con el del padrón electoral — sin discrepancias geográficas.</p>
  <div class="map-address-block">
    <div class="addr-line"><span class="addr-label">CP Padrón:</span><span class="addr-value">{_esc(padron_cp)}</span></div>
    <div class="addr-line"><span class="addr-label">CP CheckID:</span><span class="addr-value">{_esc(checkid_cp)}</span></div>
  </div>
  <div class="alert alert-ok"><strong>✓</strong> Coincidencia: padrón y SAT reportan el mismo CP.</div>
</section>
"""
    elif checkid_cp and not checkid_map_image_base64:
        # Tenemos CP de CheckID pero no se pudo geocodificar
        checkid_map_html = f"""
<section class="page map-section">
  <h2><span class="num">04b</span> Verificación CP CheckID <span class="badge">CHECKID</span></h2>
  <p class="section-intro">El código postal devuelto por CheckID/SAT difiere del registrado en el padrón.</p>
  <div class="map-address-block">
    <div class="addr-line"><span class="addr-label">CP Padrón:</span><span class="addr-value">{_esc(padron_cp or "—")}</span></div>
    <div class="addr-line"><span class="addr-label">CP CheckID (SAT):</span><span class="addr-value"><strong>{_esc(checkid_cp)}</strong></span></div>
  </div>
  <div class="alert alert-warn"><strong>⚠</strong> Discrepancia de CP detectada, pero no se pudo geocodificar el CP de CheckID para mostrar el mapa.</div>
</section>
"""

    # ===== PÁGINA 04c: MAPAS DE DOMICILIOS EN OTRAS BASES (2026-08-13) =====
    # Cada dirección recolectada (CFE, ATT, TELCEL, IMSS, REPUVE, empleadores, sepomex,
    # checkid CP si difiere, etc.) se muestra en su propia sub-sección con mapa.
    # Sin límite en cantidad salvo el cap del caller (default 25).
    extra_maps_html = ""
    if extra_maps:
        # Agrupar por fuente para encabezado
        fuentes = {}
        for m in extra_maps:
            fuentes.setdefault(m.get("fuente", "?"), []).append(m)

        # Resumen por fuente (un mapa cada una)
        resumen_parts = []
        for fuente, lst in fuentes.items():
            resumen_parts.append(
                f'<span class="badge fuente-{fuente}">{_esc(fuente.upper())}</span> '
                f'<strong>{len(lst)}</strong>'
            )
        resumen_html = " · ".join(resumen_parts)

        # Cada mapa individual
        maps_blocks = []
        for i, m in enumerate(extra_maps, 1):
            titulo = _esc(m.get("titulo", f"Domicilio {i}"))
            fuente = m.get("fuente", "?")
            direccion = _esc(m.get("direccion", ""))
            cp = m.get("cp", "")
            img_b64 = m.get("image_b64")
            lat = m.get("lat", "")
            lon = m.get("lon", "")
            display = _esc(m.get("display_name", "")[:120])
            geocode_src = m.get("geocode_source", "?")
            meta = m.get("metadata", {}) or {}
            coords_str = f"{lat}, {lon}" if lat and lon else ""

            # Metadata: mostrar lo más relevante por fuente
            meta_html = ""
            if meta:
                items = []
                for k, v in meta.items():
                    if v and str(v).strip():
                        items.append(f"<li><strong>{_esc(k)}:</strong> {_esc(str(v)[:80])}</li>")
                if items:
                    meta_html = "<ul class='map-meta'>" + "".join(items[:8]) + "</ul>"

            # Imagen o fallback CFE
            cfe_fallback = m.get("cfe_fallback") or {}
            cfe_fallback_html = ""
            if img_b64:
                img_html = f'<img src="data:image/png;base64,{img_b64}" alt="{titulo}" />'
            elif cfe_fallback and cfe_fallback.get("count", 0) > 0:
                # 2026-08-13: Nominatim no geocodificó pero CFE fuzzy match sí.
                # Mostrar tabla de medidores como "mapa CFE" textual.
                rows = cfe_fallback.get("rows", [])[:10]
                row_htmls = []
                for r in rows:
                    ns = _esc(r.get("num_servicio", ""))
                    nom = _esc((r.get("nombre") or "")[:40])
                    div = _esc(r.get("division", ""))
                    rcp = _esc(r.get("cp", ""))
                    zon = _esc(f"{r.get('zona_cod', '')} {r.get('zona_nom', '')}".strip())
                    col = _esc((r.get("colonia") or "")[:30])
                    row_htmls.append(
                        f"<tr><td>{ns}</td><td>{nom}</td><td>{div}</td>"
                        f"<td>{rcp}</td><td>{col}</td><td>{zon}</td></tr>"
                    )
                cfe_fallback_html = f"""
  <div class="alert alert-info">
    <strong>📋 Integración pasada (CFE por domicilio):</strong> Nominatim no
    geocodificó esta dirección, pero el padrón CFE tiene
    <strong>{cfe_fallback.get('count', 0)}</strong> medidor(es) coincidentes
    (búsqueda fuzzy en <em>api.cfe_medidor</em>).
    <table class="cfe-fallback-table">
      <thead><tr>
        <th>num_servicio</th><th>nombre</th><th>division</th>
        <th>cp</th><th>colonia</th><th>zona</th>
      </tr></thead>
      <tbody>{''.join(row_htmls)}</tbody>
    </table>
    <p class="hint">Query: calle={_esc(str(cfe_fallback.get('query', {}).get('calle', ''))[:40])},
       cp={_esc(str(cfe_fallback.get('query', {}).get('cp', '')))},
       elapsed={cfe_fallback.get('elapsed_s', '?')}s</p>
  </div>
"""
                img_html = ""  # no hay imagen PNG
            else:
                # 2026-08-24: mensaje más informativo. Diferencia entre los
                # dos modos de falla (Nominatim vs CFE parse) y muestra la
                # dirección que se intentó geocodificar para que el lector
                # entienda por qué no se pudo mapear.
                #
                # Lógica de detección:
                #   - geocode_failed=True + cfe_fallback={rows:[..],count>0}
                #     → Nominatim falló PERO CFE sí encontró medidores
                #       (caso ya cubierto por el bloque elif de arriba, no llega aquí)
                #   - geocode_failed=True + cfe_fallback={count:0}
                #     → Nominatim falló Y CFE tampoco (con datos parseados)
                #   - geocode_failed=True + cfe_fallback={calle:'',colonia:'',cp:''}
                #     → Nominatim falló Y ni siquiera se pudo parsear calle/colonia
                #       (los 3 componentes vienen vacíos desde _search_cfe_by_domicilio)
                #
                # En este "else" llegamos al segundo o tercer caso.
                cfe_query = (cfe_fallback or {}).get("query", {}) or {}
                calle_intentada = cfe_query.get("calle") or ""
                colonia_intentada = cfe_query.get("colonia") or ""
                cp_intentado = cfe_query.get("cp") or ""
                if not calle_intentada and not colonia_intentada and not cp_intentado:
                    # No se pudo parsear la dirección para buscar en CFE
                    msg_detalle = (
                        "La dirección original no contiene calle, colonia "
                        "ni código postal parseable, por lo que no fue "
                        "posible hacer la búsqueda fuzzy contra la base "
                        "de medidores de CFE (66M de registros)."
                    )
                else:
                    # Nominatim no geocodificó Y CFE no encontró medidores.
                    # 2026-10-13: el texto anterior («sin ubicación verificable») se leía como
                    # un hallazgo sobre el sujeto, no como un límite de la consulta.
                    msg_detalle = (
                        "Este domicilio no se pudo ubicar en el mapa: OpenStreetMap no lo "
                        "reconoce con los datos disponibles y el padrón de medidores de la CFE "
                        "no tiene un titular con esa dirección. El domicilio SÍ consta en el "
                        "registro original y se lista, con el motivo, en el anexo 04d "
                        "(Domicilios sin Mapa). No es un dato que falte: es un límite de las "
                        "fuentes de geolocalización."
                    )
                    if calle_intentada or colonia_intentada or cp_intentado:
                        msg_detalle += (
                            " Componentes enviados a CFE: "
                            f"<code>calle=\"{_esc(calle_intentada[:40])}\"</code>"
                            f"{', ' if colonia_intentada else ''}"
                            f"<code>colonia=\"{_esc(colonia_intentada[:30])}\"</code>"
                            f"{', ' if cp_intentado else ''}"
                            f"<code>cp=\"{_esc(cp_intentado)}\"</code>."
                        )
                img_html = (
                    f'<div class="alert alert-warn">'
                    f'<strong>⚠ Domicilio no ubicable en el mapa.</strong> '
                    f'{msg_detalle}'
                    f'</div>'
                )

            src_badge = f'<span class="source-badge source-{geocode_src}">{_esc(geocode_src)}</span>' if geocode_src else ""

            maps_blocks.append(f"""
<section class="page map-section">
  <h2><span class="num">04c.{i:02d}</span> {_esc(titulo)} <span class="badge fuente-tag">{_esc(fuente.upper())}</span></h2>
  <div class="map-address-block">
    <div class="addr-line"><span class="addr-label">Dirección:</span><span class="addr-value">{direccion}</span></div>
    {f'<div class="addr-line"><span class="addr-label">CP:</span><span class="addr-value">{_esc(cp)}</span></div>' if cp else ''}
    {f'<div class="map-coords">📍 Coordenadas: {_esc(coords_str)} {src_badge}</div>' if coords_str else ''}
  </div>
  {meta_html}
  <div class="map-container">
    {img_html}
    {cfe_fallback_html}
    {f'<div class="map-caption">{display}</div>' if display else ''}
  </div>
</section>
""")

        # Encabezado general de la sección
        intro_count = f"{len(extra_maps)} mapa(s) individual(es) generado(s)"
        intro_disclaimer = (
            "Cada mapa corresponde a una dirección distinta encontrada en las bases "
            "de datos. Las direcciones pueden repetirse entre fuentes (la misma calle "
            "puede aparecer en CFE, ATT y TELCEL). Se muestran todas para auditoría."
        )

        extra_maps_html = f"""
<section class="page map-section">
  <h2><span class="num">04c</span> Mapas de Domicilios — Todas las Bases</h2>
  <p class="section-intro">{intro_count}: {resumen_html}</p>
  <p class="section-intro">{intro_disclaimer}</p>
</section>
{''.join(maps_blocks)}
"""

    # ===== PÁGINA 04d: DOMICILIOS SIN MAPA (LISTADO) =====
    # 2026-08-20: dos tipos de direcciones van aquí en lugar de al mapa:
    #   1) REPUVE — texto libre del padrón vehicular, Nominatim no geocodifica
    #   2) Non-matched — direcciones de CFE/ATT/TELCEL/IMSS cuyo titular no
    #      coincide 100% con el nombre del sujeto. Pueden ser familiares,
    #      ex-parejas, vecinos, o simples homónimos en la misma calle.
    # Mostramos todo en un listado compacto con badge de fuente para que
    # el analista pueda decidir si investigar o descartar.
    non_matched_addresses = non_matched_addresses or []
    no_match_items_html = []
    for a in non_matched_addresses:
        meta = a.get("metadata", {}) or {}
        fuente = a.get("fuente", "?")
        titular = (meta.get("nombre_en_cfe") or meta.get("propietario")
                   or meta.get("nombres") or meta.get("titular_nombre1")
                   or meta.get("nombre") or "—")
        extra_meta = ""
        if meta.get("num_servicio"):
            extra_meta = f" · num_serv {_esc(meta.get('num_servicio', ''))}"
        if meta.get("telefono"):
            extra_meta += f" · tel {_esc(meta.get('telefono', ''))}"
        no_match_items_html.append(f"""
<li class="repuve-item">
  <div class="repuve-vehiculo">
    <span class="badge fuente-{fuente}">{_esc(fuente.upper())}</span>
    <strong>{_esc(titular)}</strong>{extra_meta}
  </div>
  <div class="repuve-direccion">📍 {_esc(a.get("direccion", "—"))}</div>
</li>
""")

    repuve_items_html = []
    if repuve_addresses:
        for a in repuve_addresses:
            meta = a.get("metadata", {}) or {}
            repuve_items_html.append(f"""
<li class="repuve-item">
  <div class="repuve-vehiculo">
    <span class="badge fuente-repuve">REPUVE</span>
    <strong>Placa {_esc(meta.get("placa", "—"))}</strong> ·
    {_esc(meta.get("vehiculo", "—"))}
  </div>
  <div class="repuve-direccion">📍 {_esc(a.get("direccion", "—"))}</div>
  <div class="repuve-propietario">Propietario: {_esc(meta.get("propietario", "—"))}</div>
</li>
""")

    if repuve_items_html or no_match_items_html:
        total_count = len(repuve_items_html) + len(no_match_items_html)
        repuve_section_html = f"""
<section class="page">
  <h2><span class="num">04d</span> Domicilios sin Mapa — Listado de Auditoría</h2>
  <p class="section-intro">{total_count} dirección(es) recopilada(s) que no se geocodificaron en
     el reporte. Razones: (a) direcciones del padrón vehicular (REPUVE) en formato libre que
     Nominatim no resuelve, o (b) domicilios en CFE/ATT/TELCEL/IMSS donde el titular no coincide
     100% con el nombre completo del sujeto (pueden ser familiares, ex-parejas, vecinos u homónimos).
     Útil para confirmar residencia histórica del sujeto y detectar vínculos secundarios.</p>
  {('<h3 style="margin-top:14px;color:#6366f1;font-size:11pt">🚗 Vehículos REPUVE</h3>' + chr(10) + '<ul class="repuve-list">' + ''.join(repuve_items_html) + '</ul>') if repuve_items_html else ''}
  {('<h3 style="margin-top:14px;color:#6366f1;font-size:11pt">🏠 Otros domicilios no coincidentes</h3>' + chr(10) + '<ul class="repuve-list">' + ''.join(no_match_items_html) + '</ul>') if no_match_items_html else ''}
</section>
"""
    else:
        repuve_section_html = ""

    # ===== PÁGINA 5: IDENTIDAD OFICIAL (TLALOC) =====
    datos_id = fiscal.get("datos_identidad", {}) if isinstance(fiscal, dict) else {}
    doc_prob = datos_id.get("doc_probatorio", {}) if isinstance(datos_id.get("doc_probatorio"), dict) else {}

    tlaloc_rows = ""
    if datos_id and not datos_id.get("error"):
        tlaloc_fields = [
            ("Nombres", datos_id.get("nombres")),
            ("Apellido Paterno", datos_id.get("apellido_paterno")),
            ("Apellido Materno", datos_id.get("apellido_materno")),
            ("Sexo", datos_id.get("sexo")),
            ("Fecha de Nacimiento", datos_id.get("fecha_nacimiento")),
            ("Nacionalidad", datos_id.get("nacionalidad")),
            ("Entidad de Registro", datos_id.get("entidad")),
            ("Clave de Entidad", datos_id.get("clave_entidad")),
            ("Estatus CURP", datos_id.get("status_curp")),
            ("Año de Registro", doc_prob.get("anioReg")),
            ("Entidad de Registro (Doc)", doc_prob.get("entidadRegistro")),
            ("Municipio de Registro", doc_prob.get("municipioRegistro")),
            ("Número de Acta", doc_prob.get("numActa")),
        ]
        tlaloc_rows = "".join(
            f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{_esc(v)}</td></tr>"
            for k, v in tlaloc_fields
        )

    tlaloc_alert = ""
    if tlaloc_curp and tlaloc_curp.get("valid"):
        tlaloc_alert = '<div class="alert alert-ok"><strong>✓</strong> CURP validado correctamente contra RENAPO.</div>'
    elif tlaloc_curp and tlaloc_curp.get("error"):
        tlaloc_alert = f'<div class="alert alert-err"><strong>✗</strong> Error: {_esc(tlaloc_curp.get("error", "desconocido"))}</div>'
    else:
        tlaloc_alert = '<div class="alert alert-info"><strong>ℹ</strong> No se ha ejecutado la validación con Tlaloc.</div>'

    tlaloc_html = f"""
<section class="page">
  <h2><span class="num">05</span> Identidad Oficial (RENAPO) <span class="badge">TLALOC</span></h2>
  <p class="section-intro">Validación de identidad contra el Registro Nacional de Población (RENAPO) vía API Tlaloc.</p>
  {tlaloc_alert}
  <h3>Datos Verificados</h3>
  <table>
    <tr><th>Campo</th><th>Valor</th></tr>
    {tlaloc_rows or "<tr><td colspan='2' class='k'>Sin datos — ejecute la validación Tlaloc primero</td></tr>"}
  </table>
</section>
"""

    # ===== PÁGINA 6: SITUACIÓN FISCAL Y LABORAL (CHECKID) =====
    checkid_alert = ""
    if checkid_ok:
        checkid_alert = f'<div class="alert alert-ok"><strong>✓</strong> Datos fiscales y laborales obtenidos vía CheckID: RFC, NSS, régimen fiscal, código postal y estado en listas 69/69B.</div>'
    elif checkid.get("error"):
        checkid_alert = f'<div class="alert alert-err"><strong>✗</strong> Error CheckID: {_esc(checkid.get("error", "desconocido"))}</div>'
    else:
        checkid_alert = '<div class="alert alert-info"><strong>ℹ</strong> No se ha ejecutado la consulta con CheckID.</div>'

    checkid_rows = ""
    if checkid_ok:
        e69 = checkid.get("estado_69_69b", {}) or {}
        # estado_69_69b puede venir como string (legacy) o dict (nuevo)
        if not isinstance(e69, dict):
            e69 = {"con_problema": e69 if e69 and e69 != "OK" else None}
        con_problema = e69.get("con_problema")
        if con_problema is None:
            con_problema = e69.get("conProblema")
        checkid_fields = [
            ("RFC", checkid.get("rfc")),
            ("Razón social", checkid.get("razon_social")),
            ("NSS", checkid.get("nss")),
            ("Email fiscal", checkid.get("email")),
            ("Código postal", checkid.get("codigo_postal")),
            ("Régimen fiscal", checkid.get("regimen_fiscal")),
            ("69/69B con problema", "Sí" if con_problema else "No" if con_problema is False else "—"),
        ]
        checkid_rows = "".join(
            f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{_esc(v)}</td></tr>"
            for k, v in checkid_fields
        )
        detalles = e69.get("detalles", {})
        if detalles:
            problemas = detalles.get("problemas", [])
            if problemas:
                for p in problemas:
                    checkid_rows += f"<tr><td class='k'>Problema 69/69B</td><td class='v'>{_esc(p.get('descripcion', '—'))} ({_esc(p.get('fechaActualizacion', '—'))})</td></tr>"
            sit = detalles.get("situacionContribuyente")
            sta = detalles.get("statusContribuyente")
            if sit:
                checkid_rows += f"<tr><td class='k'>Situación contribuyente</td><td class='v'>{_esc(sit)}</td></tr>"
            if sta:
                checkid_rows += f"<tr><td class='k'>Status contribuyente</td><td class='v'>{_esc(sta)}</td></tr>"

    checkid_html = f"""
<section class="page">
  <h2><span class="num">06</span> Situación Fiscal y Laboral (SAT/IMSS) <span class="badge">CHECKID</span></h2>
  <p class="section-intro">Consulta fiscal y laboral vía CheckID (Canicalabs): RFC, NSS, código postal, régimen fiscal y estatus en listas 69 y 69B del SAT.</p>
  {checkid_alert}
  <h3>Datos Fiscales y Laborales</h3>
  <table>
    <tr><th>Campo</th><th>Valor</th></tr>
    {checkid_rows or "<tr><td colspan='2' class='k'>Sin datos — ejecute la validación CheckID primero</td></tr>"}
  </table>
</section>
"""

    # ===== PÁGINA 6b: ISSSTE — Padrón de empleados del sector público federal =====
    # Búsqueda por nombre+paterno+materno en api.issste_empleado (2.7M filas).
    # Solo aplica si el subject tiene nombre + paterno + materno (no RFC/CURP).
    issste_data = enrichment.get("issste", {}) if isinstance(enrichment, dict) else {}
    issste_rows_html = ""
    issste_alert = ""
    issste_ai_html = ""
    issste_count = 0
    issste_total_sueldo = 0
    issste_avg_sueldo = 0
    if issste_data.get("matches"):
        issste_count = len(issste_data["matches"])
        for m in issste_data["matches"][:25]:
            sueldo = m.get("sueldo", 0) or 0
            issste_total_sueldo += float(sueldo)
            ai_score = m.get("ai_score")
            ai_razon = m.get("ai_razon", "")
            ai_badge = ""
            if isinstance(ai_score, (int, float)):
                color = "#16a34a" if ai_score >= 0.70 else "#f59e0b" if ai_score >= 0.40 else "#94a3b8"
                ai_badge = f' <span style="background:{color};color:#000;padding:2px 6px;border-radius:3px;font-size:10px;font-weight:600">score={ai_score:.2f}</span>'
                if ai_razon:
                    ai_badge += f' <span style="color:var(--muted);font-size:10px;font-style:italic">{_esc(ai_razon)}</span>'
            issste_rows_html += f"""
    <tr>
      <td>{_esc(m.get('paterno', ''))} {_esc(m.get('materno', ''))}</td>
      <td>{_esc(m.get('nombres', ''))}{ai_badge}</td>
      <td>{_esc(m.get('cargo', ''))}</td>
      <td>{_esc(m.get('sexo', ''))}</td>
      <td>${float(sueldo):,.2f}</td>
      <td>{_esc((m.get('ramo') or '')[:40])}</td>
      <td>{_esc(m.get('entidad', ''))}</td>
      <td>{_esc(m.get('sector', ''))}</td>
    </tr>"""
        if issste_count > 0:
            issste_avg_sueldo = issste_total_sueldo / issste_count

        # Análisis IA si está disponible
        ai = issste_data.get("ai_analysis") or {}
        if ai and not ai.get("skipped"):
            conf = ai.get("confianza_global", "sin_datos")
            conf_color = {"alta": "#16a34a", "media": "#f59e0b",
                          "baja": "#ef4444"}.get(conf, "#94a3b8")
            resumen = ai.get("resumen", "")
            issste_ai_html = f"""
  <div class="alert alert-ai" style="border-left:4px solid {conf_color}">
    <strong>🤖 Análisis IA:</strong> <span style="background:{conf_color};color:#000;padding:2px 8px;border-radius:3px;font-size:11px">confianza: {conf.upper()}</span><br>
    <span style="font-size:13px">{_esc(resumen)}</span>
  </div>"""
            # Cambiar el alert principal para reflejar el filtrado IA
            n_match = sum(1 for m in issste_data["matches"] if m.get("ai_match"))
            issste_alert = (
                f'<div class="alert alert-ok"><strong>✓</strong> '
                f'IA identificó <strong>{n_match}</strong> de {issste_count} matches '
                f'como plausibles del sujeto ({issste_avg_sueldo:,.2f} MXN sueldo promedio).</div>'
                if n_match > 0 else
                f'<div class="alert alert-warn"><strong>⚠</strong> '
                f'IA revisó {issste_count} matches ISSSTE — ninguno parece corresponder '
                f'al sujeto ({issste_avg_sueldo:,.2f} MXN sueldo promedio).</div>'
            )
        else:
            issste_alert = (
                f'<div class="alert alert-ok"><strong>✓</strong> '
                f'Encontrado(s) {issste_count} registro(s) en padrón ISSSTE '
                f'({issste_avg_sueldo:,.2f} MXN sueldo promedio).</div>'
                if issste_count == 1 else
                f'<div class="alert alert-ok"><strong>✓</strong> '
                f'Encontrados {issste_count} registros en padrón ISSSTE '
                f'(${issste_avg_sueldo:,.2f} MXN sueldo promedio).</div>'
            )
    elif issste_data.get("error"):
        issste_alert = f'<div class="alert alert-warn"><strong>⚠</strong> {_esc(issste_data["error"])}</div>'
    else:
        issste_alert = '<div class="alert alert-info"><strong>ℹ</strong> No se ha ejecutado la búsqueda en padrón ISSSTE.</div>'

    issste_html = f"""
<section class="page">
  <h2><span class="num">06b</span> Padrón ISSSTE (Empleados Federales) <span class="badge">ISSSTE</span></h2>
  <p class="section-intro">Búsqueda en padrón del Instituto de Seguridad y Servicios Sociales de los Trabajadores del Estado (2.7M empleados). Búsqueda por nombre + paterno + materno (sin RFC/CURP).</p>
  {issste_alert}
  {issste_ai_html}
  <h3>Coincidencias</h3>
  <table>
    <tr>
      <th>Apellidos</th><th>Nombre</th><th>Cargo</th><th>Sexo</th>
      <th>Sueldo</th><th>Ramo</th><th>Entidad</th><th>Sector</th>
    </tr>
    {issste_rows_html or "<tr><td colspan='8' class='k'>Sin coincidencias en padrón ISSSTE</td></tr>"}
  </table>
</section>
"""

    # ===== PÁGINA 7: SITUACIÓN FISCAL ADICIONAL (SINGULA) =====
    # Soporta dos formatos de datos:
    #   - legacy: fiscal.datos_fiscales.rfc_singula (viejo formato)
    #   - nuevo: enrichment.singula.{customer_id, validations, enrichment}
    singula_rfc = fiscal.get("datos_fiscales", {}).get("rfc_singula", {}) if isinstance(fiscal, dict) else {}
    singula_data = enrichment.get("singula", {}) if isinstance(enrichment, dict) else {}
    singula_validations = singula_data.get("validations", {}) if isinstance(singula_data, dict) else {}
    singula_enrichment = singula_data.get("enrichment", {}) if isinstance(singula_data, dict) else {}

    singula_alert = ""
    if singula_rfc and not singula_rfc.get("error"):
        singula_alert = f'<div class="alert alert-ok"><strong>✓</strong> RFC validado: {_esc(singula_rfc.get("message", "OK"))}</div>'
    elif singula_rfc.get("error"):
        singula_alert = f'<div class="alert alert-err"><strong>✗</strong> Error: {_esc(singula_rfc.get("error", "desconocido"))}</div>'
    elif singula_data.get("enrich_ok"):
        singula_alert = f'<div class="alert alert-ok"><strong>✓</strong> Perfil Singula completo: customer {_esc(singula_data.get("customer_id", "—"))}, enriquecido con {len(singula_data.get("enrich_sources", []))} fuentes (padrón, checkid, tlaloc, sepomex, apify).</div>'
    elif singula_data.get("enrich_error"):
        singula_alert = f'<div class="alert alert-err"><strong>✗</strong> Error Singula: {_esc(singula_data.get("enrich_error", "desconocido"))}</div>'
    else:
        singula_alert = '<div class="alert alert-info"><strong>ℹ</strong> No se ha ejecutado la validación con Singula.</div>'

    singula_rows = ""
    if singula_rfc and not singula_rfc.get("error"):
        for k, v in singula_rfc.items():
            singula_rows += f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{_esc(v)}</td></tr>"

    # Sección de perfil enriquecido
    singula_profile_rows = ""
    if singula_enrichment:
        for source_key, source_label in [
            ("padron", "Padrón electoral"),
            ("sepomex", "Dirección SEPOMEX"),
            ("checkid", "Datos fiscales CheckID"),
            ("tlaloc", "Validación RENAPO + SAT"),
            ("apify_social", "Redes sociales"),
        ]:
            section = singula_enrichment.get(source_key)
            if not section:
                continue
            singula_profile_rows += f"<tr><td class='k' colspan='2'><strong>{_esc(source_label)}</strong></td></tr>"
            if isinstance(section, dict):
                for k, v in section.items():
                    if isinstance(v, (str, int, float, bool)):
                        singula_profile_rows += f"<tr><td class='k'>{_esc(k)}</td><td class='v'>{_esc(v)}</td></tr>"
                    else:
                        singula_profile_rows += f"<tr><td class='k'>{_esc(k)}</td><td class='v'><pre>{_esc(json.dumps(v, default=str, ensure_ascii=False)[:500])}</pre></td></tr>"

    # Sección de validaciones
    singula_validations_html = ""
    if singula_validations and isinstance(singula_validations, dict):
        from_cache = singula_data.get("validations_from_cache", {})
        executed = singula_data.get("validations_executed", [])
        cache_persist_error = singula_data.get("validations_error", "")

        singula_validations_html = f"""
<h3>Validaciones Singula</h3>
<div class="kpi-row">
  <div class="kpi"><div class="kpi-k">Customer ID</div><div class="kpi-v" style="font-size:11pt">{_esc(singula_data.get("customer_id", "—"))}</div></div>
  <div class="kpi"><div class="kpi-k">Reusadas del cache</div><div class="kpi-v">{len([k for k, v in (from_cache or {}).items() if v])}/4</div></div>
  <div class="kpi"><div class="kpi-k">Ejecutadas nuevas</div><div class="kpi-v">{len(executed or [])}/4</div></div>
</div>
"""
        # 1) Antecedentes judiciales
        jud = singula_validations.get("judicial", {})
        if jud:
            jud_status = _esc(jud.get("status", "—"))
            jud_risk = _esc(jud.get("risk_level", "—"))
            jud_total = jud.get("total_records", 0)
            jud_summary = _esc(jud.get("summary", "—"))
            jud_sources = ", ".join(jud.get("sources_checked", []) or [])
            cache_tag = '<span class="badge" style="background:#fef3c7;color:#92400e;font-size:9pt">CACHE</span>' if from_cache.get("judicial") else ""
            jud_alert_class = "alert-ok" if jud_status == "clean" else "alert-warn" if jud_status else "alert-info"
            singula_validations_html += f"""
<h4>1. Antecedentes Judiciales {cache_tag}</h4>
<div class="alert {jud_alert_class}">
  <strong>Estatus:</strong> {jud_status} ·
  <strong>Risk level:</strong> {jud_risk} ·
  <strong>Registros:</strong> {jud_total} ·
  <strong>Fuentes:</strong> {_esc(jud_sources)}
</div>
<p class="section-intro">{jud_summary}</p>
"""

        # 2) Email lookup
        email_lookup = singula_validations.get("email_lookup", {})
        if email_lookup and not email_lookup.get("skipped"):
            cache_tag = '<span class="badge" style="background:#fef3c7;color:#92400e;font-size:9pt">CACHE</span>' if from_cache.get("email_lookup") else ""
            total_found = email_lookup.get("total_found", 0)
            total_checked = email_lookup.get("total_checked", 0)
            email_value = _esc(email_lookup.get("email", "—"))
            platforms = email_lookup.get("platforms", []) or []
            platforms_html = ""
            if platforms:
                rows = "".join(
                    f"<tr><td class='k'>{_esc(p.get('name', '?'))}</td><td class='v'>{'✓' if p.get('exists') else '✗'}</td></tr>"
                    for p in platforms
                )
                platforms_html = f"<table><tr><th>Plataforma</th><th>Existe</th></tr>{rows}</table>"
            el_alert_class = "alert-ok" if total_found > 0 else "alert-info"
            singula_validations_html += f"""
<h4>2. Email Lookup {cache_tag}</h4>
<div class="alert {el_alert_class}">
  <strong>Email:</strong> {email_value} ·
  <strong>Plataformas con cuenta:</strong> {total_found}/{total_checked}
</div>
{platforms_html}
"""
        elif email_lookup.get("skipped"):
            singula_validations_html += f"""
<h4>2. Email Lookup</h4>
<div class="alert alert-info"><strong>ℹ</strong> {_esc(email_lookup.get('skipped', 'sin email'))}</div>
"""

        # 3) Blacklist / PEP
        bl = singula_validations.get("blacklist", {})
        if bl:
            cache_tag = '<span class="badge" style="background:#fef3c7;color:#92400e;font-size:9pt">CACHE</span>' if from_cache.get("blacklist") else ""
            hit = bl.get("hit", False)
            total = bl.get("total", 0)
            risk = _esc(bl.get("risk_level", "—"))
            bl_alert_class = "alert-err" if hit else "alert-ok"
            hit_text = f"<strong>⚠ MATCH</strong> {total} coincidencias" if hit else "Sin coincidencias"
            singula_validations_html += f"""
<h4>3. Blacklist / PEP {cache_tag}</h4>
<div class="alert {bl_alert_class}">
  {hit_text} · <strong>Risk level:</strong> {risk}
</div>
"""

        # 4) Intel básico
        intel = singula_validations.get("intel_basic", {})
        if intel and not intel.get("error"):
            cache_tag = '<span class="badge" style="background:#fef3c7;color:#92400e;font-size:9pt">CACHE</span>' if from_cache.get("intel_basic") else ""
            tier = _esc(intel.get("tier", "—"))
            summary = _esc(intel.get("summary") or "Sin resumen")
            linkedin = intel.get("linkedin") or {}
            work = intel.get("work_history", []) or []
            edu = intel.get("education", []) or []
            web_results = intel.get("web_results", []) or []
            digital_footprint = _esc(intel.get("digital_footprint", "—"))

            linkedin_html = ""
            if isinstance(linkedin, dict) and linkedin.get("url"):
                linkedin_html = f"""
<div class="alert alert-info">
  <strong>LinkedIn:</strong> <a href="{_esc(linkedin.get('url', '#'))}">{_esc(linkedin.get('url', ''))}</a><br>
  {f'<strong>Título:</strong> {_esc(linkedin.get("title", ""))}' if linkedin.get("title") else ''}
  {f'<br><strong>Empresa:</strong> {_esc(linkedin.get("company", ""))}' if linkedin.get("company") else ''}
</div>
"""
            work_html = ""
            if work:
                rows = "".join(
                    f"<tr><td class='k'>{_esc(w.get('company', '—'))}</td><td class='v'>{_esc(w.get('title', '—'))}<br><small>{_esc(w.get('period', ''))}</small></td></tr>"
                    for w in work[:5]
                )
                work_html = f"<table><tr><th>Empresa</th><th>Puesto / Periodo</th></tr>{rows}</table>"

            web_html = ""
            if web_results:
                items = "".join(
                    f'<li><a href="{_esc(w.get("url", "#"))}">{_esc(w.get("title", "—"))}</a><br><small>{_esc(w.get("snippet", "")[:200])}</small></li>'
                    for w in web_results[:5]
                )
                web_html = f"<ul>{items}</ul>"

            singula_validations_html += f"""
<h4>4. Inteligencia Digital Básica {cache_tag}</h4>
<div class="alert alert-info">
  <strong>Tier:</strong> {tier} ·
  <strong>Huella digital:</strong> {digital_footprint}
</div>
{linkedin_html}
{f'<h5>Historial laboral</h5>{work_html}' if work_html else ''}
{f'<h5>Resultados web</h5>{web_html}' if web_html else ''}
<p class="section-intro">{summary}</p>
"""

    # HTML de tabla legacy de RFC (separado para evitar backslash en f-string)
    if singula_rows:
        legacy_rfc_html = f'<h3>Datos del RFC (legacy)</h3><table><tr><th>Campo</th><th>Valor</th></tr>{singula_rows}</table>'
    else:
        legacy_rfc_html = ''

    singula_html = f"""
<section class="page">
  <h2><span class="num">07</span> Validaciones Singula <span class="badge">SINGULA</span></h2>
  <p class="section-intro">Customer-centric de Singula: RFC validado, antecedentes judiciales, email lookup, blacklist/PEP e inteligencia digital básica. El perfil es creado/reusado por CURP y enriquecido automáticamente con datos del padrón electoral, CheckID, Tlaloc y SEPOMEX.</p>
  {singula_alert}
  {f'<h3>Perfil del Customer</h3><table><tr><th>Campo</th><th>Valor</th></tr>{singula_profile_rows}</table>' if singula_profile_rows else ''}
  {singula_validations_html}
  {legacy_rfc_html}
</section>
"""

    # ===== PÁGINA 8: REDES SOCIALES (SOCIAL MEDIA FINDER) =====
    sm_alert = ""
    if sm_error:
        sm_alert = f'<div class="alert alert-err"><strong>✗</strong> Error: {_esc(sm_error)}</div>'
    elif sm_perfiles:
        sm_alert = f'<div class="alert alert-ok"><strong>✓</strong> Se encontraron {sm_exactas} coincidencias exactas de nombre de {sm_total} candidatos revisados en 13 redes sociales (Instagram, Facebook, LinkedIn, TikTok, Twitter/X, YouTube, Twitch, Medium, Pinterest, Snapchat, Reddit, GitHub, Spotify).</div>'
    else:
        sm_alert = f'<div class="alert alert-info"><strong>ℹ</strong> No se encontraron coincidencias exactas de nombre. Se revisaron {sm_total} candidatos en 13 redes sociales.</div>'

    sm_kpi_row = ""
    if sm_total:
        sm_kpi_row = f"""
<div class="kpi-row">
  <div class="kpi"><div class="kpi-k">Candidatos revisados</div><div class="kpi-v">{sm_total}</div></div>
  <div class="kpi amber"><div class="kpi-k">Coincidencias exactas</div><div class="kpi-v">{sm_exactas}</div></div>
  <div class="kpi"><div class="kpi-k">Redes consultadas</div><div class="kpi-v">13</div></div>
</div>
"""

    redes_html = ""
    if sm_perfiles:
        for perfil in sm_perfiles[:20]:
            plataforma = _esc(perfil.get("platform") or perfil.get("_search_name") or "?")
            url = _esc(perfil.get("url") or perfil.get("profileUrl") or perfil.get("link") or "")
            display = _esc(perfil.get("displayName") or perfil.get("name") or perfil.get("fullName") or perfil.get("title") or "")
            username = _esc(perfil.get("username") or perfil.get("handle") or "")
            bio = _esc((perfil.get("bio") or perfil.get("description") or perfil.get("biography") or "")[:150])
            followers = perfil.get("followers") or perfil.get("followerCount") or perfil.get("followersCount") or ""
            verified = " ✓" if (perfil.get("verified") or perfil.get("isVerified")) else ""

            redes_html += f"""
<div class="network-card">
  <div class="plat">{plataforma}{verified}</div>
  {f'<a class="url" href="{url}">{url}</a>' if url else ''}
  {f'<div class="name">{display}</div>' if display else ''}
  {f'<div class="name">@{username}</div>' if username else ''}
  {f'<div class="bio">{bio}</div>' if bio else ''}
  {f'<div class="followers">{followers} seguidores</div>' if followers else ''}
</div>
"""
        redes_html = f'<div class="network-grid">{redes_html}</div>'
    else:
        redes_html = '<div class="alert alert-info"><strong>ℹ</strong> No se encontraron perfiles con coincidencia exacta de nombre. Solo se muestran perfiles cuyo nombre mostrado coincide exactamente con el nombre registrado en el padrón.</div>'

    social_html = f"""
<section class="page">
  <h2><span class="num">08</span> Presencia en Redes Sociales <span class="badge">SOCIAL MEDIA FINDER</span></h2>
  <p class="section-intro">Búsqueda automática en 13 plataformas sociales (Instagram, Facebook, LinkedIn, TikTok, Twitter/X, YouTube, Twitch, Medium, Pinterest, Snapchat, Reddit, GitHub, Spotify) vía tri_angle/social-media-finder en Apify. Solo se incluyen perfiles cuyo nombre mostrado coincide <strong>exactamente</strong> con el nombre completo registrado en el padrón electoral.</p>
  {sm_alert}
  {sm_kpi_row}
  {redes_html}
  <h3>Nota Metodológica</h3>
  <p class="section-intro">La búsqueda se realiza por nombre completo. El filtro de coincidencia exacta compara el nombre mostrado del perfil (displayName, name, fullName, title) contra el nombre del sujeto en el padrón, ignorando mayúsculas/minúsculas y acentos. Un perfil que aparece aquí tiene alta probabilidad de pertenecer a la entidad buscada, pero no constituye una verificación definitiva de identidad.</p>
</section>
"""

    # ===== PÁGINA 9: OBSERVACIONES Y CONCLUSIONES =====
    obs = []
    if tlaloc_ok and tlaloc_curp.get("nombres"):
        nombres_padron = f"{subject_data.get('nombre', '')} {subject_data.get('paterno', '')}".upper().strip()
        nombres_renapo = f"{tlaloc_curp.get('nombres', '')} {tlaloc_curp.get('primerApellido', '')}".upper().strip()
        if nombres_padron and nombres_renapo and nombres_padron != nombres_renapo:
            obs.append(f"<strong>Inconsistencia de nombre:</strong> Padrón reporta «{_esc(nombres_padron)}» pero RENAPO devuelve «{_esc(nombres_renapo)}».")

    if subject_data.get("fecnac") and tlaloc_curp.get("fechaNacimiento"):
        if str(subject_data.get("fecnac")) != str(tlaloc_curp.get("fechaNacimiento")):
            obs.append(f"<strong>Inconsistencia de fecha de nacimiento:</strong> Padrón «{_esc(subject_data.get('fecnac'))}» vs RENAPO «{_esc(tlaloc_curp.get('fechaNacimiento'))}».")

    if checkid_ok:
        e69 = checkid.get("estado_69_69b", {}) or {}
        if not isinstance(e69, dict):
            e69 = {"con_problema": e69 if e69 and e69 != "OK" else None}
        con_problema = e69.get("con_problema")
        if con_problema is None:
            con_problema = e69.get("conProblema")
        if con_problema:
            obs.append("<strong>Alerta fiscal:</strong> El sujeto aparece con problemas en listas 69/69B del SAT según CheckID.")
        if checkid.get("email") and subject_data.get("email_checkid"):
            obs.append(f"<strong>Email fiscal identificado:</strong> {_esc(checkid.get('email'))} (proviene de datos del SAT/IMSS).")

    if sm_perfiles:
        platforms_found = set()
        for p in sm_perfiles:
            plat = p.get("platform") or p.get("_search_name") or ""
            if plat:
                platforms_found.add(plat.lower())
        if platforms_found:
            obs.append(f"<strong>Redes sociales detectadas:</strong> Se encontraron {sm_exactas} perfiles con coincidencia exacta de nombre en: {', '.join(sorted(platforms_found))}.")

    obs_html = ""
    if obs:
        for o in obs:
            obs_html += f'<div class="alert alert-warn">⚠ {o}</div>'
    else:
        obs_html = '<div class="alert alert-ok"><strong>✓</strong> Sin inconsistencias detectadas entre las fuentes.</div>'

    sources_html = """
<ul class="sources-list">
  <li><strong>Padrón INE 2018</strong> — 88.4M registros locales</li>
  <li><strong>CheckID</strong> — SAT (RFC, régimen, 69/69B) + IMSS (NSS)</li>
  <li><strong>Tlaloc</strong> — RENAPO (CURP)</li>
  <li><strong>Singula</strong> — SAT (RFC validation, fallback)</li>
  <li><strong>ISSSTE</strong> — Padrón de empleados federales (2.7M)</li>
  <li><strong>Social Media Finder</strong> — tri_angle/social-media-finder vía Apify (13 redes)</li>
  <li><strong>Ollama Cloud</strong> — Análisis narrativo (glm-5.2)</li>
  <li><strong>OpenStreetMap</strong> — Geocodificación local (Nominatim México) + mapa de ubicación</li>
</ul>
"""

    # 2026-08-24: Sección de Inteligencia Integral (convivientes, consanguíneos,
    # vecinos, mapeo CFE y dictamen conclusivo). Se renderiza como página 08b
    # (entre CFE/ISSSTE/Singula y la conclusión).
    inteligencia_html = _render_inteligencia_section(inteligencia_data)

    actas_anexos_html = _render_actas_anexos(actas_anexos)

    alcance_html = _render_alcance_y_limites(subject_data, enrichment, extra_maps=extra_maps,
                                            non_matched_addresses=non_matched_addresses,
                                            repuve_addresses=repuve_addresses,
                                            actas_anexos=actas_anexos,
                                            inteligencia_data=inteligencia_data)
    metodo_html = _render_nota_metodologica(subject_data, enrichment, extra_maps=extra_maps)

    conclusion_html = f"""
<section class="page">
  <h2><span class="num">09</span> Observaciones y Conclusiones</h2>
  <h3>Validación Cruzada</h3>
  {obs_html}
  <h3>Alcance de este informe</h3>
  <p class="section-intro">Lo que cada fuente devolvió para este sujeto, los datos inferidos y los
  límites de cobertura están en la <strong>sección 11</strong>; la forma en que se hizo la búsqueda,
  en la <strong>sección 12</strong>. Se separaron allí porque antes se resolvían con un párrafo
  idéntico en todos los dossieres, que no decía nada de este caso.</p>
  <h3>Fuentes Utilizadas</h3>
  {sources_html}
</section>
"""

    clausula_html = f"""
<section class="page">
  <h2><span class="num">13</span> Confidencialidad y Uso</h2>
  <p class="section-intro">Este documento contiene información personal protegida por la LFPDPPP. Su
  uso está restringido a los fines autorizados por el titular. Prohibida su reproducción total o
  parcial sin consentimiento escrito. La veracidad de los datos corresponde a las fuentes
  consultadas; este reporte no certifica la identidad del sujeto.</p>
  <p class="section-intro">El documento se generó el {fecha} y refleja el estado de las fuentes en ese
  momento. Los datos que no se pudieron obtener están declarados en la sección 11, no omitidos.</p>
</section>
"""

    # ===== HTML COMPLETO =====
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Reporte de Verificación — {nombre}</title>
<style>{REPORT_CSS}</style>
</head>
<body>
{cover}
{narrative_html}
{padron_html}
{map_html}
{checkid_map_html}
{extra_maps_html}
{repuve_section_html}
{tlaloc_html}
{checkid_html}
{issste_html}
{singula_html}
{social_html}
{inteligencia_html}
{conclusion_html}
{actas_anexos_html}
{alcance_html}
{metodo_html}
{clausula_html}
</body>
</html>"""


def _render_actas_anexos(actas: list | None) -> str:
    """Renderiza la sección "Anexos — Actas del Registro Civil".

    actas: lista de dicts {uuid, acta_type, con_folio, created_at, status,
    r2_key, r2_url}. Sólo se incluyen las `status='completed'` con r2_url.

    Devuelve HTML de la sección anexos o string vacío si no hay ninguna.
    """
    if not actas:
        return ""
    completadas = [a for a in actas if a.get("status") == "completed" and a.get("r2_url")]
    if not completadas:
        return ""

    rows = "".join(
        f"""
    <tr>
      <td class="v">{_esc(a['acta_type'].capitalize())}{' (foliada)' if a.get('con_folio') else ''}</td>
      <td class="v">{_esc(a.get('created_at', ''))}</td>
      <td class="v"><code style="font-size:8.5pt;">{_esc(a['uuid'])}</code></td>
      <td class="v"><a href="{_esc(a['r2_url'])}" target="_blank" rel="noopener">Ver PDF</a></td>
    </tr>"""
        for a in completadas
    )
    return f"""
<section class="page">
  <h2><span class="num">10</span> Anexos — Actas del Registro Civil <span class="badge">R2</span></h2>
  <p class="section-intro">Documentos oficiales obtenidos del Registro Civil a través de Consulta Única. Cada PDF está firmado por el Registro Civil y almacenado en Cloudflare R2.</p>
  <table>
    <thead>
      <tr><th>Tipo de acta</th><th>Solicitada</th><th>UUID</th><th>Documento</th></tr>
    </thead>
    <tbody>
      {rows}
    </tbody>
  </table>
</section>
"""


def generate_html_to_pdf(html: str) -> bytes:
    """Convierte HTML a PDF usando weasyprint."""
    try:
        from weasyprint import HTML
        return HTML(string=html).write_pdf()
    except ImportError:
        raise RuntimeError("weasyprint no instalado")
    except Exception as e:
        raise RuntimeError(f"error generando PDF: {e}")


def generate_static_map(lat: float, lon: float, width: int = 780, height: int = 320,
                        zoom: int = 16) -> bytes:
    """Genera una imagen PNG de mapa estático con marcador usando staticmap.

    2026-08-24: valida bbox de México antes de generar el mapa. Si las
    coordenadas están fuera de México, lanza ValueError para que el caller
    use el fallback (sin mapa).

    Returns:
        bytes de la imagen PNG
    """
    # Bbox México (mismo que geocode_address)
    MX_LAT_MIN, MX_LAT_MAX = 14.0, 33.5
    MX_LON_MIN, MX_LON_MAX = -119.0, -86.5
    if not (MX_LAT_MIN <= lat <= MX_LAT_MAX and MX_LON_MIN <= lon <= MX_LON_MAX):
        raise ValueError(
            f"coordenadas fuera de México (lat={lat}, lon={lon}) — "
            "no se genera mapa para evitar geolocalización incorrecta"
        )
    from staticmap import StaticMap, CircleMarker
    import io

    m = StaticMap(width, height, url_template="https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png")

    # Círculo exterior blanco para visibilidad
    outer = CircleMarker((lon, lat), "white", 16)
    m.add_marker(outer)

    # Marcador rojo en la ubicación exacta
    marker = CircleMarker((lon, lat), "red", 10)
    m.add_marker(marker)

    image = m.render(zoom=zoom)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


_GEO_CON = None
_CP_CACHE: dict = {}

# Marcadores de interior que NO son parte de la calle: si se cuelan en la consulta,
# Nominatim no encuentra nada y la búsqueda por LIKE contra CFE devuelve cero.
_RE_INTERIOR = None


def _re_interior():
    global _RE_INTERIOR
    if _RE_INTERIOR is None:
        import re
        _RE_INTERIOR = re.compile(
            r"\b(INT|INTERIOR|PISO|P(?=\s*\d)|OFICINA|OFIC|DEPTO|DPTO|DEPT|DEPARTAMENTO|CASA|"
            r"EDIF|EDIFICIO|LOCAL|LOCALES|MZ|MZA|MANZANA|LT|LOTE|AND|ANDADOR|"
            r"PASILLO|BODEGA|NAVE|TORRE|PB|PLANTA)\b\.?", re.I)
    return _RE_INTERIOR


def _resolver_cp(cp: str) -> dict:
    """Colonia / municipio / estado desde el CP, con las tablas locales del proyecto.

    El generador enviaba `colonia=""` porque nunca consultaba el CP, aunque la
    respuesta está en geo.db y sepomex.db. Sin red y en memoria.
    """
    global _GEO_CON
    cp = (cp or "").strip()
    if not (len(cp) == 5 and cp.isdigit() and cp != "00000"):
        return {}
    if cp in _CP_CACHE:
        return _CP_CACHE[cp]
    dato = {}
    try:
        import duckdb
        from pathlib import Path
        if _GEO_CON is None:
            ruta = Path(__file__).resolve().parent.parent / "bases" / "geo.db"
            _GEO_CON = duckdb.connect(str(ruta), read_only=True)
        fila = _GEO_CON.execute(
            "SELECT colonia, municipio, estado FROM cp WHERE cp = ? ORDER BY colonia LIMIT 1",
            (cp,)).fetchone()
        if fila:
            dato = {"colonia": fila[0] or "", "municipio": fila[1] or "", "estado": fila[2] or ""}
    except Exception:
        dato = {}
    _CP_CACHE[cp] = dato
    return dato


def limpiar_direccion(direccion: str, cp: str = "") -> dict:
    """Separa una dirección cruda en calle + número y resuelve la colonia por CP.

    El padrón, la banca y la telefónica guardan el domicilio como un bloque de
    texto («RIO SAN JOAQUIN 406 INT PISO 3 OFICINA 3»). Enviado tal cual, Nominatim
    no lo ubica y el LIKE contra CFE no encuentra nada, y el informe acababa
    diciendo «sin ubicación verificable» sobre una dirección que sí existe.

    Devuelve {calle, num_ext, interior, colonia, municipio, estado, cp, query, calle_cfe}.
    """
    import re
    t = re.sub(r"\s+", " ", (direccion or "").replace("\n", " ")).strip(" ,;.")
    # 2026-10-13: muchas direcciones vienen con comas («AV REFORMA 100 INT 5,
    # COL CENTRO, CDMX, 06060»). Sólo el primer segmento es la calle; de los demás
    # se rescatan la colonia y el CP cuando no llegaron como argumento.
    segmentos = [s.strip(" ,;.") for s in re.split(r"[,;]", t) if s.strip(" ,;.")]
    cp_txt = ""
    for s in reversed(segmentos):
        if re.fullmatch(r"\d{5}", s):
            cp_txt = s
            segmentos = [x for x in segmentos if x is not s]
            break
    colonia_txt = ""
    for s in segmentos[1:]:
        if re.match(r"^(COL|COLONIA|FRACC|BARRIO|UNIDAD|EJIDO|AMPL|SECC)\b", s, re.I):
            colonia_txt = s
            break
    if segmentos:
        t = segmentos[0]
    cp = (cp or "").strip() or cp_txt
    calle_num, interior = t, ""
    m = _re_interior().search(t)
    if m and m.start() > 2:
        calle_num, interior = t[:m.start()].strip(" ,;."), t[m.start():].strip(" ,;.")
    num_ext = ""
    m = re.search(r"(?:^|\s)(\d+[A-Za-z]?(?:\s?(?:BIS|A|B))?)$", calle_num)
    if m:
        num_ext = m.group(1).strip()
        calle_num = calle_num[:m.start()].strip(" ,;.")
    calle = calle_num.strip()
    dato = _resolver_cp(cp)
    # La colonia que declara la dirección manda sobre la que deduce el CP: es la
    # del propio registro y Nominatim la usa para desambiguar la calle.
    colonia = colonia_txt or dato.get("colonia", "")
    municipio = dato.get("municipio", "")
    estado = dato.get("estado", "")
    partes = [f"{calle} {num_ext}".strip() if (calle and num_ext) else calle,
              colonia, municipio, estado, (cp or "").strip()]
    query = ", ".join([p for p in partes if p])
    return {"calle": calle, "num_ext": num_ext, "interior": interior,
            "colonia": colonia, "colonia_cp": dato.get("colonia", ""),
            "municipio": municipio, "estado": estado,
            "cp": (cp or "").strip(), "query": query, "calle_cfe": calle.upper()}


_GEO_CACHE: dict = {}
_GEO_ULTIMA = [0.0]


def _nominatim_espera() -> None:
    """Respeta el límite del Nominatim público (≤1 petición por segundo)."""
    import time
    delta = time.time() - _GEO_ULTIMA[0]
    if delta < 1.1:
        time.sleep(1.1 - delta)
    _GEO_ULTIMA[0] = time.time()


def limpiar_cache_geocode() -> None:
    """Vacía la caché de geocodificado (la usan las pruebas y la regeneración de un
    dossier completo, para no arrastrar resultados de una corrida anterior)."""
    _GEO_CACHE.clear()


def geocode_address(direccion: str, cp: str = "") -> Optional[dict]:
    """Geocodifica una dirección mexicana vía Nominatim.

    2026-08-13: intenta Nominatim LOCAL primero (más rápido, sin rate limit),
    fallback al público si falla.

    2026-08-24: valida que el resultado esté dentro del bbox aproximado de
    México (lat 13.5-33.5, lon -119 a -86). Si Nominatim devuelve coords
    fuera de México (porque la calle tiene nombre USA o hay ambigüedad),
    intenta el siguiente resultado hasta encontrar uno válido. Si todos
    están fuera, devuelve None.

    Returns:
        dict con {lat, lon, display_name} o None
    """
    import urllib.request
    import urllib.parse
    import os

    local_url = os.environ.get("NOMINATIM_LOCAL_URL", "http://127.0.0.1:8088")
    public_url = "https://nominatim.openstreetmap.org"

    if not direccion and not cp:
        return None

    # Caché por dirección+CP: en un dossier se repiten domicilios y cada repetición
    # gastaba una petición contra el Nominatim público.
    clave = (str(direccion).strip(), str(cp).strip())
    if clave in _GEO_CACHE:
        return _GEO_CACHE[clave]

    # 2026-10-13: la dirección cruda trae el interior pegado («... 406 INT PISO 3
    # OFICINA 3») y sin colonia. Se limpia y se completa con la colonia del CP
    # antes de armar la consulta: es lo que hacía fallar el geocodificado.
    limpio = limpiar_direccion(direccion, cp)

    # Bbox aproximado de México continental + algunas islas
    # (sin Yucatán sur ni Quintana Roo oriental que están en 18°N).
    # Lat: 14.5 (sur Chiapas) a 32.7 (norte Baja California).
    # Lon: -118.5 (costa Pacífico) a -86.7 (Quintana Roo).
    MX_LAT_MIN, MX_LAT_MAX = 14.0, 33.5
    MX_LON_MIN, MX_LON_MAX = -119.0, -86.5

    def _is_in_mexico(lat, lon):
        return MX_LAT_MIN <= lat <= MX_LAT_MAX and MX_LON_MIN <= lon <= MX_LON_MAX

    def _build_params(local: bool) -> str:
        consulta = limpio.get("query") or ""
        if consulta:
            params = {
                "q": f"{consulta}, Mexico",
                "format": "jsonv2" if local else "json",
                # Pedimos varios resultados para poder elegir el que esté en México.
                "limit": "5",
            }
        else:
            # Sin calle utilizable: al menos la colonia/municipio que da el CP,
            # que ubica mejor que el código postal suelto.
            zona = ", ".join([p for p in (limpio.get("colonia"), limpio.get("municipio"),
                                          limpio.get("estado")) if p])
            if zona:
                params = {
                    "q": f"{zona}, Mexico",
                    "format": "jsonv2" if local else "json",
                    "limit": "5",
                }
            else:
                params = {
                    "postalcode": cp,
                    "country": "Mexico",
                    "format": "jsonv2" if local else "json",
                    "limit": "5",
                }
        return urllib.parse.urlencode(params)

    def _do_request(url_base: str, params_str: str, use_ua: bool):
        url = f"{url_base}/search?{params_str}"
        headers = {"Accept": "application/json"}
        if use_ua:
            headers["User-Agent"] = "ArgosOSINT/1.0 (argos-osint.com)"
        ultimo = None
        # Sólo se reintenta contra el público: el local, si está caído, lo está para
        # toda la corrida y reintentarlo sólo gasta tiempo.
        for intento in range(2 if use_ua else 1):
            # 2026-10-13: el Nominatim público pide como máximo UNA petición por
            # segundo. Sin la instancia local (que puede estar caída), ir a la
            # carrera devuelve 429 y el informe acaba diciendo «no ubicada» sobre
            # direcciones que sí existen: se espera y se reintenta una vez.
            if use_ua:
                _nominatim_espera()
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    return json.loads(resp.read().decode())
            except Exception as e:
                ultimo = e
                if intento == 0:
                    import time as _t
                    _t.sleep(2.0)
        raise ultimo

    def _pick_in_mexico(results):
        """Devuelve el primer resultado cuyas coordenadas caen en México."""
        if not results:
            return None
        for r in results:
            try:
                lat = float(r["lat"])
                lon = float(r["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            if _is_in_mexico(lat, lon):
                return {"lat": lat, "lon": lon,
                        "display_name": r.get("display_name", ""),
                        "source": None}  # source se setea fuera
        return None

    # Precisión declarada: con calle es una ubicación de calle; si sólo se pudo
    # usar la colonia del CP, el informe lo dice en vez de simular precisión.
    precision = "calle" if limpio.get("calle") else "colonia"

    def _cerrar(picked, precision_forzada=None):
        if picked:
            picked["precision"] = precision_forzada or precision
            picked["consulta"] = limpio.get("query") or ""
            # Sólo se cachean los aciertos: un fallo de red no debe quedar pegado.
            _GEO_CACHE[clave] = picked
        return picked

    # 1) Intentar local primero
    if local_url:
        try:
            data = _do_request(local_url, _build_params(local=True), use_ua=False)
            picked = _pick_in_mexico(data)
            if picked:
                picked["source"] = "local"
                return _cerrar(picked)
        except Exception:
            pass

    # 2) Fallback al público
    try:
        data = _do_request(public_url, _build_params(local=False), use_ua=True)
        picked = _pick_in_mexico(data)
        if picked:
            picked["source"] = "public"
            return _cerrar(picked)
    except Exception:
        pass

    # 3) Último recurso: la colonia del código postal, DECLARADO como aproximación.
    # Antes se devolvía None y el informe decía «sin ubicación verificable» aunque la
    # colonia fuera ubicable: mejor una referencia aproximada y rotulada.
    # Nominatim no conoce las secciones («Lomas de Chapultepec I Sección» da cero,
    # «Lomas de Chapultepec» ubica), así que se prueban las variantes sin sección.
    def _base_colonia(s):
        import re as _re
        return _re.sub(r"\s*(([IVX]+|\d+[aº°]?)\s+)?secci[oó]n.*$", "", s or "", flags=_re.I).strip(" ,;.")

    candidatas = []
    for c in (limpio.get("colonia"), limpio.get("colonia_cp")):
        if c:
            candidatas.append(c)
            b = _base_colonia(c)
            if b and b not in candidatas:
                candidatas.append(b)
    for colonia_cand in candidatas:
        try:
            zona = ", ".join([p for p in (colonia_cand, limpio.get("municipio"),
                                          limpio.get("estado"), cp) if p])
            params = urllib.parse.urlencode({"q": f"{zona}, Mexico", "format": "json", "limit": "5"})
            data = _do_request(public_url, params, use_ua=True)
            picked = _pick_in_mexico(data)
            if picked:
                picked["source"] = "public"
                picked["colonia_usada"] = colonia_cand
                return _cerrar(picked, precision_forzada="colonia")
        except Exception:
            continue

    return _cerrar(None)
