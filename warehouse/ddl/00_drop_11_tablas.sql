-- Borra las 11 tablas (orden inverso: hechos → dimensiones → staging)
-- Usar solo si un DDL anterior quedó a medias: mclient -d ev_reg_dw < warehouse/ddl/00_drop_11_tablas.sql

DROP TABLE IF EXISTS fact_tramite;
DROP TABLE IF EXISTS fact_flota_electrica;
DROP TABLE IF EXISTS stg_electric_vehicles;
DROP TABLE IF EXISTS dim_propietario;
DROP TABLE IF EXISTS dim_inspector;
DROP TABLE IF EXISTS dim_estado_vehiculo;
DROP TABLE IF EXISTS dim_tipo_tramite;
DROP TABLE IF EXISTS dim_utility;
DROP TABLE IF EXISTS dim_vehiculo;
DROP TABLE IF EXISTS dim_ubicacion;
DROP TABLE IF EXISTS dim_tiempo;
