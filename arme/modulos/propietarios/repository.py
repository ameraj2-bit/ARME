"""Acceso a dim_propietario en MonetDB."""
from datetime import date

from arme.core.database import get_connection
from arme.core.repository import PER_PAGE_DEFAULT, _rows_to_dicts, pagination_info

TABLE = "dim_propietario"
PK = "id_propietario"


def _search_where(search: str) -> tuple[str, tuple]:
    if not search:
        return "", ()
    like = f"%{search}%"
    return (
        " WHERE CAST(nombres AS VARCHAR) LIKE %s"
        " OR CAST(apellidos AS VARCHAR) LIKE %s"
        " OR CAST(cedula AS VARCHAR) LIKE %s",
        (like, like, like),
    )


def list_propietarios(
    search: str = "",
    page: int = 1,
    per_page: int = PER_PAGE_DEFAULT,
) -> tuple[list[dict], int, str | None]:
    page = max(1, page)
    offset = (page - 1) * per_page
    where, params = _search_where(search.strip())

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {TABLE}{where}", params)
        total = int(cur.fetchone()[0])

        cur.execute(
            f"""
            SELECT id_propietario, nombres, apellidos, cedula, email, telefono, fecha_registro, pb_id
            FROM {TABLE}{where}
            ORDER BY apellidos, nombres, id_propietario
            LIMIT %s OFFSET %s
            """,
            params + (per_page, offset),
        )
        rows = _rows_to_dicts(cur)
        cur.close()
        conn.close()
        return rows, total, None
    except Exception as exc:
        return [], 0, str(exc)


def get_propietario(id_propietario: int) -> tuple[dict | None, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT * FROM {TABLE} WHERE {PK} = %s", (id_propietario,))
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


def formato_label_propietario(row: dict) -> str:
    nombre = f"{row.get('nombres') or ''} {row.get('apellidos') or ''}".strip()
    cedula = row.get("cedula") or "—"
    return f"{nombre} ({cedula})" if nombre else f"ID {row.get('id_propietario')} ({cedula})"


def buscar_para_selector(q: str, limit: int = 50) -> tuple[list[dict], str | None]:
    """Búsqueda por nombre, apellido o cédula; varias palabras se exigen todas (AND)."""
    texto = (q or "").strip()
    if len(texto) < 2:
        return [], None
    tokens = [t.strip() for t in texto.split() if t.strip()]
    if not tokens:
        return [], None
    lim = max(1, min(int(limit), 100))

    token_clauses = []
    params: list = []
    for token in tokens:
        like = f"%{token}%"
        token_clauses.append(
            "(CAST(nombres AS VARCHAR) LIKE %s"
            " OR CAST(apellidos AS VARCHAR) LIKE %s"
            " OR CAST(cedula AS VARCHAR) LIKE %s"
            " OR CAST(email AS VARCHAR) LIKE %s"
            " OR (CAST(nombres AS VARCHAR) || ' ' || CAST(apellidos AS VARCHAR)) LIKE %s)"
        )
        params.extend([like, like, like, like, like])

    where = " WHERE " + " AND ".join(token_clauses)
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"""
            SELECT id_propietario, nombres, apellidos, cedula, email
            FROM {TABLE}{where}
            ORDER BY apellidos, nombres, id_propietario
            LIMIT %s
            """,
            tuple(params) + (lim,),
        )
        rows = _rows_to_dicts(cur)
        for r in rows:
            r["label"] = formato_label_propietario(r)
        return rows, None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def cedula_existe(cedula: str, excluir_id: int | None = None) -> tuple[bool, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        if excluir_id:
            cur.execute(
                f"SELECT 1 FROM {TABLE} WHERE cedula = %s AND {PK} <> %s LIMIT 1",
                (cedula, excluir_id),
            )
        else:
            cur.execute(f"SELECT 1 FROM {TABLE} WHERE cedula = %s LIMIT 1", (cedula,))
        return cur.fetchone() is not None, None
    except Exception as exc:
        return False, str(exc)
    finally:
        cur.close()
        conn.close()


def _next_id() -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT COALESCE(MAX({PK}), 0) + 1 FROM {TABLE}")
        return int(cur.fetchone()[0])
    finally:
        cur.close()
        conn.close()


def insert_propietario(data: dict) -> tuple[int | None, str | None]:
    new_id = _next_id()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"""
            INSERT INTO {TABLE}
                ({PK}, nombres, apellidos, cedula, email, telefono, direccion, fecha_registro)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                new_id,
                data["nombres"],
                data["apellidos"],
                data["cedula"],
                data.get("email"),
                data.get("telefono"),
                data.get("direccion"),
                date.today(),
            ),
        )
        conn.commit()
        return new_id, None
    except Exception as exc:
        conn.rollback()
        return None, str(exc)
    finally:
        cur.close()
        conn.close()


def update_propietario(id_propietario: int, data: dict) -> tuple[bool, str | None]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"""
            UPDATE {TABLE} SET
                nombres = %s, apellidos = %s, cedula = %s,
                email = %s, telefono = %s, direccion = %s
            WHERE {PK} = %s
            """,
            (
                data["nombres"],
                data["apellidos"],
                data["cedula"],
                data.get("email"),
                data.get("telefono"),
                data.get("direccion"),
                id_propietario,
            ),
        )
        conn.commit()
        return True, None
    except Exception as exc:
        conn.rollback()
        return False, str(exc)
    finally:
        cur.close()
        conn.close()


def get_vehiculos_de_propietario(id_propietario: int) -> tuple[list[dict], str | None]:
    """Vehículos en flota vinculados al propietario vía fact_tramite."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT DISTINCT
                ft.id_fact, ft.vin, COALESCE(ft.origen, 'etl') AS origen,
                COALESCE(dm.nombre, '—') AS marca_nombre,
                COALESCE(dmo.nombre, '—') AS modelo_nombre,
                ft.electric_range, ft.id_tiempo
            FROM fact_tramite ftr
            JOIN fact_flota_electrica ft
              ON ft.id_fact = ftr.id_fact_flota
              OR (ftr.id_fact_flota IS NULL AND ft.vin = ftr.vin)
            LEFT JOIN dim_marca dm ON dm.id_marca = ft.id_marca
            LEFT JOIN dim_modelo dmo ON dmo.id_modelo = ft.id_modelo
            WHERE ftr.id_propietario = %s
            ORDER BY ft.id_fact DESC
            """,
            (id_propietario,),
        )
        return _rows_to_dicts(cur), None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def pager(total: int, page: int, per_page: int) -> dict:
    return pagination_info(total, page, per_page)
