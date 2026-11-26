"""Generador de datos SINTÉTICOS de empresas y estados financieros (nunca datos reales).

Cada empresa tiene una "salud" oculta entre 0 y 1 que mueve todas sus razones; así los
ratings resultantes tienen sentido. Una fracción pequeña de filas sale con datos sucios
(activo_total en 0) para que la etapa de carga tenga algo que validar.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

SECTORES = ["COMERCIO", "MANUFACTURA", "SERVICIOS", "CONSTRUCCION", "AGRO"]
CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga", "Manizales"]
TAMANOS = ["PYME"] * 55 + ["MEDIANA"] * 30 + ["GRANDE"] * 15
VENTAS_BASE = {"PYME": 2e9, "MEDIANA": 25e9, "GRANDE": 250e9}  # pesos
PREFIJOS = ["Andina", "Cafetera", "Delta", "Orinoco", "Pacífico", "Sabana", "Tayrona", "Zenit"]
SUFIJOS = ["Alimentos", "Construcciones", "Logística", "Servicios", "Textiles", "Agro", "Comercial"]

CAMPOS_EMPRESA = ["nit", "razon_social", "sector", "tamano", "ciudad"]
CAMPOS_ESTADO = [
    "nit", "anio", "activo_corriente", "pasivo_corriente", "activo_total", "pasivo_total",
    "patrimonio", "ventas", "utilidad_neta", "ebitda", "gastos_financieros",
]


def generar(n_empresas: int = 200, semilla: int = 42, anios=(2023, 2024, 2025), sucio: float = 0.02):
    rng = random.Random(semilla)
    empresas, estados = [], []

    for i in range(1, n_empresas + 1):
        nit = f"900{i:06d}-{i % 10}"
        tamano = rng.choice(TAMANOS)
        empresas.append(
            {
                "nit": nit,
                "razon_social": f"{rng.choice(PREFIJOS)} {rng.choice(SUFIJOS)} {i} S.A.S.",
                "sector": rng.choice(SECTORES),
                "tamano": tamano,
                "ciudad": rng.choice(CIUDADES),
            }
        )

        salud = rng.betavariate(3, 2)
        ventas = VENTAS_BASE[tamano] * rng.lognormvariate(0, 0.4)
        rotacion = rng.uniform(0.8, 1.4)

        for k, anio in enumerate(anios):
            if k > 0:
                ventas *= 1 + (-0.10 + 0.25 * salud + rng.gauss(0, 0.04))
            liquidez = max(0.3, 0.7 + 1.3 * salud + rng.gauss(0, 0.1))
            endeudamiento = min(0.95, max(0.10, 0.85 - 0.5 * salud + rng.gauss(0, 0.03)))
            margen_neto = -0.06 + 0.18 * salud + rng.gauss(0, 0.01)

            activo_total = ventas / rotacion
            pasivo_total = endeudamiento * activo_total
            activo_corriente = 0.45 * activo_total

            fila = {
                "nit": nit,
                "anio": anio,
                "activo_corriente": activo_corriente,
                "pasivo_corriente": activo_corriente / liquidez,
                "activo_total": activo_total,
                "pasivo_total": pasivo_total,
                "patrimonio": activo_total - pasivo_total,
                "ventas": ventas,
                "utilidad_neta": margen_neto * ventas,
                "ebitda": ventas * (margen_neto + 0.06 + rng.gauss(0, 0.01)),
                "gastos_financieros": pasivo_total * 0.07 * rng.uniform(0.8, 1.2),
            }
            fila = {c: (round(v, 2) if isinstance(v, float) else v) for c, v in fila.items()}
            if rng.random() < sucio:
                fila["activo_total"] = 0  # dato corrupto: debe ser rechazado en la carga
            estados.append(fila)

    return empresas, estados


def escribir_csv(directorio: str, empresas: list, estados: list) -> None:
    d = Path(directorio)
    d.mkdir(parents=True, exist_ok=True)
    for nombre, campos, filas in (
        ("empresas.csv", CAMPOS_EMPRESA, empresas),
        ("estados_financieros.csv", CAMPOS_ESTADO, estados),
    ):
        with open(d / nombre, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=campos)
            w.writeheader()
            w.writerows(filas)
