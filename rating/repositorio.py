"""Adaptador SQLite del puerto `RepositorioRating` (ver motor.py)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from rating.base import ESCALA_RATING, Metodologia
from rating.modelos import Calificacion, Empresa, EstadoFinanciero

ORDEN_RATING = [r for _, r in ESCALA_RATING] + ["D"]  # AAA ... CCC, D

SCHEMA = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


def abrir_db(ruta: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(ruta)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    return conn


class SqliteRepositorio:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # --- lectura -----------------------------------------------------------------
    def empresas(self) -> list:
        filas = self.conn.execute("SELECT * FROM empresa ORDER BY id").fetchall()
        return [Empresa(**dict(f)) for f in filas]

    def empresa_por_nit(self, nit: str) -> Optional[Empresa]:
        fila = self.conn.execute("SELECT * FROM empresa WHERE nit = ?", (nit,)).fetchone()
        return Empresa(**dict(fila)) if fila else None

    def estados(self, empresa_id: int) -> list:
        filas = self.conn.execute(
            """SELECT empresa_id, anio, activo_corriente, pasivo_corriente, activo_total,
                      pasivo_total, patrimonio, ventas, utilidad_neta, ebitda, gastos_financieros
               FROM estado_financiero WHERE empresa_id = ? ORDER BY anio""",
            (empresa_id,),
        ).fetchall()
        return [EstadoFinanciero(**dict(f)) for f in filas]

    def buscar_empresas(self, texto: str, limite: int = 10) -> list:
        patron = f"%{texto.strip()}%"
        filas = self.conn.execute(
            """SELECT e.nit, e.razon_social, e.sector, e.tamano, u.score, u.rating
               FROM empresa e
               LEFT JOIN v_ultima_calificacion u ON u.empresa_id = e.id
               WHERE e.nit LIKE ? OR e.razon_social LIKE ?
               ORDER BY e.razon_social LIMIT ?""",
            (patron, patron, limite),
        ).fetchall()
        return [dict(f) for f in filas]

    def listar_calificaciones(
        self,
        sector: Optional[str] = None,
        rating: Optional[str] = None,
        limite: int = 20,
        desplazamiento: int = 0,
        ascendente: bool = False,
    ) -> dict:
        """Última calificación de cada empresa, con filtros opcionales y paginación."""
        condiciones, params = [], []
        if sector:
            condiciones.append("e.sector = ?")
            params.append(sector)
        if rating:
            condiciones.append("u.rating = ?")
            params.append(rating)
        donde = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
        sentido = "ASC" if ascendente else "DESC"  # valor fijo, nunca viene del usuario

        total = self.conn.execute(
            f"""SELECT COUNT(*) FROM v_ultima_calificacion u
                JOIN empresa e ON e.id = u.empresa_id {donde}""",
            params,
        ).fetchone()[0]
        filas = self.conn.execute(
            f"""SELECT e.nit, e.razon_social, e.sector, e.tamano, e.ciudad,
                       u.score, u.rating, u.ejecutado_en
                FROM v_ultima_calificacion u
                JOIN empresa e ON e.id = u.empresa_id {donde}
                ORDER BY u.score {sentido}, e.razon_social
                LIMIT ? OFFSET ?""",
            params + [limite, desplazamiento],
        ).fetchall()
        return {"total": total, "items": [dict(f) for f in filas]}

    def exportar_calificaciones(
        self,
        sector: Optional[str] = None,
        rating: Optional[str] = None,
        ascendente: bool = False,
    ) -> list:
        """Última calificación de cada empresa, sin paginar y con trazabilidad: para exportar."""
        condiciones, params = [], []
        if sector:
            condiciones.append("e.sector = ?")
            params.append(sector)
        if rating:
            condiciones.append("u.rating = ?")
            params.append(rating)
        donde = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
        sentido = "ASC" if ascendente else "DESC"  # valor fijo, nunca viene del usuario
        filas = self.conn.execute(
            f"""SELECT e.nit, e.razon_social, e.sector, e.tamano, e.ciudad,
                       u.anio_base, m.codigo AS metodologia, mv.version AS version,
                       u.score, u.rating, u.ejecutado_por, u.ejecutado_en, u.input_hash
                FROM v_ultima_calificacion u
                JOIN empresa e ON e.id = u.empresa_id
                JOIN metodologia_version mv ON mv.id = u.metodologia_version_id
                JOIN metodologia m ON m.id = mv.metodologia_id {donde}
                ORDER BY u.score {sentido}, e.razon_social""",
            params,
        ).fetchall()
        return [dict(f) for f in filas]

    def resumen(self) -> dict:
        """Cifras para el panorama: totales, distribución por rating, sector y metodología."""
        total_empresas = self.conn.execute("SELECT COUNT(*) FROM empresa").fetchone()[0]
        g = self.conn.execute(
            """SELECT COUNT(*) AS calificadas, ROUND(AVG(score), 1) AS score_promedio,
                      MAX(ejecutado_en) AS ultima_ejecucion
               FROM v_ultima_calificacion"""
        ).fetchone()
        por_rating = {
            f["rating"]: f["n"]
            for f in self.conn.execute(
                "SELECT rating, COUNT(*) AS n FROM v_ultima_calificacion GROUP BY rating"
            )
        }
        por_sector = self.conn.execute(
            """SELECT e.sector, COUNT(*) AS empresas, ROUND(AVG(u.score), 1) AS score_promedio
               FROM v_ultima_calificacion u JOIN empresa e ON e.id = u.empresa_id
               GROUP BY e.sector ORDER BY score_promedio DESC"""
        ).fetchall()
        por_metodologia = self.conn.execute(
            """SELECT m.codigo AS metodologia, mv.version AS version, COUNT(*) AS empresas
               FROM v_ultima_calificacion u
               JOIN metodologia_version mv ON mv.id = u.metodologia_version_id
               JOIN metodologia m ON m.id = mv.metodologia_id
               GROUP BY m.codigo, mv.version ORDER BY empresas DESC"""
        ).fetchall()
        return {
            "total_empresas": total_empresas,
            "calificadas": g["calificadas"],
            "score_promedio": g["score_promedio"],
            "ultima_ejecucion": g["ultima_ejecucion"],
            "distribucion_rating": [
                {"rating": r, "empresas": por_rating.get(r, 0)} for r in ORDEN_RATING
            ],
            "por_sector": [dict(f) for f in por_sector],
            "por_metodologia": [dict(f) for f in por_metodologia],
        }

    def historial_por_nit(self, nit: str) -> Optional[dict]:
        empresa = self.empresa_por_nit(nit)
        if empresa is None:
            return None
        filas = self.conn.execute(
            """SELECT c.id, m.codigo AS metodologia, mv.version AS version, c.anio_base,
                      c.score, c.rating, c.ejecutado_por, c.ejecutado_en, c.input_hash,
                      c.detalle_json
               FROM calificacion c
               JOIN metodologia_version mv ON mv.id = c.metodologia_version_id
               JOIN metodologia m ON m.id = mv.metodologia_id
               WHERE c.empresa_id = ?
               ORDER BY c.ejecutado_en DESC, c.id DESC""",
            (empresa.id,),
        ).fetchall()
        historial = []
        for f in filas:
            d = dict(f)
            d["detalle"] = json.loads(d.pop("detalle_json"))
            historial.append(d)
        return {
            "empresa": {
                "nit": empresa.nit,
                "razon_social": empresa.razon_social,
                "sector": empresa.sector,
                "tamano": empresa.tamano,
                "ciudad": empresa.ciudad,
            },
            "historial": historial,
        }

    # --- escritura ---------------------------------------------------------------
    def asegurar_version(self, m: Metodologia) -> int:
        """Crea (si no existe) la metodología y su versión; devuelve el id de la versión."""
        self.conn.execute(
            "INSERT OR IGNORE INTO metodologia (codigo, nombre) VALUES (?, ?)",
            (m.codigo, m.nombre),
        )
        metodologia_id = self.conn.execute(
            "SELECT id FROM metodologia WHERE codigo = ?", (m.codigo,)
        ).fetchone()["id"]
        self.conn.execute(
            """INSERT OR IGNORE INTO metodologia_version (metodologia_id, version, descripcion)
               VALUES (?, ?, ?)""",
            (metodologia_id, m.version, m.descripcion),
        )
        return self.conn.execute(
            "SELECT id FROM metodologia_version WHERE metodologia_id = ? AND version = ?",
            (metodologia_id, m.version),
        ).fetchone()["id"]

    def guardar(self, c: Calificacion) -> int:
        cur = self.conn.execute(
            """INSERT INTO calificacion
               (empresa_id, metodologia_version_id, anio_base, score, rating,
                ejecutado_por, ejecutado_en, input_hash, detalle_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                c.empresa_id,
                c.metodologia_version_id,
                c.anio_base,
                c.score,
                c.rating,
                c.ejecutado_por,
                c.ejecutado_en,
                c.input_hash,
                json.dumps(c.detalle, ensure_ascii=False, sort_keys=True),
            ),
        )
        return cur.lastrowid

    def confirmar(self) -> None:
        self.conn.commit()
