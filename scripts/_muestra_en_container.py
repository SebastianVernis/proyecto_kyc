"""Renderiza la muestra de las secciones 11 y 12 con el motor del contenedor
(weasyprint), cargando la versión NUEVA de report_generator desde /tmp, sin
reemplazar el código que está sirviendo el servicio.
"""
import importlib.util
import sys

sys.path.insert(0, "/app")

spec = importlib.util.spec_from_file_location("rg_new", "/tmp/rg_new.py")
R = importlib.util.module_from_spec(spec)
sys.modules["rg_new"] = R
spec.loader.exec_module(R)

sujeto = {
    "nombre_completo": "FÉLIX TOBÍAS ARANA MALDONADO",
    "curp": "AAMF670107HMCRLL05", "rfc": "AAMF670107",
    "folio": "99346045", "seccion": "678", "cp": "70610",
    "calle": "C BENITO JUAREZ", "ext": "S/N", "colonia": "COL HIDALGO ORIENTE",
    "fecnac": "1967-01-07", "sexo": "H", "edad": "59", "e": "20",
}
enrichment = {
    "checkid": {"exitoso": True},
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

muestra = html

pdf = R.generate_html_to_pdf(muestra)
open("/tmp/muestra.pdf", "wb").write(pdf)
print("PDF generado:", len(pdf), "bytes | secciones incluidas:", fragmento.count("<section"))
