import os
HERE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(HERE, "splice_v4.py")
s = open(p, encoding="utf-8").read()

MARCA = "# --- 3) nombre del entregable ---"
assert MARCA in s, "no encontré la sección de reemplazos"

NUEVO = '''# --- 3) SIN LOGO, SIN HUELLA: portada sin marca y metadatos limpios ---
sin_logo = [
    ("""    lg = Image.open(LOGO).convert("RGB")
    lw = 210; lh = int(lg.size[1] * lw / lg.size[0])
    im.paste(lg.resize((lw, lh), Image.LANCZOS), (120, 330))
""", "    # portada SIN logo: el entregable no lleva ninguna marca de la entidad\\n"),
    ('txt(125, 640, "DOCUMENTO CONFIDENCIAL"', 'txt(125, 470, "DOCUMENTO CONFIDENCIAL"'),
    ('d.text((125, 705), "EXPEDIENTE DE ATAQUE DIGITAL"', 'd.text((125, 535), "EXPEDIENTE DE ATAQUE DIGITAL"'),
    ('d.text((125, 785), "RED DE PÁGINAS Y CUENTAS"', 'd.text((125, 615), "RED DE PÁGINAS Y CUENTAS"'),
    ('d.text((125, 935), \\'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec\\'',
     'd.text((125, 765), \\'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec\\''),
    ('d.rectangle([125, 1000, 1150, 1002]', 'd.rectangle([125, 830, 1150, 832]'),
    ('d.text((125, 1055), "Mapeo de la red', 'd.text((125, 885), "Mapeo de la red'),
    ('d.text((125, 1225), "Fecha de elaboración: 10 de octubre de 2026"',
     'd.text((125, 1055), "Fecha de elaboración: 10 de octubre de 2026"'),
    ('d.text((125, 1262), "Clasificación: Uso interno — no distribuir"',
     'd.text((125, 1092), "Clasificación: Uso interno — no distribuir"'),
]
meta_pdf = [
    ('    p = Doc(orientation="P", unit="mm", format="Letter")',
     '    p = Doc(orientation="P", unit="mm", format="Letter")\\n'
     '    for _f, _v in (("set_title", "Expediente"), ("set_author", ""), ("set_creator", ""),\\n'
     '                   ("set_subject", ""), ("set_keywords", ""), ("set_producer", "")):\\n'
     '        try: getattr(p, _f)(_v)\\n'
     '        except Exception: pass'),
]
meta_docx = [
    ('    d = Document()',
     '    d = Document()\\n'
     '    _cp = d.core_properties\\n'
     '    _cp.title = "Expediente"; _cp.author = ""; _cp.last_modified_by = ""\\n'
     '    _cp.comments = ""; _cp.category = ""; _cp.subject = ""; _cp.keywords = ""'),
]
reps += [("    " + a if a.startswith("lg = Image") else a, b) for a, b in sin_logo] + meta_pdf + meta_docx

'''
s = s.replace(MARCA, NUEVO + MARCA, 1)
# el bloque original definía reps = [...] : hay que unir las dos listas
s = s.replace("for a, b in reps:", "for a, b in reps:")
open(p, "w", encoding="utf-8").write(s)
print("splice_v4.py ampliado: sin logo + metadatos limpios")
print("¿define reps antes de usarlo?", "reps = [" in s, "| ¿extiende reps?", "reps += " in s)
