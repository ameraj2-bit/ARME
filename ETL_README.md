# ARME / VoltService — Pipeline (indicaciones 1 a 5)

> El código ETL y la app viven en el paquete `arme/`. Los scripts en `etl/` delegan ahí por compatibilidad.

## Requisitos

```bash
pip install -r requirements-dw.txt
```

Copia `.env.example` → `.env` y configura:

- `PB_EMAIL`, `PB_PASSWORD` (PocketBase)
- `MONETDB_HOST`, `MONETDB_PORT`, `MONETDB_DATABASE`, `MONETDB_USER`, `MONETDB_PASSWORD`

### MonetDB con Docker

```bash
docker compose -f docker-compose.monetdb.yml up -d
docker ps
```

En `.env`: `MONETDB_HOST=localhost` y `MONETDB_PORT` = puerto publicado (ej. `50000`).

Los scripts Python se ejecutan **en tu PC** (PowerShell, carpeta del proyecto); se conectan al contenedor por ese puerto.

`mclient` no hace falta: usa `python etl/00_drop_monetdb.py` y `python etl/03_load_monetdb.py`.

## Indicación 1 — Extraer desde PocketBase

```bash
python etl/01_extract_pocketbase.py
```

Salida: `data/raw/*.json` (electric_vehicles, tipo_tramite, estado_vehiculo, inspector, propietario, tramite).

## Indicación 2 — Convertir a Parquet

```bash
python etl/02_to_parquet.py
```

Salida: `data/stage/*.parquet`

## Indicación 3 y 4 — Cargar a MonetDB (dimensiones + hechos)

```bash
python etl/03_load_monetdb.py
```

**Más rápido:** el script usa lotes de 20 000 filas por defecto. En `.env` puedes subir `ETL_BATCH_SIZE=30000` si tienes RAM libre. Prueba rápida (sin cargar todo): `ETL_MAX_ROWS=50000`.

Crea las tablas (staging, dimensiones, catálogos marca/modelo/tipo EV/CAFV, hechos) y carga los datos. La flota enlaza directamente a los catálogos.

Todo el pipeline:

```bash
python etl/run_pipeline.py
```

### Base ya cargada (añadir columnas de catálogo en flota)

Si cargaste antes de tener `id_marca`, `id_modelo`, etc. en `fact_flota_electrica`:

```bash
python etl/07_migrate_fact_catalog_fks.py
```

## Indicación 5 — CRUD

```bash
python run_arme.py
```

(`python dw_app.py` sigue funcionando como alias.)

Abre http://127.0.0.1:5051/ — CRUD de dimensiones operativas, módulo **Catálogo** (marca, tipo EV, CAFV, modelo) y flota/trámites.

- **Flota eléctrica**: alta y edición con marca, modelo, tipo EV y CAFV (sin dimensión “Vehículo” en el menú).
- **Catálogo**: http://127.0.0.1:5051/catalogo

## Tablas principales en MonetDB

| Área | Tablas |
|------|--------|
| Staging | stg_electric_vehicles |
| Dimensiones | dim_tiempo, dim_ubicacion, dim_utility, dim_tipo_tramite, dim_estado_vehiculo, dim_inspector, dim_propietario |
| Catálogo vehículo | dim_marca, dim_modelo, dim_tipo_ev, dim_cafv |
| Hechos | fact_flota_electrica, fact_tramite |

`dim_vehiculo` puede existir por compatibilidad del ETL histórico; la aplicación DW no la expone en el menú.
