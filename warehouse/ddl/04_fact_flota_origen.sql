-- Marca origen de cada fila en flota (etl | sintetico | manual)
ALTER TABLE fact_flota_electrica ADD COLUMN origen VARCHAR(16) DEFAULT 'etl';
