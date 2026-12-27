#!/usr/bin/env python3
"""splice_v4.py — genera gen_expediente_v4.py: mismo formato, narrativa nueva (alias + red + orquestadores)."""
import os, py_compile
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "gen_informe_formato.py"), encoding="utf-8").read()

pdf_block = open(os.path.join(HERE, "bloque_pdf_v4.txt"), encoding="utf-8").read().rstrip("\n")
docx_block = open(os.path.join(HERE, "bloque_docx_v4.txt"), encoding="utf-8").read().rstrip("\n")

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

# --- 3) SIN LOGO, SIN HUELLA: portada sin marca y metadatos limpios ---
sin_logo = [
    ("""    lg = Image.open(LOGO).convert("RGB")
    lw = 210; lh = int(lg.size[1] * lw / lg.size[0])
    im.paste(lg.resize((lw, lh), Image.LANCZOS), (120, 330))
""", "    # portada SIN logo: el entregable no lleva ninguna marca de la entidad\n"),
    ('txt(125, 640, "DOCUMENTO CONFIDENCIAL"', 'txt(125, 470, "DOCUMENTO CONFIDENCIAL"'),
    ('d.text((125, 705), "EXPEDIENTE DE ATAQUE DIGITAL"', 'd.text((125, 535), "EXPEDIENTE DE ATAQUE DIGITAL"'),
    ('d.text((125, 785), "RED DE PÁGINAS Y CUENTAS"', 'd.text((125, 615), "RED DE PÁGINAS Y CUENTAS"'),
    ('d.text((125, 935), \'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec\'',
     'd.text((125, 765), \'Caso: "El Blog del Capo" · San Juan Bautista Tuxtepec\''),
    ('d.rectangle([125, 1000, 1150, 1002]', 'd.rectangle([125, 830, 1150, 832]'),
    ('d.text((125, 1055), "Mapeo de la red', 'd.text((125, 885), "Mapeo de la red'),
    ('d.text((125, 1225), "Fecha de elaboración: 10 de octubre de 2026"',
     'd.text((125, 1055), "Fecha de elaboración: 10 de octubre de 2026"'),
    ('d.text((125, 1262), "Clasificación: Uso interno — no distribuir"',
     'd.text((125, 1092), "Clasificación: Uso interno — no distribuir"'),
]
meta_pdf = [
    ('    p = Doc(orientation="P", unit="mm", format="Letter")',
     '    p = Doc(orientation="P", unit="mm", format="Letter")\n'
     '    for _f, _v in (("set_title", "Expediente"), ("set_author", ""), ("set_creator", ""),\n'
     '                   ("set_subject", ""), ("set_keywords", ""), ("set_producer", "")):\n'
     '        try: getattr(p, _f)(_v)\n'
     '        except Exception: pass'),
]
meta_docx = [
    ('    d = Document()',
     '    d = Document()\n'
     '    _cp = d.core_properties\n'
     '    _cp.title = "Expediente"; _cp.author = ""; _cp.last_modified_by = ""\n'
     '    _cp.comments = ""; _cp.category = ""; _cp.subject = ""; _cp.keywords = ""'),
]
EXTRA = sin_logo + meta_pdf + meta_docx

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
reps = reps + EXTRA
for a, b in reps:
    assert a in src, f"no encontré: {a[:70]}"
    src = src.replace(a, b, 1)

src = src.replace('"""\ngen_informe_formato.py —', '"""\ngen_expediente_v4.py — (generado por splice_v4.py) —')
out = os.path.join(HERE, "gen_expediente_v4.py")
open(out, "w", encoding="utf-8").write(src)
py_compile.compile(out, doraise=True)
print("generado:", out, "| líneas:", len(src.splitlines()))
