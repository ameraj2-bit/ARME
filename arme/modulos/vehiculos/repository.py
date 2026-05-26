"""Consulta VIN en padrón DOL (fact_flota_electrica) y altas manuales."""
from arme.core.database import get_connection
from arme.core.repository import (
    PER_PAGE_DEFAULT,
    _rows_to_dicts,
    get_by_pk,
    get_fact_flota_detalle_rows,
    get_tramite_operativo_for_flota,
    pagination_info,
)


def normalize_vin(vin: str) -> str:
    return (vin or "").strip().upper()


def vin_exists(vin: str, excluir_id_fact: int | None = None) -> tuple[bool, str | None]:
    vin_norm = normalize_vin(vin)
    if not vin_norm:
        return False, None
    try:
        conn = get_connection()
        cur = conn.cursor()
        if excluir_id_fact:
            cur.execute(
                """
                SELECT 1 FROM fact_flota_electrica
                WHERE UPPER(TRIM(vin)) = %s AND id_fact <> %s
                LIMIT 1
                """,
                (vin_norm, excluir_id_fact),
            )
        else:
            cur.execute(
                """
                SELECT 1 FROM fact_flota_electrica
                WHERE UPPER(TRIM(vin)) = %s
                LIMIT 1
                """,
                (vin_norm,),
            )
        found = cur.fetchone() is not None
        cur.close()
        conn.close()
        return found, None
    except Exception as exc:
        return False, str(exc)


def get_flota_by_vin(vin: str) -> tuple[dict | None, str | None]:
    vin_norm = normalize_vin(vin)
    if not vin_norm:
        return None, None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id_fact, vin, COALESCE(origen, 'etl') AS origen
            FROM fact_flota_electrica
            WHERE UPPER(TRIM(vin)) = %s
            ORDER BY id_fact DESC
            LIMIT 1
            """,
            (vin_norm,),
        )
        row = cur.fetchone()
        if not row:
            cur.close()
            conn.close()
            return None, None
        cols = [d[0] for d in cur.description]
        result = dict(zip(cols, row))
        cur.close()
        conn.close()
        return result, None
    except Exception as exc:
        return None, str(exc)


def consulta_padron_vin(vin: str) -> tuple[dict | None, str | None]:
    """
    Consulta integral por VIN en el padrón DOL (MonetDB).
    Retorna dict con detail_rows, origen, id_fact, propietario, tramite_resumen o None si no existe.
    """
    flota, err = get_flota_by_vin(vin)
    if err:
        return None, err
    if not flota:
        return None, None

    id_fact = flota["id_fact"]
    detail_rows, err_d = get_fact_flota_detalle_rows(id_fact)
    if err_d:
        return None, err_d

    tram, _ = get_tramite_operativo_for_flota(id_fact, flota.get("vin"))
    propietario = None
    if tram and tram.get("id_propietario"):
        propietario, _ = get_by_pk("dim_propietario", "id_propietario", tram["id_propietario"])

    return {
        "id_fact": id_fact,
        "vin": flota["vin"],
        "origen": flota.get("origen", "etl"),
        "detail_rows": detail_rows,
        "propietario": propietario,
        "tramite": tram,
    }, None


def list_manual_flota(
    search: str = "",
    page: int = 1,
    per_page: int = PER_PAGE_DEFAULT,
) -> tuple[list[dict], int, str | None]:
    page = max(1, page)
    offset = (page - 1) * per_page
    where = " WHERE COALESCE(origen, 'etl') = 'manual'"
    params: list = []
    if search:
        where += " AND CAST(vin AS VARCHAR) LIKE %s"
        params.append(f"%{search}%")

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM fact_flota_electrica{where}", tuple(params))
        total = int(cur.fetchone()[0])

        cur.execute(
            f"""
            SELECT ft.id_fact, ft.vin, ft.electric_range, ft.id_tiempo, ft.fecha_carga,
                   COALESCE(dm.nombre, '—') AS marca_nombre,
                   COALESCE(dmo.nombre, '—') AS modelo_nombre
            FROM fact_flota_electrica ft
            LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
            LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
            {where}
            ORDER BY ft.id_fact DESC
            LIMIT %s OFFSET %s
            """,
            tuple(params) + (per_page, offset),
        )
        rows = _rows_to_dicts(cur)
        cur.close()
        conn.close()
        return rows, total, None
    except Exception as exc:
        return [], 0, str(exc)


def pager(total: int, page: int, per_page: int) -> dict:
    return pagination_info(total, page, per_page)
