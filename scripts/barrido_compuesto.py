#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""barrido_compuesto.py — exige la coocurrencia de TODOS los tokens en la MISMA fila.

Complemento de `barrido_universal.py`, que para nombres arma un solo `or` y por eso no
sirve con apellidos comunes. Este exige que todos los tokens aparezcan, como palabra
completa, en la MISMA fila del nombre concatenado. Normaliza acentos (GÓMEZ = GOMEZ) y
reconoce las columnas en mayúsculas de covid_clinico (NOMBRE/APEPATER/APEMATER).

Uso:
    python barrido_compuesto.py ARMANDO GOMEZ SANCHEZ --json hits.json
    python barrido_compuesto.py --afinar hits.json --extra JORGE --json afinado.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
BASES = RAIZ / "bases"
INVENTARIO = RAIZ / "scripts" / "inventario_bases.json"

RE_NOMBRE = re.compile(
    r"^(nombre|nombres|paterno|materno|pat|may|apellido|apellidos|"
    r"nom_prop|nom_prop_fix|nombre1|nombre2|nom|titular|"
    r"apepater|apemater)$", re.I)
NO_NOMBRE = re.compile(
    r"(razon|empresa|patron|comercial|vialidad|calle|colonia|"
    r"ciudad|estado|municipio|afore|banco|contacto)", re.I)

ACC = "translate(upper({}), 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNaeiouun')"


def norm(expr: str) -> str:
    return ACC.format(expr)


def cols_nombre(cols):
    return [c for c in cols if RE_NOMBRE.match(c) and not NO_NOMBRE.search(c)]


def predicado(expr, tokens):
    e = norm(expr)
    return " and ".join(
        f"regexp_matches({e}, '(^|[^A-Z]){re.escape(t.upper())}([^A-Z]|$)')"
        for t in tokens)


def inventariar():
    inv = {}
    for path in sorted(BASES.glob("*.duckdb")):
        try:
            con = duckdb.connect(str(path), read_only=True)
        except Exception as e:
            print(f"[skip] {path.name}: {str(e)[:70]}", flush=True)
            continue
        tablas = []
        try:
            for esq, tn in con.execute(
                    "select schema_name, table_name from duckdb_tables()").fetchall():
                cols = [r[0] for r in con.execute(f'describe "{esq}"."{tn}"').fetchall()]
                tablas.append({"esquema": esq, "tabla": tn, "columnas": cols})
        except Exception as e:
            print(f"[err] {path.name}: {str(e)[:70]}", flush=True)
        inv[path.name] = {"tablas": tablas}
        con.close()
    return inv


def consultar(archivo, esq, tabla, cols, tokens):
    con = duckdb.connect(str(BASES / archivo), read_only=True)
    expr = "concat_ws(' ', " + ", ".join(f'"{c}"' for c in cols) + ")"
    cond = predicado(expr, tokens)
    n = con.execute(f'select count(*) from "{esq}"."{tabla}" where {cond}').fetchone()[0]
    filas = []
    if n:
        sel = ", ".join(f'"{c}"' for c in cols)
        filas = [[str(x) for x in row] for row in con.execute(
            f'select {sel} from "{esq}"."{tabla}" where {cond} limit 50').fetchall()]
    con.close()
    return n, filas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tokens", nargs="*")
    ap.add_argument("--afinar", help="JSON del barrido previo que se va a estrechar")
    ap.add_argument("--extra", help="token adicional exigido en el modo --afinar")
    ap.add_argument("--solo", help="substrings de bases a incluir, separados por coma")
    ap.add_argument("--excluir", help="substrings de bases a saltar, separados por coma")
    ap.add_argument("--json", dest="salida", default="barrido_compuesto.json")
    args = ap.parse_args()

    if args.afinar:
        prev = json.load(open(args.afinar))
        tokens = list(prev["tokens"]) + ([args.extra] if args.extra else [])
        objetivos = [(r["archivo"], r["esquema"], r["tabla"], r["columnas"])
                     for r in prev["resultados"]]
    else:
        tokens = args.tokens
        if not tokens:
            ap.error("faltan los tokens (o usa --afinar con --extra)")
        inv = json.load(open(INVENTARIO)) if INVENTARIO.exists() else inventariar()
        objetivos = []
        for archivo, meta in inv.items():
            if args.solo and not any(s in archivo for s in args.solo.split(",")):
                continue
            if args.excluir and any(s in archivo for s in args.excluir.split(",")):
                continue
            for t in meta.get("tablas") or []:
                cn = cols_nombre(t.get("columnas") or [])
                if cn:
                    objetivos.append((archivo, t.get("esquema", "main"), t["tabla"], cn))

    print(f"tokens={tokens} | tablas a consultar={len(objetivos)}", flush=True)
    resultados = []
    vistos = set()
    for archivo, esq, tabla, cols in objetivos:
        if (archivo, esq, tabla) in vistos:
            continue
        vistos.add((archivo, esq, tabla))
        t0 = time.time()
        try:
            n, filas = consultar(archivo, esq, tabla, cols, tokens)
        except Exception as e:
            print(f"[err] {archivo}::{tabla}: {str(e)[:90]}", flush=True)
            continue
        seg = round(time.time() - t0, 1)
        if n:
            print(f"*** {archivo} :: {esq}.{tabla} -> {n} fila(s) ({seg}s)", flush=True)
            for f in filas[:6]:
                print("     " + " | ".join(v for v in f if v), flush=True)
            resultados.append({"archivo": archivo, "tabla": tabla, "esquema": esq,
                               "n": n, "columnas": cols, "muestras": filas})
        else:
            print(f"    {archivo} :: {esq}.{tabla} -> 0 ({seg}s)", flush=True)

    json.dump({"tokens": tokens, "resultados": resultados},
              open(args.salida, "w"), ensure_ascii=False, indent=1)
    print(f"\n{len(resultados)} tabla(s) con aciertos -> {args.salida}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
