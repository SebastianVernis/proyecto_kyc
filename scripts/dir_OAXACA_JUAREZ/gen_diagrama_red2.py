#!/usr/bin/env python3
"""
gen_diagrama_red2.py — Diagrama de la RED descubierta (estilo tarjeta oscura del expediente).
Nodos: dorado = alias operador · rojo = página atacante · gris = páginas de la red ·
       azul = capa de amplificación · verde = polos políticos · blanco/rojo = blanco del ataque.
Salida: diagrama_red2.png
"""
import os, math
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "diagrama_red2.png")
W, H = 1560, 1020
BG = (22, 27, 38)
DORADO = (193, 162, 88); ROJO = (181, 67, 45); GRIS = (52, 60, 76)
AZUL = (74, 143, 201); VERDE = (34, 139, 94); BLANCO = (238, 240, 245)
TXT = (235, 238, 245); LINEA = (108, 120, 142)
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
_fc = {}
def F(sz, bold=True):
    k = (sz, bold)
    if k not in _fc:
        p = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf" % ("Bold" if bold else "Regular")
        _fc[k] = ImageFont.truetype(p, sz)
    return _fc[k]

def geom(cx, cy, text, fsz=16, pad=(14, 8)):
    f = F(fsz); lines = text.split("\n")
    wpx = max(d.textlength(l, font=f) for l in lines)
    w = wpx + pad[0]*2; h = (fsz+5)*len(lines) + pad[1]*2
    return (cx-w/2, cy-h/2, cx+w/2, cy+h/2), lines, f

def pinta(box, lines, f, color, fsz=16, pad=(14, 8), tcol=TXT):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1], radius=(y1-y0)/2.2, fill=color)
    yy = y0 + pad[1] - 1; cx = (x0+x1)/2
    for l in lines:
        lw = d.textlength(l, font=f)
        d.text((cx - lw/2, yy), l, font=f, fill=tcol); yy += fsz+5

def guion(p1, p2, color=LINEA, dash=9, gap=7, width=2, flecha=False):
    (x1, y1), (x2, y2) = p1, p2
    L = math.hypot(x2-x1, y2-y1)
    if L == 0: return
    ux, uy = (x2-x1)/L, (y2-y1)/L; t = 0
    while t < L - (14 if flecha else 0):
        a, b = t, min(t+dash, L - (14 if flecha else 0))
        d.line([x1+ux*a, y1+uy*a, x1+ux*b, y1+uy*b], fill=color, width=width)
        t = b + gap
    if flecha:
        ax, ay = x1+ux*L, y1+uy*L
        for s in (-1, 1):
            ang = math.atan2(uy, ux) + s*0.42
            d.line([ax, ay, ax-math.cos(ang)*16, ay-math.sin(ang)*16], fill=color, width=width+1)

# ---------------- nodos ----------------
T_ALIAS = "«ILIANA HERRERA»\nAlias / nombre falso\nID 61593443505482"
T_PAG   = "EL BLOG DEL CAPO\nPágina atacante\ncreada 24-sep-2026"
T_RESP  = "Perfil responsable\n61594823667553"
T_MOL   = "La Molienda\n1325966947268771"
T_CUAR  = "Cuentos de la Cuarta\nemula su comportamiento"
T_SOL   = "SOL VILLEGAS\npágina «Blog personal»\ncreada 17-ago-2026 · puente"
T_ROSA  = "Rosaura Ramírez\nsigue a toda la red"
T_SEG   = "8 seguidores visibles\nDxandi 2.0 · Vicky de la Parra…"
T_COM   = "69 comentaristas\n77 comentarios"
T_METR  = "1,385 likes · 293 compartidos\nsin pauta (0 anuncios)"
T_GABY  = "GABY DELGADO\nAna Gabriela Delgado (verificada)\nSan Juan Bautista Tuxtepec"
T_FERN  = "FERNANDO HUERTA\nCERECEDO\nSan Juan Bautista Tuxtepec"
T_LALO  = "BLANCO DEL ATAQUE\nEduardo «Lalo» Ximénez de Sandoval\n(y Emilio Montero)"

POS = {
    "alias": (760, 470), "pag": (300, 500), "resp": (300, 250),
    "mol": (140, 780), "cuar": (470, 800), "sol": (700, 880),
    "rosa": (1000, 830), "seg": (1230, 700), "com": (900, 620),
    "metr": (520, 640), "gaby": (1330, 470), "fern": (1290, 300),
    "lalo": (760, 120),
}
TXT_DE = {"alias": (T_ALIAS, DORADO, 19, (20, 11), (25, 28, 36)),
          "pag": (T_PAG, ROJO, 17, (16, 9), TXT),
          "resp": (T_RESP, GRIS, 15, (14, 8), TXT),
          "mol": (T_MOL, GRIS, 15, (14, 8), TXT),
          "cuar": (T_CUAR, GRIS, 15, (14, 8), TXT),
          "sol": (T_SOL, GRIS, 15, (14, 8), (255, 235, 190)),
          "rosa": (T_ROSA, AZUL, 15, (14, 8), TXT),
          "seg": (T_SEG, AZUL, 14, (13, 8), TXT),
          "com": (T_COM, AZUL, 15, (14, 8), TXT),
          "metr": (T_METR, AZUL, 15, (14, 8), TXT),
          "gaby": (T_GABY, VERDE, 16, (15, 9), TXT),
          "fern": (T_FERN, VERDE, 15, (14, 8), TXT),
          "lalo": (T_LALO, (58, 40, 44), 16, (15, 9), (255, 200, 200))}

G = {}
for k, (x, y) in POS.items():
    t, col, fs, pad, tc = TXT_DE[k]
    G[k] = geom(x, y, t, fs, pad)

def centro(k):
    b = G[k][0]; return ((b[0]+b[2])/2, (b[1]+b[3])/2)

# 2) conectores
CADENAS = [
    ("pag", "resp", LINEA, 2), ("resp", "alias", ROJO, 2), ("metr", "pag", LINEA, 2),
    ("mol", "alias", LINEA, 2), ("cuar", "alias", LINEA, 2), ("sol", "pag", DORADO, 3),
    ("sol", "mol", DORADO, 3), ("rosa", "pag", AZUL, 2), ("rosa", "gaby", VERDE, 3),
    ("seg", "pag", AZUL, 1), ("com", "pag", AZUL, 1),
    ("gaby", "alias", VERDE, 2), ("fern", "alias", VERDE, 2),
    ("alias", "lalo", ROJO, 4),
]
for a, b, col, wdt in CADENAS:
    guion(centro(a), centro(b), col, width=wdt, flecha=(b == "lalo"))

# 3) nodos encima
orden = ["mol", "cuar", "rosa", "seg", "com", "metr", "resp", "pag", "sol", "gaby", "fern", "lalo", "alias"]
for k in orden:
    t, col, fs, pad, tc = TXT_DE[k]
    pinta(G[k][0], G[k][1], G[k][2], col, fs, pad, tc)

# leyenda
fl = F(15, False)
leg = ("Dorado: alias operador  ·  Rojo: página atacante y dirección del ataque  ·  "
       "Gris: páginas de la red (Sol Villegas es el puente)  ·  Azul: capa de amplificación  ·  "
       "Verde: polos políticos a los que converge")
d.text((30, H - 34), leg, font=fl, fill=(150, 160, 178))
img.save(OUT)
print("diagrama ->", OUT, img.size)
