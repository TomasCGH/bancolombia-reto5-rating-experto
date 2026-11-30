"""Contrato común de las metodologías (patrón Strategy)."""
from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from typing import Optional

from rating.ratios import Razones


@dataclass(frozen=True)
class Regla:
    nombre: str
    valor: Optional[float]
    puntos: float
    maximo: float


@dataclass(frozen=True)
class EspecificacionRegla:
    """Qué razón se evalúa y cómo se puntúa: `malo` da 0 puntos y `bueno` da `maximo`."""

    nombre: str  # nombre de la razón financiera (atributo de Razones)
    malo: float
    bueno: float
    maximo: float


@dataclass(frozen=True)
class Resultado:
    score: float  # 0 a 100
    rating: str
    reglas: tuple


# Escala única de rating para todas las metodologías: es lo que permite comparar entre ellas.
ESCALA_RATING = (
    (90, "AAA"),
    (80, "AA"),
    (70, "A"),
    (60, "BBB"),
    (50, "BB"),
    (40, "B"),
    (30, "CCC"),
)


def score_a_rating(score: float) -> str:
    for minimo, rating in ESCALA_RATING:
        if score >= minimo:
            return rating
    return "D"


def escala(valor: float, malo: float, bueno: float, maximo: float) -> float:
    """Interpola linealmente: `malo` da 0 puntos y `bueno` da `maximo`.

    Sirve en ambos sentidos: si `malo > bueno` (p. ej. endeudamiento), menos es mejor.
    """
    if bueno == malo:
        raise ValueError("`malo` y `bueno` no pueden ser iguales")
    t = (valor - malo) / (bueno - malo)
    return maximo * min(1.0, max(0.0, t))


def regla(nombre: str, valor: Optional[float], malo: float, bueno: float, maximo: float) -> Regla:
    """Construye una Regla. Un dato faltante (None) no suma puntos: criterio conservador."""
    puntos = 0.0 if valor is None else escala(valor, malo, bueno, maximo)
    return Regla(nombre=nombre, valor=valor, puntos=round(puntos, 4), maximo=maximo)


class Metodologia(ABC):
    codigo: str = ""
    version: int = 0
    nombre: str = ""
    descripcion: str = ""
    # Cada metodología se define declarando sus reglas; así también se pueden mostrar y comparar.
    especificacion: tuple = ()

    def reglas(self, r: Razones) -> list:
        """Devuelve la lista de Regla evaluadas para unas razones financieras."""
        if not self.especificacion:
            raise NotImplementedError("La metodología no declara su `especificacion`")
        return [
            regla(e.nombre, getattr(r, e.nombre), e.malo, e.bueno, e.maximo)
            for e in self.especificacion
        ]

    def calificar(self, r: Razones) -> Resultado:
        reglas = self.reglas(r)
        maximo = sum(x.maximo for x in reglas)
        score = round(100 * sum(x.puntos for x in reglas) / maximo, 2)
        return Resultado(score=score, rating=score_a_rating(score), reglas=tuple(reglas))
