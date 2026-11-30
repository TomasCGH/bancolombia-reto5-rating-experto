# Exportar el listado a CSV y llevarlo a Power BI

Esta guía explica **qué es** el botón «Exportar CSV», **por qué sirve** para practicar Power BI y **cómo** pasar el archivo
a Power BI, paso a paso.

> **Qué está verificado y qué no.** El CSV se probó aquí de punta a punta (descarga desde el navegador, filtros, número de filas,
> codificación, valores). Los pasos de Power BI están escritos a partir del comportamiento documentado del programa, pero **no
> pude ejecutarlos aquí** (Power BI no corre en este entorno). Si un menú se llama distinto en tu versión, busca el nombre
> parecido; la idea de cada paso es la importante.

## 1. ¿Qué es un CSV y qué significa «exportar el listado filtrado»?

**CSV** (*comma-separated values*) es el formato de tabla más simple que existe: un archivo de texto donde cada línea es una fila y
las columnas van separadas por comas. Lo abren Excel, Power BI, Python, SQL… prácticamente todo. Por eso es el «idioma común»
para pasar datos de un sistema a otro.

En el frontend, la pantalla **Empresas** muestra una tabla que se puede filtrar por **sector**, **rating** y **orden**. El botón
**Exportar CSV** descarga *esa misma selección* como archivo. Dos detalles importantes:

- **Sale todo, no solo lo que ves.** La tabla de pantalla muestra 20 filas por página; el CSV trae **todas** las que cumplen
  el filtro (por ejemplo, las 6 empresas AGRO con rating D, o las 200 si no filtras).
- **La búsqueda por texto no cuenta.** Si escribes un nombre en el buscador, el CSV sigue usando solo sector, rating y orden
  (la pantalla lo avisa).

### Qué trae el archivo

Una fila por empresa (su calificación **vigente**) y estas 13 columnas:

| Columna | Qué es | Ejemplo |
|---|---|---|
| `nit`, `razon_social` | Identificación de la empresa | `900000010-0`, `Andina Comercial 10 S.A.S.` |
| `sector`, `tamano`, `ciudad` | Para segmentar | `SERVICIOS`, `PYME`, `Bucaramanga` |
| `anio_base` | Año de los estados financieros usados | `2025` |
| `metodologia`, `version` | Con qué reglas se calificó | `PYME`, `1` |
| `score` | Puntaje de 0 a 100 | `100.0` |
| `rating` | Escala AAA → D | `AAA` |
| `ejecutado_por`, `ejecutado_en` | Quién y cuándo (trazabilidad) | `tomas.gomez`, `2026-11-30T00:54:55+00:00` |
| `input_hash` | Huella SHA-256 de los datos usados | `cef3f33a…` |

### Cómo está escrito (y por qué)

| Decisión | Razón |
|---|---|
| UTF-8 **con BOM** | Marca de 3 bytes al inicio para que Excel y Power BI lean bien las tildes (por ejemplo, `Logística`). |
| **Punto** como separador decimal (`67.34`) y coma entre columnas | Es el formato estándar y lo entiende cualquier herramienta. **Ojo:** en un Windows en español hay que decírselo a Power BI (paso 3 de la sección 4). |
| Saltos de línea `CRLF` | El estándar de CSV (RFC 4180). |
| Un texto que empieza con `=`, `+`, `-` o `@` se escribe con `'` delante | Evita la «inyección de fórmulas»: si alguien guardara un nombre como `=HYPERLINK(...)`, Excel lo ejecutaría. |
| Sin paginar y con trazabilidad | Es una foto completa y auditable de lo que ve el listado. |

## 2. Por qué sirve para practicar Power BI

Un proyecto de datos real tiene siempre el mismo recorrido, y este archivo te deja practicarlo completo con datos que ya conoces:

```
 Backend (Python)                                 Power BI
 ───────────────                                  ────────
 Genera y califica empresas  ──►  CSV  ──►  1 Obtener datos   (cargar el archivo)
                                            2 Transformar     (Power Query: tipos, limpieza)
                                            3 Modelar         (medidas DAX, columnas, orden)
                                            4 Visualizar      (tarjetas, barras, segmentaciones)
                                            5 Publicar        (compartir el informe)
```

Y el mismo backend alimenta al frontend por otra vía:

```
 Backend ──► API JSON ──► Angular (frontend)         Backend ──► CSV ──► Power BI
```

**Angular y Power BI no se conectan entre sí.** Ambos leen los mismos datos del backend, cada uno por su camino. Eso mismo es lo que
conviene decir en una entrevista: *«una sola fuente de verdad, varios consumidores»*.

Además, tienes un **control de calidad gratis**: la pantalla de Inicio del frontend ya muestra los números correctos. Si tu informe de
Power BI da otra cosa, hay un error en tus pasos (un tipo mal convertido, un filtro olvidado), y practicar a encontrarlo es parte del oficio.

## 3. ¿Dónde puedo correr Power BI? (importante si trabajas en Mac)

| Opción | Detalle |
|---|---|
| **Power BI Desktop** | Es el programa completo y gratuito, pero **solo existe para Windows**. No hay versión para Mac. |
| **Power BI en el navegador** (Power BI Service, `app.powerbi.com`) | Funciona en Mac. Permite subir el CSV y crear informes, pero la edición es **más limitada** que en Desktop. Normalmente pide una cuenta **de trabajo o de estudiante** de Microsoft (un correo personal tipo Gmail suele no servir): prueba con tu correo institucional de la universidad. |
| **Un computador con Windows** | Un laboratorio de la universidad, el de un amigo, etc. Es la forma más cómoda de practicar todo. |
| **Máquina virtual de Windows en el Mac** | Posible, pero en un MacBook Air de 2015 va a ir muy lenta. No la recomiendo. |
| **Mientras tanto, Excel** | Una **tabla dinámica** con gráficos sobre el mismo CSV practica la misma lógica (agrupar, contar, promediar, segmentar). |

Las secciones 4 y 5 usan Power BI Desktop; en el navegador los conceptos son los mismos y los botones están en lugares parecidos.

## 4. Paso a paso con Power BI Desktop

### Paso 1. Conseguir el archivo

- **Desde el frontend:** Empresas → elige filtros (o ninguno) → **Exportar CSV**. Se descarga `calificaciones.csv`.
- **Sin frontend:** con el backend corriendo (`python3 -m web.server --port 8000`), abre en el navegador
  `http://localhost:8000/api/exportar.csv`, o con filtros: `http://localhost:8000/api/exportar.csv?sector=AGRO&rating=D&orden=peor`.

Para practicar, descarga primero **todo, sin filtros** (200 empresas).

### Paso 2. Cargar el archivo

1. Abre Power BI Desktop → **Inicio → Obtener datos → Texto o CSV** → elige `calificaciones.csv`.
2. En la ventana de vista previa revisa: **Origen del archivo: 65001: Unicode (UTF-8)** y **Delimitador: Coma**.
3. Pulsa **Transformar datos** (no «Cargar» todavía): así abres **Power Query**, donde se arreglan los tipos.

### Paso 3. Arreglar los tipos de datos en Power Query

Esta es la parte donde más se aprende, y la que más se equivoca.

| Columna | Tipo correcto | Nota |
|---|---|---|
| `nit` | **Texto** | **No** lo conviertas a número: tiene un guion (`900000010-0`). |
| `anio_base`, `version` | Número entero | |
| `score` | **Número decimal**, con configuración regional **Inglés (EE. UU.)** | Ver más abajo. |
| `ejecutado_en` | Fecha y hora con zona horaria | Viene en UTC (`+00:00`). |
| Las demás | Texto | |

**La trampa del punto decimal.** El archivo usa punto decimal (`67.34`). Un Windows configurado en español de Colombia usa la **coma**
como decimal y el **punto como separador de miles**, así que Power BI podría leer `67.34` como texto, como un error o como `6734`.
Para evitarlo, en la columna `score`:

1. Clic derecho en el encabezado → **Cambiar tipo → Usar configuración regional…**
2. **Tipo de datos:** Número decimal · **Configuración regional:** **Inglés (Estados Unidos)** → Aceptar.

Comprueba que el score máximo sea `100` y el mínimo ronde `3,41`; si ves `10000` o errores, el paso falló.

*(Opcional, avanzado)* Para ver la hora de Colombia (UTC−5) en vez de UTC, en el **Editor avanzado** puedes añadir:
`= Table.TransformColumns(#"Tipo cambiado", {{"ejecutado_en", each DateTimeZone.SwitchZone(_, -5), type datetimezone}})`

Cuando termines: **Cerrar y aplicar**.

### Paso 4. Crear el modelo: orden, grupos y medidas

Power BI llama a la tabla como el archivo (`calificaciones`). En la vista **Datos**, con la tabla seleccionada,
**Herramientas de tabla → Nueva columna**, y crea estas dos columnas (lenguaje **DAX**):

```dax
Orden rating =
SWITCH ( calificaciones[rating],
    "AAA", 1, "AA", 2, "A", 3, "BBB", 4, "BB", 5, "B", 6, "CCC", 7, "D", 8 )
```

```dax
Nivel de riesgo =
SWITCH ( TRUE (),
    calificaciones[rating] IN { "AAA", "AA", "A" }, "Riesgo bajo",
    calificaciones[rating] IN { "BBB", "BB" },      "Riesgo moderado",
    calificaciones[rating] IN { "B", "CCC" },       "Riesgo alto",
    "Riesgo crítico" )
```

Después selecciona la columna `rating` → **Herramientas de columna → Ordenar por columna → Orden rating**. Sin esto, los gráficos
ordenan alfabéticamente (A, AA, AAA, B, BB…) en lugar de AAA → D.

Ahora las **medidas** (**Nueva medida**). Una medida es un cálculo que se recalcula según los filtros del informe:

```dax
Empresas = DISTINCTCOUNT ( calificaciones[nit] )
```

```dax
Score promedio = AVERAGE ( calificaciones[score] )
```

```dax
Empresas riesgo bajo =
CALCULATE ( [Empresas], calificaciones[rating] IN { "AAA", "AA", "A" } )
```

```dax
% riesgo bajo = DIVIDE ( [Empresas riesgo bajo], [Empresas] )
```

`DIVIDE` en vez de `/` evita el error si el denominador es cero (por ejemplo, si un filtro deja 0 empresas).

### Paso 5. Construir el informe

En la vista **Informe**, arma estos visuales (arrastra campos al visual):

| Visual | Campos | Qué comprueba |
|---|---|---|
| 3 **Tarjetas** | `Empresas`, `Score promedio`, `% riesgo bajo` (formato porcentaje) | Los KPI de la pantalla de Inicio |
| **Columnas agrupadas** | Eje: `rating` · Valores: `Empresas` | Distribución por rating, ya ordenada AAA → D |
| **Barras agrupadas** | Eje: `sector` · Valores: `Score promedio` | Score promedio por sector |
| **Anillo** | Leyenda: `Nivel de riesgo` · Valores: `Empresas` | Perfil de riesgo |
| 3 **Segmentaciones** | `sector`, `tamano`, `metodologia` | Filtrar todo el informe a la vez |
| **Tabla** | `nit`, `razon_social`, `sector`, `score`, `rating` | Detalle, ordenable por columna |

Prueba a hacer clic en una barra: **todos los demás visuales se filtran solos** (*filtrado cruzado*). Eso es lo que hace especial a Power BI.

### Paso 6. Comprobar que tus números cuadran

Con el CSV **completo** generado con los parámetros por defecto del proyecto (200 empresas, semilla 42; es lo que hace
`python3 -m etl.pipeline` sin argumentos), debes obtener:

| Qué | Valor esperado |
|---|---|
| Empresas | **200** |
| Score promedio | **67,34** (el Inicio del frontend lo muestra redondeado: 67,3) |
| % riesgo bajo | **55,0 %** (110 empresas) |
| Por rating | AAA 68 · AA 27 · A 15 · BBB 14 · BB 13 · B 21 · CCC 10 · D 32 |
| Score promedio por sector | AGRO 69,64 · MANUFACTURA 68,46 · COMERCIO 67,52 · CONSTRUCCION 66,47 · SERVICIOS 64,18 |
| Empresas por metodología | CORPORATIVA v2: 84 · PYME v1: 84 · CONSTRUCCION v1: 32 |

`ejecutado_por` y `ejecutado_en` serán los tuyos (los que usaste en `--usuario` y la hora en que calificaste). Si generaste otra
cantidad de empresas u otra semilla, los números cambian, pero el **Inicio del frontend** debe coincidir siempre con Power BI.

### Paso 7. Actualizar cuando cambien los datos

Power BI no mira el backend en vivo: trabaja con la **foto** que cargaste. Si recalificas (`python3 -m rating.cli calificar …`):
descarga un CSV nuevo (con el **mismo nombre y en la misma carpeta** que usaste) → en Power BI, **Inicio → Actualizar**.

## 5. Variante: conectar Power BI Desktop directo a la API (sin descargar el archivo)

Con el backend corriendo **en el mismo computador**: **Obtener datos → Web** → URL
`http://localhost:8000/api/exportar.csv` (o con filtros). Power BI descargará el CSV por ti y, al pulsar **Actualizar**, volverá a pedirlo.
No lo pude probar aquí, pero es el mismo CSV por otra vía. Dos límites:

- `localhost` solo existe en **tu** computador: el Power BI del navegador (Service) no puede llegar ahí.
- Para refrescar un informe publicado habría que montar el backend en un servidor y una *puerta de enlace*; eso va más allá de un ejercicio.

## 6. Ejercicios para ir subiendo de nivel

1. **Los KPI y el gráfico por rating** (pasos 4 y 5), y comprobar la tabla de control.
2. **Color con significado:** en el gráfico por rating, pon cada barra del color de su nivel de riesgo (verde, amarillo, naranja, rojo).
   *(Formato → Colores de datos → «fx» → Formato condicional por `Nivel de riesgo`.)*
3. **Matriz sector × rating:** visual **Matriz**, filas `sector`, columnas `rating`, valores `Empresas`. Útil para ver dónde se concentra el riesgo.
4. **Medida de comparación:** `Score vs promedio = [Score promedio] - CALCULATE ( [Score promedio], ALL ( calificaciones ) )` y úsala por sector.
5. **Exportar con filtros:** baja el CSV de `rating=D` y otro de `rating=AAA` y **combínalos** (*Inicio → Anexar consultas*): practicas unir fuentes.
6. **Trazabilidad:** una tabla con `input_hash`, `metodologia`, `version` y `ejecutado_en`; y una segmentación por `metodologia`. Es lo que distingue este proyecto de uno cualquiera.
7. **Separar en dimensiones:** desde la misma consulta crea una tabla `empresas` (nit, razón social, sector, tamaño, ciudad, sin duplicados) y deja `calificaciones`
   con lo medible; relaciónalas por `nit`. Es el primer paso hacia un **modelo en estrella**.
8. **Página de detalle con *drill-through*:** una segunda página con el detalle de una empresa, a la que se llegue con clic derecho desde la tabla.

## 7. Cómo explicarlo en una entrevista

**¿Para qué exportas a CSV si ya tienes un frontend?** Porque son públicos distintos: el frontend es para consultar y entender un caso; Power BI es para
analizar el portafolio y construir tableros que otros equipos puedan explorar. Los dos leen la misma fuente, así que los números coinciden.

**¿Por qué el CSV sale del backend?** El navegador solo tiene la página que ve (20 filas); el backend tiene todas, aplica los mismos filtros y añade la trazabilidad.
Y cualquier otra herramienta puede pedir el mismo archivo.

**¿Qué cuidados tiene el archivo?** UTF-8 con BOM para las tildes, punto decimal estándar, y protección contra inyección de fórmulas en Excel.

**¿Qué problema encontraste con el punto decimal?** En un Windows en español el punto es separador de miles. Se evita indicando la configuración regional **Inglés (EE. UU.)** al convertir `score`.

**¿Cómo sabes que tu informe está bien?** Lo comparo contra los totales de la pantalla de Inicio y contra la tabla de control: 200 empresas, 55,0 % en riesgo bajo, y la misma distribución por rating.
