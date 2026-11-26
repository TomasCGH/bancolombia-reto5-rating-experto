-- Esquema del mini-proyecto "Rating Experto" (SQLite, compatible en espíritu con PostgreSQL).
-- Idea central: la calificación es APPEND-ONLY. Nunca se edita ni se borra; cada ejecución
-- deja una fila nueva con qué metodología y versión, quién, cuándo y con qué insumos (hash).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS empresa (
    id            INTEGER PRIMARY KEY,
    nit           TEXT NOT NULL UNIQUE,
    razon_social  TEXT NOT NULL,
    sector        TEXT NOT NULL,
    tamano        TEXT NOT NULL CHECK (tamano IN ('PYME', 'MEDIANA', 'GRANDE')),
    ciudad        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS estado_financiero (
    id                  INTEGER PRIMARY KEY,
    empresa_id          INTEGER NOT NULL REFERENCES empresa (id),
    anio                INTEGER NOT NULL,
    activo_corriente    REAL NOT NULL,
    pasivo_corriente    REAL NOT NULL,
    activo_total        REAL NOT NULL,
    pasivo_total        REAL NOT NULL,
    patrimonio          REAL NOT NULL,
    ventas              REAL NOT NULL,
    utilidad_neta       REAL NOT NULL,
    ebitda              REAL NOT NULL,
    gastos_financieros  REAL NOT NULL,
    UNIQUE (empresa_id, anio)
);

CREATE TABLE IF NOT EXISTS metodologia (
    id      INTEGER PRIMARY KEY,
    codigo  TEXT NOT NULL UNIQUE,
    nombre  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metodologia_version (
    id              INTEGER PRIMARY KEY,
    metodologia_id  INTEGER NOT NULL REFERENCES metodologia (id),
    version         INTEGER NOT NULL,
    descripcion     TEXT NOT NULL DEFAULT '',
    UNIQUE (metodologia_id, version)
);

CREATE TABLE IF NOT EXISTS calificacion (
    id                      INTEGER PRIMARY KEY,
    empresa_id              INTEGER NOT NULL REFERENCES empresa (id),
    metodologia_version_id  INTEGER NOT NULL REFERENCES metodologia_version (id),
    anio_base               INTEGER NOT NULL,           -- año del estado financiero usado
    score                   REAL NOT NULL CHECK (score BETWEEN 0 AND 100),
    rating                  TEXT NOT NULL,
    ejecutado_por           TEXT NOT NULL,              -- quién
    ejecutado_en            TEXT NOT NULL,              -- cuándo (ISO 8601, UTC)
    input_hash              TEXT NOT NULL,              -- huella de los insumos y la metodología
    detalle_json            TEXT NOT NULL               -- razones y reglas que explican el score
);

CREATE INDEX IF NOT EXISTS ix_calificacion_empresa ON calificacion (empresa_id, ejecutado_en);

-- Trazabilidad: la tabla de calificaciones no se modifica ni se borra.
CREATE TRIGGER IF NOT EXISTS calificacion_no_update
BEFORE UPDATE ON calificacion
BEGIN
    SELECT RAISE(ABORT, 'calificacion es append-only: no se puede modificar');
END;

CREATE TRIGGER IF NOT EXISTS calificacion_no_delete
BEFORE DELETE ON calificacion
BEGIN
    SELECT RAISE(ABORT, 'calificacion es append-only: no se puede borrar');
END;

-- Última calificación vigente de cada empresa (window function ROW_NUMBER).
CREATE VIEW IF NOT EXISTS v_ultima_calificacion AS
SELECT *
FROM (
    SELECT c.*,
           ROW_NUMBER() OVER (
               PARTITION BY c.empresa_id
               ORDER BY c.ejecutado_en DESC, c.id DESC
           ) AS rn
    FROM calificacion c
)
WHERE rn = 1;
