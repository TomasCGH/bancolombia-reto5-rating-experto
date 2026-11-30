"""Metodologías de ejemplo. En el Banco son ~25; aquí simulamos 3 (y una segunda versión).

Cada una se define declarando sus reglas: (razón, umbral "malo", umbral "bueno", puntos máximos).
"""
from __future__ import annotations

from rating.base import EspecificacionRegla as R
from rating.base import Metodologia


class Corporativa(Metodologia):
    codigo = "CORPORATIVA"
    version = 1
    nombre = "Corporativa (empresas medianas y grandes)"
    descripcion = "Pondera liquidez, endeudamiento, rentabilidad, cobertura y crecimiento."
    especificacion = (
        R("liquidez", malo=0.8, bueno=1.8, maximo=20),
        R("endeudamiento", malo=0.8, bueno=0.4, maximo=25),
        R("roa", malo=0.0, bueno=0.06, maximo=20),
        R("cobertura_intereses", malo=1.0, bueno=4.0, maximo=25),
        R("crecimiento_ventas", malo=-0.10, bueno=0.10, maximo=10),
    )


class CorporativaV2(Corporativa):
    """Segunda versión: pesa más la rentabilidad y es más exigente con el endeudamiento."""

    version = 2
    descripcion = "v2: mayor peso del ROA y umbral de endeudamiento más estricto."
    especificacion = (
        R("liquidez", malo=0.8, bueno=1.8, maximo=15),
        R("endeudamiento", malo=0.75, bueno=0.35, maximo=25),
        R("roa", malo=0.0, bueno=0.06, maximo=30),
        R("cobertura_intereses", malo=1.0, bueno=4.0, maximo=20),
        R("crecimiento_ventas", malo=-0.10, bueno=0.10, maximo=10),
    )


class Pyme(Metodologia):
    codigo = "PYME"
    version = 1
    nombre = "Pyme"
    descripcion = "Reglas simples: liquidez, margen neto, crecimiento y endeudamiento."
    especificacion = (
        R("liquidez", malo=0.7, bueno=1.5, maximo=30),
        R("margen_neto", malo=0.0, bueno=0.06, maximo=30),
        R("crecimiento_ventas", malo=-0.15, bueno=0.15, maximo=20),
        R("endeudamiento", malo=0.9, bueno=0.5, maximo=20),
    )


class Construccion(Metodologia):
    codigo = "CONSTRUCCION"
    version = 1
    nombre = "Sector construcción"
    descripcion = "Sector intensivo en deuda: se enfatiza apalancamiento y margen EBITDA."
    especificacion = (
        R("endeudamiento", malo=0.85, bueno=0.5, maximo=30),
        R("margen_ebitda", malo=0.02, bueno=0.15, maximo=30),
        R("liquidez", malo=0.9, bueno=1.6, maximo=20),
        R("cobertura_intereses", malo=1.0, bueno=4.0, maximo=20),
    )
