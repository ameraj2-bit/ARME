# Paquete ARME

**ARME** — Agencia Regional de Movilidad Eléctrica.

## Estructura

| Carpeta | Contenido |
|---------|-----------|
| `app.py` | Flask: dashboard, dimensiones, catálogo, padrón/flota, administración |
| `config.py` | Rutas de templates/static y secret key |
| `core/` | `database.py` (MonetDB), `repository.py` (CRUD DW) |
| `etl/` | Pipeline PocketBase → Parquet → MonetDB |
| `padron/` | Metadatos de hechos, sintéticos, `flota_union` |
| `catalogo/` | Metadatos de catálogos |
| `dimensiones/` | Metadatos de dimensiones |
| `modulos/` | Módulos de negocio (stubs → 1.er avance en `propietarios`, `vehiculos`) |
| `web/` | Templates y CSS |

## Ejecutar

```bash
python run_arme.py
```

ETL (rutas antiguas siguen funcionando):

```bash
python etl/run_pipeline.py
# o
python arme/etl/run_pipeline.py
```

## Próximo paso (código)

**1.er avance (25%) — implementado:** `modulos/propietarios` y `modulos/vehiculos`.

- **Propietarios:** menú **Módulos ARME** → CRUD en `/dim/propietario` (misma UI que dimensiones; ya no aparece duplicado bajo Dimensiones).
- **Vehículos:** `/modulos/vehiculos/` — consulta VIN en padrón DOL, alta manual (`origen=manual`), listado de manuales, API JSON (`/api/vin/<vin>`).

Requiere MonetDB en marcha (`docker compose -f docker-compose.monetdb.yml up -d`).
