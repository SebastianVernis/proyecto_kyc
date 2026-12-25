#!/usr/bin/env python3
"""Genera el informe de auditoría en DOCX (y luego PDF con soffice)."""
import json
from datetime import date

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = 'datos/jara/'
D = json.load(open(BASE + 'datos_informe.json', encoding='utf-8'))
CSV_PATH = '/home/sebastianvernis/NAS_Desarrollo/projects/kyc/proyecto_kyc/datos/jara/anuncios_jara.csv'

VERDE = RGBColor(0x1F, 0x3B, 0x33)
GRIS = RGBColor(0x55, 0x5F, 0x5B)


def money(v, dec=0):
    return f"${v:,.{dec}f}"


def mill(v):
    return f"${v/1_000_000:,.2f} M"


doc = Document()

# --- estilos base ---
st = doc.styles['Normal']
st.font.name = 'Calibri'
st.font.size = Pt(10.5)
st.paragraph_format.line_spacing = 1.15
st.paragraph_format.space_after = Pt(6)

sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
for attr in ('top_margin', 'bottom_margin'):
    setattr(sec, attr, Cm(2.3))
sec.left_margin = sec.right_margin = Cm(2.3)


def h_rule(p):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '3')
    bottom.set(qn('w:color'), '1F3B33')
    b.append(bottom)
    pPr.append(b)


def h2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = VERDE
    h_rule(p)
    return p


def h3(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = VERDE
    return p


def par(text, size=10.5, italic=False, color=None, space_after=6, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    if align:
        p.alignment = align
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.italic = italic
    if color:
        r.font.color.rgb = color
    return p


def bullets(items, size=10.5):
    for it in items:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(it)
        r.font.size = Pt(size)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hexcolor)
    tcPr.append(shd)


def tabla(headers, rows, widths=None, align_right=None, size=9.2):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0]
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.text = ''
        p = c.paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
        shade(c, '1F3B33')
    trPr = hdr._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader')
    trPr.append(th)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            r = p.add_run(str(v))
            r.font.size = Pt(size)
            if align_right and i in align_right:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif i > 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    # cantSplit
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement('w:cantSplit')
        trPr.append(cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def caja(titulo, texto, fill='F2F5F3'):
    t = doc.add_table(rows=1, cols=1)
    t.style = 'Table Grid'
    c = t.rows[0].cells[0]
    shade(c, fill)
    c.text = ''
    p = c.paragraphs[0]
    r = p.add_run(titulo)
    r.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = VERDE
    p2 = c.add_paragraph()
    r2 = p2.add_run(texto)
    r2.font.size = Pt(9.6)
    trPr = t.rows[0]._tr.get_or_add_trPr()
    cs = OxmlElement('w:cantSplit')
    trPr.append(cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def pie_pagina():
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Auditoría de publicidad digital · Salomón Jara Cruz · página ')
    r.font.size = Pt(8)
    r.font.color.rgb = GRIS
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    p._p.append(fld)


# ============================ PORTADA ============================
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(60)
r = p.add_run('AUDITORÍA DE PUBLICIDAD DIGITAL')
r.font.size = Pt(8.5)
r.bold = True
r.font.color.rgb = GRIS
r.font.name = 'Calibri'

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(10)
r = p.add_run('La pauta del gobernador: 2,973 anuncios y 8.6 millones de pesos en Meta')
r.font.size = Pt(24)
r.bold = True
r.font.color.rgb = VERDE

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(12)
r = p.add_run('Página «Salomón Jara Cruz» en la Biblioteca de Anuncios de Meta · agosto de 2020 a '
              'diciembre de 2026 · quién paga, cuánto y qué no cuadra')
r.font.size = Pt(12)
r.font.color.rgb = GRIS

doc.add_paragraph()
t = doc.add_table(rows=5, cols=2)
t.autofit = False
datos_portada = [
    ('Corte de la extracción', '10 de diciembre de 2026'),
    ('Universo', '2,973 anuncios (de 3,010 reportados por Meta)'),
    ('Gasto acumulado', '$7,711,000 a $9,526,551 MXN'),
    ('Fuente', 'Biblioteca de Anuncios de Meta (Ad Library), vía Apify'),
    ('Carácter', 'Análisis documental de datos públicos; no es resolución judicial'),
]
for i, (k, v) in enumerate(datos_portada):
    c0, c1 = t.rows[i].cells
    if i % 2 == 0:
        shade(c0, 'F2F5F3')
        shade(c1, 'F2F5F3')
    c0.text = ''
    c1.text = ''
    r0 = c0.paragraphs[0].add_run(k)
    r0.font.size = Pt(9.5)
    r0.bold = True
    r1 = c1.paragraphs[0].add_run(v)
    r1.font.size = Pt(9.5)
    c0.width, c1.width = Cm(5.2), Cm(11.0)

pie_pagina()

# ============================ 1. RESUMEN ============================
doc.add_page_break()
h2('1. Resumen ejecutivo')

par(
    'Entre agosto de 2020 y el 10 de diciembre de 2026, la página personal del gobernador de Oaxaca '
    'publicó 2,973 anuncios en Facebook e Instagram por un gasto declarado a Meta que va de 7.7 a 9.5 '
    'millones de pesos. El punto medio de esos rangos, que es la cifra que este informe usa para agregar, es de '
    f"{money(D['tot']['mid'])}. Son 5.0 millones de pesos más de lo que gastó en su campaña de 2022 y "
    'corresponden, en su mayoría, a los cuatro años de gobierno.'
)
par(
    'El hallazgo central no es el monto: es quién firma los anuncios. De los 2,973 anuncios, 2,259 llevan '
    'la firma «Gobierno del Estado de Oaxaca» y 2,261 tienen registrada como entidad de pago la cuenta de '
    'correo de la coordinación de comunicación del gobierno estatal (comunicaciondigital@oaxaca.gob.mx). '
    'Es propaganda de gobierno pagada y atribuida al gobierno, pero difundida desde la cuenta política '
    'personal del titular del Ejecutivo, que es exactamente la operación que la ley separa.'
)
par('Los siete hallazgos que sostienen la auditoría:')
bullets([
    f"Propaganda de gobierno en cuenta personal. 2,261 anuncios ({D['fev']['comunicaciondigital@oaxaca.gob.mx']['n']*100/D['n']:.1f} % del total) "
    f"declaran como entidad de pago el correo institucional de comunicación del gobierno estatal, por {mill(D['fev']['comunicaciondigital@oaxaca.gob.mx']['mid'])}. "
    'La página, además, no está registrada como anunciante político en Meta, aunque sus 2,973 anuncios están categorizados como POLITICAL.',
    f"Veda electoral con pauta activa. Diez anuncios de obra pública y programas siguieron entregándose entre el 29 de mayo y el 1 de junio de 2025, "
    f"durante la veda de la elección judicial, por {money(D['vedas'][1]['mid'])}. Otro anuncio cruzó la veda federal de 2024.",
    f"Anuncios sin la etiqueta «Pagado por». 67 anuncios ({money(D['sin_etiqueta']['mid'])}) se publicaron sin la leyenda de pago obligatoria; "
    '44 son de 2025 y 19 de 2026, es decir, del periodo de gobierno.',
    f"Un Gmail como entidad de pago. 47 anuncios ({money(D['gmail']['mid'])}) declaran «descargooaxaca@gmail.com» como entidad responsable del pago, "
    f"todos entre el 6 de noviembre y el 6 de diciembre de 2026.",
    f"Repetición masiva de la misma pieza. 1,215 anuncios (41 % del universo) son variantes de 392 textos, por {mill(D['dups']['mid'])}. "
    'La misma frase se compró decenas de veces con segmentaciones distintas.',
    'Sin transparencia agregada de la plataforma. Meta muestra el gasto por anuncio pero deja vacío el reporte acumulado de la página, '
    'de modo que no existe una cifra oficial única que el gobierno pueda exhibir como su inversión total.',
    f"Dos páginas comprando lo mismo. La página institucional del gobierno estatal sumó {D['cruce']['pagina_gobierno']['n']:,} anuncios y "
    f"{mill(D['cruce']['pagina_gobierno']['mid'])} en el mismo periodo; {D['cruce']['textos_compartidos']} mensajes idénticos se compraron desde ambas cuentas.",
])
par(
    'Ninguno de estos puntos, por sí solo, prueba una conducta ilícita: el gasto en redes es legal y la '
    'mayoría de los anuncios de 2020 a 2022 corresponden a campaña electoral. Lo que la evidencia muestra '
    'es un patrón sostenido de comunicación de gobierno operada desde una cuenta política, con huecos de '
    'etiquetado y con pauta viva en periodos donde debía estar apagada. Eso es lo que corresponde auditar.'
)

# ============================ 2. MÉTODO ============================
h2('2. Alcance y método')

par(
    'La fuente es la Biblioteca de Anuncios de Meta, el registro público donde la plataforma conserva los '
    'anuncios sobre temas sociales, elecciones y política, incluidos los de México. Se extrajo la ficha '
    'completa de cada anuncio de la página identificada con el número 589986837753932 («Salomón Jara Cruz», '
    'categoría Político, 326,037 seguidores en Facebook y 35,634 en Instagram).'
)
par(
    'Meta reporta 3,010 anuncios para esa página. La extracción recuperó 2,973, es decir, 98.8 %. La '
    'diferencia corresponde a piezas retiradas o sin ficha disponible al momento del barrido; no se '
    'imputa como faltante ni se estima. Los datos crudos, un archivo CSV con una fila por anuncio y los '
    'guiones de análisis quedan a disposición para replicar cada cifra.'
)
caja(
    'Cómo leer el gasto',
    'Meta no publica el gasto exacto de cada anuncio: publica un rango (por ejemplo, «MX$1K - MX$1.5K»). '
    'Este informe suma los extremos inferior y superior de cada rango y reporta también el punto medio. '
    'El total real de la inversión está entre esos dos extremos; el punto medio es una estimación de '
    'trabajo, no un dato contable. Cualquier cifra exacta tiene que salir de las facturas de Meta y de los '
    'contratos de servicios de comunicación del gobierno estatal.'
)
par(
    'Se registraron 2,973 anuncios, 2,145 en video y el resto en imagen, carrusel o colección. La duración '
    f"media de cada anuncio fue de {D['prom_dias']:.1f} días, un patrón de rotación corta y constante más "
    'propio de una operación permanente que de campañas puntuales.'
)

# ============================ 3. GASTO ============================
h2('3. Cuánto y cuándo')

rows = []
for y, v in D['anios'].items():
    rows.append([y, f"{v['n']:,}", money(v['lo']), money(v['mid']), money(v['hi']),
                 f"{v['mid']*100/D['tot']['mid']:.1f} %"])
rows.append(['Total', f"{D['n']:,}", money(D['tot']['lo']), money(D['tot']['mid']),
             money(D['tot']['hi']), '100 %'])
tabla(['Año', 'Anuncios', 'Mínimo', 'Punto medio', 'Máximo', '% del total'], rows,
      widths=[2.2, 2.4, 3.0, 3.0, 3.0, 2.4], align_right={2, 3, 4, 5})
par('Gasto declarado por año de inicio del anuncio. Montos en pesos mexicanos.', 8.8, italic=True, color=GRIS)

par(
    'Tres momentos explican 3.04 millones, el 35 % del gasto. La campaña de 2022 concentra 448 anuncios '
    'y 2.5 millones de pesos, con un pico brutal en mayo: 1.33 millones en un solo mes, 266 anuncios '
    'lanzados en 31 días. Noviembre de 2024, con 207 anuncios y 599 mil pesos, es el segundo pico y '
    'corresponde a la promoción del segundo informe de gobierno. El tercero es el cierre de 2025: 531 mil '
    'pesos en octubre y 583 mil en noviembre.'
)
par(
    'Los años de gobierno suman 2,375 anuncios y 6.04 millones de pesos, un promedio cercano a 4,100 pesos '
    'diarios de pauta sostenida. Es una cifra modesta para una gubernatura, y precisamente por eso es '
    'difícil de detectar: no hay un gasto escandaloso, hay una gota constante.'
)

h3('Qué se está comprando')
rows = [[t['tema'], f"{t['n']:,}", money(t['mid']),
         f"{t['mid']*100/D['tot']['mid']:.1f} %"] for t in D['temas']]
tabla(['Tema detectado en el texto del anuncio', 'Anuncios', 'Gasto medio', '% del total'], rows,
      widths=[9.6, 3.0, 3.2, 2.6], align_right={1, 2, 3})
par('Clasificación por coincidencia de palabras clave en el texto del creativo; un anuncio puede caer en '
    'más de un tema, por lo que las columnas no se suman entre sí.', 8.8, italic=True, color=GRIS)

T = {t['tema']: t for t in D['temas']}
par(
    f"El contenido dominante es obra pública e inversión ({T['Obra pública e inversión']['n']} anuncios, "
    f"{money(T['Obra pública e inversión']['mid'])}), seguido por seguridad "
    f"({T['Seguridad']['n']} anuncios, {money(T['Seguridad']['mid'])}) y programas sociales con tarjeta "
    f"({T['Programas sociales y tarjetas']['n']} anuncios, {money(T['Programas sociales y tarjetas']['mid'])}). "
    f"Los informes de gobierno son {T['Informes de gobierno']['n']} anuncios y "
    f"{money(T['Informes de gobierno']['mid'])}. La crítica a la oposición aparece en "
    f"{T['Crítica a la oposición']['n']} anuncios y los llamados al voto en "
    f"{T['Llamado al voto / electoral']['n']}, casi todos de 2022."
)

# ============================ 4. QUIÉN PAGA ============================
h2('4. Quién paga')

par(
    'Meta obliga a los anunciantes políticos a registrar una entidad responsable del pago, que queda '
    'publicada en la ficha de cada anuncio. Es el dato más revelador del expediente, porque conecta la '
    'cuenta que publica con la estructura que financia.'
)
rows = []
for k, v in D['fev'].items():
    rows.append([k, f"{v['n']:,}", money(v['mid']), f"{v['n']*100/D['n']:.1f} %"])
tabla(['Entidad de pago declarada', 'Anuncios', 'Gasto medio', '% del total'], rows,
      widths=[8.6, 2.6, 3.2, 2.6], align_right={1, 2, 3})
par('Correo registrado por el anunciante como entidad de pago en la verificación de financiamiento de Meta.',
    8.8, italic=True, color=GRIS)

par(
    'Dos dominios explican el 90 % del gasto. El correo institucional del gobierno del estado '
    '(comunicaciondigital@oaxaca.gob.mx, con sitio oaxaca.gob.mx) aparece en 2,261 anuncios por 5.68 '
    'millones. El dominio salomongobernador.mx, un sitio político separado del portal de gobierno, aparece '
    'en 413 anuncios por 2.48 millones y se concentra en la campaña de 2022.'
)
par(
    'La firma del anuncio, el «byline» que Meta muestra al usuario, repite la misma historia: 2,259 '
    'anuncios dicen «Gobierno del Estado de Oaxaca»; 349 de la campaña dicen «Salomon Jara - Campaña '
    'Estatal Oaxaca 2022»; 111 llevan su nombre como persona; y 106 de 2020 y 2021 aparecen firmados por '
    'personas físicas distintas, entre ellas Noe Jara Espejel (106 anuncios) y Silverio Espinoza López (34).'
)
caja(
    'La contradicción que importa',
    'La página está categorizada como Político y sus 2,973 anuncios llevan la etiqueta POLITICAL de Meta, pero '
    'la ficha de transparencia de la página declara «is_political_page: false» y deja vacío el reporte de '
    'gasto acumulado por entidad de pago. Con eso, Meta no entrega una cifra agregada verificable de cuánto '
    'gastó esa página, y el anunciante tampoco tiene que sostenerla. La transparencia depende, entonces, de '
    'sumar anuncio por anuncio, que es lo que hace este informe.'
)

# ============================ 5. AUDITORÍA ============================
doc.add_page_break()
h2('5. Auditoría de inconsistencias')

par(
    'Cada hallazgo se presenta con la evidencia que lo sostiene, la norma que conviene revisar y una '
    'valoración de gravedad. Las normas se citan como marco de revisión, no como sentencia: determinar si '
    'hubo infracción corresponde al Instituto Estatal Electoral y de Participación Ciudadana de Oaxaca, al '
    'Instituto Nacional Electoral y, en su caso, al Tribunal Electoral y a la autoridad fiscalizadora.'
)

h3('5.1 Propaganda de gobierno difundida desde la cuenta política del gobernador')
par(
    'Los 2,261 anuncios con entidad de pago institucional no son campaña: son comunicación de gobierno. '
    'Promocionan obra pública terminada, entrega de tarjetas, resultados de seguridad e informes de '
    'gestión. Se difunden desde una página personal cuya biografía dice «Gobernador Constitucional del '
    'Estado de Oaxaca», es decir, desde el perfil que construye imagen política, no desde la página '
    'institucional del gobierno estatal, que existe y opera por separado.'
)
par(
    'El artículo 134 constitucional prohíbe que los recursos públicos se usen con fines de promoción '
    'personal; el artículo 21 de la Ley General de Comunicación Social prohíbe la propaganda que incluya '
    'nombres, imágenes o voces que impliquen promoción personalizada de servidores públicos. La mecánica '
    'documentada aquí (pago institucional, atribución institucional, cuenta personal) es la que esas normas '
    'buscan impedir.'
)
par('Gravedad: alta. Es el hallazgo con mayor volumen económico y el más sistemático: se repite en los '
    'cuatro años de gobierno.')

h3('5.2 Pauta activa durante la veda electoral')
par(
    'Entre el 29 de mayo y el 1 de junio de 2025, mientras estaba suspendida la propaganda gubernamental por '
    'la elección judicial, diez anuncios de la página siguieron entregándose. No son piezas de servicios '
    'básicos ni de emergencia: son obra pública («Con más de dos mil obras de infraestructura…», «Estamos '
    'haciendo lo que nunca se hizo…»), un mensaje sobre el gusano barrenador y testimonios de afiliación a '
    'programas. El gasto conjunto fue de 20,798 pesos.'
)
rows = []
for p_ in D['vedas']:
    rows.append([p_['ventana'], f"{p_['n']}", money(p_['mid'])])
tabla(['Ventana de veda y jornada', 'Anuncios activos', 'Gasto medio'], rows,
      widths=[10.0, 3.4, 3.4], align_right={1, 2})
par('Anuncios cuyo periodo de entrega se cruza con la ventana indicada.', 8.8, italic=True, color=GRIS)

par(
    'En 2024 el cruce es un solo anuncio: la promoción de la Guelaguetza 2024, publicada el 31 de mayo y '
    'mantenida hasta el 5 de junio, es decir, durante la veda y el día de la jornada del 2 de junio. En 2022 '
    'no hay cruce con la veda porque la pauta de campaña se detuvo antes.'
)
par(
    'El artículo 41 constitucional ordena suspender la propaganda gubernamental durante el tiempo que '
    'comprende la campaña y hasta el día de la jornada. La excepción son campañas de información de '
    'servicios de salud, educación y protección civil, que no es el caso de una pieza sobre dos mil obras. '
    'Gravedad: alta por la naturaleza del contenido, baja por el monto.')

h3('5.3 Anuncios sin la etiqueta obligatoria de «pagado por»')
par(
    'Sesenta y siete anuncios se publicaron sin la leyenda que Meta exige a los anunciantes políticos para '
    'identificar a quien paga. Suman 88,432 pesos y se concentran en el periodo de gobierno: 44 en 2025 y '
    '19 en 2026. Los mismos 67 anuncios son los únicos que no tienen registro de verificación de entidad de '
    'pago; es decir, salieron sin responsable declarado, ni en la etiqueta ni en la ficha de transparencia.'
)
par('Gravedad: media. El monto es menor, pero se trata de un requisito de transparencia que la plataforma '
    'impone y que en estos casos no se cumplió.')

h3('5.4 Un correo personal de Gmail como entidad de pago')
par(
    'Cuarenta y siete anuncios, con 278,346 pesos, declaran «descargooaxaca@gmail.com» como entidad '
    'responsable del pago. Todos son de un solo mes: del 6 de noviembre al 6 de diciembre de 2026. Es el '
    'periodo del cuarto informe de gobierno. Un Gmail no es una entidad verificable: no tiene razón social, '
    'no responde a un área administrativa y no permite rastrear el recurso hasta una partida presupuestal. '
    'Las demás entidades declaradas son dominios institucionales o políticos identificables.'
)
par('Gravedad: alta como señal de opacidad, aunque el monto sea pequeño. Una entidad de pago anónima en '
    'pleno informe de gobierno es exactamente el hueco que la verificación de financiamiento debería cerrar.')

h3('5.5 La misma pieza comprada una y otra vez')
par(
    'Mil doscientos quince anuncios, el 41 % del universo, son variantes de solo 392 textos. El caso '
    'extremo es una pieza de llamado al voto de 2022, publicada en 32 versiones distintas; le siguen otras '
    'con 24, 18 y 16 repeticiones. En conjunto, esos anuncios repetidos concentran 4.87 millones de pesos, '
    'más de la mitad del gasto total.')
par(
    'Comprar la misma frase decenas de veces con segmentaciones distintas no es ilegal, pero distorsiona '
    'cualquier lectura de resultados: infla el número de anuncios, fragmenta el reporte de alcance y hace '
    'que la métrica de «cuántas piezas distintas se comunicaron» sea mucho menor de lo que parece. Para una '
    'auditoría de gasto, obliga a revisar si cada compra tuvo una justificación de segmentación o si fue '
    'gasto inercial.')
par('Gravedad: media. Es un indicador de eficiencia y de control interno, no de ilegalidad.')

h3('5.6 Anuncios pagados por personas físicas antes de la campaña')
par(
    'Los 150 anuncios de 2020 y 2021, previos a la campaña formal de 2022, aparecen firmados por personas '
    'físicas: Noe Jara Espejel en 106 casos, Silverio Espinoza López en 34 y Alejandra Ariel Gómez Sánchez '
    'en 10. El gasto es bajo (75,540 pesos en total), pero la estructura no: una precampaña sostenida por '
    'particulares en lugar de por el partido o por el precandidato de manera identificable.'
)
par('Gravedad: media. Merece contraste con los informes de precampaña ante el INE para establecer si esos '
    'gastos fueron reportados.')

h3('5.7 Dos páginas pagando la misma pieza')
C = D['cruce']
par(
    f"Para dimensionar la operación completa se extrajo también la página institucional «Gobierno del "
    f"Estado de Oaxaca» (ID 126053684120856): {C['pagina_gobierno']['n']:,} anuncios y "
    f"{money(C['pagina_gobierno']['mid'])} entre marzo de 2023 y el 6 de diciembre de 2026. Sumadas las dos "
    f"páginas, la comunicación digital de esta administración asciende a {C['combinado_n']:,} anuncios y "
    f"{mill(C['combinado_mid'])} de gasto medio declarado."
)
par(
    f"El cruce de creativos muestra {C['textos_compartidos']} mensajes idénticos difundidos desde ambas "
    f"páginas: {C['ads_gobierno_gemelos']} anuncios en la institucional ({money(C['mid_gobierno_gemelos'])}) "
    f"y {C['ads_gobernador_gemelos']} en la personal ({money(C['mid_gobernador_gemelos'])}). La misma frase, "
    'el mismo video, comprados dos veces por la misma estructura, una a nombre del gobierno y otra a nombre '
    'del gobernador. Eso es lo que produce la duplicidad que la auditoría convencional no ve: no hay un '
    'gasto inflado en una cuenta, hay dos cuentas comprando lo mismo.'
)
par(
    f"La página institucional tiene además su propio hueco de etiquetado: 468 anuncios "
    f"({money(C['pagina_gobierno']['gmail_mid'])}) declaran «gobierno.oaxaca.2022@gmail.com» como entidad de "
    'pago. Es el segundo correo gratuito usado como entidad responsable en esta administración.'
)
par('Gravedad: alta. Es el hallazgo que más se acerca a un problema de control interno del gasto: dos '
    'unidades comprando el mismo creativo sin que ninguna de las dos reporte la duplicidad.')

# ============================ 6. LÍMITES ============================
h2('6. Lo que este informe no puede decir')

bullets([
    'El gasto real, al centavo. Meta publica rangos. La cifra exacta está en las facturas de Meta y en los contratos del gobierno estatal.',
    'Quién autorizó cada compra. La Biblioteca no publica órdenes de servicio, áreas contratantes ni partidas presupuestales.',
    'Si el gasto se reportó ante el INE y el IEEPCO. Eso requiere cruzar con los informes de campaña, precampaña y los informes anuales de fiscalización.',
    'Si el contenido constituye promoción personalizada en el sentido jurídico estricto. Eso lo determina la autoridad electoral con el expediente completo, no un análisis de textos.',
    'El alcance y las impresiones exactas. Meta entrega los rangos de impresiones por anuncio, que aquí se usaron solo para ordenar, nunca para sumar.',
])

h2('7. Qué haría falta para cerrar la auditoría')

bullets([
    'Solicitar al gobierno del estado el listado de órdenes de servicio de comunicación digital de 2023 a 2026 y cruzarlas con las fechas de los 2,375 anuncios de gobierno.',
    'Pedir a Meta, vía el procedimiento de acceso a la información de la plataforma, el gasto agregado de la página 589986837753932 por trimestre.',
    'Contrastar los 150 anuncios de 2020 y 2021 con los informes de precampaña ante el INE.',
    'Revisar los 67 anuncios sin etiqueta y los 47 con entidad Gmail contra la verificación de financiamiento de la plataforma y con el área de comunicación social.',
    'Verificar con el IEEPCO si hubo denuncias por la pauta activa durante la veda judicial de 2025.',
])

# ============================ ANEXO ============================
doc.add_page_break()
h2('Anexo. Ficha técnica')

rows = [
    ['Página analizada', 'Salomón Jara Cruz · ID 589986837753932'],
    ['Categoría en Meta', 'Político · 326,037 seguidores en Facebook · 35,634 en Instagram'],
    ['Periodo cubierto', '7 de agosto de 2020 al 6 de diciembre de 2026'],
    ['Anuncios extraídos', f"{D['n']:,} de 3,010 reportados (98.8 %)"],
    ['Formato', '2,145 video · 540 varias imágenes · 269 imagen · 17 carrusel'],
    ['Plataformas', 'Facebook e Instagram en 1,662 casos · solo Facebook 598 · más Threads 351 · solo Instagram 308'],
    ['Gasto mínimo', money(D['tot']['lo'])],
    ['Gasto punto medio', money(D['tot']['mid'])],
    ['Gasto máximo', money(D['tot']['hi'])],
    ['Moneda', 'Peso mexicano (MXN) en los 2,973 anuncios'],
    ['Página institucional', f"{D['cruce']['pagina_gobierno']['n']:,} anuncios · {money(D['cruce']['pagina_gobierno']['mid'])} · marzo 2023 a diciembre 2026"],
    ['Ambas páginas', f"{D['cruce']['combinado_n']:,} anuncios · {money(D['cruce']['combinado_mid'])} de gasto medio"],
    ['Fuente', 'Meta Ad Library, extracción vía Apify (actor curious_coder/facebook-ads-library-scraper)'],
    ['Fecha de corte', '10 de diciembre de 2026'],
    ['Datos de trabajo', 'anuncios_jara.csv y datos_informe.json, disponibles con este informe'],
]
tabla(['Campo', 'Valor'], rows, widths=[5.0, 11.2])
par('Los montos son la suma de los extremos de los rangos publicados por Meta. El punto medio es la media '
    'aritmética de cada rango y se usa solo para agregar; no sustituye una cifra contable.', 8.8,
    italic=True, color=GRIS)

par(
    'Para replicar cualquier cifra de este informe basta el archivo anuncios_jara.csv, que trae una fila por '
    'anuncio con fechas, rango de gasto, plataformas, entidad de pago, etiqueta y el texto del creativo, y el '
    'archivo datos_informe.json, que contiene los agregados por año, mes, tema y ventana electoral. Los dos '
    'acompañan a este documento. La extracción se puede repetir con el actor '
    'curious_coder/facebook-ads-library-scraper de Apify indicando el identificador de página '
    '589986837753932; los resultados cambian si Meta retira anuncios, así que el corte queda fechado.'
)

doc.save('/tmp/informe_jara.docx')
print('ok')
