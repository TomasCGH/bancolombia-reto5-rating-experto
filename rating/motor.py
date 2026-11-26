"""Motor único de calificación: aplica la metodología correcta y deja trazabilidad."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Callable, Optional, Protocol

from rating.base import Metodologia
from rating.modelos import Calificacion, Empresa, EstadoFinanciero
from rating.ratios import calcular_razones
from rating.registro import RegistroMetodologias, seleccionar_codigo


class SinEstadosFinancieros(Exception):
    """La empresa no tiene estados financieros válidos para calificar."""


class RepositorioRating(Protocol):
    """Puerto: lo que el motor necesita de la persistencia (arquitectura hexagonal)."""

    def empresas(self) -> list: ...
    def estados(self, empresa_id: int) -> list: ...
    def asegurar_version(self, m: Metodologia) -> int: ...
    def guardar(self, c: Calificacion) -> int: ...
    def confirmar(self) -> None: ...


def _ahora_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def huella_de_insumos(
    m: Metodologia, actual: EstadoFinanciero, anterior: Optional[EstadoFinanciero]
) -> str:
    """Hash estable de metodología + versión + datos usados: mismos insumos, misma huella."""
    payload = {
        "metodologia": m.codigo,
        "version": m.version,
        "actual": asdict(actual),
        "anterior": asdict(anterior) if anterior else None,
    }
    crudo = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


class MotorRating:
    def __init__(
        self,
        repo: RepositorioRating,
        registro: RegistroMetodologias,
        ahora: Callable[[], str] = _ahora_utc,
    ):
        self.repo = repo
        self.registro = registro
        self.ahora = ahora

    def calificar_empresa(
        self,
        empresa: Empresa,
        usuario: str,
        codigo: Optional[str] = None,
        version: Optional[int] = None,
        anio: Optional[int] = None,
    ) -> Calificacion:
        estados = self.repo.estados(empresa.id)
        if anio is not None:
            estados = [e for e in estados if e.anio <= anio]
        if not estados:
            raise SinEstadosFinancieros(empresa.nit)

        actual = estados[-1]
        previo = estados[-2] if len(estados) > 1 else None
        anterior = previo if previo is not None and previo.anio == actual.anio - 1 else None

        metodologia = self.registro.obtener(codigo or seleccionar_codigo(empresa), version)
        razones = calcular_razones(actual, anterior)
        resultado = metodologia.calificar(razones)

        calificacion = Calificacion(
            empresa_id=empresa.id,
            metodologia_version_id=self.repo.asegurar_version(metodologia),
            anio_base=actual.anio,
            score=resultado.score,
            rating=resultado.rating,
            ejecutado_por=usuario,
            ejecutado_en=self.ahora(),
            input_hash=huella_de_insumos(metodologia, actual, anterior),
            detalle={
                "metodologia": {"codigo": metodologia.codigo, "version": metodologia.version},
                "razones": asdict(razones),
                "reglas": [asdict(r) for r in resultado.reglas],
            },
        )
        self.repo.guardar(calificacion)
        return calificacion

    def calificar_todas(self, usuario: str, **kwargs) -> dict:
        """Califica todas las empresas. Devuelve un resumen: calificadas y omitidas."""
        calificadas, omitidas = 0, []
        for empresa in self.repo.empresas():
            try:
                self.calificar_empresa(empresa, usuario, **kwargs)
                calificadas += 1
            except SinEstadosFinancieros:
                omitidas.append(empresa.nit)
        self.repo.confirmar()
        return {"calificadas": calificadas, "omitidas": omitidas}
