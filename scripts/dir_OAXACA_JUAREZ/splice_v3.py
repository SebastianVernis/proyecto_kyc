#!/usr/bin/env python3
"""splice_v3.py — genera gen_expediente_v3.py: mismo formato, narrativa nueva (alias + red + orquestadores)."""
import os, py_compile
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "gen_informe_formato.py"), encoding="utf-8").read()

pdf_block = open(os.path.join(HERE, "bloque_pdf_v3.txt"), encoding="utf-8").read().rstrip("\n")
docx_block = open(os.path.join(HERE, "bloque_docx_v3.txt"), encoding="utf-8").read().rstrip("\n")

# --- 1) contenido PDF ---
m1 = "    # ===== contenido =====\n"
m2 = "    p.output(PDF); print(\"PDF ->\", PDF)\n"
i, j = src.index(m1), src.index(m2)
src = src[:i] + pdf_block + "\n\n" + src[j:]

# --- 2) contenido DOCX ---
m3 = '    h1("Resumen ejecutivo")\n'
m4 = '    d.save(DOCX); print("DOCX ->", DOCX)\n'
i, j = src.index(m3), src.index(m4)
src = src[:i] + docx_block + "\n\n" + src[j:]

# --- 3) nombre del entregable ---
reps = [
    ('STEM = "INFORME_RED_EL_BLOG_DEL_CAPO"', 'STEM = "EXPEDIENTE_ATENTADO_DIGITAL_TUXTEPEC"'),
    ("FUENTE_HEADER = 'INFORME · RED \"EL BLOG DEL CAPO\" · CONFIDENCIAL'",
     "FUENTE_HEADER = 'EXPEDIENTE · ATAQUE DIGITAL · TUXTEPEC · CONFIDENCIAL'"),
    ('DIAG  = os.path.join(HERE, "diagrama_red.png")', 'DIAG  = os.path.join(HERE, "diagrama_red2.png")'),
    ('d.text((125, 705), "INFORME DE ANÁLISIS"', 'd.text((125, 705), "EXPEDIENTE DE ATAQUE DIGITAL"'),
    ('d.text((125, 785), "RED DE PÁGINAS DIGITALES"', 'd.text((125, 785), "RED DE PÁGINAS Y CUENTAS"'),
    ('d.text((125, 935), \'Caso: "El Blog del Capo"\'',
     'd.text((125, 935), \'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec\''),
    ('d.text((125, 1055), "Mapeo de administradores, páginas asociadas, patrimonio y ubicación geográfica"',
     'd.text((125, 1055), "Mapeo de la red, identificación del alias operador y atribución de los orquestadores"'),
]
for a, b in reps:
    assert a in src, f"no encontré: {a[:70]}"
    src = src.replace(a, b, 1)

src = src.replace('"""\ngen_informe_formato.py —', '"""\ngen_expediente_v3.py — (generado por splice_v3.py) —')
out = os.path.join(HERE, "gen_expediente_v3.py")
open(out, "w", encoding="utf-8").write(src)
py_compile.compile(out, doraise=True)
print("generado:", out, "| líneas:", len(src.splitlines()))
