import pytest

from rating.base import escala, score_a_rating
from rating.metodologias import Construccion, Corporativa, Pyme
from rating.modelos import Empresa, EstadoFinanciero
from rating.ratios import TOPE_COBERTURA, calcular_razones
from rating.registro import registro_por_defecto, seleccionar_codigo


def estado(**cambios):
    base = dict(
        empresa_id=1, anio=2025, activo_corriente=450.0, pasivo_corriente=300.0,
        activo_total=1000.0, pasivo_total=500.0, patrimonio=500.0, ventas=1200.0,
        utilidad_neta=100.0, ebitda=180.0, gastos_financieros=30.0,
    )
    base.update(cambios)
    return EstadoFinanciero(**base)


def test_razones_basicas():
    r = calcular_razones(estado(), estado(anio=2024, ventas=1000.0))
    assert r.liquidez == pytest.approx(1.5)
    assert r.endeudamiento == pytest.approx(0.5)
    assert r.roa == pytest.approx(0.10)
    assert r.margen_ebitda == pytest.approx(0.15)
    assert r.cobertura_intereses == pytest.approx(6.0)
    assert r.crecimiento_ventas == pytest.approx(0.20)


def test_sin_anio_anterior_no_hay_crecimiento():
    assert calcular_razones(estado()).crecimiento_ventas is None


def test_sin_gastos_financieros_la_cobertura_se_topa():
    assert calcular_razones(estado(gastos_financieros=0)).cobertura_intereses == TOPE_COBERTURA


def test_escala_en_ambos_sentidos_y_con_tope():
    assert escala(1.3, malo=0.8, bueno=1.8, maximo=20) == pytest.approx(10)
    assert escala(0.6, malo=0.8, bueno=0.4, maximo=25) == pytest.approx(12.5)  # menos es mejor
    assert escala(5.0, malo=0.8, bueno=1.8, maximo=20) == 20  # no pasa del máximo
    assert escala(-1.0, malo=0.8, bueno=1.8, maximo=20) == 0  # no baja de cero


@pytest.mark.parametrize(
    "score,rating", [(95, "AAA"), (90, "AAA"), (75, "A"), (60, "BBB"), (35, "CCC"), (5, "D")]
)
def test_score_a_rating(score, rating):
    assert score_a_rating(score) == rating


@pytest.mark.parametrize("metodologia", [Corporativa(), Pyme(), Construccion()])
def test_los_puntos_maximos_suman_100(metodologia):
    r = calcular_razones(estado(), estado(anio=2024))
    assert sum(x.maximo for x in metodologia.reglas(r)) == 100


def test_empresa_sana_califica_mejor_que_una_debil():
    sana = calcular_razones(
        estado(activo_corriente=600, utilidad_neta=130, ebitda=200, pasivo_total=350),
        estado(anio=2024, ventas=1000.0),
    )
    debil = calcular_razones(
        estado(activo_corriente=250, utilidad_neta=-30, ebitda=40, pasivo_total=850),
        estado(anio=2024, ventas=1500.0),
    )
    for m in (Corporativa(), Pyme(), Construccion()):
        assert m.calificar(sana).score > m.calificar(debil).score
    assert Corporativa().calificar(sana).rating in ("AAA", "AA", "A")
    assert Corporativa().calificar(debil).rating in ("CCC", "D")


def test_dato_faltante_no_suma_puntos():
    r = calcular_razones(estado())  # sin crecimiento
    regla_crecimiento = next(x for x in Corporativa().reglas(r) if x.nombre == "crecimiento_ventas")
    assert regla_crecimiento.puntos == 0


def test_seleccion_de_metodologia():
    def e(sector, tamano):
        return Empresa(1, "900", "X", sector, tamano, "Bogotá")

    assert seleccionar_codigo(e("CONSTRUCCION", "GRANDE")) == "CONSTRUCCION"
    assert seleccionar_codigo(e("COMERCIO", "GRANDE")) == "CORPORATIVA"
    assert seleccionar_codigo(e("AGRO", "MEDIANA")) == "CORPORATIVA"
    assert seleccionar_codigo(e("SERVICIOS", "PYME")) == "PYME"


def test_el_registro_devuelve_la_version_mas_reciente_por_defecto():
    registro = registro_por_defecto()
    assert registro.obtener("CORPORATIVA").version == 2
    assert registro.obtener("CORPORATIVA", 1).version == 1
    with pytest.raises(KeyError):
        registro.obtener("NO_EXISTE")
