-- Enlazar flota directamente a catalogos (sin dim_vehiculo en la app)
ALTER TABLE fact_flota_electrica ADD COLUMN id_marca INTEGER;
ALTER TABLE fact_flota_electrica ADD COLUMN id_modelo INTEGER;
ALTER TABLE fact_flota_electrica ADD COLUMN id_tipo_ev INTEGER;
ALTER TABLE fact_flota_electrica ADD COLUMN id_cafv INTEGER;
