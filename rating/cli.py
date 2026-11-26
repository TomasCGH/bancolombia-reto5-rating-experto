"""CLI: calificar todas las empresas o consultar el historial de una.

    python -m rating.cli calificar --usuario tomas
    python -m rating.cli calificar --usuario tomas --version 1 --codigo CORPORATIVA
    python -m rating.cli ver --nit 900000001-1
"""
from __future__ import annotations

import argparse
import json

from rating.motor import MotorRating
from rating.registro import registro_por_defecto
from rating.repositorio import SqliteRepositorio, abrir_db


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Motor de rating")
    p.add_argument("--db", default="data/rating.db")
    sub = p.add_subparsers(dest="comando", required=True)

    c = sub.add_parser("calificar", help="califica todas las empresas")
    c.add_argument("--usuario", required=True)
    c.add_argument("--codigo", help="fuerza una metodología (por defecto se selecciona sola)")
    c.add_argument("--version", type=int, help="fuerza una versión (por defecto la más reciente)")

    v = sub.add_parser("ver", help="historial de calificaciones de una empresa")
    v.add_argument("--nit", required=True)

    args = p.parse_args(argv)
    repo = SqliteRepositorio(abrir_db(args.db))

    if args.comando == "calificar":
        motor = MotorRating(repo, registro_por_defecto())
        resumen = motor.calificar_todas(args.usuario, codigo=args.codigo, version=args.version)
        print(f"Calificadas: {resumen['calificadas']} | Omitidas: {len(resumen['omitidas'])}")
        return 0

    datos = repo.historial_por_nit(args.nit)
    if datos is None:
        print("NIT no encontrado")
        return 1
    print(json.dumps(datos, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
