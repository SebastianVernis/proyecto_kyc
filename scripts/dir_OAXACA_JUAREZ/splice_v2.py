#!/usr/bin/env python3
"""splice_v2.py — genera gen_informe_estructura.py a partir del generador del formato,
sustituyendo los bloques de contenido por la estructura de 6 secciones."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "gen_informe_formato.py"), encoding="utf-8").read()
pdf_block = open(os.path.join(HERE, "bloque_pdf_v2.txt"), encoding="utf-8").read().rstrip("\n")
docx_block = open(os.path.join(HERE, "bloque_docx_v2.txt"), encoding="utf-8").read().rstrip("\n")

# --- PDF: sustituir desde el marcador hasta la salida ---
m1 = "    # ===== contenido =====\n"
m2 = "    p.output(PDF); print(\"PDF ->\", PDF)\n"
i, j = src.index(m1), src.index(m2)
src = src[:i] + pdf_block + "\n\n" + src[j:]

# --- DOCX: sustituir desde el primer h1( hasta d.save ---
m3 = '    h1("Resumen ejecutivo")\n'
m4 = '    d.save(DOCX); print("DOCX ->", DOCX)\n'
i, j = src.index(m3), src.index(m4)
src = src[:i] + docx_block + "\n\n" + src[j:]

# --- constante del mapa estático ---
m5 = 'DIAG  = os.path.join(HERE, "diagrama_red.png")\n'
assert m5 in src
src = src.replace(m5, m5 + 'MAPA_PUB = os.path.join(HERE, "mapa_publicaciones.png")\n')

src = src.replace('"""\ngen_informe_formato.py —',
                  '"""\ngen_informe_estructura.py — (generado por splice_v2.py) —')
out = os.path.join(HERE, "gen_informe_estructura.py")
open(out, "w", encoding="utf-8").write(src)
print("generado:", out)
import py_compile
py_compile.compile(out, doraise=True)
print("sintaxis OK")
print("líneas:", len(src.splitlines()))
