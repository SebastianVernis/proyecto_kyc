#!/usr/bin/env python3
"""
f10_mapa_caso.py — Dataset del mapa DEL CASO (solo puntos relevantes).
  · 5 direcciones IP del dossier
  · 3 CP que el dossier asigna a las fichas
  · domicilios de las entidades halladas (padron + CFE + contacto)
Salida: caso_datos.json , MAPA_CASO_UBICACIONES.csv
Geocodifica con Nominatim (cache propio) y deriva la precision del `type` devuelto.
"""
import json, os, csv, time, unicodedata, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
BASES = "/mnt/disco2/projects/kyc/proyecto_kyc/bases"
CACHE = os.path.join(HERE, "_geocode_caso.json")
UA = {"User-Agent": "proyecto-kyc/1.0 (analisis interno; contacto: sebastianvernis)"}
PUNTUAL = {"house","building","residential","apartments","road","street","neighbourhood","quarter",
           "suburb","village","hamlet","yes","commercial","retail","school","pedestrian","square",
           "tertiary","secondary","primary","service","university","hospital","park"}
ADMIN = {"municipality","city","town","county","state","administrative","region","postcode"}

cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
def geo(q):
    if q in cache: return cache[q]
    u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "jsonv2", "limit": 1, "addressdetails": 1, "accept-language": "es"})
    try:
        r = urllib.request.Request(u, headers=UA)
        with urllib.request.urlopen(r, timeout=25) as f: d = json.load(f)
        if d:
            t = d[0]; ty = t.get("type", "")
            prec = "exacta" if ty in ("house", "building") else ("aprox" if ty in PUNTUAL else ("cp" if ty in ADMIN else "otra"))
            out = {"lat": float(t["lat"]), "lon": float(t["lon"]), "display": t.get("display_name"),
                   "tipo": ty, "precision": prec}
        else:
            out = {"lat": None, "lon": None, "display": None, "tipo": None, "precision": "sin_geo"}
    except Exception as e:
        out = {"lat": None, "lon": None, "display": None, "tipo": None, "precision": "error"}
    cache[q] = out; json.dump(cache, open(CACHE, "w"), ensure_ascii=False, indent=1)
    time.sleep(1.15); return out

# ---------------- puntos del caso ----------------
HOGAR = "Trinidad de las Huertas, 68120, Oaxaca de Juárez, Oaxaca, México"
INFON = "INFONAVIT 1ro. de Mayo, 68027, Oaxaca de Juárez, Oaxaca, México"
FOVIS = "FOVISSSTE, 68027, Oaxaca de Juárez, Oaxaca, México"
ISSST = "ISSSTE, 68024, Oaxaca de Juárez, Oaxaca, México"
ENTIDADES = [
 dict(id="E1", nombre="JANETH ILIANA HERRERA FLORES",
      dirq="HUERTA LOS PERALES 104, Trinidad de las Huertas, Oaxaca de Juárez, Oaxaca, México", dirq2=HOGAR,
      etiqueta="Domicilio del padrón (CURP HEFJ670314MOCRLN01)", cp="68120",
      fuente="Padrón INE + Telcel (mismo domicilio)", evidencia="Coincidencia de nombre y domicilio en dos fuentes independientes", kind="entidad"),
 dict(id="E2", nombre="CFE · HTO LOS PERALES 104",
      dirq="HUERTA LOS PERALES 104, Trinidad de las Huertas, Oaxaca de Juárez, Oaxaca, México", dirq2=HOGAR,
      etiqueta="Medidor 679041005451 · titular JANETH ILIANA HERRERA FLORES", cp="68120",
      fuente="CFE (zona OAXACA)", evidencia="Titularidad del suministro a su nombre", kind="entidad"),
 dict(id="E3", nombre="CFE · SIETE DE ENERO MZ O",
      dirq="SIETE DE ENERO, INFONAVIT 1ro. de Mayo, Oaxaca de Juárez, Oaxaca, México", dirq2=INFON,
      etiqueta="Medidor 679080116848 · titular JANETH ILIANA HERRERA FLORES", cp="68027",
      fuente="CFE (zona OAXACA)", evidencia="Titularidad del suministro a su nombre", kind="entidad"),
 dict(id="E4", nombre="CFE · AND. CAOBA 2",
      dirq="CAOBA, INFONAVIT 1ro. de Mayo, Oaxaca de Juárez, Oaxaca, México", dirq2=INFON,
      etiqueta="Medidor 679080416353 · titular JANETH ILIANA HERRERA FLORES", cp="68027",
      fuente="CFE (zona OAXACA)", evidencia="Titularidad del suministro a su nombre", kind="entidad"),
 dict(id="E5", nombre="CFE · MARTIRES DE CHICAGO 711",
      dirq="MARTIRES DE CHICAGO 711, FOVISSSTE, Oaxaca de Juárez, Oaxaca, México", dirq2=FOVIS,
      etiqueta="Medidor 679201221041 · titular JANETH ILIANA HERRERA FLORES", cp="68027",
      fuente="CFE (zona OAXACA)", evidencia="Titularidad del suministro a su nombre", kind="entidad"),
 dict(id="E6", nombre="ALEJANDRINA MONTAÑO SÁNCHEZ",
      dirq="RUFO FIGUEROA, ISSSTE, Oaxaca de Juárez, Oaxaca, México", dirq2=ISSST,
      etiqueta="Contacto telefónico en una línea de la candidata (RFC MOSA481201)", cp="68024",
      fuente="Telefonía (tel_contacto)", evidencia="Vínculo de contacto telefónico; unidad FOVISSSTE/ISSSTE donde la candidata tiene otro medidor", kind="entidad"),
 dict(id="E7", nombre="LILIANA HERRERA MARTINEZ",
      dirq="ALMENDROS 721, Reforma, 68050, Oaxaca de Juárez, Oaxaca, México", dirq2="Reforma, 68050, Oaxaca de Juárez, Oaxaca, México",
      etiqueta="Candidata alterna (RFC HEML890402)", cp="68050",
      fuente="Telefonía (tres bases)", evidencia="Domicilio en la colonia del CP que el dossier asigna a la ficha de persona", kind="entidad"),
]

CP_FIJOS = [
 dict(id="CP68043", nombre="CP 68043", kind="cp_dossier", lat=17.0717, lon=-96.7269, cp="68043",
      etiqueta="CP del dossier — página El Blog del Capo", fuente="Dossier OSINT", precision="cp",
      evidencia="CP declarado en la ficha de la página"),
 dict(id="CP68044", nombre="CP 68044", kind="cp_dossier", lat=17.0724, lon=-96.7160, cp="68044",
      etiqueta="CP del dossier", fuente="Dossier OSINT", precision="cp", evidencia="CP del historial de IP"),
 dict(id="CP68050", nombre="CP 68050", kind="cp_dossier", lat=17.0764, lon=-96.7205, cp="68050",
      etiqueta="CP del dossier — ficha de persona", fuente="Dossier OSINT", precision="cp",
      evidencia="CP declarado en la ficha de llana Herrera"),
]

f5 = json.load(open(os.path.join(HERE, "f5_ip.json")))
IPS = [dict(id=f"IP{i+1}", nombre=r["ip"], kind="ip", lat=float(r["lat_api"]), lon=float(r["lon_api"]),
            cp=r["cp_api"], etiqueta=r["tipo"], fuente=r["isp"] + " · " + r["asn"],
            precision="ciudad", evidencia=r["rdns"] if r["rdns"].startswith("dsl") else "sin DNS inverso",
            fechas=r["fechas"], n=r["menciones"])
       for i, r in enumerate(f5)]

print("geocodificando domicilios del caso ...")
ent = []
for e in ENTIDADES:
    g = geo(e["dirq"]); via = "direccion"
    if g["lat"] is None and e.get("dirq2"):
        g = geo(e["dirq2"]); via = "colonia+CP"
        if g["lat"] is not None and g["precision"] in ("cp", "otra"):
            g = dict(g, precision="cp")
    if g["lat"] is None and e.get("cp"):
        g = geo(f"{e['cp']}, Oaxaca de Juárez, Oaxaca, México"); via = "solo CP"
        if g["lat"] is not None: g = dict(g, precision="cp")
    e2 = dict(e); e2.update({k: g[k] for k in ("lat", "lon", "display", "tipo", "precision")}); e2["via"] = via
    ent.append(e2)
    print(f"   {e['id']} {e['nombre'][:36]:38} {str(g['precision']):7} via {via:12} {str(g['tipo']):16} {g['lat']},{g['lon']}")

data = {"generado": time.strftime("%Y-%m-%d %H:%M"), "objeto": "Oaxaca de Juárez (17.0606, -96.7254)",
        "puntos": ent + CP_FIJOS + IPS}
json.dump(data, open(os.path.join(HERE, "caso_datos.json"), "w"), ensure_ascii=False, indent=1)

with open(os.path.join(HERE, "MAPA_CASO_UBICACIONES.csv"), "w", newline="", encoding="utf-8") as fh:
    cols = ["id","kind","nombre","etiqueta","cp","lat","lon","display","tipo","precision","fuente","evidencia","dirq"]
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for p in data["puntos"]: w.writerow({k: p.get(k, "") for k in cols})

sin = [p for p in data["puntos"] if p.get("lat") is None]
print(f"\npuntos: {len(data['puntos'])}  (entidades {len(ent)}, CP {len(CP_FIJOS)}, IP {len(IPS)}) | sin_geo: {len(sin)}")
