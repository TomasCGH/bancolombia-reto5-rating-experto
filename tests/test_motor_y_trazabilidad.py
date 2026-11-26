import json
import sqlite3

import pytest

from rating.registro import seleccionar_codigo


def test_califica_a_todas_las_empresas_con_estados_validos(datos, motor_y_repo):
    conn, _ = datos
    motor, _ = motor_y_repo
    resumen = motor.calificar_todas("tomas")
    total = conn.execute("SELECT COUNT(*) FROM empresa").fetchone()[0]
    assert resumen["calificadas"] + len(resumen["omitidas"]) == total
    assert conn.execute("SELECT COUNT(*) FROM calificacion").fetchone()[0] == resumen["calificadas"]


def test_cada_calificacion_guarda_quien_cuando_y_que_metodologia(datos, motor_y_repo):
    conn, _ = datos
    motor, repo = motor_y_repo
    empresa = repo.empresas()[0]
    c = motor.calificar_empresa(empresa, usuario="tomas")
    motor.repo.confirmar()

    fila = conn.execute(
        """SELECT c.ejecutado_por, c.ejecutado_en, c.input_hash, m.codigo, mv.version, c.detalle_json
           FROM calificacion c
           JOIN metodologia_version mv ON mv.id = c.metodologia_version_id
           JOIN metodologia m ON m.id = mv.metodologia_id"""
    ).fetchone()
    assert fila["ejecutado_por"] == "tomas"
    assert fila["ejecutado_en"] == c.ejecutado_en
    assert len(fila["input_hash"]) == 64
    assert fila["codigo"] == seleccionar_codigo(empresa)
    assert json.loads(fila["detalle_json"])["metodologia"]["codigo"] == fila["codigo"]


def test_calificar_dos_veces_conserva_el_historial_y_misma_huella(datos, motor_y_repo):
    conn, _ = datos
    motor, repo = motor_y_repo
    empresa = next(e for e in repo.empresas() if repo.estados(e.id))
    a = motor.calificar_empresa(empresa, "tomas", codigo="CORPORATIVA", version=1)
    b = motor.calificar_empresa(empresa, "isa", codigo="CORPORATIVA", version=1)
    assert a.input_hash == b.input_hash  # mismos insumos y misma metodología -> misma huella
    assert conn.execute("SELECT COUNT(*) FROM calificacion").fetchone()[0] == 2


def test_cambiar_de_version_cambia_la_huella(motor_y_repo):
    motor, repo = motor_y_repo
    empresa = next(e for e in repo.empresas() if repo.estados(e.id))
    v1 = motor.calificar_empresa(empresa, "tomas", codigo="CORPORATIVA", version=1)
    v2 = motor.calificar_empresa(empresa, "tomas", codigo="CORPORATIVA", version=2)
    assert v1.input_hash != v2.input_hash
    assert v1.metodologia_version_id != v2.metodologia_version_id


def test_la_tabla_de_calificaciones_es_append_only(datos, motor_y_repo):
    conn, _ = datos
    motor, repo = motor_y_repo
    motor.calificar_todas("tomas")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE calificacion SET rating = 'AAA'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM calificacion")


def test_filtrar_por_anio_usa_el_estado_de_ese_anio(datos, motor_y_repo):
    motor, repo = motor_y_repo
    empresa = next(e for e in repo.empresas() if len(repo.estados(e.id)) == 3)
    c = motor.calificar_empresa(empresa, "tomas", anio=2024)
    assert c.anio_base == 2024
