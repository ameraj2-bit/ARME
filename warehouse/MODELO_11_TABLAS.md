# Modelo de datos — 11 tablas (MonetDB)

VoltService trata el dataset de flota eléctrica como activo analítico: **PocketBase → Parquet → MonetDB → estrella → CRUD**.

## Resumen

| # | Tabla | Tipo | Rol |
|---|--------|------|-----|
| 1 | `stg_electric_vehicles` | Staging | Copia cruda post-Parquet (trazabilidad ETL) |
| 2 | `dim_tiempo` | Dimensión | Año / trimestre / semestre (desde `model_year` o fecha de trámite) |
| 3 | `dim_ubicacion` | Dimensión | County, city, state, postal, distrito, tract |
| 4 | `dim_vehiculo` | Dimensión | Marca, modelo, año, tipo EV, elegibilidad CAFV |
| 5 | `dim_utility` | Dimensión | Empresa eléctrica |
| 6 | `dim_tipo_tramite` | Dimensión | Catálogo PB `tipo_tramite` |
| 7 | `dim_estado_vehiculo` | Dimensión | Catálogo PB `estado_vehiculo` |
| 8 | `dim_inspector` | Dimensión | Inspectores (PB `inspector`) |
| 9 | `dim_propietario` | Dimensión | Propietarios (PB `propietario`) |
| 10 | `fact_flota_electrica` | **Hecho** | Grano: **1 fila = 1 vehículo del dataset**; medida: `electric_range`, `cantidad_vehiculos` |
| 11 | `fact_tramite` | **Hecho** | Grano: **1 fila = 1 trámite**; medida: `cantidad_tramites` |

**Conteo:** 1 + 7 + 2 = **11 tablas**.

## Diagrama estrella (simplificado)

```
                    dim_tiempo
                         │
    dim_ubicacion ── fact_flota_electrica ── dim_vehiculo
                         │                      │
                  dim_utility              dim_utility
                         │
                    fact_tramite ──┬── dim_tipo_tramite
                                   ├── dim_estado_vehiculo
                                   ├── dim_inspector
                                   └── dim_propietario

stg_electric_vehicles  →  (ETL)  →  dimensiones + fact_flota_electrica
PB tramite / catálogos →  (ETL)  →  dims 6–9 + fact_tramite
```

## Origen de datos

| Tabla | Fuente principal |
|--------|------------------|
| `stg_*` | Archivo `.parquet` en `data/stage/` (tras extraer `electric_vehicles` de PocketBase) |
| `dim_ubicacion`, `dim_vehiculo`, `dim_utility`, `dim_tiempo` | Derivadas de staging (valores distintos + surrogate keys) |
| `dim_tipo_tramite`, `dim_estado_vehiculo`, `dim_inspector`, `dim_propietario` | Colecciones homónimas en PocketBase |
| `fact_flota_electrica` | Staging + FKs a dims 2–5 |
| `fact_tramite` | Colección `tramite` en PocketBase + enlace opcional a `fact_flota_electrica` por VIN |

## CRUD (requisito 5)

Interfaces Flask sobre MonetDB (`pymonetdb`), una por dimensión (7) y consulta/alta sobre ambos hechos.

## DDL

Ejecutar en MonetDB:

```bash
mclient -u monetdb -d voltservice_dw -s "warehouse/ddl/01_create_11_tablas.sql"
```

(Ajusta usuario y nombre de base según tu asignación.)
