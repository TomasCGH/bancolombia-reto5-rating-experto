# Imagen del backend "Rating Experto" (API de solo lectura sobre SQLite).
#
# Los datos son SINTÉTICOS y se generan con semilla fija, así que no hace falta subir ninguna base de
# datos: se crea dentro de la imagen al construirla. Cada construcción da exactamente los mismos
# 200 empresas y ratings (ver docs/02-exportar-csv-y-power-bi.md, "valores de control").
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Solo el código que hace falta (el resto lo excluye .dockerignore). No hay dependencias que instalar:
# el servidor usa únicamente la librería estándar de Python.
COPY etl ./etl
COPY rating ./rating
COPY sql ./sql
COPY web ./web

# Genera los datos y calcula los ratings una sola vez, al construir la imagen.
RUN python -m etl.pipeline --db data/rating.db --data-dir data \
 && python -m rating.cli --db data/rating.db calificar --usuario despliegue

# No ejecutar como administrador dentro del contenedor.
RUN useradd --system --no-create-home api && chown -R api /app/data
USER api

# Dentro de un contenedor hay que escuchar en todas las interfaces. Los servicios de despliegue
# (Render, Cloud Run, Fly...) suelen pasar PORT; si no, se usa el 8000.
ENV HOST=0.0.0.0 \
    PORT=8000
EXPOSE 8000

# Dominios que pueden llamar a la API desde el navegador (separados por comas; admite `*` en una etiqueta).
# Se sobrescribe al desplegar:  CORS_ORIGINS=https://tu-app.vercel.app,https://tu-app-*.vercel.app
ENV CORS_ORIGINS=http://localhost:4200

CMD ["python", "-m", "web.server", "--db", "data/rating.db"]
