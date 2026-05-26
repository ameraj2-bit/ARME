-- VoltService — 11 tablas MonetDB
-- Orden: staging → dimensiones → hechos → claves foráneas

CREATE TABLE IF NOT EXISTS stg_electric_vehicles (
    vin                      VARCHAR(32),
    county                   VARCHAR(128),
    city                     VARCHAR(128),
    state                    VARCHAR(8),
    postal_code              VARCHAR(16),
    model_year               INTEGER,
    make                     VARCHAR(64),
    model                    VARCHAR(128),
    electric_vehicle_type    VARCHAR(64),
    cafv_eligibility         VARCHAR(128),
    electric_range           INTEGER,
    legislative_district     INTEGER,
    dol_vehicle_id           BIGINT,
    vehicle_location         VARCHAR(256),
    electric_utility         VARCHAR(256),
    census_tract             VARCHAR(32),
    loaded_at                TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim_tiempo (
    id_tiempo        INTEGER NOT NULL PRIMARY KEY,
    anio             INTEGER NOT NULL,
    trimestre        INTEGER,
    semestre         INTEGER,
    etiqueta_anio    VARCHAR(16)
);

CREATE TABLE IF NOT EXISTS dim_ubicacion (
    id_ubicacion           INTEGER NOT NULL PRIMARY KEY,
    county                 VARCHAR(128),
    city                   VARCHAR(128),
    state                  VARCHAR(8),
    postal_code            VARCHAR(16),
    legislative_district   INTEGER,
    census_tract           VARCHAR(32),
    vehicle_location       VARCHAR(256),
    clave_ubicacion        VARCHAR(512) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_vehiculo (
    id_vehiculo              INTEGER NOT NULL PRIMARY KEY,
    make                     VARCHAR(64),
    model                    VARCHAR(128),
    model_year               INTEGER,
    electric_vehicle_type    VARCHAR(64),
    cafv_eligibility         VARCHAR(128),
    clave_vehiculo           VARCHAR(512) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_utility (
    id_utility           INTEGER NOT NULL PRIMARY KEY,
    electric_utility     VARCHAR(256) NOT NULL,
    nombre_normalizado   VARCHAR(256)
);

CREATE TABLE IF NOT EXISTS dim_tipo_tramite (
    id_tipo_tramite  INTEGER NOT NULL PRIMARY KEY,
    nombre           VARCHAR(128) NOT NULL,
    descripcion      VARCHAR(512),
    pb_id            VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS dim_estado_vehiculo (
    id_estado    INTEGER NOT NULL PRIMARY KEY,
    nombre       VARCHAR(128) NOT NULL,
    descripcion  VARCHAR(512),
    pb_id        VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS dim_inspector (
    id_inspector         INTEGER NOT NULL PRIMARY KEY,
    nombres              VARCHAR(128),
    apellidos            VARCHAR(128),
    cedula               VARCHAR(32),
    email                VARCHAR(128),
    telefono             VARCHAR(32),
    fecha_contratacion   DATE,
    id_cargo_ref         VARCHAR(64),
    pb_id                VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS dim_propietario (
    id_propietario   INTEGER NOT NULL PRIMARY KEY,
    nombres          VARCHAR(128),
    apellidos        VARCHAR(128),
    cedula           VARCHAR(32) NOT NULL,
    email            VARCHAR(128),
    telefono         VARCHAR(32),
    direccion        VARCHAR(256),
    fecha_registro   DATE,
    pb_id            VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS fact_flota_electrica (
    id_fact              BIGINT NOT NULL PRIMARY KEY,
    vin                  VARCHAR(32) NOT NULL,
    dol_vehicle_id       BIGINT,
    id_tiempo            INTEGER,
    id_ubicacion         INTEGER,
    id_vehiculo          INTEGER,
    id_marca             INTEGER,
    id_modelo            INTEGER,
    id_tipo_ev           INTEGER,
    id_cafv              INTEGER,
    id_utility           INTEGER,
    electric_range       INTEGER,
    cantidad_vehiculos   INTEGER DEFAULT 1,
    fecha_carga          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_tramite (
    id_fact_tramite      BIGINT NOT NULL PRIMARY KEY,
    id_tramite_negocio   INTEGER,
    fecha_tramite        TIMESTAMP,
    id_tiempo            INTEGER,
    id_tipo_tramite      INTEGER,
    id_estado            INTEGER,
    id_inspector         INTEGER,
    id_propietario       INTEGER,
    vin                  VARCHAR(32),
    id_fact_flota        BIGINT,
    cantidad_tramites    INTEGER DEFAULT 1,
    observaciones        VARCHAR(1024),
    pb_id                VARCHAR(64)
);

ALTER TABLE fact_flota_electrica
    ADD CONSTRAINT fk_fact_flota_tiempo
    FOREIGN KEY (id_tiempo) REFERENCES dim_tiempo (id_tiempo);

ALTER TABLE fact_flota_electrica
    ADD CONSTRAINT fk_fact_flota_ubicacion
    FOREIGN KEY (id_ubicacion) REFERENCES dim_ubicacion (id_ubicacion);

ALTER TABLE fact_flota_electrica
    ADD CONSTRAINT fk_fact_flota_vehiculo
    FOREIGN KEY (id_vehiculo) REFERENCES dim_vehiculo (id_vehiculo);

ALTER TABLE fact_flota_electrica
    ADD CONSTRAINT fk_fact_flota_utility
    FOREIGN KEY (id_utility) REFERENCES dim_utility (id_utility);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_tiempo
    FOREIGN KEY (id_tiempo) REFERENCES dim_tiempo (id_tiempo);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_tipo
    FOREIGN KEY (id_tipo_tramite) REFERENCES dim_tipo_tramite (id_tipo_tramite);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_estado
    FOREIGN KEY (id_estado) REFERENCES dim_estado_vehiculo (id_estado);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_inspector
    FOREIGN KEY (id_inspector) REFERENCES dim_inspector (id_inspector);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_propietario
    FOREIGN KEY (id_propietario) REFERENCES dim_propietario (id_propietario);

ALTER TABLE fact_tramite
    ADD CONSTRAINT fk_fact_tramite_flota
    FOREIGN KEY (id_fact_flota) REFERENCES fact_flota_electrica (id_fact);
