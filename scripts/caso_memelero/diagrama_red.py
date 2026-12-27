#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diagrama_red.py — diagrama limpio de la red Memelero (layout por capas, sin solapes)."""
from PIL import Image, ImageDraw, ImageFont

FUENTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FUENTE_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def dibuja_red(out_path):
    W, H = 1680, 1180
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    F = lambda s, b=False: ImageFont.truetype(FUENTE_B if b else FUENTE, s)

    def caja(cx, cy, w, h, color, texto, fs=16):
        d.rounded_rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2],
                            radius=14, fill=color)
        d.multiline_text((cx, cy), texto, font=F(fs), fill=(255, 255, 255),
                         align="center", anchor="mm", spacing=4)

    def linea(p1, p2, color=(120, 130, 150), lw=2, dash=False):
        if not dash:
            d.line([p1, p2], fill=color, width=lw)
            return
        import math
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        n = max(1, int(L // 16))
        for i in range(0, n, 2):
            a = (x1 + dx * i / n, y1 + dy * i / n)
            b = (x1 + dx * min(i + 1, n) / n, y1 + dy * min(i + 1, n) / n)
            d.line([a, b], fill=color, width=lw)

    def lbl(x, y, t, fs=13, color=(90, 95, 110)):
        d.multiline_text((x, y), t, font=F(fs), fill=color, align="center", anchor="mm", spacing=2)

    # encabezado
    d.text((40, 28), "MEMELERO OAXAQUENO — RED Y NODOS (corte 17-oct-2026)", font=F(24, True), fill=(20, 45, 110))
    d.text((40, 64), "Nodos verificados y vínculos documentados. La línea punteada marca relación adversarial, no orgánica.",
           font=F(14), fill=(90, 95, 110))

    # centro
    cx, cy = 840, 560
    caja(cx, cy, 430, 134, (192, 57, 43),
         "MEMELERO OAXAQUENO\nFacebook · 36,000 seguidores · 367 seguidos\nID 100087551287379 · Digital creator", fs=18)

    # activos propios (izquierda)
    activos = [
        (300, 300, "INSTAGRAM\n@memelero_oaxaqueno\n114 seg · 271 sig · 1,430 posts"),
        (300, 460, "SITIO ARCHIVO\nmemelerooaxaqueno.org\nCF Pages · 500 posts · 404 fotos"),
        (300, 620, "REVISTA\nEl Memelero Oaxaqueño\nportadas numeradas (≥247)"),
        (300, 780, "#clubmemeleros\n174 posts · comunidad de marca"),
    ]
    for x, y, t in activos:
        caja(x, y, 330, 104, (46, 109, 164), t, fs=16)

    # autores (derecha)
    autores = [
        (1380, 260, "René Reyes JR — 115 posts\nmar 30 → sep 17 · Jara/Morena/INE"),
        (1380, 400, "Abigail Torres — 67 posts\nmar 25 → sep 7 · Jara/Morena"),
        (1380, 540, "Romeo Zúñiga — 42 posts\nmar 25 → sep 16 · INE/Sheinbaum"),
    ]
    for x, y, t in autores:
        caja(x, y, 460, 100, (184, 134, 11), t, fs=15)

    # comunidad
    caja(1380, 690, 460, 96, (74, 74, 74),
         "COMUNIDAD\n36,000 seguidores\n184 comentarios muestreados (5 posts top)", fs=15)

    # Tuxtepec: red (arriba) y Huerta (abajo-derecha)
    caja(840, 150, 520, 84, (123, 36, 28),
         "RED TUXTEPEC — El Blog del Capo · La Molienda\nCuentos de la Cuarta · Sol Villegas\n(sirve a Huerta y Gaby Delgado)", fs=15)
    caja(1240, 850, 420, 96, (123, 36, 28),
         "FERNANDO HUERTA (Tuxtepec)\natacado por Memelero:\nzapatos (200%) · 900 mil a Karely", fs=14)

    # objetivos (fila inferior)
    tg = [
        (300, 1010, "Salomón Jara\n142 posts"),
        (520, 1010, "Morena\n120"),
        (740, 1010, "INE\n91"),
        (960, 1010, "Sheinbaum\n62"),
        (1180, 1010, "J. Romero\n23"),
        (1400, 1010, "S. Pineda\n9"),
    ]
    for x, y, t in tg:
        caja(x, y, 190, 76, (74, 74, 74), t, fs=14)

    # ------- líneas -------
    for x, y, t in activos:
        linea((cx - 215, cy), (x + 165, y), (46, 109, 164), 3)
    for x, y, t in autores:
        linea((cx + 215, cy - 10), (x - 230, y), (184, 134, 11), 3)
    linea((cx + 120, cy + 67), (1160, 690), (74, 74, 74), 2)
    lbl(1210, 745, "amplifica (36k)", fs=13)
    for x, y, t in tg:
        linea((cx, cy + 67), (x, y - 38), (165, 130, 130), 1)
    # ataque Memelero -> Huerta
    linea((cx + 190, cy + 55), (1035, 830), (123, 36, 28), 3)
    lbl(1045, 800, "ATAQUE\n(2 columnas)", fs=13, color=(123, 36, 28))
    # red Tuxtepec -> Huerta (dashed)
    linea((860, 192), (1150, 810), (123, 36, 28), 3, dash=True)
    lbl(1010, 470, "SIRVE\n(expediente\nTuxtepec)", fs=13, color=(123, 36, 28))

    # leyenda
    ly = 1110
    items = [
        ((192, 57, 43), "Página principal"),
        ((46, 109, 164), "Activos propios"),
        ((184, 134, 11), "Autoría"),
        ((74, 74, 74), "Comunidad / objetivos"),
        ((123, 36, 28), "Adversario (punteado)"),
    ]
    lx = 60
    for color, txt in items:
        d.rectangle([lx, ly, lx + 18, ly + 18], fill=color)
        d.text((lx + 26, ly + 1), txt, font=F(14), fill=(60, 60, 60))
        lx += 26 + int(d.textlength(txt, font=F(14))) + 40

    # nota pie
    d.text((40, 1150), "Operador/administradores de la página: sin dato público verificable (no se infiere).",
           font=F(12), fill=(120, 120, 120))

    img.save(out_path, "PNG", optimize=True)
    return out_path
