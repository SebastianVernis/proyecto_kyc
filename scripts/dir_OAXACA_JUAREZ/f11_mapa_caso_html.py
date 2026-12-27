#!/usr/bin/env python3
"""
f11_mapa_caso_html.py — Mapa Leaflet AUTOCONTENIDO del CASO (offline, sin CDN).
Entrada: caso_datos.json   Salida: reportes/OAXACA_JUAREZ_MAPA_DEL_CASO.html
Reutiliza la cache de tiles en disco.
"""
import json, os, math, base64, io, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REP  = os.path.abspath(os.path.join(HERE, "..", "..", "reportes"))
OUT  = os.path.join(REP, "OAXACA_JUAREZ_MAPA_DEL_CASO.html")
UA   = {"User-Agent": "proyecto-kyc/1.0 (analisis interno)"}

D = json.load(open(os.path.join(HERE, "caso_datos.json")))
pts = [p for p in D["puntos"] if p.get("lat") is not None and p.get("kind") not in ("cp_dossier",)]   # usuario: mapa sin la capa de CP
print(f"puntos: {len(pts)}")

lats = [p["lat"] for p in pts]; lons = [p["lon"] for p in pts]
M = 0.012
S, N, W, E = min(lats)-M, max(lats)+M, min(lons)-M, max(lons)+M
print(f"bbox: S={S:.4f} N={N:.4f} W={W:.4f} E={E:.4f}")

def tile_xy(lat, lon, z):
    n = 2**z
    x = int((lon+180.0)/360.0*n)
    y = int((1.0-math.log(math.tan(math.radians(lat))+1/math.cos(math.radians(lat)))/math.pi)/2.0*n)
    return x, y
def tiles_for(box, z, ring=1):
    s, n, w, e = box
    x0, y0 = tile_xy(n, w, z); x1, y1 = tile_xy(s, e, z)
    return [(z, x, y) for x in range(min(x0,x1)-ring, max(x0,x1)+ring+1)
                      for y in range(min(y0,y1)-ring, max(y0,y1)+ring+1)]

plan = []
for z, ring in ((12,2), (13,2), (14,1), (15,1), (16,0)):
    plan += tiles_for((S,N,W,E), z, ring=ring)
plan = sorted(set(plan))
print(f"tiles: {len(plan)}")

from PIL import Image
CACHE_DIR = os.path.join(HERE, "_tiles_cache"); os.makedirs(CACHE_DIR, exist_ok=True)
tiles, t0, nuevos = {}, time.time(), 0
for z, x, y in plan:
    key = f"{z}_{x}_{y}"; cf = os.path.join(CACHE_DIR, key+".webp")
    if os.path.exists(cf):
        tiles[key] = base64.b64encode(open(cf, "rb").read()).decode(); continue
    try:
        req = urllib.request.Request(f"https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png", headers=UA)
        with urllib.request.urlopen(req, timeout=20) as f: raw = f.read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        b = io.BytesIO(); im.save(b, "WEBP", quality=80, method=6); raw = b.getvalue()
        tiles[key] = base64.b64encode(raw).decode(); open(cf, "wb").write(raw); nuevos += 1
        time.sleep(0.34)
    except Exception as e:
        print("  tile fallo", key, str(e)[:50])
print(f"tiles embebidos: {len(tiles)} (nuevos {nuevos}, caché {len(tiles)-nuevos}) ({time.time()-t0:.0f}s)")

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as f: return f.read().decode("utf-8")
LF = "https://unpkg.com/leaflet@1.9.4/dist/"
print("descargando leaflet ...")
lf_css, lf_js = get(LF+"leaflet.css"), get(LF+"leaflet.js")

payload = json.dumps({"puntos": pts, "tiles": tiles,
                       "meta": {"objeto": D["objeto"], "generado": D["generado"],
                                "bbox": [S,N,W,E]}}, ensure_ascii=False)

HTML = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<title>Mapa del caso — Oaxaca de Juárez</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>__LF_CSS__
html,body{margin:0;height:100%;font-family:system-ui,Segoe UI,Roboto,sans-serif}
#wrap{display:flex;height:100%}
#panel{width:380px;min-width:380px;height:100%;overflow-y:auto;background:#0f172a;color:#e6edf7;padding:14px 12px}
#panel h1{font-size:15px;margin:0 0 4px}#panel h2{font-size:12px;margin:14px 0 6px;color:#8fb4ff;text-transform:uppercase;letter-spacing:.5px}
#sub{font-size:11px;color:#9fb0c8;margin-bottom:10px;line-height:1.45}
.chip{display:inline-flex;align-items:center;gap:6px;background:#1e293b;border:1px solid #334155;color:#dbe6f6;
      border-radius:14px;padding:3px 9px;margin:2px 3px 2px 0;font-size:11px;cursor:pointer;user-select:none}
.chip.off{opacity:.35}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.card{background:#16233a;border:1px solid #26364f;border-radius:8px;padding:7px 9px;margin-bottom:6px;cursor:pointer;font-size:11.5px}
.card:hover{background:#1d2f4d}.card b{color:#fff}.card .m{color:#9fb0c8;font-size:10.5px}
#map{flex:1;height:100%}
.pop{font-size:12px;line-height:1.45;max-width:340px}
.pop table{border-collapse:collapse}.pop td{padding:2px 5px 2px 0;vertical-align:top}
.pop td:first-child{color:#555;white-space:nowrap}
.badge{display:inline-block;background:#eef2fa;border-radius:3px;padding:0 4px;font-size:11px}
.prec{display:inline-block;border-radius:3px;padding:0 5px;font-size:10.5px;font-weight:600}
</style></head><body><div id="wrap">
<div id="panel"><h1>Mapa del caso</h1><div id="sub"></div><div id="chips"></div>
<h2>Puntos</h2><div id="cards"></div></div><div id="map"></div></div>
<script>__LF_JS__</script><script>
const DATA=__PAYLOAD__;
const COLOR={entidad:"#a855f7",cp_dossier:"#f59e0b",ip:"#10b981"};
const NAME={entidad:"Entidades del caso",cp_dossier:"CP del dossier",ip:"Direcciones IP"};
const [S,N,W,E]=DATA.meta.bbox;
const mapa=L.map("map",{zoomControl:true,minZoom:12}).fitBounds([[S,W],[N,E]],{maxZoom:15,padding:[24,24]});
L.TileLayer.Custom=L.TileLayer.extend({createTile:function(c,done){
  const img=document.createElement("img"); img.alt="";
  img.onload=()=>done(null,img); img.onerror=()=>done(null,img);
  const b64=DATA.tiles[c.z+"_"+c.x+"_"+c.y];
  if(b64) img.src="data:image/webp;base64,"+b64; else img.style.background="#e8eef7";
  return img;}});
new L.TileLayer.Custom("",{minZoom:12,maxNativeZoom:16,maxZoom:18,attribution:"© OpenStreetMap"}).addTo(mapa);
const capas={}; for(const k in NAME) capas[k]=L.layerGroup().addTo(mapa);
const idx={}; DATA.puntos.forEach(p=>idx[p.id]=p);
const PRECC={exacta:"#16a34a",aprox:"#ca8a04",cp:"#dc2626",otra:"#6b7280","centroide municipal":"#6b7280"};
DATA.puntos.forEach(p=>{
  const c=COLOR[p.kind]||"#666";
  const big=(p.kind!=="ip"); const r=big?11:8;
  const mk=L.marker([p.lat,p.lon],{icon:L.divIcon({className:"",iconSize:[r*2,r*2],
    html:`<div style="width:${r*2}px;height:${r*2}px;border-radius:50%;background:${c};border:2.5px solid #fff;
    box-shadow:0 0 0 1px ${c},0 1px 4px rgba(0,0,0,.4)"></div>`})});
  const row=(k,v)=>v?`<tr><td>${k}</td><td>${v}</td></tr>`:"";
  const pr=p.precision?`<span class="prec" style="background:${PRECC[p.precision]||"#6b7280"}22;color:${PRECC[p.precision]||"#6b7280"}">${p.precision}</span>`:"";
  const pop=`<div class="pop"><b>${p.nombre||p.id}</b><br><span class="badge">${NAME[p.kind]||p.kind}</span> ${pr}
   <table>${row("Detalle",p.etiqueta)}${p.dirq?row("Dirección",p.display||p.dirq):""}
   ${row("CP",p.cp)}${row("Fuente",p.fuente)}${row("Evidencia",p.evidencia)}
   ${row("Coordenada",p.lat.toFixed(5)+", "+p.lon.toFixed(5))}</table>
   <a href="https://www.google.com/maps?q=${p.lat},${p.lon}" target="_blank">Ver en Google Maps</a></div>`;
  mk.bindPopup(pop,{maxWidth:370});
  mk.on("click",()=>{const el=document.getElementById("card-"+p.id);
    if(el){el.scrollIntoView({block:"nearest"});document.querySelectorAll(".card").forEach(x=>x.style.borderColor="#26364f");el.style.borderColor="#60a5fa";}});
  capas[p.kind].addLayer(mk); p._mk=mk;});
const chips=document.getElementById("chips");
for(const k in NAME){const n=DATA.puntos.filter(p=>p.kind===k).length; if(!n) continue;
  const d=document.createElement("span"); d.className="chip"; d.dataset.k=k;
  d.innerHTML=`<span class="dot" style="background:${COLOR[k]}"></span>${NAME[k]} <b>${n}</b>`;
  d.onclick=()=>{if(mapa.hasLayer(capas[k])){mapa.removeLayer(capas[k]);d.classList.add("off");}
                 else{mapa.addLayer(capas[k]);d.classList.remove("off");}};
  chips.appendChild(d);}
const cards=document.getElementById("cards");
DATA.puntos.slice().sort((a,b)=>(a.kind>b.kind?1:-1)).forEach(p=>{
  const el=document.createElement("div"); el.className="card"; el.id="card-"+p.id;
  el.innerHTML=`<b>${p.nombre||p.id}</b><div class="m">${(p.etiqueta||"").slice(0,58)}</div>`;
  el.onclick=()=>{mapa.setView([p.lat,p.lon],Math.max(mapa.getZoom(),15)); p._mk.openPopup();};
  cards.appendChild(el);});
const q=new URLSearchParams(location.search);
const sel=q.get("sel"); if(sel&&idx[sel]){const p=idx[sel];mapa.setView([p.lat,p.lon],15);setTimeout(()=>p._mk.openPopup(),400);}
document.getElementById("sub").innerHTML=
 `Objeto: ${DATA.meta.objeto}<br>${DATA.puntos.length} puntos: ${Object.keys(NAME).filter(k=>DATA.puntos.some(p=>p.kind===k)).map(k=>NAME[k].toLowerCase()).join(" + ")}.<br>
  <b>Precisión:</b> <span class="prec" style="background:#16a34a22;color:#16a34a">exacta</span>
  <span class="prec" style="background:#ca8a0422;color:#ca8a04">aprox</span>
  <span class="prec" style="background:#dc262622;color:#dc2626">cp</span> = sólo el CP resuelto.<br>
  Tiles embebidos: funciona sin internet. Generado ${DATA.meta.generado}.`;
</script></body></html>"""

open(OUT, "w", encoding="utf-8").write(
    HTML.replace("__LF_CSS__", lf_css).replace("__LF_JS__", lf_js).replace("__PAYLOAD__", payload))
print(f"\nHTML -> {OUT}  ({os.path.getsize(OUT)/1024/1024:.1f} MB)")
