import duckdb

c = duckdb.connect('bases/padron.duckdb', read_only=True)
cols = [x[0] for x in c.execute("describe padron").fetchall()]

n1 = c.execute("select count(*) from padron where nombre='JESUS ARMANDO' and paterno='GARCIA' and materno='CARRILLO'").fetchone()[0]
n2 = c.execute("select count(*) from padron where nombre='ARMANDO' and paterno='GARCIA' and materno='CARRILLO'").fetchone()[0]
n3 = c.execute("select count(*) from padron where paterno='GARCIA' and materno='CARRILLO'").fetchone()[0]
n4 = c.execute("select count(*) from padron where (nombre='JESUS' or nombre='JESUS ARMANDO') and paterno='GARCIA' and materno='CARRILLO'").fetchone()[0]
print('GARCIA CARRillo total:', n3)
print('JESUS ARMANDO GARCIA CARRILLO:', n1)
print('ARMANDO GARCIA CARRILLO:', n2)
print('JESUS/JESUS ARMANDO GARCIA CARRILLO:', n4)

print()
r = c.execute("""select * from padron where nombre in ('JESUS','JESUS ARMANDO','ARMANDO')
 and paterno='GARCIA' and materno='CARRILLO' order by fecnac""").fetchall()
print('== candidatos', len(r))
for x in r:
    d = dict(zip(cols, x))
    print(' ', d['nombre'], '|', d['paterno'], d['materno'], '|', d['fecnac'], d['sexo'],
          '|', d['calle'], str(d['ext']), str(d['int']), '|', d['colonia'], d['cp'],
          '| e', d['e'], 'm', d['m'], 's', d['s'], 'mza', d['mza'], '|', d['curp'])
