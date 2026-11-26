"""Pipeline completo: generar datos sintéticos -> crear BD -> cargar -> sembrar metodologías.

    python -m etl.pipeline --n 200 --seed 42
"""
from __future__ import annotations

import argparse
from pathlib import Path

from etl.cargar import cargar_csv
from etl.generar_datos import escribir_csv, generar
from rating.registro import registro_por_defecto
from rating.repositorio import SqliteRepositorio, abrir_db


def ejecutar(db: str, data_dir: str, n: int, semilla: int, sucio: float = 0.02):
    empresas, estados = generar(n_empresas=n, semilla=semilla, sucio=sucio)
    escribir_csv(data_dir, empresas, estados)

    if db != ":memory:":
        Path(db).unlink(missing_ok=True)  # reconstrucción limpia
    conn = abrir_db(db)

    resumen = cargar_csv(conn, data_dir)

    repo = SqliteRepositorio(conn)
    for metodologia in registro_por_defecto().todas():
        repo.asegurar_version(metodologia)
    repo.confirmar()
    return conn, resumen


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Pipeline ETL del mini-proyecto")
    p.add_argument("--db", default="data/rating.db")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    _, r = ejecutar(args.db, args.data_dir, args.n, args.seed)
    print(f"Empresas: {r.empresas} | Estados cargados: {r.estados} | Rechazados: {len(r.rechazados)}")
    for nit, anio, motivo in r.rechazados[:5]:
        print(f"  rechazado {nit} {anio}: {motivo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
