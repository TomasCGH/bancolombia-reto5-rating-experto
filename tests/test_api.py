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
from web.server import compilar_origenes, crear_servidor, origen_permitido, parsear_argumentos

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


# --- metodologías, simulador y exportación --------------------------------------------------

BUENAS = "liquidez=2&endeudamiento=0.3&roa=0.08&margen_neto=0.08&margen_ebitda=0.2&cobertura_intereses=6&crecimiento_ventas=0.2"
MALAS = "liquidez=0.2&endeudamiento=0.99&roa=-0.1&margen_neto=-0.1&margen_ebitda=-0.1&cobertura_intereses=0.1&crecimiento_ventas=-0.5"


def pedir_crudo(url):
    with urllib.request.urlopen(url) as r:
        return r.status, dict(r.headers), r.read()


def test_metodologias_expone_reglas_umbrales_y_uso(api):
    status, _, datos = pedir(api + "/api/metodologias")
    assert status == 200
    assert {(m["codigo"], m["version"]) for m in datos} == {
        ("CORPORATIVA", 1), ("CORPORATIVA", 2), ("PYME", 1), ("CONSTRUCCION", 1),
    }
    for m in datos:
        assert sum(r["maximo"] for r in m["reglas"]) == 100  # los pesos de cada metodología suman 100
        assert all({"nombre", "malo", "bueno", "maximo"} <= set(r) for r in m["reglas"])
    # cada empresa calificada usa exactamente una metodología
    _, _, resumen = pedir(api + "/api/resumen")
    assert sum(m["empresas"] for m in datos) == resumen["calificadas"]


def test_simular_coincide_con_el_motor_y_no_guarda_nada(api):
    from rating.metodologias import Pyme
    from rating.ratios import Razones

    _, _, antes = pedir(api + "/api/resumen")
    status, _, buena = pedir(api + "/api/simular?codigo=PYME&" + BUENAS)
    assert status == 200
    esperado = Pyme().calificar(Razones(2, 0.3, 0.08, 0.08, 0.2, 6, 0.2))
    assert buena["score"] == esperado.score and buena["rating"] == esperado.rating == "AAA"
    assert buena["metodologia"] == {"codigo": "PYME", "version": 1}
    assert [r["nombre"] for r in buena["reglas"]] == [r.nombre for r in esperado.reglas]

    _, _, mala = pedir(api + "/api/simular?codigo=pyme&" + MALAS)
    assert mala["rating"] == "D" and mala["score"] < buena["score"]
    _, _, despues = pedir(api + "/api/resumen")
    assert despues == antes  # simular no escribe en la base


def test_simular_usa_la_version_pedida_o_la_vigente(api):
    _, _, v1 = pedir(api + "/api/simular?codigo=CORPORATIVA&version=1&" + BUENAS)
    _, _, vigente = pedir(api + "/api/simular?codigo=CORPORATIVA&" + BUENAS)
    assert v1["metodologia"]["version"] == 1
    assert vigente["metodologia"]["version"] == 2


def test_simular_crecimiento_es_opcional_y_sin_dato_no_suma(api):
    sin = BUENAS.replace("&crecimiento_ventas=0.2", "")
    _, _, r = pedir(api + "/api/simular?codigo=PYME&" + sin)
    regla = next(x for x in r["reglas"] if x["nombre"] == "crecimiento_ventas")
    assert regla["valor"] is None and regla["puntos"] == 0


@pytest.mark.parametrize("consulta, codigo", [
    ("codigo=PYME&liquidez=2", 400),                                   # faltan razones
    ("codigo=PYME&" + BUENAS.replace("liquidez=2", "liquidez=abc"), 400),
    ("codigo=PYME&" + BUENAS.replace("liquidez=2", "liquidez=nan"), 400),
    ("codigo=PYME&version=x&" + BUENAS, 400),
    ("codigo=NOEXISTE&" + BUENAS, 404),
    ("codigo=PYME&version=9&" + BUENAS, 404),
])
def test_simular_rechaza_entradas_invalidas(api, consulta, codigo):
    status, _, datos = pedir(api + "/api/simular?" + consulta)
    assert status == codigo and "error" in datos


def test_exportar_csv_trae_todas_las_filas_con_trazabilidad(api):
    import csv, io

    status, cab, cuerpo = pedir_crudo(api + "/api/exportar.csv")
    assert status == 200
    assert cab["Content-Type"].startswith("text/csv")
    assert 'attachment; filename="calificaciones.csv"' in cab["Content-Disposition"]
    assert cuerpo.startswith(b"\xef\xbb\xbf")  # BOM: Excel y Power BI leen bien las tildes
    filas = list(csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig"))))
    _, _, resumen = pedir(api + "/api/resumen")
    assert len(filas) == resumen["calificadas"]  # sin paginar
    assert set(filas[0]) >= {"nit", "score", "rating", "metodologia", "version", "ejecutado_por", "input_hash"}
    assert len(filas[0]["input_hash"]) == 64
    scores = [float(f["score"]) for f in filas]
    assert scores == sorted(scores, reverse=True)


def test_exportar_csv_respeta_los_filtros(api):
    import csv, io

    _, _, cuerpo = pedir_crudo(api + "/api/exportar.csv?sector=agro&rating=AAA&orden=peor")
    filas = list(csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig"))))
    assert all(f["sector"] == "AGRO" and f["rating"] == "AAA" for f in filas)
    _, _, ambos = pedir(api + "/api/calificaciones?sector=agro&rating=AAA&limite=100")
    assert len(filas) == ambos["total"]
    status, _, datos = pedir(api + "/api/exportar.csv?rating=XYZ")
    assert status == 400


def test_csv_neutraliza_formulas_en_celdas_de_texto():
    from web.server import COLUMNAS_CSV, _a_csv

    fila = {c: "x" for c in COLUMNAS_CSV}
    fila["razon_social"] = "=HYPERLINK(\"http://malo\")"
    texto = _a_csv([fila]).decode("utf-8-sig")
    assert "'=HYPERLINK" in texto


# --- configuración para desplegar: patrones de CORS y variables HOST / PORT ---------------------


def test_origenes_exactos_y_con_barra_final():
    ok = compilar_origenes("https://rating.vercel.app/, http://localhost:4200 ,")
    assert origen_permitido("https://rating.vercel.app", ok)
    assert origen_permitido("http://localhost:4200", ok)
    assert not origen_permitido("https://rating.vercel.app.evil.example", ok)
    assert not origen_permitido("http://rating.vercel.app", ok)  # otro esquema = otro origen


def test_patron_con_asterisco_vale_por_una_sola_etiqueta_de_dominio():
    ok = compilar_origenes("https://rating-*.vercel.app")
    assert origen_permitido("https://rating-git-feature-x-tomas.vercel.app", ok)
    assert origen_permitido("https://RATING-abc123.vercel.app", ok)  # el dominio no distingue mayúsculas
    assert not origen_permitido("https://rating-x.vercel.app.evil.example", ok)
    assert not origen_permitido("https://rating-x.evil.example", ok)
    assert not origen_permitido("https://rating-a.b.vercel.app", ok)  # el * no cruza puntos
    assert not origen_permitido("https://otro.vercel.app", ok)
    assert not origen_permitido("http://rating-x.vercel.app", ok)


def test_un_asterisco_suelto_nunca_abre_la_api_a_todo_el_mundo():
    assert compilar_origenes("*") == []
    assert compilar_origenes("*.vercel.app") == []  # sin http(s):// se ignora
    assert not origen_permitido("https://cualquiera.example", compilar_origenes("*"))


def test_cors_con_patron_se_aplica_en_el_servidor(tmp_path, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://rating-*.vercel.app")
    db = str(tmp_path / "c.db")
    conn, _ = ejecutar(db, str(tmp_path), n=10, semilla=1, sucio=0.0)
    conn.close()
    servidor = crear_servidor(db, puerto=0)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    base = f"http://127.0.0.1:{servidor.server_address[1]}"
    try:
        _, cab, _ = pedir(base + "/api/resumen", {"Origin": "https://rating-abc.vercel.app"})
        assert cab["Access-Control-Allow-Origin"] == "https://rating-abc.vercel.app"
        _, cab, _ = pedir(base + "/api/resumen", {"Origin": ORIGEN})  # el de por defecto ya no aplica
        assert "Access-Control-Allow-Origin" not in cab
    finally:
        servidor.shutdown()
        servidor.server_close()


def test_host_y_port_salen_del_entorno_y_los_argumentos_los_vencen():
    por_defecto = parsear_argumentos([], entorno={})
    assert (por_defecto.host, por_defecto.port, por_defecto.db) == ("127.0.0.1", 8000, "data/rating.db")

    nube = parsear_argumentos([], entorno={"HOST": "0.0.0.0", "PORT": "10000"})
    assert (nube.host, nube.port) == ("0.0.0.0", 10000)

    manual = parsear_argumentos(["--port", "9000", "--host", "127.0.0.1"], entorno={"HOST": "0.0.0.0", "PORT": "10000"})
    assert (manual.host, manual.port) == ("127.0.0.1", 9000)


def test_port_invalido_en_el_entorno_vuelve_al_valor_por_defecto():
    assert parsear_argumentos([], entorno={"PORT": "abc"}).port == 8000
    assert parsear_argumentos([], entorno={"PORT": "0"}).port == 8000  # fuera de rango
    assert parsear_argumentos([], entorno={"PORT": "70000"}).port == 8000
    assert parsear_argumentos([], entorno={"PORT": ""}).port == 8000
