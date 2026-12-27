#!/usr/bin/env python3
"""
f7_mapa_datos.py — Dataset del mapa de densidad territorial.
  1) Agrega el universo normalizado por (CP, colonia).
  2) Geocodifica con Nominatim (cache en _geocode_map.json).
  3) Exporta mapa_datos.json + MAPA_UBICACIONES.csv
Precision derivada del `type` devuelto, nunca de "respondio".
"""
import duckdb, os, json, time, csv, urllib.request, urllib.parse, re

HERE=os.path.dirname(os.path.abspath(__file__))
CACHE=os.path.join(HERE,"_geocode_map.json")
LOG=os.path.join(HERE,"f7_mapa.log")
def log(*a):
    m=" ".join(str(x) for x in a); print(m,flush=True); open(LOG,"a").write(m+"\n")
if os.path.exists(LOG): os.remove(LOG)

UA={"User-Agent":"proyecto-kyc/1.0 (analisis interno; contacto: sebastianvernis)"}
PUNTUAL={"house","building","residential","apartments","road","street","neighbourhood",
         "quarter","suburb","village","hamlet","yes","commercial","retail","school",
         "place_of_worship","park","pedestrian","square","bus_stop","hotel","hospital"}
ADMIN={"municipality","city","town","county","state","administrative","region","postcode"}

# ---------- 1. agregacion ----------
con=duckdb.connect()
log("agregando universo normalizado por CP+colonia ...")
rows=con.execute(f"""
select cp, colonia, count(*) n, count(distinct curp) ncurp,
       count(distinct nombre) nnombres, string_agg(distinct base,'|') fuentes
from read_csv_auto('{HERE}/PERSONAS_OAXACA_JUAREZ_norm.csv', all_varchar=true, union_by_name=true)
where cp is not null
group by 1,2 order by n desc""").fetchall()
log(f"  {len(rows):,} combinaciones CP+colonia")
TOP=rows[:160]
CP_DOSSIER={"68043","68044","68050"}

# ---------- 2. geocodificacion ----------
cache=json.load(open(CACHE)) if os.path.exists(CACHE) else {}
def geocode(q):
    if q in cache: return cache[q]
    u="https://nominatim.openstreetmap.org/search?"+urllib.parse.urlencode(
        {"q":q,"format":"jsonv2","limit":1,"addressdetails":1,"accept-language":"es"})
    try:
        r=urllib.request.Request(u,headers=UA)
        with urllib.request.urlopen(r,timeout=25) as f: d=json.load(f)
        if d:
            t=d[0]; ty=t.get("type","")
            prec = "exacta" if ty in ("house","building") else ("aprox" if ty in PUNTUAL else ("cp" if ty in ADMIN else "otra"))
            out={"lat":float(t["lat"]),"lon":float(t["lon"]),"display":t.get("display_name"),
                 "tipo":ty,"precision":prec}
        else: out={"lat":None,"lon":None,"display":None,"tipo":None,"precision":"sin_geo"}
    except Exception as e:
        out={"lat":None,"lon":None,"display":None,"tipo":None,"precision":"error:"+str(e)[:60]}
    cache[q]=out
    json.dump(cache,open(CACHE,"w"),ensure_ascii=False,indent=1)
    time.sleep(1.15)
    return out

log("\ngeocodificando (Nominatim, 1 req/s) ...")
pts=[]
for i,(cp,col,n,ncurp,nnom,fuentes) in enumerate(TOP):
    q = f"{col}, {cp}, Oaxaca de Juárez, Oaxaca, México" if col else f"{cp}, Oaxaca de Juárez, Oaxaca, México"
    g = geocode(q)
    if g["lat"] is None:
        g2 = geocode(f"{cp}, Oaxaca de Juárez, Oaxaca, México")
        if g2["lat"] is not None: g = dict(g2, precision="cp")
    pts.append({"id":f"C{i+1:03d}","kind":"colonia","colonia":col,"cp":cp,"n":n,"ncurp":ncurp,
                "nnombres":nnom,"fuentes":fuentes,"query":q,
                "lat":g["lat"],"lon":g["lon"],"display":g["display"],
                "tipo":g["tipo"],"precision":g["precision"],
                "en_dossier": cp in CP_DOSSIER})
    if (i+1) % 25 == 0: log(f"   {i+1}/{len(TOP)} geocodificadas")

geo=[p for p in pts if p["lat"] is not None]
sin=[p for p in pts if p["lat"] is None]
log(f"  con coordenada: {len(geo)} | sin_geo: {len(sin)}")

# ---------- puntos fijos del expediente ----------
fijos=[
 {"id":"ZOCALO","kind":"punto_analizado","nombre":"Coordenada analizada — Zócalo",
  "lat":17.0606,"lon":-96.7254,"display":"Zócalo / Portal de Palacio, Centro Histórico de Oaxaca, CP 68000",
  "fuente":"OSINT (Predicted Location)","evidencia":"Coordenada del dossier; verificada a 6.0 m de la Plaza de la Constitución","precision":"centroide municipal"},
 {"id":"CP68043","kind":"cp_dossier","nombre":"CP 68043 (página El Blog del Capo)","cp":"68043",
  "lat":17.0717,"lon":-96.7269,"display":"CP 68043, Oaxaca de Juárez","fuente":"dossier OSINT","precision":"cp"},
 {"id":"CP68044","kind":"cp_dossier","nombre":"CP 68044","cp":"68044",
  "lat":17.0724,"lon":-96.7160,"display":"CP 68044, Oaxaca de Juárez","fuente":"dossier OSINT","precision":"cp"},
 {"id":"CP68050","kind":"cp_dossier","nombre":"CP 68050 (ficha de persona)","cp":"68050",
  "lat":17.0764,"lon":-96.7205,"display":"CP 68050, Oaxaca de Juárez","fuente":"dossier OSINT","precision":"cp"},
]
ips=[{"id":"IP1","kind":"ip","nombre":"189.150.222.122","lat":17.1053,"lon":-96.7225,"cp":"68028",
      "fuente":"ip-api.com","evidencia":"DSL dinámica Uninet/AS8151","precision":"ciudad"},
     {"id":"IP2","kind":"ip","nombre":"189.150.221.79","lat":17.1114,"lon":-96.7045,"cp":"68020",
      "fuente":"ip-api.com","evidencia":"DSL dinámica Uninet/AS8151","precision":"ciudad"},
     {"id":"IP3","kind":"ip","nombre":"189.129.69.52","lat":17.0665,"lon":-96.7266,"cp":"68000",
      "fuente":"ip-api.com","evidencia":"DSL dinámica Uninet/AS8151 (ipwho.is: Miahuatlán)","precision":"ciudad"},
     {"id":"IP4","kind":"ip","nombre":"177.238.21.119","lat":17.0665,"lon":-96.7226,"cp":"68000",
      "fuente":"ip-api.com","evidencia":"Cable residencial Cablemas/AS28509","precision":"ciudad"},
     {"id":"IP5","kind":"ip","nombre":"177.238.18.253","lat":17.1401,"lon":-96.7453,"cp":"68040",
      "fuente":"ip-api.com","evidencia":"Cable residencial Cablemas/AS28509","precision":"ciudad"}]

data={"generado":time.strftime("%Y-%m-%d %H:%M"),"municipio":"Oaxaca de Juárez, Oaxaca",
      "total_registros":sum(p["n"] for p in pts),"total_colonias":len(rows),
      "puntos":geo+fijos+ips,"sin_geo":[{"colonia":p["colonia"],"cp":p["cp"],"n":p["n"]} for p in sin]}
json.dump(data,open(os.path.join(HERE,"mapa_datos.json"),"w"),ensure_ascii=False,indent=1)

with open(os.path.join(HERE,"MAPA_UBICACIONES.csv"),"w",newline="",encoding="utf-8") as fh:
    w=csv.DictWriter(fh,fieldnames=["id","kind","colonia","cp","nombre","n","ncurp","fuentes",
                                    "lat","lon","display","tipo","precision","en_dossier","evidencia"])
    w.writeheader()
    for p in data["puntos"]:
        w.writerow({k:p.get(k,"") for k in w.fieldnames})
log(f"\n[FIN] puntos en el mapa: {len(data['puntos'])} (colonia {len(geo)} + fijos/ip {len(fijos)+len(ips)})")
for p in geo[:10]:
    log(f"   {str(p.get('colonia') or '(sin colonia)')[:32]:34} CP {str(p.get('cp') or '-'):6} n={p['n']:>7,}  {p.get('precision',''):6} {p.get('tipo') or ''}")
