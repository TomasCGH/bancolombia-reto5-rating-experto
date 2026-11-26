-- Ejercicios de práctica (CTE y window functions). Escribe tu consulta debajo de cada enunciado.
-- Prepara los datos antes:
--   python3 -m etl.pipeline
--   python3 -m rating.cli calificar --usuario tomas --codigo CORPORATIVA --version 1
--   python3 -m rating.cli calificar --usuario tomas
-- Abre la base con:  sqlite3 data/rating.db
-- Tablas: empresa, estado_financiero, calificacion, metodologia, metodologia_version
-- Vista:  v_ultima_calificacion (la última calificación de cada empresa)

-- Ejercicio 1: las 3 empresas con mejor score de cada sector (nit, razón social, sector, score, puesto).
-- Pista: ROW_NUMBER() OVER (PARTITION BY ...) dentro de una CTE, y luego filtrar el puesto.

-- TU CONSULTA AQUÍ


-- Ejercicio 2: para cada empresa y año, el crecimiento de ventas contra el año anterior,
-- con una columna que diga 'CAIDA' si fue negativo y 'CRECE' si fue positivo.
-- Pista: LAG() y CASE.

-- TU CONSULTA AQUÍ


-- Ejercicio 3: el score de cada empresa, el score promedio de su sector y la diferencia entre ambos.
-- Pista: AVG() OVER (PARTITION BY ...), sobre v_ultima_calificacion unida a empresa.

-- TU CONSULTA AQUÍ


-- Ejercicio 4: divide las empresas en cuartiles de score (1 = mejores) y cuenta cuántas quedan en cada uno.
-- Pista: NTILE(4) en una CTE y luego GROUP BY.

-- TU CONSULTA AQUÍ


-- Ejercicio 5: empresas cuyo rating empeoró entre la primera y la segunda ejecución.
-- Pista: LAG() sobre calificacion particionado por empresa; compara scores (no letras).

-- TU CONSULTA AQUÍ
