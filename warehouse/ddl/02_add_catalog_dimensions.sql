-- Dimensiones de catalogo desglosadas
CREATE TABLE IF NOT EXISTS dim_marca (
    id_marca           INTEGER NOT NULL PRIMARY KEY,
    nombre             VARCHAR(128) NOT NULL,
    nombre_normalizado VARCHAR(128),
    descripcion        VARCHAR(512)
);

CREATE TABLE IF NOT EXISTS dim_tipo_ev (
    id_tipo_ev    INTEGER NOT NULL PRIMARY KEY,
    nombre        VARCHAR(256) NOT NULL,
    descripcion   VARCHAR(512)
);

CREATE TABLE IF NOT EXISTS dim_cafv (
    id_cafv       INTEGER NOT NULL PRIMARY KEY,
    nombre        VARCHAR(512) NOT NULL,
    descripcion   VARCHAR(512)
);

CREATE TABLE IF NOT EXISTS dim_modelo (
    id_modelo     INTEGER NOT NULL PRIMARY KEY,
    id_marca      INTEGER,
    nombre        VARCHAR(128) NOT NULL,
    descripcion   VARCHAR(512)
);
