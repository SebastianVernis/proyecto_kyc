#!/usr/bin/env python3
"""f17_consolida.py — consolida fiscal + seguridad social + Apify en un solo markdown."""
import json, os
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
REP = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
OUT = os.path.join(REP, "KYC_FISCAL_SEGSOCIAL_APIFY_2026-10-10.md")

def carga(n):
    p = os.path.join(HERE, n)
    return json.load(open(p)) if os.path.exists(p) else None

f12 = carga("f12_seg_social.json"); f13 = carga("f13_apify.json")
f13b = carga("f13b_apify_social.json"); f15 = carga("f15_fiscal.json"); f16 = carga("f16_fiscal_segsocial.json")

L = []
w = L.append
w("# KYC · Fiscal + Seguridad social + Apify — sujeto JANETH ILIANA HERRERA FLORES")
w("")
w("**Fecha:** 10 de octubre de 2026  ·  **Sujeto:** CURP `HEFJ670314MOCRLN01` · RFC local `HEFJ670314`")
w("**Herramientas:** bases locales del corpus `./bases`, proveedores del proyecto (ConsultaÚnica v3, CheckID),")
w("broker Apify del proyecto (`backend/apify_broker.py`).")
w("")
w("## 1. FISCAL")
w("")
rfc = (f16 or {}).get("resultados", {}).get("fiscal_rfc_search (SAT)", {})
w(f"- **RFC completo ante el SAT:** `{rfc.get('rfc')}` — válido: **{rfc.get('valido')}**. "
  "El corpus local sólo tenía la raíz de 10 caracteres; el proveedor reconstruye y valida el RFC completo.")
w("- **Huella fiscal en el corpus (barrido por RFC sobre las 68 bases):** aparece **sólo en el volcado de "
  "telefonía** (7 tablas, 4 corpus distintos: `telcel` / `telcel_master_v2` / `telcel_mexico_master` / `telcel1_master`, "
  "2 filas por corpus).")
w("- **Cero registros bancarios:** ninguna base de banco (banorte, hsbc, citibanamex, santander 1-7, bancomer, "
  "bancoppel, amex) contiene su RFC. Tampoco REPUVE ni empleadores.")
w("- **CheckID (proveedor fiscal original del proyecto): APAGADO.** Saldo `resultado: 0` y servicio además "
  "bloqueado temporalmente; la consulta devuelve `E901 «tus consultas se han agotado»`. Está detrás de "
  "`CHECKID_ENABLED=false` en la configuración. Su papel lo cubre ConsultaÚnica.")
w("")
w("## 2. SEGURIDAD SOCIAL")
w("")
w("- **NSS `78876721578`** — aparece **únicamente** en sus registros y coinciden las **dos fuentes IMSS "
  "independientes** (`imss_asegurados` y `imss_segmentacion`): identidad coherente, no un valor suelto.")
w("- **IMSS:** registro patronal `D6897021` / `D689705710`, razón social *«INCORPORACIÓN VOLUNTARIA PARA PERSONAS "
  "TRABAJADORAS INDEPENDIENTES»*, zona OAXACA, delegación **21**, OOAD Oaxaca, **Unidad de Medicina Familiar 65 "
  "(Santa Lucía del Camino)**, primer nivel. Edad 58, femenino.")
w("- **Modalidad:** asegurados la reporta como *Esquema Integral de Seguridad Social*; segmentación la etiqueta "
  "como *trabajadores permanentes y temporales*. La razón social de incorporación voluntaria es la que manda: "
  "cotiza **como independiente**, no por un empleo formal.")
w("- **Sueldo base reportado:** `027880` en el campo crudo (centavos) → **$278.80**; consistente con una base "
  "mínima de incorporación voluntaria.")
w("- **AFORE INVERCAP**, con app activa. Registra teléfono **9511306211** y correo "
  "**iliana_flores67@hotmail.com**.")
w("- **ISSSTE: no aparece.** El barrido por apellidos devuelve 117 empleados HERRERA/FLORES y ninguno es ella. "
  "Su seguridad social es IMSS, no ISSSTE.")
w("- ConsultaÚnica `nss_lookup`: **HTTP 500 del proveedor** en dos intentos, sin cargo (saldo intacto 243). "
  "El NSS se obtuvo de las bases locales, que además lo validan por doble fuente.")
w("")
w("## 3. VINCULACIÓN DE LÍNEAS (IFETEL, vía ConsultaÚnica)")
w("")
w("- `9515579981` → **móvil, TELCEL**")
w("- `9512273474` → **móvil, DIRI TELECOMUNICACIONES** (operador móvil virtual)")
w("- La segunda línea no figura bajo Telcel en el corpus: el operador registrado ante el regulador es otro.")
w("")
w("## 4. APIFY")
w("")
w("- **Cuenta:** plan free, gasto **$0.1992 de $5.00** (la corrida costó ≈ $0.196).")
w("- **`tri_angle~social-media-finder` (13 redes):** el único actor que devolvió resultados. **26 items** para la "
  "persona (2 nombres × 13 redes) y **13** para la página.")
w("- **Los otros dos actores del broker fallaron:** `facebook-user-search` (lexis-solutions) → *run TIMED-OUT*; "
  "`apify~facebook-search-scraper` → *«Empty or private data for provided input»*.")
w("")
w("### Candidatos devueltos (SIN VERIFICAR — ver advertencia)")
w("")
w("| Nombre consultado | Red | URL candidata |")
w("|---|---|---|")
if f13b:
    for it in f13b["consultas"]["persona"]["items"]:
        if it.get("socialProfileUrl"):
            w(f"| {it['inputProfileName']} | {it['social']} | {it['socialProfileUrl']} |")
    for it in f13b["consultas"]["pagina"]["items"]:
        if it.get("socialProfileUrl"):
            w(f"| {it['inputProfileName']} | {it['social']} | {it['socialProfileUrl']} |")
w("")
w("> **Advertencia de método:** este actor es un buscador de *nombres de usuario* al estilo Sherlock: prueba "
  "variantes del nombre en cada sitio y devuelve la URL que responde. **No verifica identidad.** La mayoría son "
  "colisiones de nombre — `github.com/klerith`, `github.com/topics` o `youtube.com/@lsh26` no tienen relación "
  "alguna con el caso. Se listan como **candidatos a abrir y descartar**, no como hallazgos. El único que merece "
  "revisión es `facebook.com/lana.herrera.7`, que calca el identificador «llana Herrera».")
w("")
w("## 5. HALLAZGOS NUEVOS (no estaban en el informe)")
w("")
w("| Dato | Valor | Fuente |")
w("|---|---|---|")
w(f"| RFC completo (con homoclave) | `{rfc.get('rfc')}` | ConsultaÚnica / SAT |")
w("| NSS | `78876721578` | IMSS (doble fuente) |")
w("| Unidad médica | UMF 65 Santa Lucía del Camino, delegación 21 | IMSS segmentación |")
w("| AFORE | AFORE INVERCAP (app activa) | ConsultaÚnica |")
w("| Teléfono nuevo | `9511306211` | AFORE |")
w("| Correo | `iliana_flores67@hotmail.com` | AFORE |")
w("")
w("**Sobre «llana Herrera»:** el correo registrado ante la AFORE es `iliana_flores67` — *Iliana* + *Flores* + 67 "
  "(año de nacimiento). Es la primera evidencia de una fuente institucional que escribe **Iliana** y no *Liliana*, "
  "lo que pesa en la disyuntiva que el informe dejó abierta entre Janeth Iliana Herrera Flores y Liliana Herrera "
  "Martínez. No es el correo de la cuenta de Facebook, así que **no cierra** el punto por sí solo.")
w("")
w("## 6. DOS DEFECTOS ENCONTRADOS EN LA PLATAFORMA")
w("")
w("1. **El DNS de los contenedores está roto.** El `/etc/resolv.conf` del host lo reescribe Tailscale a "
  "`100.100.100.100` (MagicDNS), que no es alcanzable desde dentro de un contenedor; Docker lo propaga y "
  "**ningún contenedor resuelve nombres**. Por eso CheckID y Apify no pudieron consultarse desde `kyc-backend` y "
  "hubo que ejecutarlos desde el host. Afecta a cualquier servicio que salga a internet.")
w("2. **`backend/apify_broker.py`: la búsqueda social siempre falla.** El default de `socials` para "
  "`tri_angle~social-media-finder` incluye `twitter`, `snapchat`, `reddit` y `spotify`, que el actor rechaza "
  "(sólo acepta askfm, discord, facebook, github, instagram, linkedin, medium, pinterest, steam, threads, tiktok, "
  "twitch, youtube) → **HTTP 400 invalid-input** en toda llamada. Corregir la lista, y recuerda que un cambio en "
  "`backend/*.py` exige `docker compose build backend && docker compose up -d backend`.")
w("")
w("## 7. COSTOS")
w("")
w("- **ConsultaÚnica:** 4 créditos de 247 (RFC search, RFC validation, AFORE, 2× IFETEL = 5 llamadas, 4 cobradas; "
  "el nss_lookup falló y no cobró). Saldo final **243**, verificado leyendo el saldo antes y después.")
w("- **CheckID:** 0 créditos, sin gasto posible.")
w("- **Apify:** ≈ $0.196 USD.")
w("")
w("## 8. ARCHIVOS")
w("")
for n in ("f12_seg_social.json", "f13_apify.json", "f13b_apify_social.json", "f15_fiscal.json",
          "f16_fiscal_segsocial.json", "f14_barrido.log"):
    w(f"- `scripts/dir_OAXACA_JUAREZ/{n}`")

open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("->", OUT, f"({os.path.getsize(OUT)/1024:.1f} KB)")
