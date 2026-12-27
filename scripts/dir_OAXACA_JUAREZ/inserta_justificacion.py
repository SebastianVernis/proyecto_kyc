#!/usr/bin/env python3
"""inserta_justificacion.py — mete el bloque de justificación (sección 6) en los bloques maestros."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
pares = [("bloque_pdf_v2.txt", "add_pdf_v2.txt", '    H1("Metodología y fuentes")\n'),
         ("bloque_docx_v2.txt", "add_docx_v2.txt", '    h1("Metodología y fuentes")\n')]
for destino, fuente, marca in pares:
    dp = os.path.join(HERE, destino)
    s = open(dp, encoding="utf-8").read()
    add = open(os.path.join(HERE, fuente), encoding="utf-8").read().rstrip("\n") + "\n"
    if "Por qué pueden ser" in s:
        print(f"{destino}: ya tenía la justificación, se reemplaza")
        i = s.index("    H2(\"Por qué pueden ser") if '    H2("Por qué pueden ser' in s else s.index("    h2(\"Por qué pueden ser")
        j = s.index(marca)
        s = s[:i] + add + "\n" + s[j:]
    else:
        assert marca in s, f"marca no encontrada en {destino}"
        s = s.replace(marca, add + "\n" + marca, 1)
    open(dp, "w", encoding="utf-8").write(s)
    print(f"{destino}: insertado ({len(add)} bytes)")
