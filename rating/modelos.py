"""Entidades del dominio (sin dependencia de SQL ni de la web)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Empresa:
    id: int
    nit: str
    razon_social: str
    sector: str
    tamano: str
    ciudad: str


@dataclass(frozen=True)
class EstadoFinanciero:
    empresa_id: int
    anio: int
    activo_corriente: float
    pasivo_corriente: float
    activo_total: float
    pasivo_total: float
    patrimonio: float
    ventas: float
    utilidad_neta: float
    ebitda: float
    gastos_financieros: float


@dataclass(frozen=True)
class Calificacion:
    empresa_id: int
    metodologia_version_id: int
    anio_base: int
    score: float
    rating: str
    ejecutado_por: str
    ejecutado_en: str
    input_hash: str
    detalle: dict
