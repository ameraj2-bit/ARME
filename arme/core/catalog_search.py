"""Búsqueda con filtro para selectores de catálogo / dimensiones en formularios."""
from arme.core.database import get_connection
from arme.core.repository import _rows_to_dicts


def _buscar_dimension(
    table: str,
    pk: str,
    q: str,
    limit: int,
    search_cols: list[str],
    order_by: str,
    label_fn,
) -> tuple[list[dict], str | None]:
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
        parts = [f"CAST({col} AS VARCHAR) LIKE %s" for col in search_cols]
        params.extend([like] * len(search_cols))
        token_clauses.append("(" + " OR ".join(parts) + ")")

    where = " WHERE " + " AND ".join(token_clauses)
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT * FROM {table}{where} ORDER BY {order_by} LIMIT %s",
            tuple(params) + (lim,),
        )
        rows = _rows_to_dicts(cur)
        for r in rows:
            r["label"] = label_fn(r)
        return rows, None
    except Exception as exc:
        return [], str(exc)
    finally:
        cur.close()
        conn.close()


def _label_inspector(row: dict) -> str:
    nombre = f"{row.get('nombres') or ''} {row.get('apellidos') or ''}".strip()
    cedula = row.get("cedula") or ""
    if nombre and cedula:
        return f"{nombre} ({cedula})"
    return nombre or f"ID {row.get('id_inspector')}"


def buscar_inspectores(q: str, limit: int = 40) -> tuple[list[dict], str | None]:
    rows, err = _buscar_dimension(
        "dim_inspector",
        "id_inspector",
        q,
        limit,
        ["nombres", "apellidos", "cedula", "email", "telefono"],
        "apellidos, nombres, id_inspector",
        _label_inspector,
    )
    if err:
        return rows, err
    return [
        {"id_inspector": r["id_inspector"], "label": r["label"]}
        for r in rows
    ], None
