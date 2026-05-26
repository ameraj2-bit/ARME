"""Acceso a MonetDB para CRUD del data warehouse."""
import math
from datetime import datetime

from arme.core.database import get_connection

PER_PAGE_DEFAULT = 20


def _rows_to_dicts(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _where_sql(search_col: str | None, search: str) -> tuple[str, tuple]:
    if search and search_col:
        return f" WHERE CAST({search_col} AS VARCHAR) LIKE %s", (f"%{search}%",)
    return "", ()


def _where_sql_multi(search_cols: list[str] | None, search: str) -> tuple[str, tuple]:
    """
    Búsqueda por varias columnas. Varios términos (ej. nombre + apellido) se exigen todos (AND);
    cada término puede coincidir en cualquier campo (OR), incluido 'nombres apellidos' juntos.
    """
    if not search or not search_cols:
        return "", ()
    tokens = [t.strip() for t in search.split() if t.strip()]
    if not tokens:
        return "", ()

    has_nombre = "nombres" in search_cols and "apellidos" in search_cols
    token_clauses = []
    params: list = []

    for token in tokens:
        like = f"%{token}%"
        parts = [f"CAST({col} AS VARCHAR) LIKE %s" for col in search_cols]
        params.extend([like] * len(search_cols))
        if has_nombre:
            parts.append(
                "(CAST(nombres AS VARCHAR) || ' ' || CAST(apellidos AS VARCHAR)) LIKE %s"
            )
            params.append(like)
        token_clauses.append("(" + " OR ".join(parts) + ")")

    return " WHERE " + " AND ".join(token_clauses), tuple(params)


def count_table(
    table: str,
    search_col: str | None = None,
    search: str = "",
    search_cols: list[str] | None = None,
) -> tuple[int, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        if search_cols:
            where, params = _where_sql_multi(search_cols, search)
        else:
            where, params = _where_sql(search_col, search)
        cur.execute(f"SELECT COUNT(*) FROM {table}{where}", params)
        row = cur.fetchone()
        return int(row[0]) if row else 0, None
    except Exception as exc:
        return 0, str(exc)
    finally:
        cur.close()
        conn.close()


def _count_fact_tramite(search: str = "") -> tuple[int, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        if search:
            cur.execute(
                """SELECT COUNT(*) FROM fact_tramite ft
                   WHERE CAST(ft.vin AS VARCHAR) LIKE %s
                      OR CAST(ft.id_fact_tramite AS VARCHAR) LIKE %s""",
                (f"%{search}%", f"%{search}%"),
            )
        else:
            cur.execute("SELECT COUNT(*) FROM fact_tramite")
        return int(cur.fetchone()[0]), None
    except Exception as exc:
        return 0, str(exc)
    finally:
        cur.close()
        conn.close()


def _count_fact_flota(search: str = "") -> tuple[int, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        if search:
            like = f"%{search}%"
            cur.execute(
                """
                SELECT COUNT(*) FROM fact_flota_electrica ft
                LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
                LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
                WHERE CAST(ft.vin AS VARCHAR) LIKE %s
                   OR CAST(dm.nombre AS VARCHAR) LIKE %s
                   OR CAST(dmo.nombre AS VARCHAR) LIKE %s
                """,
                (like, like, like),
            )
        else:
            cur.execute("SELECT COUNT(*) FROM fact_flota_electrica")
        return int(cur.fetchone()[0]), None
    except Exception as exc:
        return 0, str(exc)
    finally:
        cur.close()
        conn.close()


def list_fact_flota_page(
    page: int = 1,
    per_page: int = PER_PAGE_DEFAULT,
    search: str = "",
) -> tuple[list[dict], int, str | None]:
    page = max(1, page)
    offset = (page - 1) * per_page
    total, err = _count_fact_flota(search)
    if err:
        return [], 0, err

    conn = get_connection()
    cur = conn.cursor()
    try:
        if search:
            where = """
                WHERE CAST(ft.vin AS VARCHAR) LIKE %s
                   OR CAST(dm.nombre AS VARCHAR) LIKE %s
                   OR CAST(dmo.nombre AS VARCHAR) LIKE %s
            """
            params: tuple = (f"%{search}%", f"%{search}%", f"%{search}%", per_page, offset)
        else:
            where = ""
            params = (per_page, offset)

        sql = f"""
            SELECT ft.id_fact, ft.vin, ft.electric_range, ft.id_tiempo,
                   COALESCE(ft.origen, 'etl') AS origen,
                   COALESCE(dm.nombre, '—') AS marca_nombre,
                   COALESCE(dmo.nombre, '—') AS modelo_nombre,
                   COALESCE(dte.nombre, '—') AS tipo_ev_nombre,
                   COALESCE(du.electric_utility, '—') AS utility_nombre,
                   COALESCE(dub.city || ', ' || dub.state, '—') AS ubicacion_label
            FROM fact_flota_electrica ft
            LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
            LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
            LEFT JOIN dim_tipo_ev dte ON dte.id_tipo_ev = ft.id_tipo_ev
            LEFT JOIN dim_utility du ON du.id_utility = ft.id_utility
            LEFT JOIN dim_ubicacion dub ON dub.id_ubicacion = ft.id_ubicacion
            {where}
            ORDER BY ft.id_fact DESC
            LIMIT %s OFFSET %s
        """
        cur.execute(sql, params)
        return _rows_to_dicts(cur), total, None
    except Exception as exc:
        return [], total, str(exc)
    finally:
        cur.close()
        conn.close()


def list_fact_tramite_page(
    page: int = 1,
    per_page: int = PER_PAGE_DEFAULT,
    search: str = "",
) -> tuple[list[dict], int, str | None]:
    """Lista trámites con nombres de tipo y estado (join a dimensiones)."""
    page = max(1, page)
    offset = (page - 1) * per_page
    total, err = _count_fact_tramite(search)
    if err:
        return [], 0, err

    conn = get_connection()
    cur = conn.cursor()
    try:
        if search:
            where = """WHERE CAST(ft.vin AS VARCHAR) LIKE %s
                         OR CAST(ft.id_fact_tramite AS VARCHAR) LIKE %s"""
            params: tuple = (f"%{search}%", f"%{search}%", per_page, offset)
        else:
            where = ""
            params = (per_page, offset)

        sql = f"""
            SELECT ft.id_fact_tramite, ft.fecha_tramite, ft.vin,
                   COALESCE(dt.nombre, '—') AS tipo_nombre,
                   COALESCE(de.nombre, '—') AS estado_nombre,
                   COALESCE(di.nombres || ' ' || di.apellidos, '—') AS inspector_nombre,
                   ft.cantidad_tramites
            FROM fact_tramite ft
            LEFT JOIN dim_tipo_tramite dt ON dt.id_tipo_tramite = ft.id_tipo_tramite
            LEFT JOIN dim_estado_vehiculo de ON de.id_estado = ft.id_estado
            LEFT JOIN dim_inspector di ON di.id_inspector = ft.id_inspector
            {where}
            ORDER BY ft.id_fact_tramite DESC
            LIMIT %s OFFSET %s
        """
        cur.execute(sql, params)
        return _rows_to_dicts(cur), total, None
    except Exception as exc:
        return [], total, str(exc)
    finally:
        cur.close()
        conn.close()


def list_table_page(
    table: str,
    order_by: str,
    page: int = 1,
    per_page: int = PER_PAGE_DEFAULT,
    search_col: str | None = None,
    search: str = "",
    search_cols: list[str] | None = None,
) -> tuple[list[dict], int, str | None]:
    """Retorna (filas, total_registros, error)."""
    page = max(1, page)
    offset = (page - 1) * per_page
    total, err = count_table(table, search_col, search, search_cols=search_cols)
    if err:
        return [], 0, err

    conn = get_connection()
    cur = conn.cursor()
    try:
        if search_cols:
            where, params = _where_sql_multi(search_cols, search)
        else:
            where, params = _where_sql(search_col, search)
        sql = f"SELECT * FROM {table}{where} ORDER BY {order_by} LIMIT %s OFFSET %s"
        cur.execute(sql, params + (per_page, offset))
        return _rows_to_dicts(cur), total, None
    except Exception as exc:
        return [], total, str(exc)
    finally:
        cur.close()
        conn.close()


def list_table(table: str, order_by: str, limit: int = 200, search_col: str | None = None, search: str = ""):
    rows, _, err = list_table_page(table, order_by, page=1, per_page=limit, search_col=search_col, search=search)
    return rows, err


def list_all_rows(table: str, order_by: str) -> tuple[list[dict], str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT * FROM {table} ORDER BY {order_by}")
        return _rows_to_dicts(cur), None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def get_by_pk(table: str, pk: str, pk_val):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT * FROM {table} WHERE {pk} = %s", (pk_val,))
        row = cur.fetchone()
        if not row:
            return None, None
        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row)), None
    except Exception as exc:
        return None, str(exc)
    finally:
        cur.close()
        conn.close()


def insert_row(table: str, columns: list[str], values: list):
    conn = get_connection()
    cur = conn.cursor()
    try:
        ph = ", ".join(["%s"] * len(columns))
        cols = ", ".join(columns)
        cur.execute(f"INSERT INTO {table} ({cols}) VALUES ({ph})", values)
        conn.commit()
        return True, None
    except Exception as exc:
        conn.rollback()
        return False, str(exc)
    finally:
        cur.close()
        conn.close()


def update_row(table: str, pk: str, pk_val, columns: list[str], values: list):
    conn = get_connection()
    cur = conn.cursor()
    try:
        sets = ", ".join(f"{c}=%s" for c in columns)
        cur.execute(f"UPDATE {table} SET {sets} WHERE {pk}=%s", values + [pk_val])
        conn.commit()
        return True, None
    except Exception as exc:
        conn.rollback()
        return False, str(exc)
    finally:
        cur.close()
        conn.close()


def delete_by_pk(table: str, pk: str, pk_val):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"DELETE FROM {table} WHERE {pk}=%s", (pk_val,))
        conn.commit()
        return True, None
    except Exception as exc:
        conn.rollback()
        return False, str(exc)
    finally:
        cur.close()
        conn.close()


def next_pk(table: str, pk: str) -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT COALESCE(MAX({pk}), 0) + 1 FROM {table}")
        row = cur.fetchone()
        return int(row[0]) if row else 1
    finally:
        cur.close()
        conn.close()


def get_dashboard_stats() -> tuple[dict, str | None]:
    stats = {
        "vehiculos": 0,
        "propietarios": 0,
        "tramites": 0,
        "inspectores": 0,
    }
    queries = {
        "vehiculos": "SELECT COUNT(*) FROM fact_flota_electrica",
        "propietarios": "SELECT COUNT(*) FROM dim_propietario",
        "tramites": "SELECT COUNT(*) FROM fact_tramite",
        "inspectores": "SELECT COUNT(*) FROM dim_inspector",
    }
    conn = get_connection()
    cur = conn.cursor()
    try:
        for key, sql in queries.items():
            cur.execute(sql)
            stats[key] = int(cur.fetchone()[0])
        return stats, None
    except Exception as exc:
        return stats, str(exc)
    finally:
        cur.close()
        conn.close()


def get_recent_flota(limit: int = 10) -> tuple[list[dict], str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"""
            SELECT ft.id_fact, ft.vin, ft.electric_range, ft.id_tiempo,
                   COALESCE(dm.nombre, '—') AS marca_nombre,
                   COALESCE(dmo.nombre, '—') AS modelo_nombre,
                   ft.fecha_carga
            FROM fact_flota_electrica ft
            LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
            LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
            ORDER BY ft.id_fact DESC
            LIMIT {int(limit)}
            """
        )
        return _rows_to_dicts(cur), None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def _display_val(val) -> str:
    if val is None:
        return "—"
    if hasattr(val, "isoformat"):
        try:
            return val.strftime("%Y-%m-%d %H:%M") if hasattr(val, "hour") else val.isoformat()[:10]
        except Exception:
            return str(val)
    return str(val)


def _display_rows(pairs: list[tuple[str, object]]) -> list[dict]:
    return [{"label": label, "value": _display_val(val)} for label, val in pairs]


def get_fact_flota_detalle_rows(id_fact: int) -> tuple[list[dict], str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT ft.id_fact, ft.vin, ft.dol_vehicle_id, ft.electric_range,
                   ft.cantidad_vehiculos, ft.fecha_carga, COALESCE(ft.origen, 'etl') AS origen,
                   COALESCE(dt.etiqueta_anio, CAST(dt.anio AS VARCHAR), '—') AS tiempo_label,
                   COALESCE(
                       NULLIF(TRIM(COALESCE(dub.city, '') || ', ' || COALESCE(dub.state, '')), ','),
                       '—'
                   ) AS ubicacion_label,
                   COALESCE(dub.county, '') AS county_label,
                   COALESCE(du.electric_utility, '—') AS utility_label,
                   COALESCE(dm.nombre, '—') AS marca_label,
                   COALESCE(dmo.nombre, '—') AS modelo_label,
                   COALESCE(dte.nombre, '—') AS tipo_ev_label,
                   COALESCE(dc.nombre, '—') AS cafv_label
            FROM fact_flota_electrica ft
            LEFT JOIN dim_tiempo dt ON dt.id_tiempo = ft.id_tiempo
            LEFT JOIN dim_ubicacion dub ON dub.id_ubicacion = ft.id_ubicacion
            LEFT JOIN dim_utility du ON du.id_utility = ft.id_utility
            LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
            LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
            LEFT JOIN dim_tipo_ev dte ON dte.id_tipo_ev = ft.id_tipo_ev
            LEFT JOIN dim_cafv dc ON dc.id_cafv = ft.id_cafv
            WHERE ft.id_fact = %s
            """,
            (id_fact,),
        )
        row = cur.fetchone()
        if not row:
            return [], "Registro no encontrado."
        cols = [d[0] for d in cur.description]
        r = dict(zip(cols, row))
        ubic = r["ubicacion_label"]
        if r.get("county_label"):
            ubic = f"{ubic} ({r['county_label']})" if ubic != "—" else r["county_label"]
        pairs = [
            ("ID registro", r["id_fact"]),
            ("VIN", r["vin"]),
            ("DOL vehicle ID", r["dol_vehicle_id"]),
            ("Año", r["tiempo_label"]),
            ("Ubicación", ubic),
            ("Empresa eléctrica", r["utility_label"]),
            ("Marca", r["marca_label"]),
            ("Modelo", r["modelo_label"]),
            ("Tipo EV", r["tipo_ev_label"]),
            ("Elegibilidad CAFV", r["cafv_label"]),
            ("Rango eléctrico (mi)", r["electric_range"]),
            ("Cantidad", r["cantidad_vehiculos"]),
            ("Origen", r.get("origen", "—")),
            ("Fecha de carga", r["fecha_carga"]),
        ]
        return _display_rows(pairs), None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def get_fact_tramite_detalle_rows(id_fact_tramite: int) -> tuple[list[dict], str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT ft.id_fact_tramite, ft.fecha_tramite, ft.vin, ft.observaciones,
                   ft.cantidad_tramites, ft.id_fact_flota,
                   COALESCE(ff.vin, '—') AS flota_vin_label,
                   COALESCE(dt.nombre, '—') AS tipo_label,
                   COALESCE(de.nombre, '—') AS estado_label,
                   COALESCE(
                       NULLIF(TRIM(COALESCE(di.nombres, '') || ' ' || COALESCE(di.apellidos, '')), ''),
                       '—'
                   ) AS inspector_label,
                   COALESCE(
                       NULLIF(
                           TRIM(COALESCE(dp.nombres, '') || ' ' || COALESCE(dp.apellidos, '')
                                || CASE WHEN dp.cedula IS NOT NULL THEN ' (' || dp.cedula || ')' ELSE '' END),
                           ''
                       ),
                       '—'
                   ) AS propietario_label,
                   COALESCE(CAST(dti.anio AS VARCHAR), CAST(ft.id_tiempo AS VARCHAR), '—') AS tiempo_label
            FROM fact_tramite ft
            LEFT JOIN dim_tipo_tramite dt ON dt.id_tipo_tramite = ft.id_tipo_tramite
            LEFT JOIN dim_estado_vehiculo de ON de.id_estado = ft.id_estado
            LEFT JOIN dim_inspector di ON di.id_inspector = ft.id_inspector
            LEFT JOIN dim_propietario dp ON dp.id_propietario = ft.id_propietario
            LEFT JOIN dim_tiempo dti ON dti.id_tiempo = ft.id_tiempo
            LEFT JOIN fact_flota_electrica ff ON ff.id_fact = ft.id_fact_flota
            WHERE ft.id_fact_tramite = %s
            """,
            (id_fact_tramite,),
        )
        row = cur.fetchone()
        if not row:
            return [], "Registro no encontrado."
        cols = [d[0] for d in cur.description]
        r = dict(zip(cols, row))
        pairs = [
            ("ID trámite", r["id_fact_tramite"]),
            ("Fecha", r["fecha_tramite"]),
            ("VIN", r["vin"]),
            ("Tipo de trámite", r["tipo_label"]),
            ("Estado del vehículo", r["estado_label"]),
            ("Inspector", r["inspector_label"]),
            ("Propietario", r["propietario_label"]),
            ("Año", r["tiempo_label"]),
            ("Vehículo en flota (VIN)", r["flota_vin_label"]),
            ("Observaciones", r["observaciones"]),
            ("Cantidad", r["cantidad_tramites"]),
        ]
        return _display_rows(pairs), None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def get_tramite_operativo_detalle_rows(
    id_fact_flota: int, vin: str | None = None
) -> tuple[list[dict], str | None]:
    tram, err = get_tramite_operativo_for_flota(id_fact_flota, vin)
    if err or not tram:
        return [], err
    return get_fact_tramite_detalle_rows(int(tram["id_fact_tramite"]))


def _dim_id_by_nombre(table: str, pk: str, nombre_col: str, *candidates: str) -> int | None:
    conn = get_connection()
    cur = conn.cursor()
    try:
        for cand in candidates:
            cur.execute(
                f"SELECT {pk} FROM {table} WHERE LOWER({nombre_col}) LIKE %s ORDER BY {pk} LIMIT 1",
                (f"%{cand.lower()}%",),
            )
            row = cur.fetchone()
            if row:
                return int(row[0])
        return None
    finally:
        cur.close()
        conn.close()


def get_tramite_operativo_for_flota(id_fact_flota: int, vin: str | None = None) -> tuple[dict | None, str | None]:
    """Último trámite ligado a la flota (por id_fact_flota o VIN)."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT * FROM fact_tramite
            WHERE id_fact_flota = %s
               OR (vin = %s AND %s IS NOT NULL)
            ORDER BY
                CASE WHEN id_fact_flota = %s THEN 0 ELSE 1 END,
                id_fact_tramite DESC
            LIMIT 1
            """,
            (id_fact_flota, vin, vin, id_fact_flota),
        )
        row = cur.fetchone()
        if not row:
            return None, None
        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row)), None
    except Exception as exc:
        return None, str(exc)
    finally:
        cur.close()
        conn.close()


def _default_inspector_id() -> int | None:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id_inspector FROM dim_inspector ORDER BY id_inspector LIMIT 1")
        row = cur.fetchone()
        return int(row[0]) if row else None
    finally:
        cur.close()
        conn.close()


def assign_propietario_to_flota(
    id_fact_flota: int, vin: str, id_propietario: int
) -> str | None:
    """Vincula un propietario al trámite operativo del vehículo (crea trámite si no existe)."""
    vin_norm = (vin or "").strip().upper()
    existing, err = get_tramite_operativo_for_flota(id_fact_flota, vin_norm or None)
    if err:
        return err
    if existing:
        vin_use = vin_norm or str(existing.get("vin") or "").strip().upper()
        return save_tramite_operativo_from_flota(
            id_fact_flota=id_fact_flota,
            vin=vin_use,
            id_inspector=int(existing["id_inspector"]),
            id_propietario=id_propietario,
            id_tipo_tramite=existing.get("id_tipo_tramite"),
            id_estado=existing.get("id_estado"),
            observaciones=existing.get("observaciones"),
            id_tiempo=existing.get("id_tiempo"),
            is_new_flota=False,
        )
    id_inspector = _default_inspector_id()
    if not id_inspector:
        return "No hay inspectores registrados; agregue uno en Dimensiones."
    return save_tramite_operativo_from_flota(
        id_fact_flota=id_fact_flota,
        vin=vin_norm,
        id_inspector=id_inspector,
        id_propietario=id_propietario,
        is_new_flota=True,
    )


def save_tramite_operativo_from_flota(
    *,
    id_fact_flota: int,
    vin: str,
    id_inspector: int,
    id_propietario: int | None = None,
    id_tipo_tramite: int | None = None,
    id_estado: int | None = None,
    observaciones: str | None = None,
    id_tiempo: int | None = None,
    is_new_flota: bool = False,
) -> str | None:
    """
    Crea o actualiza el trámite operativo asociado a un alta/edición de flota.
    Los datos del inspector viven en fact_tramite, no en fact_flota_electrica.
    """
    id_tipo = id_tipo_tramite or _dim_id_by_nombre(
        "dim_tipo_tramite", "id_tipo_tramite", "nombre", "registro nuevo", "registro"
    )
    id_estado = id_estado or _dim_id_by_nombre(
        "dim_estado_vehiculo", "id_estado", "nombre", "activo"
    )
    if not id_tipo:
        id_tipo = 1
    if not id_estado:
        id_estado = 1

    existing, err = get_tramite_operativo_for_flota(id_fact_flota, vin)
    if err:
        return err

    now = datetime.now()
    id_tiempo_val = id_tiempo or now.year

    conn = get_connection()
    cur = conn.cursor()
    try:
        if existing and not is_new_flota:
            cur.execute(
                """
                UPDATE fact_tramite SET
                    vin = %s,
                    id_fact_flota = %s,
                    id_inspector = %s,
                    id_propietario = %s,
                    id_tipo_tramite = %s,
                    id_estado = %s,
                    id_tiempo = %s,
                    observaciones = %s,
                    fecha_tramite = %s
                WHERE id_fact_tramite = %s
                """,
                (
                    vin,
                    id_fact_flota,
                    id_inspector,
                    id_propietario,
                    id_tipo,
                    id_estado,
                    id_tiempo_val,
                    observaciones,
                    now,
                    existing["id_fact_tramite"],
                ),
            )
        else:
            new_id = next_pk("fact_tramite", "id_fact_tramite")
            cur.execute(
                """
                INSERT INTO fact_tramite (
                    id_fact_tramite, id_tramite_negocio, fecha_tramite, id_tiempo,
                    id_tipo_tramite, id_estado, id_inspector, id_propietario,
                    vin, id_fact_flota, cantidad_tramites, observaciones
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, %s)
                """,
                (
                    new_id,
                    new_id,
                    now,
                    id_tiempo_val,
                    id_tipo,
                    id_estado,
                    id_inspector,
                    id_propietario,
                    vin,
                    id_fact_flota,
                    observaciones,
                ),
            )
        conn.commit()
        return None
    except Exception as exc:
        conn.rollback()
        return str(exc)
    finally:
        cur.close()
        conn.close()


def pagination_info(total: int, page: int, per_page: int) -> dict:
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, page), total_pages)
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
    }
