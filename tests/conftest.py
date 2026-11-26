import itertools
from datetime import datetime, timedelta, timezone

import pytest

from etl.pipeline import ejecutar
from rating.motor import MotorRating
from rating.registro import registro_por_defecto
from rating.repositorio import SqliteRepositorio


@pytest.fixture
def datos(tmp_path):
    """BD en memoria con 60 empresas sintéticas ya cargadas (y algunas filas rechazadas)."""
    conn, resumen = ejecutar(":memory:", str(tmp_path), n=60, semilla=7, sucio=0.10)
    return conn, resumen


@pytest.fixture
def motor_y_repo(datos):
    conn, _ = datos
    repo = SqliteRepositorio(conn)
    base = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    segundos = itertools.count()  # reloj falso: cada llamada avanza un segundo
    reloj = lambda: (base + timedelta(seconds=next(segundos))).isoformat(timespec="seconds")
    return MotorRating(repo, registro_por_defecto(), ahora=reloj), repo
