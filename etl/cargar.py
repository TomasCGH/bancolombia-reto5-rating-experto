"""Carga de los CSV a SQL con validación: lo inválido se rechaza y se reporta."""
from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

CAMPOS_NUMERICOS = [
    "activo_corriente", "pasivo_corriente", "activo_total", "pasivo_total",
    "patrimonio", "ventas", "utilidad_neta", "ebitda", "gastos_financieros",
]


@dataclass
class ResumenCarga:
    empresas: int = 0
    estados: int = 0
    rechazados: list = field(default_factory=list)  # (nit, anio, motivo)


def validar_estado(fila: dict):
    """Devuelve None si la fila es válida, o el motivo del rechazo."""
    try:
        valores = {c: float(fila[c]) for c in CAMPOS_NUMERICOS}
        int(fila["anio"])
    except (KeyError, ValueError):
        return "valor faltante o no numérico"
    if valores["activo_total"] <= 0:
        return "activo_total debe ser positivo"
    if valores["pasivo_corriente"] <= 0:
        return "pasivo_corriente debe ser positivo"
    if valores["ventas"] < 0:
        return "ventas negativas"
    return None


def cargar_csv(conn: sqlite3.Connection, directorio: str) -> ResumenCarga:
    d = Path(directorio)
    resumen = ResumenCarga()

    with open(d / "empresas.csv", newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            cur = conn.execute(
                """INSERT OR IGNORE INTO empresa (nit, razon_social, sector, tamano, ciudad)
                   VALUES (:nit, :razon_social, :sector, :tamano, :ciudad)""",
                fila,
            )
            resumen.empresas += cur.rowcount

    ids = {r["nit"]: r["id"] for r in conn.execute("SELECT id, nit FROM empresa")}

    with open(d / "estados_financieros.csv", newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            motivo = validar_estado(fila)
            if motivo is None and fila["nit"] not in ids:
                motivo = "empresa inexistente"
            if motivo is not None:
                resumen.rechazados.append((fila.get("nit"), fila.get("anio"), motivo))
                continue
            cur = conn.execute(
                f"""INSERT OR IGNORE INTO estado_financiero
                    (empresa_id, anio, {', '.join(CAMPOS_NUMERICOS)})
                    VALUES (?, ?, {', '.join('?' for _ in CAMPOS_NUMERICOS)})""",
                [ids[fila["nit"]], int(fila["anio"])] + [float(fila[c]) for c in CAMPOS_NUMERICOS],
            )
            resumen.estados += cur.rowcount

    conn.commit()
    return resumen
