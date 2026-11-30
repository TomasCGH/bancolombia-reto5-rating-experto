# 03 · Docker, CI y despliegue del backend

Esta guía explica cómo se empaqueta la API (Docker), cómo se prueba sola en cada cambio (CI con GitHub
Actions) y cómo se publica en internet (Render). La parte del **frontend** (Vercel) y la visión completa de
extremo a extremo están en el
[repositorio del frontend](https://github.com/TomasCGH/bancolombia-reto5-rating-frontend)
(`docs/03-ci-cd-y-despliegue.md`); léela junto con esta.

> **Qué verifiqué y qué no.** Las pruebas pasan en Python 3.9, 3.11, 3.12 y 3.13. Los pasos del `Dockerfile`
> los ejecuté a mano en una carpeta limpia (pipeline → calificar → servidor con `PORT`, `HOST` y
> `CORS_ORIGINS`) y dieron los valores de control (200 empresas, score ≈ 67,3). **No pude construir la imagen
> Docker de verdad ni ejecutar el workflow en GitHub**: el entorno donde trabajé no tiene acceso al registro
> de imágenes. La primera construcción real ocurrirá en GitHub Actions cuando abras un PR; si algo falla ahí,
> el registro del paso dirá qué. Tampoco desplegué en Render (requiere tu cuenta).

---

## 1. Qué se añadió

| Archivo | Para qué |
|---|---|
| `Dockerfile` | Receta de la imagen: copia el código, genera los datos sintéticos y los ratings **al construir**, y arranca la API. |
| `.dockerignore` | Lista lo que **no** entra a la imagen (pruebas, docs, `.git`, datos locales). |
| `.github/workflows/ci.yml` | El CI: pruebas en Python 3.9 y 3.13, y una prueba real de la imagen Docker. |
| `web/server.py` (cambios) | Lee `HOST` y `PORT` del entorno y acepta patrones en `CORS_ORIGINS` (sección 3). |
| `tests/test_api.py` (ampliado) | 6 pruebas nuevas de esos cambios (57 en total). |

---

## 2. El Dockerfile, línea por línea

**Qué es Docker, en una frase:** una forma de empaquetar tu programa *con* su entorno (Python incluido) en una
«imagen», para que corra igual en tu computador, en GitHub y en el servidor. Un *contenedor* es una imagen en
ejecución.

```dockerfile
FROM python:3.12-slim
```
Punto de partida: una imagen oficial con Python 3.12 en su versión reducida (`slim`).

```dockerfile
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
```
Hace que los mensajes (`print`) salgan de inmediato a los registros y que no se creen archivos `.pyc` inútiles.

```dockerfile
WORKDIR /app
COPY etl ./etl
COPY rating ./rating
COPY sql ./sql
COPY web ./web
```
Trabaja en `/app` y copia **solo** las cuatro carpetas que hacen falta. No hay `pip install` porque el
servidor usa únicamente la librería estándar de Python (las pruebas necesitan `pytest`, pero no van a la imagen).

```dockerfile
RUN python -m etl.pipeline --db data/rating.db --data-dir data \
 && python -m rating.cli --db data/rating.db calificar --usuario despliegue
```
**La decisión clave.** Los datos son sintéticos y salen de una semilla fija, así que no hay que subir ninguna
base de datos: se **genera dentro de la imagen al construirla**. Cada construcción da exactamente las mismas
200 empresas y los mismos ratings (los «valores de control» de
[docs/02](02-exportar-csv-y-power-bi.md)). `RUN` se ejecuta una vez, al construir, no cada vez que arranca.

```dockerfile
RUN useradd --system --no-create-home api && chown -R api /app/data
USER api
```
Buena práctica de seguridad: el programa no corre como administrador (`root`) dentro del contenedor.

```dockerfile
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
ENV CORS_ORIGINS=http://localhost:4200
CMD ["python", "-m", "web.server", "--db", "data/rating.db"]
```
- `HOST=0.0.0.0`: dentro de un contenedor hay que escuchar en **todas** las interfaces; con `127.0.0.1` nadie
  de afuera podría entrar.
- `PORT=8000`: valor por defecto. Los servicios de despliegue lo sobrescriben con el suyo (Render usa 10000).
- `EXPOSE` es solo documentación (indica qué puerto usa la app).
- `CORS_ORIGINS`: qué páginas web pueden llamar a la API. Aquí es solo un valor de arranque; **al desplegar se
  cambia** (sección 3).
- `CMD`: el comando que corre al arrancar el contenedor.

`.dockerignore` hace que `COPY` y el contexto de construcción ignoren `tests/`, `docs/`, `.git`, `data/`
(la base local) y similares: la imagen es más pequeña y no arrastra datos de tu computador.

### ¿Tengo que instalar Docker?

**No.** Docker lo usan GitHub Actions (para probar la imagen) y Render (para construirla). Instalar Docker
Desktop en un Mac antiguo suele no ser posible (pide un macOS reciente), y no lo necesitas. Si algún día
quieres probarlo en un computador con Docker:

```bash
docker build -t rating-api .
docker run --rm -p 8000:8000 rating-api
# en otra terminal: curl http://localhost:8000/api/resumen
```

Lo mismo, **sin Docker**, es lo que ya conoces (`python3 -m web.server`), y con las variables de entorno:

```bash
HOST=0.0.0.0 PORT=8123 CORS_ORIGINS="https://rating-*.vercel.app" python3 -m web.server
```

---

## 3. Variables de entorno de la API

| Variable | Qué hace | Valor por defecto |
|---|---|---|
| `HOST` | Interfaz en la que escucha. `127.0.0.1` = solo tu computador; `0.0.0.0` = cualquiera que llegue. | `127.0.0.1` |
| `PORT` | Puerto. Si es ilegible o está fuera de 1-65535 se ignora y se usa el valor por defecto. | `8000` |
| `CORS_ORIGINS` | Lista (separada por comas) de páginas que pueden llamar a la API desde el navegador. | `http://localhost:4200,http://127.0.0.1:4200` |

`--host` y `--port` en la línea de comandos tienen prioridad sobre las variables (el orden es: argumento >
variable > valor por defecto).

### Patrones en `CORS_ORIGINS` (para las vistas previas de Vercel)

Cada PR del frontend se publica en una dirección distinta (`rating-experto-git-mi-rama-tuequipo.vercel.app`,
`rating-experto-abc123-tuequipo.vercel.app`...). No se puede listar una por una, así que un origen puede llevar
un `*`:

```
CORS_ORIGINS=https://rating-experto.vercel.app,https://rating-experto-*.vercel.app
```

Reglas (hechas así a propósito, con pruebas):

- El `*` vale por **una sola etiqueta de dominio**: letras, números y guiones, **sin puntos**.
  `https://rating-experto-*.vercel.app` acepta `https://rating-experto-abc123.vercel.app`, pero **no**
  `https://rating-experto-abc.vercel.app.evil.example` ni `https://rating-experto-a.b.vercel.app`.
- Un patrón debe empezar por `http://` o `https://`. Un `*` suelto (o `*.vercel.app`) **se ignora**: permitir
  cualquier origen no es una opción.
- Los dominios no distinguen mayúsculas de minúsculas, y una barra final (`https://x.app/`) se descarta.
- Esto **no es autenticación**: CORS solo le dice al *navegador* qué páginas pueden leer las respuestas. La API
  es pública y de solo lectura, con datos sintéticos.

---

## 4. El CI: `.github/workflows/ci.yml`

**CI (integración continua)** = cada vez que alguien propone un cambio, un robot lo instala y prueba, y dice si
está sano. Así nadie mezcla un cambio roto sin enterarse.

Se ejecuta en cada *pull request* y en cada push a `main`. Tiene dos trabajos:

1. **Pruebas (Python 3.9 y 3.13).** Corre `pytest` en una matriz de dos versiones: la **mínima** que promete el
   README (3.9) y una reciente. Así, si alguien usa una sintaxis de Python nuevo que rompe 3.9, se entera en el
   PR, no el día de la entrevista. `fail-fast: false` deja que ambas terminen aunque una falle.
2. **Imagen Docker** (solo si el 1 pasa): construye la imagen, la **arranca** con `PORT=9000` y un patrón de
   CORS, y comprueba que (a) `/api/resumen` responde con 200 empresas calificadas y (b) un dominio de vista
   previa recibe la cabecera de CORS y uno ajeno no. Es una prueba de humo: no basta con que la imagen
   «construya», tiene que **funcionar**.

Cómo verlo: en tu PR, abajo aparece la lista de comprobaciones (✓ verde / ✗ roja). Pulsa «Details» en una roja
para ver el registro.

---

## 5. El CD: publicar en Render

**CD (despliegue continuo)** = cuando el cambio ya pasó el CI y entra a `main`, se publica solo.

Para el backend uso **Render** porque lee el `Dockerfile` directamente y se conecta a GitHub. No hace falta
ningún secreto en GitHub: la conexión la hace Render con tu repositorio. Los pasos (la interfaz puede cambiar
de nombre; confirma en la [documentación de Render](https://render.com/docs/web-services)):

1. Crea una cuenta en render.com e inicia sesión con GitHub.
2. **New → Web Service**, elige este repositorio (`bancolombia-reto5-rating-experto`), rama `main`, y como
   lenguaje/entorno **Docker**.
3. Plan **Free**.
4. En *Advanced*: **Health Check Path** = `/api/resumen`.
5. **Environment Variables**: añade `CORS_ORIGINS` con tu dominio de Vercel, por ejemplo
   `https://rating-experto.vercel.app,https://rating-experto-*.vercel.app` (ajusta al nombre real de tu
   proyecto; lo ves tras el primer despliegue del frontend). **No** hace falta definir `PORT` ni `HOST`:
   la imagen ya escucha en `0.0.0.0` y respeta el `PORT` que Render le dé (por defecto 10000; si no, Render
   detecta el puerto abierto).
6. Crea el servicio. Render construye la imagen (tarda unos minutos), arranca y te da una URL como
   `https://rating-experto-api.onrender.com`. **Esa URL (sin barra final) es la que va en la variable
   `RATING_API_URL` del frontend.**
7. En el servicio → **Settings → Auto-Deploy**, elige **After CI Checks Pass**. Con eso Render despliega un
   commit de `main` solo cuando el CI de arriba salió en verde (con «On Commit» desplegaría aunque el CI
   fallara). Render no despliega un commit que no tenga ningún control; por eso `ci.yml` corre también en push
   a `main`.

Pruébalo: abre `https://TU-URL.onrender.com/api/resumen` en el navegador; debe mostrar un JSON con
`"total_empresas": 200`.

### Límites del plan gratis (de la documentación de Render)

- **Se duerme** tras 15 minutos sin tráfico y tarda **alrededor de un minuto** en despertar. La primera visita
  al frontend, tras un rato, verá la barra de carga más tiempo. **Antes de una demostración, abre la URL de la
  API un par de minutos antes** para despertarla.
- 750 horas de instancia gratis por mes y por espacio de trabajo.
- Sin disco persistente: no nos afecta (la base es de solo lectura y viene dentro de la imagen; cada despliegue
  la regenera idéntica).
- Las condiciones de los planes gratuitos cambian: revisa la página de precios de Render antes de depender de
  ellas.

### Alternativas con el mismo Dockerfile

Google Cloud Run y Fly.io también ejecutan un `Dockerfile`. Cloud Run entrega el puerto por la variable `PORT`
(la imagen la respeta); en Fly.io el puerto interno se declara en su archivo `fly.toml` (`internal_port = 8000`,
que es el valor por defecto de esta imagen). No las probé; en cualquiera la lógica es la misma: construir la
imagen, definir `CORS_ORIGINS` y copiar la URL pública al frontend.

---

## 6. Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El frontend desplegado muestra errores de carga y en la consola (F12) dice *blocked by CORS policy* | `CORS_ORIGINS` no incluye el dominio del frontend | Añade el dominio exacto (con `https://`, sin barra final) o el patrón, y redespliega el backend |
| El navegador dice *Mixed Content* | `RATING_API_URL` es `http://` y la página es `https://` | Usa la URL `https://` de Render |
| Tarda ~1 minuto en cargar la primera vez | Render durmió el servicio gratis | Espera, o despiértalo antes abriendo `/api/resumen` |
| El paso «Imagen Docker» del CI falla en *Esperar a que responda* | El contenedor no arrancó | Mira el paso final «Registros del contenedor»: ahí está el error de Python |
| El CI falla en `setup-python` con «version 3.9 was not found for Ubuntu …» | `ubuntu-latest` pasó a una Ubuntu sin Python 3.9 | El workflow fija `ubuntu-24.04` para las pruebas; si quitas 3.9 de la matriz, puedes volver a `ubuntu-latest` |
| El CI falla solo en Python 3.9 | Se usó una función de Python 3.10 o superior | Cambiarla, o subir la versión mínima en README y matriz |
| Render no despliega tras un push | Auto-Deploy en «After CI Checks Pass» y el CI falló o no corrió | Revisa la pestaña *Actions* del repositorio |

---

## 7. Preguntas probables de entrevista

- **¿Por qué la base de datos va dentro de la imagen y no en un servidor aparte?** Porque son datos sintéticos
  de solo lectura con semilla fija: regenerarlos en cada construcción es determinista, gratis y evita
  administrar una base. Para datos reales y de escritura usaría un servicio gestionado (por ejemplo PostgreSQL)
  y conservaría la lógica de la API.
- **¿Qué diferencia hay entre CI y CD?** CI valida cada cambio (pruebas, compilación). CD publica
  automáticamente lo que ya pasó la validación.
- **¿Por qué probar en Python 3.9 si desarrollas con una versión más nueva?** Porque el README promete 3.9 o
  superior; una promesa sin prueba automática se rompe sin que nadie se entere.
- **¿Cómo evitas que cualquier sitio use tu API desde un navegador?** Con una lista de orígenes permitidos
  (CORS). Es una protección del navegador, no autenticación; para restringir de verdad el acceso haría falta
  una clave o un inicio de sesión.
- **¿Qué es un contenedor y en qué se diferencia de una máquina virtual?** Empaqueta tu programa y sus
  dependencias pero comparte el núcleo del sistema operativo del anfitrión; por eso es mucho más liviano y
  arranca en segundos.
