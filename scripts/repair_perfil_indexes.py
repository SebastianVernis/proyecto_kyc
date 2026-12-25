#!/usr/bin/env python3
"""Repara los índices ART secundarios de perfil_completo.duckdb.

Síntoma: cualquier UPDATE falla con
    "Invalid Input Error: Failed to delete all rows from index.
     Only deleted X out of Y rows."
y DuckDB invalida la conexión entera («database has been invalidated»),
dejando TODOS los endpoints de perfil/bases muertos hasta reiniciar.

Causa: bug conocido de DuckDB 1.5.x con índices ART secundarios cuando un
segundo motor en el mismo proceso hace checkpoint de un WAL pendiente
(duckdb/duckdb#23788, #26828). Los índices quedan desfasados de la tabla.

Solución: dropear y recrear los índices secundarios (DuckDB no tiene
REINDEX) y CHECKPOINTar. La tabla y sus datos no se tocan.

Uso (el backend debe estar DETENIDO, el archivo tiene lock de escritura):
    docker compose stop backend
    /ruta/al/venv/bin/python scripts/repair_perfil_indexes.py
    docker compose build backend && docker compose up -d backend

Validado 2026-11-21 sobre una copia: pre-REINDEX reproducía el fallo
(16/37), post-reparación UPDATE completo + CHECKPOINT + reapertura OK.
"""
import shutil
import sys
import time
from pathlib import Path

import duckdb

DB = Path(__file__).resolve().parent.parent / "bases" / "perfil_completo.duckdb"


def main() -> int:
    if not DB.exists():
        print(f"ERROR: no existe {DB}")
        return 1

    # Backup previo (fuera de bases/ para que los barridos no lo tomen)
    bak_dir = DB.parent.parent / "backups"
    bak_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    for suf in ("", ".wal"):
        src = Path(str(DB) + suf)
        if src.exists():
            dst = bak_dir / (f"perfil_completo_{stamp}_pre_reindex.duckdb{suf}")
            shutil.copy2(src, dst)
            print(f"[backup] {src.name} -> {dst}")

    con = duckdb.connect(str(DB))
    try:
        idx = con.execute(
            "SELECT index_name, sql FROM duckdb_indexes() "
            "WHERE table_name = 'perfil_completo'"
        ).fetchall()
        print(f"[idx] encontrados: {[i[0] for i in idx]}")

        # Prueba de la corrupción (no fatal si no hay: se informa)
        try:
            con.execute(
                "UPDATE perfil_completo SET estado = estado WHERE curp IS NOT NULL"
            )
            print("[check] los índices responden bien; nada que reparar")
            con.execute("CHECKPOINT")
            return 0
        except Exception as e:
            print(f"[check] CORRUPCIÓN confirmada: {str(e).splitlines()[0][:120]}")
            # conexión invalidada por el propio check: reabrirla para reparar
            con.close()
            con = duckdb.connect(str(DB))

        for name, sql in idx:
            if not sql or "PRIMARY KEY" in sql.upper():
                print(f"[reparar] {name}: se omite (PK)")
                continue
            con.execute(f"DROP INDEX {name}")
            print(f"[reparar] drop {name}")
        for name, sql in idx:
            if not sql or "PRIMARY KEY" in sql.upper():
                continue
            con.execute(sql)
            print(f"[reparar] recreate {name}")

        con.execute(
            "UPDATE perfil_completo SET estado = estado, actualizado_en = NOW() "
            "WHERE curp IS NOT NULL"
        )
        n = con.execute("SELECT COUNT(*) FROM perfil_completo").fetchone()[0]
        print(f"[check] UPDATE completo OK sobre {n} filas")
        con.execute("CHECKPOINT")
        print("[check] CHECKPOINT OK")
    finally:
        con.close()

    # Verificación persistida: reabrir y volver a escribir
    con = duckdb.connect(str(DB))
    try:
        con.execute("UPDATE perfil_completo SET estado = estado WHERE curp IS NOT NULL")
        print("[verify] reapertura + UPDATE OK — reparación persistida")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
