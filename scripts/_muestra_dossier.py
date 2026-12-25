"""Genera una muestra en PDF de las secciones nuevas (11 y 12) con datos reales,
para revisar el resultado sin tocar el servicio en vivo.
"""
import re
import sys

sys.path.insert(0, "/mnt/disco2/projects/kyc/proyecto_kyc/backend")
import duckdb  # noqa: E402
import report_generator as R  # noqa: E402

CURP = "AAMF670107HMCRLL05"
con = duckdb.connect("/mnt/disco2/projects/kyc/proyecto_kyc/bases/padron.duckdb", read_only=True)
fila = con.execute("SELECT * FROM padron WHERE upper(trim(curp))=? LIMIT 1", (CURP,)).fetchone()
cols = [d[0] for d in con.description]
sujeto = dict(zip(cols, fila))
con.close()

enrichment = {
    "checkid": {"exitoso": True, "datos": "RFC, régimen, NSS"},
    "tlaloc_curp": {"valid": True},
    "issste": {},
    "social_media": {"total_encontrados": 0, "perfiles": [], "coincidencias_exactas": 0},
}
maps = [
    {"titulo": "Domicilio declarado ante la telefónica", "fuente": "telcel",
     "direccion": "IGNACIO MATAMOROS", "cp": "70790", "lat": 15.9, "lon": -95.9,
     "display_name": "Santiago Astata, Oaxaca", "precision": "calle",
     "geocode_source": "public", "image_b64": None, "metadata": {}},
    {"titulo": "Domicilio electoral", "fuente": "padron", "direccion": "BENITO JUAREZ",
     "cp": "70610", "lat": 16.1, "lon": -95.2, "display_name": "Salina Cruz, Oaxaca",
     "precision": "colonia", "geocode_source": "public", "image_b64": None, "metadata": {}},
]

html = R.generate_subject_html(sujeto, narrative="", enrichment=enrichment, extra_maps=maps,
                               non_matched_addresses=[{"direccion": "CALLE X 100", "fuente": "repuve"}])

# Recorto sólo las secciones 11 y 12 para la muestra
i11 = html.find('<span class="num">11</span>')
i12 = html.find('<span class="num">12</span>')
fin = html.find("</section>", html.find("</section>", i12) + 1) + len("</section>")
muestra = f"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<title>Muestra — Alcance y método</title><style>{R.REPORT_CSS}</style></head><body>
{html[i11 - len('<section class="page">'):fin]}
</body></html>"""

ruta = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes/_muestra_alcance_y_metodo.html"
open(ruta, "w").write(muestra)
print("HTML:", ruta, len(muestra), "bytes")

solo = re.sub(r"<[^>]+>", " ", html[i11:fin])
solo = re.sub(r"\s+", " ", solo)
for frase in ("Domicilios recabados", "precisión de calle", "nivel colonia", "Sin ubicación posible",
              "no incluye Oaxaca", "Qué cerraría cada hueco", "una consulta por segundo"):
    print(f"  {'✓' if frase in solo else '✗'} {frase}")
print("\nmuestra de texto:", solo[:600])
