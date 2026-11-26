from pathlib import Path

import pytest

from etl.cargar import validar_estado
from etl.generar_datos import generar
from rating.repositorio import SqliteRepositorio

CONSULTAS = Path(__file__).resolve().parent.parent / "sql" / "consultas.sql"


def test_el_generador_es_determinista_con_la_misma_semilla():
    assert generar(20, semilla=1) == generar(20, semilla=1)
    assert generar(20, semilla=1) != generar(20, semilla=2)


def test_el_generador_produce_tres_anios_por_empresa():
    empresas, estados = generar(10, semilla=3)
    assert len(empresas) == 10
    assert len(estados) == 30


def test_la_carga_rechaza_filas_sucias(datos):
    conn, resumen = datos
    assert resumen.empresas == 60
    assert len(resumen.rechazados) > 0
    assert resumen.estados + len(resumen.rechazados) == 180
    assert conn.execute("SELECT COUNT(*) FROM estado_financiero").fetchone()[0] == resumen.estados


def test_validar_estado():
    ok = {c: "10" for c in (
        "activo_corriente", "pasivo_corriente", "activo_total", "pasivo_total",
        "patrimonio", "ventas", "utilidad_neta", "ebitda", "gastos_financieros")}
    ok["anio"] = "2025"
    assert validar_estado(ok) is None
    assert validar_estado({**ok, "activo_total": "0"}) is not None
    assert validar_estado({**ok, "ventas": "abc"}) is not None


def test_las_consultas_sql_de_analisis_corren_y_devuelven_filas(datos, motor_y_repo):
    conn, _ = datos
    motor, _ = motor_y_repo
    motor.calificar_todas("tomas", codigo="CORPORATIVA", version=1)   # 1.ª ejecución
    motor.calificar_todas("tomas", codigo="CORPORATIVA", version=2)   # 2.ª: genera historial
    bloques = [b for b in CONSULTAS.read_text(encoding="utf-8").split("-- name:")[1:]]
    assert len(bloques) == 5
    for bloque in bloques:
        nombre, _, sql = bloque.partition("\n")
        filas = conn.execute(sql).fetchall()
        assert filas, f"la consulta {nombre.strip()} no devolvió filas"


def test_historial_por_nit_para_la_web(datos, motor_y_repo):
    motor, repo = motor_y_repo
    motor.calificar_todas("tomas")
    empresa = next(e for e in repo.empresas() if repo.estados(e.id))
    datos_web = repo.historial_por_nit(empresa.nit)
    assert datos_web["empresa"]["nit"] == empresa.nit
    assert datos_web["historial"][0]["ejecutado_por"] == "tomas"
    assert "reglas" in datos_web["historial"][0]["detalle"]
    assert repo.historial_por_nit("000") is None


def test_busqueda_de_empresas_por_nit_o_nombre(datos):
    repo = SqliteRepositorio(datos[0])
    assert repo.buscar_empresas("900000001")
    assert repo.buscar_empresas("S.A.S.", limite=3).__len__() == 3
