import os
HERE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(HERE, "add_pdf_v2.txt")
s = open(p, encoding="utf-8").read()
marca = '    P("b) Liliana Herrera Martínez — coincide por domicilio:")'
guard = "    if p.get_y() + 68 > BOT(): p.add_page()   # la tabla b) no se parte de su encabezado\n"
if guard in s:
    print("ya tenía el salto guardado")
else:
    assert marca in s, "marca no encontrada"
    s = s.replace(marca, guard + marca, 1)
    open(p, "w", encoding="utf-8").write(s)
    print("salto guardado añadido antes de la tabla b)")
