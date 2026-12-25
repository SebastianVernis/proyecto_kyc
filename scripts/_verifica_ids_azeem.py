rfc = "SAAC920121A22"
tabla = {}
for i, c in enumerate("0123456789"):
    tabla[c] = i
for i, c in enumerate("ABCDEFGHIJKLMN"):
    tabla[c] = 10 + i
tabla["&"] = 24
for i, c in enumerate("OPQRSTUVWXYZ"):
    tabla[c] = 25 + i
tabla[" "] = 37
pesos = [13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2]
s = sum(tabla[c] * p for c, p in zip(rfc[:12], pesos))
resto = s % 11
digito = "0" if resto == 0 else ("A" if resto == 1 else str(11 - resto))
print("RFC           :", rfc)
print("suma ponderada:", s)
print("mod 11        :", resto)
print("digito calc.  :", digito, "| digito en el RFC:", rfc[-1])
print("RFC COHERENTE :", digito == rfc[-1])
print()
curp = "SAAC920121HDFNLR06"
print("CURP          :", curp)
print("fecha en CURP :", curp[4:10], "-> 92-01-21")
print("sexo (pos 11) :", curp[10], "H = hombre")
print("entidad 12-13 :", curp[11:13], "DF = Ciudad de Mexico")
print("cons. interna pos 14 (de ALVARADO):", curp[13])
print("homoclave pos 17 :", curp[16])
print("digito verif.    :", curp[17])
