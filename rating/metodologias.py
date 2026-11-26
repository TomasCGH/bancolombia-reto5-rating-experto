"""Metodologías de ejemplo. En el Banco son ~25; aquí simulamos 3 (y una segunda versión)."""
from __future__ import annotations

from rating.base import Metodologia, regla
from rating.ratios import Razones


class Corporativa(Metodologia):
    codigo = "CORPORATIVA"
    version = 1
    nombre = "Corporativa (empresas medianas y grandes)"
    descripcion = "Pondera liquidez, endeudamiento, rentabilidad, cobertura y crecimiento."

    def reglas(self, r: Razones) -> list:
        return [
            regla("liquidez", r.liquidez, malo=0.8, bueno=1.8, maximo=20),
            regla("endeudamiento", r.endeudamiento, malo=0.8, bueno=0.4, maximo=25),
            regla("roa", r.roa, malo=0.0, bueno=0.06, maximo=20),
            regla("cobertura_intereses", r.cobertura_intereses, malo=1.0, bueno=4.0, maximo=25),
            regla("crecimiento_ventas", r.crecimiento_ventas, malo=-0.10, bueno=0.10, maximo=10),
        ]


class CorporativaV2(Corporativa):
    """Segunda versión: pesa más la rentabilidad y es más exigente con el endeudamiento."""

    version = 2
    descripcion = "v2: mayor peso del ROA y umbral de endeudamiento más estricto."

    def reglas(self, r: Razones) -> list:
        return [
            regla("liquidez", r.liquidez, malo=0.8, bueno=1.8, maximo=15),
            regla("endeudamiento", r.endeudamiento, malo=0.75, bueno=0.35, maximo=25),
            regla("roa", r.roa, malo=0.0, bueno=0.06, maximo=30),
            regla("cobertura_intereses", r.cobertura_intereses, malo=1.0, bueno=4.0, maximo=20),
            regla("crecimiento_ventas", r.crecimiento_ventas, malo=-0.10, bueno=0.10, maximo=10),
        ]


class Pyme(Metodologia):
    codigo = "PYME"
    version = 1
    nombre = "Pyme"
    descripcion = "Reglas simples: liquidez, margen neto, crecimiento y endeudamiento."

    def reglas(self, r: Razones) -> list:
        return [
            regla("liquidez", r.liquidez, malo=0.7, bueno=1.5, maximo=30),
            regla("margen_neto", r.margen_neto, malo=0.0, bueno=0.06, maximo=30),
            regla("crecimiento_ventas", r.crecimiento_ventas, malo=-0.15, bueno=0.15, maximo=20),
            regla("endeudamiento", r.endeudamiento, malo=0.9, bueno=0.5, maximo=20),
        ]


class Construccion(Metodologia):
    codigo = "CONSTRUCCION"
    version = 1
    nombre = "Sector construcción"
    descripcion = "Sector intensivo en deuda: se enfatiza apalancamiento y margen EBITDA."

    def reglas(self, r: Razones) -> list:
        return [
            regla("endeudamiento", r.endeudamiento, malo=0.85, bueno=0.5, maximo=30),
            regla("margen_ebitda", r.margen_ebitda, malo=0.02, bueno=0.15, maximo=30),
            regla("liquidez", r.liquidez, malo=0.9, bueno=1.6, maximo=20),
            regla("cobertura_intereses", r.cobertura_intereses, malo=1.0, bueno=4.0, maximo=20),
        ]
