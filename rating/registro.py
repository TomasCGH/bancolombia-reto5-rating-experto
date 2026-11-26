"""Registro de metodologías disponibles y selección de la que aplica a cada empresa."""
from __future__ import annotations

from typing import Iterable, Optional

from rating.base import Metodologia
from rating.metodologias import Construccion, Corporativa, CorporativaV2, Pyme
from rating.modelos import Empresa


class RegistroMetodologias:
    def __init__(self, metodologias: Iterable[Metodologia] = ()):
        self._items = {}  # (codigo, version) -> metodologia
        for m in metodologias:
            self.registrar(m)

    def registrar(self, m: Metodologia) -> None:
        clave = (m.codigo, m.version)
        if clave in self._items:
            raise ValueError(f"Metodología duplicada: {clave}")
        self._items[clave] = m

    def obtener(self, codigo: str, version: Optional[int] = None) -> Metodologia:
        """Sin `version`, devuelve la más reciente (la vigente)."""
        versiones = [v for (c, v) in self._items if c == codigo]
        if not versiones:
            raise KeyError(f"Metodología desconocida: {codigo}")
        return self._items[(codigo, version if version is not None else max(versiones))]

    def todas(self) -> list:
        return [self._items[k] for k in sorted(self._items)]


def registro_por_defecto(incluir_v2: bool = True) -> RegistroMetodologias:
    items = [Corporativa(), Pyme(), Construccion()]
    if incluir_v2:
        items.append(CorporativaV2())
    return RegistroMetodologias(items)


def seleccionar_codigo(empresa: Empresa) -> str:
    """Regla única de enrutamiento: reemplaza la decisión manual entre 25 metodologías."""
    if empresa.sector == "CONSTRUCCION":
        return "CONSTRUCCION"
    if empresa.tamano in ("MEDIANA", "GRANDE"):
        return "CORPORATIVA"
    return "PYME"
