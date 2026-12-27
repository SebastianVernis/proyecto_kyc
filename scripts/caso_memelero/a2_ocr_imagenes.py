#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a2_ocr_imagenes.py — OCR de las imágenes de la galería Memelero para extraer
marcas de agua, créditos, handles y pantallas de otras páginas.
Salida: images_ocr.jsonl (una línea por imagen con texto) + resumen en stdout.
"""
import glob
import json
import os
import subprocess

HERE = "/mnt/disco2/projects/memelero-gallery"
OUT = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/caso_memelero/images_ocr.jsonl"
imgs = sorted(glob.glob(os.path.join(HERE, "images", "*.*")))
print(f"imágenes: {len(imgs)}", flush=True)

hechas = 0
with open(OUT, "w", encoding="utf-8") as fh:
    for f in imgs:
        try:
            r = subprocess.run(
                ["tesseract", f, "stdout", "-l", "spa+eng", "--psm", "3"],
                capture_output=True, text=True, timeout=45)
            txt = (r.stdout or "").strip()
        except Exception as e:
            txt = f"__ERR__ {type(e).__name__}"
        fh.write(json.dumps({"img": os.path.basename(f), "txt": txt[:1500]}, ensure_ascii=False) + "\n")
        fh.flush()
        hechas += 1
        if hechas % 25 == 0:
            print(f"  {hechas}/{len(imgs)}", flush=True)

print(f"listo: {hechas} imágenes -> {OUT}", flush=True)
