# CURP: Posición 17 y Normalización de Fechas

## Posición 17 de la CURP: El siglo

La CURP tiene 18 caracteres. La posición 17 (segunda letra del último bloque) indica el siglo del registro:

| Letra | Siglo |
|-------|-------|
| A | 1900-1999 (sistema antiguo) |
| B | 2000-2099 (nuevo sistema) |
| C | 2100-2199 |

**Ejemplo**: CURP `LIHA000728HDFZRNA7`
- Posición 17: **A** → Nació entre 1900-1999
- El año 00 en posición 7-10 → 2000 o 1900
- Con la letra A: **1900-1999**
- Si el año es `00`, el año de nacimiento es **2000** (no 1900, que sería imposible)

## El problema del padrón y el año de 2 dígitos

El padrón INE guarda fechas de nacimiento como strings de 10 caracteres (`YYYY-MM-DD`), pero **puede normalizar mal los años**:

- Si alguien nació en **2000**, el padrón podría guardar `2000-01-01`
- Sin embargo, en procesamientos anteriores, los años podrían verse truncados a `00`

### Verificación práctica

```python
# En duckdb, verificar CURP vs fecnac
SELECT 
    curp,
    fecnac,
    substr(curp, 17, 1) as siglo_letra,
    CASE 
        WHEN substr(curp, 17, 1) = 'A' THEN 1900 + cast(substr(curp, 7, 2) as int)
        ELSE 2000 + cast(substr(curp, 7, 2) as int)
    END as año_calculado
FROM padron 
WHERE upper(curp) = 'LIHA000728HDFZRNA7'
```

## Rango de edad para nacimiento 1999-2000

Para una persona que en **2025** tenga **34 años**:
- Fecha de nacimiento: **1990-1991**
- Si la edad es aproximada: buscar en rango **1989-1992**

### Ejemplo de búsqueda

```sql
-- En el padrón
SELECT * FROM padron 
WHERE (fecnac >= '1989-01-01' AND fecnac <= '1992-12-31')
AND upper(nombre) LIKE '%MARIO%' 
AND upper(paterno) LIKE 'VILCHIS%'
```

## Tabla de referencia rápida

| Año en CURP | Posición 7-8 | Posición 17 | Año real | Rango 2025 |
|-------------|--------------|-------------|----------|------------|
| 00 | 00 | A | 2000 | 25 años |
| 00 | 00 | B | 2000 | 25 años |
| 91 | 91 | A | 1991 | 34 años |
| 92 | 92 | A | 1992 | 33 años |
| 90 | 90 | A | 1990 | 35 años |

## Nota sobre el padrón 2018 vs actualizado

- **ine_2018.duckdb**: Base histórica con datos de 2018
- **padron.duckdb**: Base actualizada continuamente
- Si el sujeto no está en el padrón actualizado, puede estar en `ine_2018` o en bases de IMSS/contratación

**Verificar siempre en `padron.duckdb` primero** antes de buscar en fuentes históricas.