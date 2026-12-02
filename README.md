# Rating Experto — mini-proyecto (Talento B, Reto 5)

Simula "unificar metodologías de calificación": 3 metodologías distintas (más una segunda versión de una de ellas) aplicadas por **un único motor** sobre datos **sintéticos** de empresas, con resultados guardados en SQL **con trazabilidad** (qué metodología y versión, quién, cuándo, con qué insumos) y una pequeña web para consultar el rating.

> Todos los datos son sintéticos y se generan con una semilla fija. No hay datos reales.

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

## API para el frontend

`python3 -m web.server --port 8000` expone una API JSON de solo lectura:

| Ruta | Qué devuelve |
|---|---|
| `GET /api/empresas?q=texto` | Búsqueda por NIT o nombre, con el rating vigente de cada empresa |
| `GET /api/rating?nit=...` | Historial de calificaciones de una empresa, con el detalle de reglas |
| `GET /api/calificaciones?sector=&rating=&limite=&desplazamiento=&orden=` | Última calificación por empresa, con filtros y paginación (`orden=peor` invierte el orden) |
| `GET /api/resumen` | Totales, distribución por rating, promedio por sector y empresas por metodología |
| `GET /api/metodologias` | Las metodologías registradas con sus reglas (umbral «malo» = 0 puntos, «bueno» = puntos máximos), sus pesos y cuántas empresas usan cada una |
| `GET /api/simular?codigo=PYME&liquidez=…&endeudamiento=…&roa=…&margen_neto=…&margen_ebitda=…&cobertura_intereses=…[&crecimiento_ventas=…][&version=…]` | Califica unas razones financieras **hipotéticas** con la metodología indicada (la vigente si no se pide versión). **No guarda nada** |
| `GET /api/exportar.csv?sector=&rating=&orden=` | La última calificación de cada empresa **sin paginar**, con trazabilidad (metodología, versión, quién, cuándo, huella), en CSV UTF-8 con punto decimal. Sirve para Excel y Power BI |

**CSV y Power BI.** Qué trae el archivo, por qué sirve para practicar y cómo cargarlo paso a paso (con medidas DAX y una tabla de números de control): [docs/02-exportar-csv-y-power-bi.md](docs/02-exportar-csv-y-power-bi.md).

**Frontend.** La interfaz web (Angular) vive en su propio repositorio: [bancolombia-reto5-rating-frontend](https://github.com/TomasCGH/bancolombia-reto5-rating-frontend). [Ver la aplicación desplegada](https://rating-experto.vercel.app). Para ejecutarla localmente, deja este servidor corriendo en el puerto 8000 y sigue las instrucciones de ese README.

**CORS.** Un navegador no deja que una página en otro origen (el frontend Angular en `http://localhost:4200`) llame a esta API a menos que el servidor lo autorice con cabeceras `Access-Control-Allow-Origin`. Los orígenes permitidos se configuran con la variable de entorno `CORS_ORIGINS` (separados por coma); por defecto son `http://localhost:4200` y `http://127.0.0.1:4200`. Cualquier otro origen no recibe la cabecera y el navegador bloquea la respuesta.

Un origen puede llevar un `*` que vale por **una sola etiqueta de dominio** (p. ej. `https://rating-*.vercel.app` para las vistas previas de Vercel). Un `*` suelto se ignora: nunca se abre la API a todo el mundo.

**Variables de entorno.** `HOST` (por defecto `127.0.0.1`), `PORT` (por defecto `8000`) y `CORS_ORIGINS`; los argumentos `--host` y `--port` tienen prioridad. Así el mismo código corre en tu computador y dentro de un contenedor (`HOST=0.0.0.0`).

**Docker, CI y despliegue.** El `Dockerfile` genera los datos sintéticos al construir la imagen; `.github/workflows/ci.yml` prueba el código en Python 3.9 y 3.13 y la imagen Docker en cada PR. Explicación completa y despliegue en Render: [docs/03-docker-y-despliegue.md](docs/03-docker-y-despliegue.md).

## Estructura

```
data/      CSV y BD generados (ignorados por git)
etl/       generar_datos.py (sintéticos), cargar.py (validación + carga), pipeline.py
rating/    base.py (Strategy), metodologias.py, registro.py (selección), motor.py, repositorio.py, cli.py
sql/       schema.sql (tablas, triggers, vista) y consultas.sql (CTE y window functions)
web/       server.py (stdlib) e index.html
tests/     pytest (57 pruebas)
Dockerfile imagen del servidor (genera los datos al construir)
.github/   workflows/ci.yml: pruebas en Python 3.9 y 3.13 + prueba de la imagen
docs/      guías: CSV y Power BI (02), Docker/CI/despliegue (03)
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
