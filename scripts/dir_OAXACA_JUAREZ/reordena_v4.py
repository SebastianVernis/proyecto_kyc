#!/usr/bin/env python3
"""reordena_v4.py — la sección 1 pasa a ser el HALLAZGO (con los orquestadores al frente);
absorbe la antigua sección 7 y el resto se renumera. Genera bloque_*_v4.txt."""

HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"

SEC1_PDF = '''    H1("1. Hallazgo: los responsables del atentado digital")
    P("El ataque contra Eduardo «Lalo» Ximénez de Sandoval no es una página suelta ni un arrebato: es una red "
      "montada con antelación, operada desde un perfil sin identidad verificable y orientada en una sola "
      "dirección política — San Juan Bautista Tuxtepec, a favor de Gaby Delgado y de Fernando Huerta Cerecedo. "
      "Lo que sigue es el reparto de responsabilidades que sostienen los datos, con el grado de sustento de cada "
      "línea a la vista.")
    TABLE(["Quién", "Papel en el atentado", "Nivel de sustento"],
          [["Perfil responsable 61594823667553", "Único nodo que publica: materializa todo el contenido del ataque", "Evidencia directa"],
           ["«Iliana Herrera» — alias", "Administra y es propietaria de las tres páginas; sin identidad real establecida", "Evidencia indirecta"],
           ["Sol Villegas — página creada el 17-ago-2026", "Puente entre las páginas de la red; existe cinco semanas antes del ataque", "Evidencia estructural"],
           ["Cuentos de la Cuarta", "Emula el comportamiento de la cabecera", "Evidencia estructural"],
           ["69 autores · 1,385 reacciones · 293 compartidos, sin pauta", "Capa de amplificación ejecutada a mano", "Evidencia de comportamiento"],
           ["Gaby Delgado (Ana Gabriela Delgado) y Fernando Huerta Cerecedo", "Dirección política a la que converge toda la red, en el municipio del atacado", "Hipótesis de autoría intelectual"]],
          [44, 88, 44])
    P("La lectura de conjunto: hay una operación, hay quien la ejecuta y hay una dirección que la explica. Los dos "
      "primeros renglones son la maquinaria; los dos siguientes, la infraestructura que la sostiene; el quinto, la "
      "mano que amplifica; el último, la dirección a la que todo apunta.")
    H2("a) El nodo de publicación — evidencia directa")
    P("El contenido se materializa desde el perfil responsable `61594823667553`, creado el 24 de septiembre de "
      "2026 y con 15 días de antigüedad al momento del análisis. Es la única entidad que publica: las tres "
      "páginas de la red sirven de fachada, y las variantes de marca existen para repetir el nombre. Quien "
      "controla ese perfil controla el ataque.")
    H2("b) El alias administrativo — evidencia indirecta")
    P("Sobre el perfil responsable se sitúa la cuenta «Iliana Herrera», Page Owner de las tres páginas, sin "
      "identidad real establecida. El alias administra, pero no firma: no hay un dato de contacto verificable "
      "atribuible a una persona física. El detalle del descarte está en la sección 3.")
    H2("c) La infraestructura previa — evidencia estructural")
    P("Sol Villegas existe como página desde el 17 de agosto de 2026 y enlaza las dos páginas del expediente; "
      "Cuentos de la Cuarta replica el comportamiento de la cabecera. Son activos que existían antes del ataque y "
      "que no se explican como reacción a una noticia: la estructura se montó y después se lanzó.")
    H2("d) La capa de amplificación — evidencia de comportamiento")
    P("1,385 reacciones, 293 compartidos y 77 comentarios sin pauta publicitaria, sobre una página que no sigue a "
      "nadie y con cinco semanas de vida. La amplificación es manual. Los 69 autores de los comentarios "
      "constituyen la capa visible de esa operación, aunque ninguno de ellos aparece entre los seguidores "
      "capturados: son dos anillos distintos de la misma estructura.")
    H2("e) LOS ORQUESTADORES — la dirección política")
    P("Los orquestadores no se identifican por un nombre en un registro, sino por la dirección en la que toda la "
      "maquinaria empuja. La red entera —las tres páginas, los seguidores capturados, los 69 comentaristas— sigue "
      "a Gaby Delgado y a Fernando Huerta Cerecedo; y el ataque se dirige contra Lalo Ximénez de Sandoval, en el "
      "mismo municipio y por la misma Presidencia Municipal de San Juan Bautista Tuxtepec.")
    P("Es el indicio más fuerte del expediente: no hay una sola pieza de la red que no apunte en esa dirección. "
      "Gaby Delgado aparece por partida doble entre los seguidos —«Soy Gaby Delgado» y la cuenta verificada «Ana "
      "Gabriela Delgado», ambas de San Juan Bautista Tuxtepec— y Fernando Huerta Cerecedo figura en la misma "
      "lista, junto a las páginas institucionales del municipio. La coincidencia entre a quién sirve la red y a "
      "quién golpea no es una lectura de contexto: está en las capturas.")
    P("El límite, dicho sin adornos: la convergencia acredita a quién beneficia el ataque y quién está en el "
      "extremo receptor de la operación; no acredita quién la pagó ni quién la ordenó. Sin pauta publicitaria no "
      "hay rastro de facturación, y sin los registros de administración del perfil no hay una firma. Por eso esta "
      "línea se sostiene como hipótesis de autoría intelectual y no como hecho probado.")
    H2("Qué cerraría el caso")
    BUL("El correo o el teléfono con que se registró el perfil 61594823667553, o su registro de inicio de sesión: "
        "es el paso de la dirección política a la persona que ordena.", 9.5)
    BUL("La identidad de quien creó la página Sol Villegas el 17 de agosto de 2026, cinco semanas antes del "
        "ataque: es el nodo que ata la infraestructura a la operación.", 9.5)
    BUL("Los administradores de las páginas institucionales de Tuxtepec que la red sigue: permitiría confirmar o "
        "descartar un vínculo orgánico con la administración municipal.", 9.5)
'''

SEC1_DOCX = '''    h1("1. Hallazgo: los responsables del atentado digital")
    para("El ataque contra Eduardo «Lalo» Ximénez de Sandoval no es una página suelta ni un arrebato: es una red "
         "montada con antelación, operada desde un perfil sin identidad verificable y orientada en una sola "
         "dirección política — San Juan Bautista Tuxtepec, a favor de Gaby Delgado y de Fernando Huerta Cerecedo. "
         "Lo que sigue es el reparto de responsabilidades que sostienen los datos, con el grado de sustento de cada "
         "línea a la vista.")
    tabla(["Quién", "Papel en el atentado", "Nivel de sustento"], [
        ["Perfil responsable 61594823667553", "Único nodo que publica: materializa todo el contenido del ataque", "Evidencia directa"],
        ["«Iliana Herrera» — alias", "Administra y es propietaria de las tres páginas; sin identidad real establecida", "Evidencia indirecta"],
        ["Sol Villegas — página creada el 17-ago-2026", "Puente entre las páginas de la red; existe cinco semanas antes del ataque", "Evidencia estructural"],
        ["Cuentos de la Cuarta", "Emula el comportamiento de la cabecera", "Evidencia estructural"],
        ["69 autores · 1,385 reacciones · 293 compartidos, sin pauta", "Capa de amplificación ejecutada a mano", "Evidencia de comportamiento"],
        ["Gaby Delgado (Ana Gabriela Delgado) y Fernando Huerta Cerecedo", "Dirección política a la que converge toda la red, en el municipio del atacado", "Hipótesis de autoría intelectual"],
    ], [4.4, 8.8, 4.4])
    para("La lectura de conjunto: hay una operación, hay quien la ejecuta y hay una dirección que la explica. Los "
         "dos primeros renglones son la maquinaria; los dos siguientes, la infraestructura que la sostiene; el "
         "quinto, la mano que amplifica; el último, la dirección a la que todo apunta.")
    h2("a) El nodo de publicación — evidencia directa")
    para("El contenido se materializa desde el perfil responsable 61594823667553, creado el 24 de septiembre de "
         "2026 y con 15 días de antigüedad al momento del análisis. Es la única entidad que publica: las tres "
         "páginas de la red sirven de fachada, y las variantes de marca existen para repetir el nombre. Quien "
         "controla ese perfil controla el ataque.")
    h2("b) El alias administrativo — evidencia indirecta")
    para("Sobre el perfil responsable se sitúa la cuenta «Iliana Herrera», Page Owner de las tres páginas, sin "
         "identidad real establecida. El alias administra, pero no firma: no hay un dato de contacto verificable "
         "atribuible a una persona física. El detalle del descarte está en la sección 3.")
    h2("c) La infraestructura previa — evidencia estructural")
    para("Sol Villegas existe como página desde el 17 de agosto de 2026 y enlaza las dos páginas del expediente; "
         "Cuentos de la Cuarta replica el comportamiento de la cabecera. Son activos que existían antes del ataque "
         "y que no se explican como reacción a una noticia: la estructura se montó y después se lanzó.")
    h2("d) La capa de amplificación — evidencia de comportamiento")
    para("1,385 reacciones, 293 compartidos y 77 comentarios sin pauta publicitaria, sobre una página que no sigue "
         "a nadie y con cinco semanas de vida. La amplificación es manual. Los 69 autores de los comentarios "
         "constituyen la capa visible de esa operación, aunque ninguno de ellos aparece entre los seguidores "
         "capturados: son dos anillos distintos de la misma estructura.")
    h2("e) LOS ORQUESTADORES — la dirección política")
    para("Los orquestadores no se identifican por un nombre en un registro, sino por la dirección en la que toda "
         "la maquinaria empuja. La red entera —las tres páginas, los seguidores capturados, los 69 comentaristas— "
         "sigue a Gaby Delgado y a Fernando Huerta Cerecedo; y el ataque se dirige contra Lalo Ximénez de Sandoval, "
         "en el mismo municipio y por la misma Presidencia Municipal de San Juan Bautista Tuxtepec.")
    para("Es el indicio más fuerte del expediente: no hay una sola pieza de la red que no apunte en esa dirección. "
         "Gaby Delgado aparece por partida doble entre los seguidos —«Soy Gaby Delgado» y la cuenta verificada «Ana "
         "Gabriela Delgado», ambas de San Juan Bautista Tuxtepec— y Fernando Huerta Cerecedo figura en la misma "
         "lista, junto a las páginas institucionales del municipio. La coincidencia entre a quién sirve la red y a "
         "quién golpea no es una lectura de contexto: está en las capturas.")
    para("El límite, dicho sin adornos: la convergencia acredita a quién beneficia el ataque y quién está en el "
         "extremo receptor de la operación; no acredita quién la pagó ni quién la ordenó. Sin pauta publicitaria no "
         "hay rastro de facturación, y sin los registros de administración del perfil no hay una firma. Por eso "
         "esta línea se sostiene como hipótesis de autoría intelectual y no como hecho probado.")
    h2("Qué cerraría el caso")
    bul("El correo o el teléfono con que se registró el perfil 61594823667553, o su registro de inicio de sesión: "
        "es el paso de la dirección política a la persona que ordena.")
    bul("La identidad de quien creó la página Sol Villegas el 17 de agosto de 2026, cinco semanas antes del "
        "ataque: es el nodo que ata la infraestructura a la operación.")
    bul("Los administradores de las páginas institucionales de Tuxtepec que la red sigue: permitiría confirmar o "
        "descartar un vínculo orgánico con la administración municipal.")
'''

RENUM_PDF = [
    ('H1("1. Punto de partida: la cuenta «Iliana Herrera»")', 'H1("2. Punto de partida: la cuenta «Iliana Herrera»")'),
    ('H1("2. La identidad real de la cuenta', 'H1("3. La identidad real de la cuenta'),
    ('H1("3. La página atacante y su línea editorial")', 'H1("4. La página atacante y su línea editorial")'),
    ('H1("4. El reel del 10 de octubre: alcance sin pauta")', 'H1("5. El reel del 10 de octubre: alcance sin pauta")'),
    ('H1("5. La red descubierta")', 'H1("6. La red descubierta")'),
    ('H1("6. Convergencia política: los dos polos")', 'H1("7. Convergencia política: los dos polos")'),
]
RENUM_DOCX = [(a.replace("H1(", "h1("), b.replace("H1(", "h1(")) for a, b in RENUM_PDF]

for archivo, sec1, renum in (("bloque_pdf_v3.txt", SEC1_PDF, RENUM_PDF),
                             ("bloque_docx_v3.txt", SEC1_DOCX, RENUM_DOCX)):
    p = f"{HERE}/{archivo}"
    s = open(p, encoding="utf-8").read()
    m_old1 = renum[0][0]
    m_old2 = renum[1][0]
    m_old7 = ('    H1("7. Posibles orquestadores del atentado digital")' if renum is RENUM_PDF
              else '    h1("7. Posibles orquestadores del atentado digital")')
    m_metod = '    H1("Metodología y fuentes")' if renum is RENUM_PDF else '    h1("Metodología y fuentes")'
    i1 = s.index("    " + m_old1)
    i7, im = s.index(m_old7), s.index(m_metod)
    assert i1 < i7 < im, "orden inesperado"
    cuerpo = s[i1:i7]                     # secciones 1..6 antiguas (hoy 2..7)
    for a, b in renum:                    # renumerar todas dentro del cuerpo
        cuerpo = cuerpo.replace(a, b)
    cola = s[im:]                         # metodología + nota
    nuevo = sec1.rstrip("\n") + "\n\n" + cuerpo + cola
    nuevo = nuevo.replace("está en la sección 2.", "está en la sección 3.")
    open(f"{HERE}/{archivo.replace('v3', 'v4')}", "w", encoding="utf-8").write(nuevo)
    print(f"{archivo} -> {archivo.replace('v3','v4')}  ({len(nuevo.splitlines())} líneas)")
