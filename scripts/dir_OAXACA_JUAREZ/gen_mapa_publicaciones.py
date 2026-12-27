#!/usr/bin/env python3
"""
gen_mapa_publicaciones.py — Mapa estático (PNG) de las ubicaciones REGISTRADAS por publicación.
Toma los CP del dossier de caso_datos.json, arma el mosaico con la caché de tiles y marca los puntos.
Salida: mapa_publicaciones.png
"""
import json, os, math, io, time, urllib.request
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_tiles_cache")
OUT = os.path.join(HERE, "mapa_publicaciones.png")
UA = {"User-Agent": "proyecto-kyc/1.0 (analisis interno)"}
Z = 14; TS = 256; MARGEN = 0.010

D = json.load(open(os.path.join(HERE, "caso_datos.json")))
pts = [p for p in D["puntos"] if p.get("kind") == "cp_dossier" and p.get("lat") is not None]
print("CP registrados:", [(p["nombre"], p["lat"], p["lon"]) for p in pts])
lats = [p["lat"] for p in pts]; lons = [p["lon"] for p in pts]
S, N = min(lats) - MARGEN, max(lats) + MARGEN
W, E = min(lons) - MARGEN, max(lons) + MARGEN

def lon2x(lon, z=Z): return (lon + 180.0) / 360.0 * (2 ** z)
def lat2y(lat, z=Z):
    r = math.radians(lat)
    return (1.0 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2.0 * (2 ** z)
def xy2px(x, y): return x * TS, y * TS

px0, py0 = xy2px(lon2x(W), lat2y(N))
px1, py1 = xy2px(lon2x(E), lat2y(S))
tx0, ty0 = int(px0 // TS), int(py0 // TS)
tx1, ty1 = int(px1 // TS), int(py1 // TS)
print(f"z{Z} tiles x {tx0}..{tx1}, y {ty0}..{ty1} ({ (tx1-tx0+1)*(ty1-ty0+1) } tiles)")

mw, mh = (tx1 - tx0 + 1) * TS, (ty1 - ty0 + 1) * TS
mosaico = Image.new("RGB", (mw, mh), (232, 238, 247))
nuevos = 0
for tx in range(tx0, tx1 + 1):
    for ty in range(ty0, ty1 + 1):
        cf = os.path.join(CACHE, f"{Z}_{tx}_{ty}.webp")
        if os.path.exists(cf):
            t = Image.open(cf).convert("RGB")
        else:
            try:
                req = urllib.request.Request(f"https://a.basemaps.cartocdn.com/light_all/{Z}/{tx}/{ty}.png", headers=UA)
                with urllib.request.urlopen(req, timeout=20) as f: raw = f.read()
                t = Image.open(io.BytesIO(raw)).convert("RGB")
                b = io.BytesIO(); t.save(b, "WEBP", quality=80, method=6)
                open(cf, "wb").write(b.getvalue()); nuevos += 1
                time.sleep(0.34)
            except Exception as ex:
                print("  tile fallo", tx, ty, str(ex)[:40]); continue
        mosaico.paste(t, ((tx - tx0) * TS, (ty - ty0) * TS))
print("tiles nuevos:", nuevos)

ox, oy = (px0 - tx0 * TS), (py0 - ty0 * TS)
cw, ch = int(px1 - px0), int(py1 - py0)
crop = mosaico.crop((int(ox), int(oy), int(ox) + cw, int(oy) + ch))
ESC = 2
crop = crop.resize((cw * ESC, ch * ESC), Image.LANCZOS)
d = ImageDraw.Draw(crop)
FS = lambda s: ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", s)
FSN = lambda s: ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", s)

def marca(p, etiqueta, color=(234, 88, 12)):
    x = (lon2x(p["lon"]) * TS - px0) * ESC
    y = (lat2y(p["lat"]) * TS - py0) * ESC
    r = 11
    d.ellipse([x - r, y - r, x + r, y + r], fill=color, outline=(255, 255, 255), width=3)
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 255, 255))
    f = FS(19)
    tw = d.textlength(etiqueta, font=f); th = 24
    bx0, by0 = x + 16, y - th / 2
    d.rounded_rectangle([bx0, by0, bx0 + tw + 18, by0 + th + 6], radius=6, fill=(22, 27, 38))
    d.text((bx0 + 9, by0 + 4), etiqueta, font=f, fill=(240, 242, 246))
    return (x, y)

sitios = []
for p in pts:
    n = p["nombre"].replace("CP ", "").strip()
    sitios.append((p, n, marca(p, "CP " + n if not n.startswith("CP") else n)))

# recuadro de referencia: centro de Oaxaca de Juárez
f = FSN(15)
leyenda = "Ubicación registrada al momento de cada publicación · datos abiertos OpenStreetMap"
d.rectangle([0, crop.size[1] - 26, crop.size[0], crop.size[1]], fill=(22, 27, 38, 255))
d.text((10, crop.size[1] - 21), leyenda, font=f, fill=(200, 208, 220))
crop.save(OUT)
print("mapa ->", OUT, crop.size)
