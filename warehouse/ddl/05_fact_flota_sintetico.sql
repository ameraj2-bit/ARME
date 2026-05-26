-- Tabla ligera para datos sintéticos (sin FK → inserción rápida).
-- Los IDs empiezan en 1_000_000_000 para no chocar con el ETL.

CREATE TABLE IF NOT EXISTS fact_flota_sintetico (
    id_fact              BIGINT NOT NULL PRIMARY KEY,
    vin                  VARCHAR(32) NOT NULL,
    dol_vehicle_id       BIGINT,
    id_tiempo            INTEGER,
    id_ubicacion         INTEGER,
    id_marca             INTEGER,
    id_modelo            INTEGER,
    id_tipo_ev           INTEGER,
    id_cafv              INTEGER,
    id_utility           INTEGER,
    electric_range       INTEGER,
    cantidad_vehiculos   INTEGER DEFAULT 1,
    fecha_carga          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
