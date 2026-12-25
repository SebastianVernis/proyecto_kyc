---
name: osint-person-mapping
description: Use when mapping a person/kin across local databases.
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [osint, kyc, duckdb, sqlite, informes, pdf, docx]
    related_skills: [pdf, docx, xlsx]
---

# OSINT / KYC Person Mapping Across Local Databases

## Flujo de perfilamiento del sujeto (orden de prioridad)

1. **Padrón y base consolidada primero**  
   - Padrón: `scripts/barrido_universal.py --nombre "APELLIDO NOMBRE"`  
   - Consolidada: `scripts/barrido_universal.py --nombre "APELLIDO NOMBRE" --solo perfil_completo`  
   - Validar fecha de actualización y datos registrados

2. **Integraciones externas DIRECTAS** (sin pasar por plataforma):  
   - Tlaloc: `scripts/argos_prov.py curp <CURP>`  
   - SAT: `scripts/argos_prov.py rfc <RFC>`  
   - Consulta Única: `scripts/argos_prov.py afore <CURP>`  
   - NSS: `scripts/argos_prov.py nss <CURP>`  
   - CheckID: `scripts/argos_prov.py checkid <CURP|RFC>`

3. **Cruce local de teléfono y correo del AFORE**

4. **Análisis de direcciones**  
   - Dirección vigente = de base NO-padrón (CFE, telco, banca, ISSSTE, COVID, REPUVE)  
   - Geocodificar directamente + CFE por zona

5. **Informe y análisis con IA**  
   - PDF + Word en `reportes/`

## Estructura del INE 2018

- El INE está estructurado en **esquemas por estado** cada uno con múltiples tablas:
  - Tablas principales: `<Estado>.Sin`, `<Estado>.Df1`, `<Estado>.Df2`, etc.
  - Códigos de postal por estado: OAX (70xxx-76xxx), CDMX (00001-15xxx), etc.
- Para buscar por estado: `SELECT * FROM "INE_2018.duckdb"."OAX"."Sin" WHERE...`
- Para buscar por rango de CP: `AND (cp >= '70000' AND cp < '77000')`

## Reglas del padrón

- **Vínculos familiares son Inferidos**: apellidos, domicilio o teléfono compartido → marcar como inferido
- **Domicilio compartido en padrón NO basta** para afirmar vínculo → solo "co-residentes (sin vínculo probado)"
- **Hermano con coincidencia plena** (ambos apellidos en misma fila): buscar titulares CFE en esa dirección
- **Dirección del padrón se conserva rotulada** como "declarada en padrón", NO como actualizada

## Límites del entorno

- **Alcance del proyecto**: solo el árbol `/mnt/disco2/projects/kyc/proyecto_kyc`
- **No leer credenciales**: las llaves se leen del entorno, nunca se imprimen
- **No Instagram/Facebook**: solo bases locales y API de proveedores

## Costos

- **Consulta Única**: 4 créditos por acta (reversibles si proveedor falla)
- **Tlaloc**: con saldo y rotación automática entre llaves cargadas

## Comandos clave

```bash
# Barrido por nombre (palabra completa)
python scripts/barrido_universal.py --nombre "GARCIA LUNA" --json out.json

# Validación CURP vía Tlaloc (RENAPO)
python scripts/argos_prov.py curp CAGC610211MDFSTR04

# Validación RFC vía Tlaloc (SAT)
python scripts/argos_prov.py rfc CAGC610211000

# AFORE con CURP (teléfono y correo de registro)
python scripts/argos_prov.py afore CAGC610211MDFSTR04
```