"""Vista lógica: flota ETL (tabla principal) + flota sintética (tabla rápida)."""

SYN_ID_BASE = 1_000_000_000

# Columnas alineadas para UNION ALL (sin id_vehiculo en sintético → NULL)
_FLOTA_COLS = """
    id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility,
    id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range,
    cantidad_vehiculos, fecha_carga, origen
"""

_FLOTA_UNION = f"""
    SELECT
        id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility,
        id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range,
        cantidad_vehiculos, fecha_carga,
        COALESCE(origen, 'etl') AS origen
    FROM fact_flota_electrica
    WHERE COALESCE(origen, 'etl') <> 'sintetico'
    UNION ALL
    SELECT
        id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility,
        id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range,
        cantidad_vehiculos, fecha_carga,
        'sintetico' AS origen
    FROM fact_flota_sintetico
"""


def flota_from_clause() -> str:
    return f"({_FLOTA_UNION}) ft"


def ensure_synthetic_table(conn) -> str | None:
    import os

    ddl = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "warehouse",
        "ddl",
        "05_fact_flota_sintetico.sql",
    )
    from monetdb_conn import execute_sql_file, table_exists  # noqa: WPS433

    try:
        if not table_exists(conn, "fact_flota_sintetico"):
            execute_sql_file(conn, ddl)
        return None
    except Exception as exc:
        return str(exc)
