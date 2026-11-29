# Rating Experto — mini-proyecto (Talento B, Reto 5)

Simula "unificar metodologías de calificación": 3 metodologías distintas (más una segunda versión de una de ellas) aplicadas por **un único motor** sobre datos **sintéticos** de empresas, con resultados guardados en SQL **con trazabilidad** (qué metodología y versión, quién, cuándo, con qué insumos) y una pequeña web para consultar el rating.

> Todos los datos son sintéticos y se generan con una semilla fija. No hay datos reales.

## Documentación

- [`docs/01-el-problema-y-la-solucion.md`](docs/01-el-problema-y-la-solucion.md): qué es el reto, qué busca y cómo lo simula este proyecto.

## Requisitos

Python 3.9 o superior. El núcleo usa solo la librería estándar (SQLite incluido). Solo las pruebas necesitan `pytest`:

```bash
pip3 install pytest
```

## Cómo correrlo

```bash
python3 -m etl.pipeline --n 200 --seed 42        # genera CSV, crea la BD y carga (valida y rechaza filas sucias)
python3 -m rating.cli calificar --usuario tomas  # el motor elige la metodología de cada empresa
python3 -m rating.cli ver --nit 900000001-1      # historial de calificaciones de una empresa
python3 -m web.server --port 8000                # http://localhost:8000
python3 -m pytest -q                             # pruebas
```

Para ver cómo cambia el rating entre versiones, corre `calificar` con `--codigo CORPORATIVA --version 1` y luego otra vez sin flags (usa la v2), y revisa la consulta `cambios_de_rating` en `sql/consultas.sql`.

## Estructura

```
data/      CSV y BD generados (ignorados por git)
etl/       generar_datos.py (sintéticos), cargar.py (validación + carga), pipeline.py
rating/    base.py (Strategy), metodologias.py, registro.py (selección), motor.py, repositorio.py, cli.py
sql/       schema.sql (tablas, triggers, vista) y consultas.sql (CTE y window functions)
web/       server.py (stdlib) e index.html
tests/     pytest
```

## Decisiones de diseño

- **Strategy**: cada metodología implementa `Metodologia.reglas()`; el motor no conoce sus detalles. Agregar la metodología 26 es agregar una clase y registrarla.
- **Un solo selector** (`seleccionar_codigo`) enruta cada empresa según sector y tamaño, en lugar de decidir a mano entre muchas metodologías.
- **Escala única de rating** (AAA…D) para todas: permite comparar resultados entre metodologías.
- **Hexagonal ligero**: el motor depende de un puerto (`RepositorioRating`); `SqliteRepositorio` es el adaptador. Cambiar a PostgreSQL implica un adaptador nuevo, no tocar el motor.
- **Trazabilidad**: la tabla `calificacion` es *append-only* (triggers bloquean UPDATE y DELETE). Cada fila guarda metodología+versión, usuario, fecha UTC, `input_hash` (SHA-256 de metodología, versión y datos usados) y el detalle de reglas que explica el score.
- **Dato faltante = 0 puntos** en esa regla (criterio conservador), por ejemplo cuando no hay año anterior para calcular crecimiento.
- **Umbrales ilustrativos**: están ajustados al generador sintético, no a criterios reales de riesgo.

## Para seguir

- Migrar a PostgreSQL y/o FastAPI.
- Reemplazar la web mínima por Angular o añadir un reporte en Power BI sobre `v_ultima_calificacion`.
- Agregar una tabla de overrides manuales con justificación (también append-only).
- Medir estabilidad: cuántas empresas cambian de rating entre versiones de una metodología.
