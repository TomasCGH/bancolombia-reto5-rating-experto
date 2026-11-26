-- Consultas de análisis. Cada consulta arranca con una línea marcadora de nombre.
-- Sirven para practicar CTE y window functions (lo que hay que reforzar para el reto).

-- name: ultima_calificacion_cte
-- Lo mismo que la vista v_ultima_calificacion, pero escrito como CTE.
WITH ordenadas AS (
    SELECT c.*,
           ROW_NUMBER() OVER (
               PARTITION BY c.empresa_id
               ORDER BY c.ejecutado_en DESC, c.id DESC
           ) AS rn
    FROM calificacion c
)
SELECT e.nit, e.razon_social, o.score, o.rating, o.ejecutado_por, o.ejecutado_en
FROM ordenadas o
JOIN empresa e ON e.id = o.empresa_id
WHERE o.rn = 1
ORDER BY o.score DESC;

-- name: ranking_por_sector
-- RANK() particionado por sector sobre la última calificación.
SELECT e.sector,
       e.razon_social,
       u.score,
       u.rating,
       RANK() OVER (PARTITION BY e.sector ORDER BY u.score DESC) AS puesto_en_sector
FROM v_ultima_calificacion u
JOIN empresa e ON e.id = u.empresa_id
ORDER BY e.sector, puesto_en_sector;

-- name: cambios_de_rating
-- Empresas cuyo rating cambió entre dos ejecuciones (p. ej. al pasar de la v1 a la v2).
WITH historial AS (
    SELECT c.empresa_id,
           c.ejecutado_en,
           c.rating,
           c.score,
           mv.version AS version_metodologia,
           LAG(c.rating) OVER (PARTITION BY c.empresa_id ORDER BY c.ejecutado_en, c.id) AS rating_anterior,
           LAG(c.score)  OVER (PARTITION BY c.empresa_id ORDER BY c.ejecutado_en, c.id) AS score_anterior
    FROM calificacion c
    JOIN metodologia_version mv ON mv.id = c.metodologia_version_id
)
SELECT e.nit, e.razon_social, h.rating_anterior, h.rating,
       ROUND(h.score - h.score_anterior, 2) AS delta_score,
       h.version_metodologia
FROM historial h
JOIN empresa e ON e.id = h.empresa_id
WHERE h.rating_anterior IS NOT NULL
  AND h.rating <> h.rating_anterior
ORDER BY ABS(h.score - h.score_anterior) DESC;

-- name: distribucion_de_ratings
-- Conteo y porcentaje por rating (SUM() OVER () sobre un agregado).
SELECT rating,
       COUNT(*) AS empresas,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS porcentaje
FROM v_ultima_calificacion
GROUP BY rating
ORDER BY MIN(score) DESC;

-- name: crecimiento_de_ventas
-- LAG sobre los estados financieros para obtener el crecimiento año contra año.
SELECT e.nit,
       ef.anio,
       ef.ventas,
       ROUND(ef.ventas * 1.0 / LAG(ef.ventas) OVER (PARTITION BY ef.empresa_id ORDER BY ef.anio) - 1, 4)
           AS crecimiento
FROM estado_financiero ef
JOIN empresa e ON e.id = ef.empresa_id
ORDER BY e.nit, ef.anio;
