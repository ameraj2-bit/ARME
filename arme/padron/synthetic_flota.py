"""Generación y borrado de registros sintéticos en fact_flota_electrica (origen=sintetico)."""
import os
import time

import numpy as np

from arme.core.database import commit_with_retry, get_connection, table_exists

VIN_PREFIX = "SYN"
BATCH_SIZE = int(os.environ.get("SYNTH_BATCH_SIZE", "5000"))
MAX_GENERATE = 200_000
_origen_column_ready = False
_merged_legacy_synth_table = False

_INSERT_COLS = (
    "id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility, "
    "id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range, cantidad_vehiculos, origen"
)


def _sql_literal(val) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, (int, np.integer)):
        return str(int(val))
    s = str(val).replace("'", "''")
    return f"'{s}'"


def _insert_rows_fast(cur, rows: list[tuple]) -> None:
    """INSERT masivo en fact_flota_electrica (menos round-trips que fila a fila)."""
    chunk = int(os.environ.get("SYNTH_SQL_CHUNK", "2000"))
    for start in range(0, len(rows), chunk):
        part = rows[start : start + chunk]
        values = ",".join(
            "(" + ",".join(_sql_literal(v) for v in row) + ",1,'sintetico')" for row in part
        )
        cur.execute(f"INSERT INTO fact_flota_electrica ({_INSERT_COLS}) VALUES {values}")


def _merge_legacy_synth_table(conn) -> None:
    """Si existía fact_flota_sintetico, copia filas a la tabla principal."""
    global _merged_legacy_synth_table
    if _merged_legacy_synth_table or not table_exists(conn, "fact_flota_sintetico"):
        _merged_legacy_synth_table = True
        return
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM fact_flota_sintetico")
    n = int(cur.fetchone()[0])
    if n > 0:
        cur.execute(
            """
            INSERT INTO fact_flota_electrica (
                id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility,
                id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range,
                cantidad_vehiculos, origen
            )
            SELECT
                id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion, id_utility,
                id_marca, id_modelo, id_tipo_ev, id_cafv, electric_range,
                cantidad_vehiculos, 'sintetico'
            FROM fact_flota_sintetico
            """
        )
        cur.execute("DELETE FROM fact_flota_sintetico")
        commit_with_retry(conn)
    _merged_legacy_synth_table = True
    cur.close()


def ensure_origen_column() -> str | None:
    """Columna origen en fact_flota_electrica (solo si falta o hay NULL)."""
    global _origen_column_ready
    if _origen_column_ready:
        return None

    conn = get_connection()
    cur = conn.cursor()
    try:
        if not table_exists(conn, "fact_flota_electrica"):
            return "No existe fact_flota_electrica. Ejecuta el ETL primero."

        cur.execute(
            "SELECT COUNT(*) FROM sys.columns WHERE table_id = "
            "(SELECT id FROM sys.tables WHERE name = 'fact_flota_electrica') "
            "AND name = 'origen'"
        )
        has_col = cur.fetchone()[0] > 0
        if not has_col:
            cur.execute(
                "ALTER TABLE fact_flota_electrica ADD COLUMN origen VARCHAR(16) DEFAULT 'etl'"
            )
            commit_with_retry(conn)
            cur.execute(
                "UPDATE fact_flota_electrica SET origen = 'etl' "
                "WHERE origen IS NULL OR TRIM(CAST(origen AS VARCHAR)) = ''"
            )
            commit_with_retry(conn)
        else:
            cur.execute(
                "SELECT COUNT(*) FROM fact_flota_electrica "
                "WHERE origen IS NULL OR TRIM(CAST(origen AS VARCHAR)) = ''"
            )
            if int(cur.fetchone()[0]) > 0:
                cur.execute(
                    "UPDATE fact_flota_electrica SET origen = 'etl' "
                    "WHERE origen IS NULL OR TRIM(CAST(origen AS VARCHAR)) = ''"
                )
                commit_with_retry(conn)

        _merge_legacy_synth_table(conn)
        _origen_column_ready = True
        return None
    except Exception as exc:
        conn.rollback()
        return str(exc)
    finally:
        cur.close()
        conn.close()


def get_flota_origen_stats() -> tuple[dict, str | None]:
    ensure_origen_column()
    conn = get_connection()
    cur = conn.cursor()
    try:
        stats = {"total": 0, "etl": 0, "sintetico": 0, "manual": 0, "otros": 0}
        cur.execute("SELECT COUNT(*) FROM fact_flota_electrica")
        stats["total"] = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COALESCE(origen, 'etl'), COUNT(*)
            FROM fact_flota_electrica
            GROUP BY COALESCE(origen, 'etl')
            """
        )
        for origen, n in cur.fetchall():
            key = str(origen).lower().strip()
            if key in stats:
                stats[key] = int(n)
            else:
                stats["otros"] += int(n)
        return stats, None
    except Exception as exc:
        return {"total": 0, "etl": 0, "sintetico": 0, "manual": 0, "otros": 0}, str(exc)
    finally:
        cur.close()
        conn.close()


def _load_dimension_pools(cur) -> dict | None:
    pools = {}

    def _ids(sql):
        cur.execute(sql)
        return [int(r[0]) for r in cur.fetchall() if r[0] is not None]

    pools["tiempo"] = _ids("SELECT id_tiempo FROM dim_tiempo")
    pools["ubicacion"] = _ids("SELECT id_ubicacion FROM dim_ubicacion")
    pools["utility"] = _ids("SELECT id_utility FROM dim_utility")
    cur.execute("SELECT id_modelo, id_marca FROM dim_modelo")
    pools["modelo_rows"] = [(int(a), int(b)) for a, b in cur.fetchall() if a is not None]
    pools["tipo_ev"] = _ids("SELECT id_tipo_ev FROM dim_tipo_ev")
    pools["cafv"] = _ids("SELECT id_cafv FROM dim_cafv")

    if not pools["modelo_rows"] or not pools["tiempo"] or not pools["ubicacion"]:
        return None
    return pools


def _next_id_fact(cur) -> int:
    cur.execute("SELECT COALESCE(MAX(id_fact), 0) + 1 FROM fact_flota_electrica")
    return int(cur.fetchone()[0])


def _pick_ids(pool: list[int], n: int) -> np.ndarray:
    arr = np.asarray(pool, dtype=np.int64)
    return arr[np.random.randint(0, arr.size, size=n)]


def _pick_optional(pool: list[int], n: int) -> list:
    if not pool:
        return [None] * n
    return [int(x) for x in _pick_ids(pool, n)]


def _build_rows(count: int, start_id: int, pools: dict) -> list[tuple]:
    n = count
    ids = np.arange(start_id, start_id + n, dtype=np.int64)
    vins = [f"{VIN_PREFIX}{int(i):014d}"[:17] for i in ids]

    modelo = np.asarray(pools["modelo_rows"], dtype=np.int64).reshape(-1, 2)
    ri = np.random.randint(0, modelo.shape[0], size=n)
    id_modelo = modelo[ri, 0]
    id_marca = modelo[ri, 1]

    return list(
        zip(
            ids.tolist(),
            vins,
            np.random.randint(100_000_000, 1_000_000_000, size=n, dtype=np.int64).tolist(),
            _pick_ids(pools["tiempo"], n).tolist(),
            _pick_ids(pools["ubicacion"], n).tolist(),
            _pick_optional(pools["utility"], n),
            id_marca.tolist(),
            id_modelo.tolist(),
            _pick_optional(pools["tipo_ev"], n),
            _pick_optional(pools["cafv"], n),
            np.random.randint(80, 401, size=n, dtype=np.int64).tolist(),
        )
    )


def generate_synthetic_flota(
    count: int,
    progress_callback=None,
) -> tuple[int, str | None]:
    count = max(1, min(int(count), MAX_GENERATE))
    err = ensure_origen_column()
    if err:
        return 0, err

    conn = get_connection()
    cur = conn.cursor()
    try:
        pools = _load_dimension_pools(cur)
        if not pools:
            return (0, "Faltan catálogos o dimensiones. Ejecuta el ETL primero.")

        start_id = _next_id_fact(cur)
        rows = _build_rows(count, start_id, pools)
        total = len(rows)
        t0 = time.time()
        print(
            f"  Generando {total} sintéticos en fact_flota_electrica (lotes SQL de 2000)...",
            flush=True,
        )

        chunk = int(os.environ.get("SYNTH_SQL_CHUNK", "2000"))
        inserted = 0
        for start in range(0, total, chunk):
            _insert_rows_fast(cur, rows[start : start + chunk])
            inserted = min(start + chunk, total)
            if progress_callback:
                progress_callback(inserted, total, time.time() - t0)
            if inserted % 10000 == 0 or inserted == total:
                print(f"    sintéticos: {inserted}/{total} ({100 * inserted // total}%)", flush=True)

        commit_with_retry(conn)
        print(f"  [OK] {inserted} filas con origen=sintetico ({time.time() - t0:.0f}s)", flush=True)
        return inserted, None
    except Exception as exc:
        conn.rollback()
        return 0, str(exc)
    finally:
        cur.close()
        conn.close()


def delete_synthetic_flota() -> tuple[int, str | None]:
    err = ensure_origen_column()
    if err:
        return 0, err

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT COUNT(*) FROM fact_flota_electrica WHERE origen = 'sintetico'"
        )
        to_delete = int(cur.fetchone()[0])
        if to_delete:
            cur.execute(
                """
                DELETE FROM fact_tramite
                WHERE id_fact_flota IN (
                    SELECT id_fact FROM fact_flota_electrica WHERE origen = 'sintetico'
                )
                """
            )
            cur.execute("DELETE FROM fact_flota_electrica WHERE origen = 'sintetico'")
        if table_exists(conn, "fact_flota_sintetico"):
            cur.execute("DELETE FROM fact_flota_sintetico")
        commit_with_retry(conn)
        return to_delete, None
    except Exception as exc:
        conn.rollback()
        return 0, str(exc)
    finally:
        cur.close()
        conn.close()
