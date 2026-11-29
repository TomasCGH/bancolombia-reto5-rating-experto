# 01 · El problema del Reto 5 y cómo lo resolvemos

Este documento explica, sin asumir conocimientos previos, **qué problema plantea el reto, qué buscan los evaluadores y cómo nuestro mini-proyecto lo simula**.

> Aclaración importante: todo lo que sigue sobre el funcionamiento interno del Banco es una interpretación a partir del enunciado del reto, no información interna. Los datos del proyecto son 100 % sintéticos.

---

## 1. Qué es un *rating* (calificación de riesgo)

Un **rating** es una letra (AAA, AA, A, BBB, ..., D) o un puntaje que resume **qué tan probable es que una empresa pague sus deudas**. AAA es un cliente muy sólido; D es uno con alto riesgo de no pagar.

Se calcula a partir de los **estados financieros** de la empresa (cuánto vende, cuánto debe, cuánto gana) usando reglas definidas. Esas reglas se llaman **metodología de calificación**.

## 2. Por qué le importa tanto al Banco

El rating influye en decisiones con dinero real:

- **Aprobar o no un crédito**, y a qué tasa de interés.
- **Provisiones**: dinero que el Banco aparta como reserva para pérdidas esperadas por créditos que podrían no pagarse. A peor rating, más provisión. Eso afecta directamente la utilidad y la salud financiera del Banco.

Por eso un rating mal calculado, inconsistente o imposible de explicar es un problema serio.

## 3. El problema que plantea el reto

El enunciado dice, en esencia:

| Dato del reto | Qué significa |
|---|---|
| Más de **5.000 clientes empresariales** | Hay que calificar muchas empresas, de forma repetida. |
| **25 metodologías independientes** | Cada tipo de empresa se califica con reglas distintas, cada una por su lado. |
| Quieren una solución **integrada** | Un solo lugar y una sola forma de aplicar todas las metodologías. |
| **Automatizada** | Que el proceso corra solo, no a mano paso por paso. |
| **Trazable** | Poder responder: ¿qué metodología y versión se usó?, ¿quién lo ejecutó?, ¿cuándo?, ¿con qué datos? |
| Reduce errores, agiliza análisis | Menos trabajo manual → menos equivocaciones y más rapidez. |

Idea clave: **no se pide inventar una metodología mejor**, sino **unificar** las que ya existen en una solución ordenada, repetible y auditable.

## 4. Qué buscan que sepas hacer

Los "conocimientos ideales" del reto dicen qué piezas va a tener la solución:

- **SQL** (consultas, transformaciones, análisis) → guardar resultados y analizarlos.
- **Python** (procesamiento y automatización) → el motor y los procesos.
- **ETL / pipelines** → llevar datos desde su origen hasta la base, limpios y estructurados.
- **HTML / desarrollo web** → una interfaz para consultar el rating.
- **Power BI** (deseable) → reportes y visualización.

## 5. Cómo lo simula el mini-proyecto

| Problema del reto | Qué hicimos en el repo | Dónde está |
|---|---|---|
| Muchos clientes y datos | Generamos 200 empresas sintéticas con 3 años de estados financieros | `etl/generar_datos.py` |
| Datos que llegan sucios o incompletos | La carga valida cada fila y rechaza las inválidas, reportándolas | `etl/cargar.py` |
| 25 metodologías separadas | 3 metodologías (+ una segunda versión), todas con el mismo contrato (patrón *Strategy*) | `rating/base.py`, `rating/metodologias.py` |
| Saber cuál metodología aplica a cada empresa | Un único selector por sector y tamaño | `rating/registro.py` |
| Solución integrada | Un único motor que ejecuta cualquier metodología | `rating/motor.py` |
| Trazabilidad | Tabla `calificacion` que no se puede editar ni borrar, con metodología, versión, usuario, fecha y huella de los datos | `sql/schema.sql` |
| Análisis | Consultas con CTE y *window functions* | `sql/consultas.sql` |
| Consultar el rating | Página web mínima | `web/` |
| Confiabilidad | 30 pruebas automáticas | `tests/` |

## 6. El flujo completo, paso a paso

```
CSV sintéticos ──► ETL (valida y carga) ──► Base SQL
                                              │
                    estados financieros ◄─────┘
                          │
                          ▼
                 Razones financieras (liquidez, deuda, ROA...)
                          │
                          ▼
        Selector: ¿qué metodología le toca a esta empresa?
                          │
                          ▼
        Metodología aplica reglas ──► score 0-100 ──► rating (AAA..D)
                          │
                          ▼
        Se guarda en `calificacion` (quién, cuándo, versión, huella)
                          │
                          ▼
              Consulta por SQL o por la web
```

## 7. Glosario

- **Estado financiero**: foto de las cuentas de la empresa en un año (ventas, activos, deudas, utilidad).
- **Razón financiera**: división entre dos cuentas que mide algo concreto.
  - **Liquidez** = activo corriente / pasivo corriente: ¿puede pagar lo que vence pronto?
  - **Endeudamiento** = pasivo total / activo total: ¿qué tanto de lo que tiene lo financió con deuda?
  - **ROA** = utilidad neta / activo total: ¿cuánto gana por cada peso invertido?
  - **EBITDA**: utilidad antes de intereses, impuestos, depreciación y amortización; mide lo que genera la operación.
  - **Cobertura de intereses** = EBITDA / gastos financieros: ¿alcanza lo que genera para pagar los intereses?
- **ETL**: *Extract, Transform, Load*. Sacar datos, limpiarlos o transformarlos, y cargarlos en su destino.
- **Pipeline**: la cadena automatizada de pasos del ETL.
- **Patrón Strategy**: forma de organizar el código donde cada metodología es una pieza intercambiable con el mismo contrato.
- **Append-only**: solo se agregan filas; nunca se editan ni se borran. Es lo que da trazabilidad.
- **Hash (huella)**: código que resume un conjunto de datos; si cambia un dato, cambia el hash. Permite probar con qué insumos se calculó un rating.
- **CTE** (`WITH ...`): consulta con nombre que se usa dentro de otra, para ordenar el razonamiento.
- **Window function** (`ROW_NUMBER`, `LAG`, `RANK`...): calcula algo sobre un grupo de filas sin colapsarlas.

## 8. Qué sabemos y qué no del assessment

- **Sabemos**: es presencial, el lunes 30 de noviembre de 2026, de 1:30 p. m. a 4:20 p. m. (hora de Bogotá), en Bancolombia Dirección General, lobby Torre Sur. Hay que llevar documento de identidad y un objeto que te represente.
- **No sabemos**: el formato exacto de la prueba (si es técnica, de caso, grupal) ni si hay que llevar computador. Hay que preguntarlo o prepararse para varios formatos.

## 9. Ruta de práctica

1. Entender este documento (hoy).
2. Correr el proyecto completo en tu máquina y leerlo en el orden del flujo de la sección 6.
3. Resolver los ejercicios de SQL (rama `ejercicios/sql-window-functions`).
4. Agregar una metodología nueva con sus pruebas.
5. Preparar la explicación del proyecto en 2 minutos.
