"""Pruebas de la API HTTP: se levanta el servidor real en un puerto libre."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from etl.pipeline import ejecutar
from rating.motor import MotorRating
from rating.registro import registro_por_defecto
from rating.repositorio import ORDEN_RATING, SqliteRepositorio
from web.server import crear_servidor

ORIGEN = "http://localhost:4200"


@pytest.fixture
def api(tmp_path):
    db = str(tmp_path / "api.db")
    conn, _ = ejecutar(db, str(tmp_path), n=60, semilla=7, sucio=0.05)
    MotorRating(SqliteRepositorio(conn), registro_por_defecto()).calificar_todas("test")
    conn.close()

    servidor = crear_servidor(db, puerto=0)  # puerto 0: el sistema elige uno libre
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()
    servidor.server_close()


def pedir(url, cabeceras=None, metodo="GET"):
    req = urllib.request.Request(url, headers=cabeceras or {}, method=metodo)
    try:
        with urllib.request.urlopen(req) as r:
            cuerpo = r.read()
            return r.status, dict(r.headers), (json.loads(cuerpo) if cuerpo else None)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), json.loads(e.read() or b"null")


def test_resumen_trae_la_distribucion_completa(api):
    status, _, datos = pedir(api + "/api/resumen")
    assert status == 200
    assert [d["rating"] for d in datos["distribucion_rating"]] == ORDEN_RATING
    assert sum(d["empresas"] for d in datos["distribucion_rating"]) == datos["calificadas"]
    assert datos["total_empresas"] == 60
    assert 0 <= datos["score_promedio"] <= 100
    assert datos["por_sector"] and datos["por_metodologia"]


def test_calificaciones_filtra_y_pagina(api):
    _, _, todas = pedir(api + "/api/calificaciones?limite=5")
    assert len(todas["items"]) == 5
    assert todas["total"] >= 5
    scores = [i["score"] for i in todas["items"]]
    assert scores == sorted(scores, reverse=True)

    _, _, agro = pedir(api + "/api/calificaciones?sector=agro&limite=100")
    assert agro["items"] and all(i["sector"] == "AGRO" for i in agro["items"])

    _, _, peores = pedir(api + "/api/calificaciones?orden=peor&limite=3")
    assert [i["score"] for i in peores["items"]] == sorted(i["score"] for i in peores["items"])


def test_rating_invalido_devuelve_400(api):
    status, _, datos = pedir(api + "/api/calificaciones?rating=ZZZ")
    assert status == 400 and "error" in datos


def test_busqueda_incluye_el_rating_vigente(api):
    _, _, resultados = pedir(api + "/api/empresas?q=900000001")
    assert resultados and "rating" in resultados[0] and "score" in resultados[0]


def test_cors_permite_el_origen_de_angular(api):
    _, cab, _ = pedir(api + "/api/resumen", {"Origin": ORIGEN})
    assert cab["Access-Control-Allow-Origin"] == ORIGEN


def test_cors_no_autoriza_origenes_desconocidos(api):
    _, cab, _ = pedir(api + "/api/resumen", {"Origin": "http://sitio-malicioso.example"})
    assert "Access-Control-Allow-Origin" not in cab


def test_preflight_options(api):
    status, cab, _ = pedir(api + "/api/resumen", {"Origin": ORIGEN}, metodo="OPTIONS")
    assert status == 204
    assert cab["Access-Control-Allow-Origin"] == ORIGEN
    assert "GET" in cab["Access-Control-Allow-Methods"]


def test_nit_inexistente_y_ruta_inexistente(api):
    assert pedir(api + "/api/rating?nit=000")[0] == 404
    assert pedir(api + "/api/nada")[0] == 404
