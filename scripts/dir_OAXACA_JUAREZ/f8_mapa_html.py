#!/usr/bin/env python3
"""
f8_mapa_html.py — Mapa Leaflet AUTOCONTENIDO (sin CDN, tiles embebidos en base64).
Entrada : mapa_datos.json
Salida  : ../../reportes/OAXACA_JUAREZ_MAPA_TERRITORIAL.html
"""
import json, os, math, base64, io, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REP  = os.path.abspath(os.path.join(HERE, "..", "..", "reportes"))
OUT  = os.path.join(REP, "OAXACA_JUAREZ_MAPA_TERRITORIAL.html")
UA   = {"User-Agent": "proyecto-kyc/1.0 (analisis interno)"}

D = json.load(open(os.path.join(HERE, "mapa_datos.json")))
CITY = (16.98, 17.20, -96.86, -96.60)   # municipio de Oaxaca de Juarez

def en_ciudad(p):
    return p.get("lat") is not None and CITY[0] <= p["lat"] <= CITY[1] and CITY[2] <= p["lon"] <= CITY[3]

EXCLUIR_KINDS = {"colonia", "punto_analizado"}   # a peticion: fuera colonias y el Zocalo
todos = [p for p in D["puntos"] if p.get("lat") is not None and p.get("kind") not in EXCLUIR_KINDS]
# las colonias que geocodificaron FUERA del municipio son errores de geocodificacion:
# se excluyen del mapa y se listan aparte (no se fabrica su ubicacion)
pts   = [p for p in todos if en_ciudad(p) or p["kind"] in ("punto_analizado", "cp_dossier", "ip")]
fuera = [p for p in todos if p not in pts]
print(f"puntos: {len(todos)} -> en el mapa {len(pts)} | excluidos por geocodificacion fuera del municipio: {len(fuera)}")
for p in fuera[:8]:
    print(f"   excluido: {p.get('colonia')} CP {p.get('cp')} -> {p['lat']:.3f},{p['lon']:.3f} ({p.get('display','')[:50]})")

# ---------- bbox ajustada a los puntos que quedan ----------
lats=[p["lat"] for p in pts]; lons=[p["lon"] for p in pts]
M=0.010
S,N,W,E = min(lats)-M, max(lats)+M, min(lons)-M, max(lons)+M
S=max(S,CITY[0]); N=min(N,CITY[1]); W=max(W,CITY[2]); E=min(E,CITY[3])
D["excluidos"] = [{"colonia": p.get("colonia"), "cp": p.get("cp"), "n": p.get("n"),
                   "lat": p["lat"], "lon": p["lon"], "display": p.get("display")} for p in fuera]
print(f"bbox: S={S:.4f} N={N:.4f} W={W:.4f} E={E:.4f}")

def tile_xy(lat, lon, z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y

def tiles_for(bbox, z, ring=1):
    s, n, w, e = bbox
    x0, y0 = tile_xy(n, w, z); x1, y1 = tile_xy(s, e, z)
    out = []
    for x in range(min(x0, x1) - ring, max(x0, x1) + ring + 1):
        for y in range(min(y0, y1) - ring, max(y0, y1) + ring + 1):
            out.append((z, x, y))
    return out

plan = []
for z, ring in ((12, 2), (13, 2), (14, 1), (15, 1), (16, 0)):
    plan += tiles_for((S,N,W,E), z, ring=ring)
# dedupe
plan = sorted(set(plan))
print(f"tiles a descargar: {len(plan)}")

try:
    from PIL import Image
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False
print("PIL disponible:", HAVE_PIL)

CACHE_DIR = os.path.join(HERE, "_tiles_cache")
os.makedirs(CACHE_DIR, exist_ok=True)
tiles = {}
t0 = time.time()
_nuevos = 0
for i, (z, x, y) in enumerate(plan):
    key = f"{z}_{x}_{y}"
    cf = os.path.join(CACHE_DIR, key + ".webp")
    if os.path.exists(cf):
        tiles[key] = base64.b64encode(open(cf, "rb").read()).decode()
        continue
    url = f"https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png"
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=20) as f:
            raw = f.read()
        if HAVE_PIL:
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            buf = io.BytesIO(); im.save(buf, "WEBP", quality=80, method=6)
            raw = buf.getvalue()
        tiles[key] = base64.b64encode(raw).decode()
        open(cf, "wb").write(raw); _nuevos += 1
    except Exception as e:
        print(f"   tile {z}/{x}/{y} fallo: {str(e)[:60]}")
    time.sleep(0.34)
    if (i + 1) % 30 == 0:
        print(f"   {i+1}/{len(plan)} tiles  ({time.time()-t0:.0f}s)")
print(f"tiles embebidos: {len(tiles)} (nuevos {_nuevos}, cacheados {len(tiles)-_nuevos})  ({time.time()-t0:.0f}s)")

# ---------- leaflet inline ----------
def get(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as f:
        d = f.read()
    return d if binary else d.decode("utf-8")
LF = "https://unpkg.com/leaflet@1.9.4/dist/"
print("descargando leaflet ...")
lf_css = get(LF + "leaflet.css")
lf_js  = get(LF + "leaflet.js")

# ---------- payload ----------
payload = json.dumps({"puntos": pts, "excluidos": D.get("excluidos", []), "meta": {
    "municipio": D["municipio"], "total_registros": D["total_registros"],
    "total_colonias": D["total_colonias"], "generado": D["generado"],
    "bbox": [S, N, W, E]}, "tiles": tiles}, ensure_ascii=False)

HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>Mapa territorial — Oaxaca de Juárez</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>__LF_CSS__
html,body{margin:0;height:100%;font-family:system-ui,Segoe UI,Roboto,sans-serif}
#wrap{display:flex;height:100%}
#panel{width:360px;min-width:360px;height:100%;overflow-y:auto;background:#0f172a;color:#e6edf7;padding:14px 12px}
#panel h1{font-size:15px;margin:0 0 4px}#panel h2{font-size:12px;margin:14px 0 6px;color:#8fb4ff;text-transform:uppercase;letter-spacing:.5px}
#sub{font-size:11px;color:#9fb0c8;margin-bottom:10px;line-height:1.4}
.chip{display:inline-flex;align-items:center;gap:6px;background:#1e293b;border:1px solid #334155;color:#dbe6f6;
      border-radius:14px;padding:3px 9px;margin:2px 3px 2px 0;font-size:11px;cursor:pointer;user-select:none}
.chip.off{opacity:.35}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.card{background:#16233a;border:1px solid #26364f;border-radius:8px;padding:7px 9px;margin-bottom:6px;cursor:pointer;font-size:11.5px}
.card:hover{background:#1d2f4d}
.card b{color:#fff}.card .m{color:#9fb0c8;font-size:10.5px}
#map{flex:1;height:100%}
.pop{font-size:12px;line-height:1.45;max-width:330px}
.pop table{border-collapse:collapse}.pop td{padding:2px 5px 2px 0;vertical-align:top}
.pop td:first-child{color:#555;white-space:nowrap}
.badge{display:inline-block;background:#eef2fa;border-radius:3px;padding:0 4px;font-size:11px}
</style></head><body>
<div id="wrap">
  <div id="panel">
    <h1>Mapa territorial — Oaxaca de Juárez</h1>
    <div id="sub"></div>
    <div id="chips"></div>
    <h2>Puntos</h2><div id="cards"></div>
  </div>
  <div id="map"></div>
</div>
<script>__LF_JS__</script>
<script>
const DATA = __PAYLOAD__;
const COLOR = {colonia:"#3b82f6", punto_analizado:"#ef4444", cp_dossier:"#f59e0b", ip:"#10b981"};
const NAME  = {colonia:"Colonias (densidad)", punto_analizado:"Coordenada analizada (Zócalo)",
               cp_dossier:"CP del dossier", ip:"Direcciones IP (ciudad)"};
const [S,N,W,E] = DATA.meta.bbox;
const mapa = L.map("map", {zoomControl:true, minZoom:12}).fitBounds([[S,W],[N,E]], {maxZoom:15, padding:[24,24]});

L.TileLayer.Custom = L.TileLayer.extend({
  createTile: function(coords, done){
    const img = document.createElement("img");
    img.alt = "";
    img.onload = () => done(null, img);
    img.onerror = () => done(null, img);
    const b64 = DATA.tiles[coords.z + "_" + coords.x + "_" + coords.y];
    if (b64) img.src = "data:image/webp;base64," + b64;
    else img.style.background = "#e8eef7";
    return img;
  }
});
new L.TileLayer.Custom("", {minZoom:12, maxNativeZoom:16, maxZoom:18, attribution:"© OpenStreetMap"}).addTo(mapa);

const capas = {}, capName = {};
for (const k in NAME) { capas[k] = L.layerGroup().addTo(mapa); }
function radio(n){ return Math.max(5, Math.min(26, 4 + Math.sqrt(n)/9)); }
const idx = {};
DATA.puntos.forEach(p => { idx[p.id] = p; });

DATA.puntos.forEach(p => {
  const c = COLOR[p.kind] || "#666";
  let mk;
  if (p.kind === "colonia") {
    const r = radio(p.n||1);
    mk = L.marker([p.lat,p.lon], {icon:L.divIcon({className:"", iconSize:[r*2,r*2],
      html:`<div style="width:${r*2}px;height:${r*2}px;border-radius:50%;background:${c}66;border:1.5px solid ${c}"></div>`})});
  } else {
    const r = (p.kind==="punto_analizado") ? 11 : 9;
    mk = L.marker([p.lat,p.lon], {icon:L.divIcon({className:"", iconSize:[r*2,r*2],
      html:`<div style="width:${r*2}px;height:${r*2}px;border-radius:50%;background:${c};border:2.5px solid #fff;
      box-shadow:0 0 0 1px ${c}, 0 1px 4px rgba(0,0,0,.4)"></div>`})});
  }
  const row = (k,v) => v ? `<tr><td>${k}</td><td>${v}</td></tr>` : "";
  const pop = `<div class="pop"><b>${p.nombre || p.colonia || p.cp || p.id}</b><br>
    <span class="badge">${NAME[p.kind]||p.kind}</span>
    <table>
    ${row("Colonia", p.colonia)}${row("CP", p.cp)}
    ${p.n ? row("Registros", p.n.toLocaleString("es-MX")) : ""}
    ${p.ncurp ? row("CURP distintas", p.ncurp.toLocaleString("es-MX")) : ""}
    ${row("Fuentes", p.fuentes)}${row("Dirección", p.display)}
    ${row("Precisión", p.precision)}${row("Tipo OSM", p.tipo)}
    ${row("Evidencia", p.evidencia)}
    ${row("Coordenada", p.lat.toFixed(5)+", "+p.lon.toFixed(5))}
    </table>
    <a href="https://www.google.com/maps?q=${p.lat},${p.lon}" target="_blank">Ver en Google Maps</a></div>`;
  mk.bindPopup(pop, {maxWidth:360});
  mk.on("click", () => {
    const el = document.getElementById("card-" + p.id);
    if (el) { el.scrollIntoView({block:"nearest"}); document.querySelectorAll(".card").forEach(x=>x.style.borderColor="#26364f"); el.style.borderColor="#60a5fa"; }
  });
  capas[p.kind].addLayer(mk);
  p._mk = mk;
});

const chips = document.getElementById("chips");
for (const k in NAME) {
  const n = DATA.puntos.filter(p=>p.kind===k).length;
  if (!n) continue;
  const d = document.createElement("span");
  d.className = "chip"; d.dataset.k = k;
  d.innerHTML = `<span class="dot" style="background:${COLOR[k]}"></span>${NAME[k]} <b>${n}</b>`;
  d.onclick = () => {
    if (mapa.hasLayer(capas[k])) { mapa.removeLayer(capas[k]); d.classList.add("off"); }
    else { mapa.addLayer(capas[k]); d.classList.remove("off"); }
  };
  chips.appendChild(d);
}

const cards = document.getElementById("cards");
const orden = DATA.puntos.slice().sort((a,b)=> (b.n||0)-(a.n||0));
orden.forEach(p => {
  const el = document.createElement("div");
  el.className = "card"; el.id = "card-" + p.id;
  el.innerHTML = `<b>${p.nombre || p.colonia || p.cp || p.id}</b><div class="m">${
      (p.kind==="colonia" ? (p.cp||"") + " · " + (p.n||0).toLocaleString("es-MX") + " reg." : (p.fuente || p.evidencia || ""))}</div>`;
  el.onclick = () => { mapa.setView([p.lat,p.lon], Math.max(mapa.getZoom(), 15)); p._mk.openPopup(); };
  cards.appendChild(el);
});

const q = new URLSearchParams(location.search);
if (q.get("view") === "todos") mapa.fitBounds([[S,W],[N,E]], {maxZoom:15, padding:[24,24]});
const sel = q.get("sel");
if (sel && idx[sel]) {
  const p = idx[sel];
  mapa.setView([p.lat,p.lon], 15);
  setTimeout(()=>p._mk.openPopup(), 400);
}
document.getElementById("sub").innerHTML =
  `${DATA.meta.municipio} — ${DATA.meta.total_colonias.toLocaleString("es-MX")} combinaciones CP-colonia · ` +
  `${DATA.meta.total_registros.toLocaleString("es-MX")} registros agregados.<br>Generado ${DATA.meta.generado}. ` +
  `Tiles embebidos (funciona sin internet).`;
</script></body></html>"""

html = (HTML.replace("__LF_CSS__", lf_css).replace("__LF_JS__", lf_js).replace("__PAYLOAD__", payload))
open(OUT, "w", encoding="utf-8").write(html)
print(f"\nHTML -> {OUT}  ({os.path.getsize(OUT)/1024/1024:.1f} MB)")
