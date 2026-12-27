#!/usr/bin/env python3
"""
gen_diagrama_red.py — Diagrama de red estilo tarjeta oscura.
Orden de dibujo: conectores -> nodos (para que ninguna línea atraviese una caja).
Colores: rojo=página principal · dorado=administradora principal ·
         gris oscuro=páginas/entidades relacionadas · azul=direcciones IP
"""
import os, math
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "diagrama_red.png")
W, H = 1500, 980
BG = (22, 27, 38); ROJO = (181, 67, 45); DORADO = (193, 162, 88)
GRIS = (52, 60, 76); AZUL = (74, 143, 201); TXT = (235, 238, 245)
LINEA = (108, 120, 142); LINEA_AZ = (74, 143, 201)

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

def draw_pill(box, lines, f, color, fsz=16, pad=(14, 8), tcol=TXT):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1], radius=(y1-y0)/2.2, fill=color)
    yy = y0 + pad[1] - 1
    cx = (x0+x1)/2
    for l in lines:
        lw = d.textlength(l, font=f)
        d.text((cx - lw/2, yy), l, font=f, fill=tcol); yy += fsz+5

def dashed(p1, p2, color=LINEA, dash=9, gap=7, width=2):
    (x1, y1), (x2, y2) = p1, p2
    L = math.hypot(x2-x1, y2-y1)
    if L == 0: return
    ux, uy = (x2-x1)/L, (y2-y1)/L; t = 0
    while t < L:
        a, b = t, min(t+dash, L)
        d.line([x1+ux*a, y1+uy*a, x1+ux*b, y1+uy*b], fill=color, width=width)
        t = b + gap

CENTRO = (W/2, 440)
TXT_ADMIN = "JANETH ILIANA HERRERA FLORES\nAdministradora y propietaria\nCURP HEFJ670314MOCRLN01"
TXT_PAG   = "EL BLOG DEL CAPO\nPágina principal\nID 1381316491723323"
GRISES = [
    (196, 200, "La Molienda\n1325966947268771"),
    (455, 122, "El blog del Capo (variante)\n1383423591510549"),
    (712, 122, "Perfil responsable\n61594823667553"),
    (975, 200, "Alejandrina Montaño Sánchez\nContacto telefónico"),
    (1180, 322, "Liliana Herrera Martínez\nCandidata alterna"),
    (1006, 880, "4 suministros CFE\na su nombre"),
    (620, 900, "CP del dossier\n68043 · 68044 · 68050"),
]
AZULES = [
    (150, 430, "189.150.222.122\nUninet · DSL dinámica"),
    (1085, 560, "177.238.21.119\nCablemas"),
    (880, 760, "189.129.69.52\nUninet"),
    (352, 806, "189.150.221.79\nUninet"),
    (1330, 180, "177.238.18.253\nCablemas"),
]
PAG_POS = (232, 700)

# 1) geometría
g_admin, l_admin, f_admin = geom(CENTRO[0], CENTRO[1], TXT_ADMIN, 19, (20, 11))
g_pag,   l_pag,   f_pag   = geom(PAG_POS[0], PAG_POS[1], TXT_PAG, 19, (18, 11))
grises = [(geom(x, y, t, 16, (14, 8)), x, y) for x, y, t in GRISES]
azules = [(geom(x, y, t, 16, (14, 8)), x, y) for x, y, t in AZULES]

# 2) conectores (por debajo)
for (bx, lines, f), x, y in grises: dashed(CENTRO, (x, y))
for (bx, lines, f), x, y in azules: dashed(CENTRO, (x, y), LINEA_AZ, dash=6, gap=6, width=1)
dashed(((g_pag[0]+g_pag[2])/2, (g_pag[1]+g_pag[3])/2), (CENTRO[0]-150, CENTRO[1]+30), ROJO, width=2)

# 3) nodos (encima)
for (bx, lines, f), x, y in grises: draw_pill(bx, lines, f, GRIS, 16, (14, 8))
for (bx, lines, f), x, y in azules: draw_pill(bx, lines, f, AZUL, 16, (14, 8))
draw_pill(g_pag, l_pag, f_pag, ROJO, 19, (18, 11))
draw_pill(g_admin, l_admin, f_admin, DORADO, 19, (20, 11), (25, 28, 36))

img.save(OUT)
print("diagrama ->", OUT, img.size)
