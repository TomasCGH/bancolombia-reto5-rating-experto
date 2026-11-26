"""Razones financieras que consumen todas las metodologías."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from rating.modelos import EstadoFinanciero

TOPE_COBERTURA = 99.0  # si no hay gastos financieros, la cobertura se topa en este valor


@dataclass(frozen=True)
class Razones:
    liquidez: float              # activo corriente / pasivo corriente
    endeudamiento: float         # pasivo total / activo total
    roa: float                   # utilidad neta / activo total
    margen_neto: float           # utilidad neta / ventas
    margen_ebitda: float         # EBITDA / ventas
    cobertura_intereses: float   # EBITDA / gastos financieros
    crecimiento_ventas: Optional[float]  # None si no hay año anterior consecutivo


def _div(numerador: float, denominador: float) -> float:
    return 0.0 if denominador == 0 else numerador / denominador


def calcular_razones(
    actual: EstadoFinanciero, anterior: Optional[EstadoFinanciero] = None
) -> Razones:
    crecimiento = None
    if anterior is not None and anterior.ventas > 0:
        crecimiento = actual.ventas / anterior.ventas - 1

    if actual.gastos_financieros <= 0:
        cobertura = TOPE_COBERTURA
    else:
        cobertura = min(actual.ebitda / actual.gastos_financieros, TOPE_COBERTURA)

    return Razones(
        liquidez=_div(actual.activo_corriente, actual.pasivo_corriente),
        endeudamiento=_div(actual.pasivo_total, actual.activo_total),
        roa=_div(actual.utilidad_neta, actual.activo_total),
        margen_neto=_div(actual.utilidad_neta, actual.ventas),
        margen_ebitda=_div(actual.ebitda, actual.ventas),
        cobertura_intereses=cobertura,
        crecimiento_ventas=crecimiento,
    )
