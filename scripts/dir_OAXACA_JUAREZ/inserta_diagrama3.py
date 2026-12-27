import os
HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"

IMG_PDF = '''    if p.get_y() + 122 > BOT(): p.add_page()
    y = p.get_y(); iw = EPW * 0.94; ih = iw * 1020 / 1560
    p.image(DIAG, x=(p.w - iw) / 2, y=y, w=iw); p.set_y(y + ih + 1.5)
    p.set_font("S", "", 8.2); p.set_text_color(*GRIS)
    p.multi_cell(EPW, 4.0, "Dorado: alias operador · Rojo: página atacante y dirección del ataque · Gris: páginas "
                           "de la red (Sol Villegas es el puente) · Azul: capa de amplificación · Verde: polos "
                           "políticos a los que converge",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    p.set_text_color(*TEXTO); p.ln(2)

'''

IMG_DOCX = '''    pi = d.add_paragraph(); pi.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pi.add_run().add_picture(DIAG, width=Cm(16.5))
    lgd = d.add_paragraph(); lgd.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = lgd.add_run("Dorado: alias operador · Rojo: página atacante y dirección del ataque · Gris: páginas de la "
                     "red (Sol Villegas es el puente) · Azul: capa de amplificación · Verde: polos políticos a los "
                     "que converge")
    rr.font.size = Pt(8.5); rr.italic = True; rr.font.color.rgb = RGBColor(0x6E, 0x76, 0x84)

'''

pares = [("bloque_pdf_v3.txt", '    P("Los rasgos que la identifican como red:")', IMG_PDF),
         ("bloque_docx_v3.txt", '    para("Los rasgos que la identifican como red:")', IMG_DOCX)]
for archivo, marca, img in pares:
    p = os.path.join(HERE, archivo)
    s = open(p, encoding="utf-8").read()
    if "p.image(DIAG" in s or "add_picture(DIAG" in s:
        print(f"{archivo}: ya tenía el diagrama")
        continue
    assert marca in s, f"marca no encontrada en {archivo}"
    s = s.replace(marca, img + marca, 1)
    open(p, "w", encoding="utf-8").write(s)
    print(f"{archivo}: diagrama insertado")
