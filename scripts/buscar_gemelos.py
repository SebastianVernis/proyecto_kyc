#!/usr/bin/env python3
import duckdb
from pathlib import Path

padron_path = Path('bases/padron.duckdb')

con = duckdb.connect(str(padron_path), read_only=True)

# Para cada Mario con fecha específica, buscar Carlos con misma fecha
dates = [
    ('1992-02-14', 'Viem920214HDFLSR02'),
    ('1992-03-23', 'Virm920323HDFLMR04'),
    ('1990-08-15', 'Vicm900815HMCLBR02'),
    ('1992-06-27', 'Vicm920627HMCLLR00'),
    ('1990-06-01', 'Vism900601HDFLNR05'),
    ('1992-01-21', 'Vihm920121HGTLRR05'),
    ('1990-03-12', 'Vimm900312HDFLNR01'),
    ('1991-11-28', 'Vipm911128HDFLRR00'),
    ('1991-01-25', 'Vidm910125HMCLSR08'),
]

for fechaNac, curp in dates:
    sql = f"SELECT nombre, paterno, materno, fecnac, curp FROM padron WHERE upper(nombre) LIKE 'CARLOS%' AND fecnac = '{fechaNac}'"
    result = con.execute(sql).fetchall()
    if result:
        print(f'\n--- Fecha {fechaNac} (posible gemelo de {curp[:5]}...) ---')
        for row in result[:5]:
            print(dict(zip(['nombre','paterno','materno','fecnac','curp'], row)))

con.close()