import psycopg2
from psycopg2.extras import RealDictCursor

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "Registro_vehicular",
    "user": "postgres",
    "password": "1234"
}


def get_connection():
    """Retorna una conexión activa a PostgreSQL."""
    return psycopg2.connect(**DB_CONFIG)


def get_cursor(conn):
    """Retorna un cursor que devuelve filas como diccionarios."""
    return conn.cursor(cursor_factory=RealDictCursor)


def test_connection():
    """Verifica que la conexión a la base de datos funcione."""
    try:
        conn = get_connection()
        conn.close()
        return True, "Conexión exitosa"
    except Exception as e:
        return False, str(e)


def get_dashboard_stats():
    """
    Retorna un dict con los 4 contadores del dashboard:
      - total_vehiculos
      - total_propietarios
      - tramites_hoy         (tramite donde fecha_tramite es la fecha actual)
      - total_tramites       (COUNT(*) de tramite)
    En caso de error devuelve todos los valores en None y el mensaje de error.
    """
    stats = {
        "total_vehiculos": None,
        "total_propietarios": None,
        "tramites_hoy": None,
        "total_tramites": None,
        "error": None,
    }
    try:
        conn = get_connection()
        cur = get_cursor(conn)

        cur.execute("SELECT COUNT(*) AS cnt FROM electric_vehicles;")
        stats["total_vehiculos"] = cur.fetchone()["cnt"]

        cur.execute("SELECT COUNT(*) AS cnt FROM propietario;")
        stats["total_propietarios"] = cur.fetchone()["cnt"]

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM tramite WHERE fecha_tramite::date = CURRENT_DATE;"
        )
        stats["tramites_hoy"] = cur.fetchone()["cnt"]

        cur.execute("SELECT COUNT(*) AS cnt FROM tramite;")
        stats["total_tramites"] = cur.fetchone()["cnt"]

        cur.close()
        conn.close()
    except Exception as e:
        stats["error"] = str(e)

    return stats


# ── MÓDULO TRÁMITES ─────────────────────────────────────────────────────────

def get_tramites(search: str = "", page: int = 1, per_page: int = 10):
    """
    Retorna trámites paginados con búsqueda por VIN o nombre de tipo de trámite.
    Devuelve (lista_filas, total_registros, error).
    """
    offset = (page - 1) * per_page
    where = ""
    params_count: list = []
    params_rows:  list = []

    if search:
        where = "WHERE ev.vin ILIKE %s OR tt.nombre ILIKE %s"
        like  = f"%{search}%"
        params_count = [like, like]
        params_rows  = [like, like, per_page, offset]
    else:
        params_rows = [per_page, offset]

    sql_count = f"""
        SELECT COUNT(*) AS cnt
        FROM tramite t
        JOIN electric_vehicles ev ON ev.id_ev = t.id_ev
        JOIN tipo_tramite       tt ON tt.id_tipo_tramite = t.id_tipo_tramite
        {where};
    """
    sql_rows = f"""
        SELECT
            t.id_tramite,
            t.fecha_tramite,
            ev.vin,
            ev.make,
            ev.model,
            tt.nombre        AS tipo_tramite,
            i.nombres        AS inspector_nombres,
            i.apellidos      AS inspector_apellidos,
            ev2.nombre       AS estado
        FROM tramite t
        JOIN electric_vehicles ev  ON ev.id_ev              = t.id_ev
        JOIN tipo_tramite       tt ON tt.id_tipo_tramite     = t.id_tipo_tramite
        JOIN inspector          i  ON i.id_inspector         = t.id_inspector
        LEFT JOIN estado_vehiculo ev2 ON ev2.id_estado       = t.id_estado
        {where}
        ORDER BY t.fecha_tramite DESC, t.id_tramite DESC
        LIMIT %s OFFSET %s;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql_count, params_count)
        total = cur.fetchone()["cnt"]
        cur.execute(sql_rows, params_rows)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_tramite_by_id(id_tramite: int):
    """
    Retorna el detalle completo de un trámite incluyendo vehículo,
    propietario (si tiene), inspector y estado.
    """
    sql = """
        SELECT
            t.id_tramite,
            t.fecha_tramite,
            t.observaciones,
            -- vehículo
            ev.id_ev,
            ev.vin,
            ev.make,
            ev.model,
            ev.model_year,
            ev.electric_vehicle_type,
            ev.city,
            ev.state,
            ev.electric_range,
            -- tipo de trámite
            tt.nombre        AS tipo_tramite,
            -- estado
            est.nombre       AS estado,
            -- inspector
            i.id_inspector,
            i.nombres        AS inspector_nombres,
            i.apellidos      AS inspector_apellidos,
            -- propietario (opcional)
            p.id_propietario,
            p.nombres        AS prop_nombres,
            p.apellidos      AS prop_apellidos,
            p.cedula         AS prop_cedula,
            p.email          AS prop_email,
            p.telefono       AS prop_telefono
        FROM tramite t
        JOIN electric_vehicles ev  ON ev.id_ev              = t.id_ev
        JOIN tipo_tramite       tt ON tt.id_tipo_tramite     = t.id_tipo_tramite
        JOIN inspector          i  ON i.id_inspector         = t.id_inspector
        LEFT JOIN estado_vehiculo est ON est.id_estado       = t.id_estado
        LEFT JOIN propietario    p   ON p.id_propietario     = t.id_propietario
        WHERE t.id_tramite = %s;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (id_tramite,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


# ── MÓDULO PROPIETARIOS ─────────────────────────────────────────────────────

def get_propietarios(search: str = "", page: int = 1, per_page: int = 10):
    """
    Retorna propietarios paginados con búsqueda por nombres, apellidos o cedula.
    Devuelve (lista_filas, total_registros, error).
    """
    offset = (page - 1) * per_page
    where = ""
    params_count: list = []
    params_rows:  list = []

    if search:
        where = """
            WHERE nombres  ILIKE %s
               OR apellidos ILIKE %s
               OR cedula    ILIKE %s
        """
        like = f"%{search}%"
        params_count = [like, like, like]
        params_rows  = [like, like, like, per_page, offset]
    else:
        params_rows = [per_page, offset]

    sql_count = f"SELECT COUNT(*) AS cnt FROM propietario {where};"
    sql_rows  = f"""
        SELECT id_propietario, nombres, apellidos, cedula, email, telefono
        FROM propietario
        {where}
        ORDER BY apellidos, nombres
        LIMIT %s OFFSET %s;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql_count, params_count)
        total = cur.fetchone()["cnt"]
        cur.execute(sql_rows, params_rows)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def buscar_propietarios_para_selector(q: str, limit: int = 50):
    """
    Lista reducida para autocompletado en formularios (nombres, apellidos, cédula).
    Si la consulta tiene menos de 2 caracteres (tras strip), devuelve lista vacía sin error.
    limit acotado entre 1 y 100.
    """
    texto = (q or "").strip()
    if len(texto) < 2:
        return [], None
    try:
        lim = int(limit)
    except (TypeError, ValueError):
        lim = 50
    lim = max(1, min(lim, 100))
    like = f"%{texto}%"
    sql = """
        SELECT id_propietario, nombres, apellidos, cedula
        FROM propietario
        WHERE nombres ILIKE %s
           OR apellidos ILIKE %s
           OR cedula ILIKE %s
        ORDER BY apellidos, nombres
        LIMIT %s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (like, like, like, lim))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


def get_propietarios_todos():
    """
    Lista todos los propietarios (para selects).
    Devuelve (lista con id_propietario, nombres, apellidos, cedula, error).
    """
    sql = """
        SELECT id_propietario, nombres, apellidos, cedula
        FROM propietario
        ORDER BY apellidos, nombres;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


def get_propietario_by_id(id_propietario: int):
    """Retorna un propietario completo por su id."""
    sql = """
        SELECT id_propietario, nombres, apellidos, cedula,
               email, telefono, direccion
        FROM propietario
        WHERE id_propietario = %s;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (id_propietario,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def cedula_existe(cedula: str, excluir_id: int = None):
    """Devuelve True si la cédula ya existe (excluye opcionalmente un id)."""
    if excluir_id:
        sql    = "SELECT 1 FROM propietario WHERE cedula = %s AND id_propietario <> %s LIMIT 1;"
        params = (cedula, excluir_id)
    else:
        sql    = "SELECT 1 FROM propietario WHERE cedula = %s LIMIT 1;"
        params = (cedula,)
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, params)
        existe = cur.fetchone() is not None
        cur.close()
        conn.close()
        return existe, None
    except Exception as e:
        return False, str(e)


def insertar_propietario(data: dict):
    """Inserta un propietario. Retorna (id_propietario, error)."""
    sql = """
        INSERT INTO propietario (nombres, apellidos, cedula, email, telefono, direccion)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id_propietario;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (
            data["nombres"], data["apellidos"], data["cedula"],
            data.get("email"), data.get("telefono"), data.get("direccion"),
        ))
        id_p = cur.fetchone()["id_propietario"]
        conn.commit()
        cur.close()
        conn.close()
        return id_p, None
    except Exception as e:
        return None, str(e)


def actualizar_propietario(id_propietario: int, data: dict):
    """Actualiza los datos de un propietario. Retorna (True, None) o (False, error)."""
    sql = """
        UPDATE propietario
        SET nombres=%s, apellidos=%s, cedula=%s,
            email=%s, telefono=%s, direccion=%s
        WHERE id_propietario=%s;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (
            data["nombres"], data["apellidos"], data["cedula"],
            data.get("email"), data.get("telefono"), data.get("direccion"),
            id_propietario,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


def get_vehiculos_de_propietario(id_propietario: int):
    """
    Retorna todos los vehículos vinculados a un propietario
    a través de la tabla tramite.
    """
    sql = """
        SELECT DISTINCT ON (ev.id_ev)
               ev.id_ev, ev.vin, ev.make, ev.model, ev.model_year,
               ev.electric_vehicle_type, ev.city, ev.state,
               t.fecha_tramite AS ultima_fecha,
               tt.nombre       AS ultimo_tramite
        FROM tramite t
        JOIN electric_vehicles ev ON ev.id_ev = t.id_ev
        JOIN tipo_tramite       tt ON tt.id_tipo_tramite = t.id_tipo_tramite
        WHERE t.id_propietario = %s
        ORDER BY ev.id_ev, t.fecha_tramite DESC;
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (id_propietario,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


def get_vehiculo_by_vin(vin: str):
    """Busca un vehículo por VIN exacto. Retorna (fila, error)."""
    sql = "SELECT id_ev, vin, make, model, model_year FROM electric_vehicles WHERE vin = %s;"
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (vin.strip().upper(),))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def cambio_propietario(id_ev: int, id_propietario: int | None, id_inspector: int):
    """
    Genera un trámite id_tipo_tramite=3 (Cambio de propietario), id_estado=1 (Activo).
    id_propietario puede ser NULL para registrar vehículo sin propietario en el trámite vigente.
    Retorna (True, None) o (False, error).
    """
    sql = """
        INSERT INTO tramite
            (id_ev, id_propietario, id_tipo_tramite, id_estado, id_inspector, fecha_tramite)
        VALUES (%s, %s, 3, 1, %s, CURRENT_DATE);
    """
    try:
        conn = get_connection()
        cur  = get_cursor(conn)
        cur.execute(sql, (id_ev, id_propietario, id_inspector))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


def get_propietario_ultimo_tramite(id_ev: int):
    """
    Propietario asociado al trámite más reciente del vehículo (puede ser NULL).
    Sin trámites devuelve (None, None).
    Retorna (fila o None, error).
    """
    sql = """
        SELECT p.id_propietario, p.nombres, p.apellidos, p.cedula, p.email, p.telefono
        FROM tramite t
        LEFT JOIN propietario p ON p.id_propietario = t.id_propietario
        WHERE t.id_ev = %s
        ORDER BY t.fecha_tramite DESC NULLS LAST, t.id_tramite DESC
        LIMIT 1;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_ev,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


# ── MÓDULO VEHÍCULOS ────────────────────────────────────────────────────────

def get_inspectores():
    """Retorna lista de todos los inspectores para los selects."""
    sql = "SELECT id_inspector, nombres, apellidos FROM inspector ORDER BY apellidos, nombres;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


def get_vehiculos(search: str = "", page: int = 1, per_page: int = 10):
    """
    Retorna vehículos paginados con búsqueda opcional por VIN, make o city.
    Devuelve (lista_filas, total_registros, error).
    """
    offset = (page - 1) * per_page
    where = ""
    params_count = []
    params_rows = []

    if search:
        where = "WHERE vin ILIKE %s OR make ILIKE %s OR city ILIKE %s"
        like = f"%{search}%"
        params_count = [like, like, like]
        params_rows  = [like, like, like, per_page, offset]
    else:
        params_rows = [per_page, offset]

    sql_count = f"SELECT COUNT(*) AS cnt FROM electric_vehicles {where};"
    sql_rows  = f"""
        SELECT id_ev, vin, make, model, model_year,
               electric_vehicle_type, city, state
        FROM electric_vehicles
        {where}
        ORDER BY id_ev DESC
        LIMIT %s OFFSET %s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql_count, params_count)
        total = cur.fetchone()["cnt"]
        cur.execute(sql_rows, params_rows)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_vehiculo_by_id(id_ev: int):
    """Retorna un vehículo completo por su id_ev."""
    sql = """
        SELECT id_ev, vin, make, model, model_year, electric_vehicle_type,
               city, county, state, postal_code, electric_range,
               electric_utility, legislative_district
        FROM electric_vehicles
        WHERE id_ev = %s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_ev,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def vin_existe(vin: str, excluir_id: int = None):
    """Devuelve True si el VIN ya existe (opcionalmente excluye un id_ev)."""
    if excluir_id:
        sql = "SELECT 1 FROM electric_vehicles WHERE vin = %s AND id_ev <> %s LIMIT 1;"
        params = (vin, excluir_id)
    else:
        sql = "SELECT 1 FROM electric_vehicles WHERE vin = %s LIMIT 1;"
        params = (vin,)
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, params)
        existe = cur.fetchone() is not None
        cur.close()
        conn.close()
        return existe, None
    except Exception as e:
        return False, str(e)


def insertar_vehiculo(data: dict, id_inspector: int, id_propietario: int = None):
    """
    Inserta un vehículo en electric_vehicles y genera un trámite
    id_tipo_tramite=1 (Registro nuevo), id_estado=1 (Activo).
    id_propietario opcional en el INSERT de tramite (NULL si no se envía).
    Retorna (id_ev_nuevo, error).
    """
    sql_ev = """
        INSERT INTO electric_vehicles
            (vin, make, model, model_year, electric_vehicle_type,
             city, county, state, postal_code, electric_range,
             electric_utility, legislative_district)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id_ev;
    """
    sql_tramite = """
        INSERT INTO tramite (id_ev, id_propietario, id_tipo_tramite, id_estado, id_inspector, fecha_tramite)
        VALUES (%s, %s, 1, 1, %s, CURRENT_DATE);
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql_ev, (
            data["vin"], data["make"], data["model"], data["model_year"],
            data["electric_vehicle_type"], data["city"], data["county"],
            data["state"], data["postal_code"], data.get("electric_range"),
            data.get("electric_utility"), data.get("legislative_district"),
        ))
        id_ev = cur.fetchone()["id_ev"]
        cur.execute(sql_tramite, (id_ev, id_propietario, id_inspector))
        conn.commit()
        cur.close()
        conn.close()
        return id_ev, None
    except Exception as e:
        return None, str(e)


def actualizar_vehiculo(id_ev: int, data: dict, id_inspector: int):
    """
    Actualiza electric_vehicles y registra en historial_cambios
    solo los campos que cambiaron.
    Retorna (True, None) o (False, error).
    """
    vehiculo_actual, err = get_vehiculo_by_id(id_ev)
    if err:
        return False, err

    campos = [
        "vin", "make", "model", "model_year", "electric_vehicle_type",
        "city", "county", "state", "postal_code", "electric_range",
        "electric_utility", "legislative_district",
    ]

    sql_update = """
        UPDATE electric_vehicles SET
            vin=%s, make=%s, model=%s, model_year=%s, electric_vehicle_type=%s,
            city=%s, county=%s, state=%s, postal_code=%s, electric_range=%s,
            electric_utility=%s, legislative_district=%s
        WHERE id_ev=%s;
    """
    sql_historial = """
        INSERT INTO historial_cambios
            (id_ev, campo_modificado, valor_anterior, valor_nuevo, id_inspector, fecha_cambio)
        VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql_update, (
            data["vin"], data["make"], data["model"], data["model_year"],
            data["electric_vehicle_type"], data["city"], data["county"],
            data["state"], data["postal_code"], data.get("electric_range"),
            data.get("electric_utility"), data.get("legislative_district"),
            id_ev,
        ))
        # Registrar solo los campos que cambiaron
        for campo in campos:
            val_ant = str(vehiculo_actual.get(campo) or "")
            val_nvo = str(data.get(campo) or "")
            if val_ant != val_nvo:
                cur.execute(sql_historial, (id_ev, campo, val_ant, val_nvo, id_inspector))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


def dar_de_baja_vehiculo(id_ev: int, id_inspector: int):
    """
    Genera un trámite id_tipo_tramite=4 (Baja), id_estado=3 (Dado de baja).
    Retorna (True, None) o (False, error).
    """
    sql = """
        INSERT INTO tramite (id_ev, id_tipo_tramite, id_estado, id_inspector, fecha_tramite)
        VALUES (%s, 4, 3, %s, CURRENT_DATE);
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_ev, id_inspector))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# ── DASHBOARD ───────────────────────────────────────────────────────────────

def get_ultimos_tramites(limit: int = 5):
    """
    Retorna los últimos `limit` trámites con:
      - fecha_tramite
      - vin del vehículo (electric_vehicles)
      - tipo_tramite (tt.nombre)
      - nombre y apellido del inspector (inspector)
    Ordenados por fecha_tramite DESC.
    """
    sql = """
        SELECT
            t.fecha_tramite,
            ev.vin,
            COALESCE(NULLIF(BTRIM(tt.nombre), ''), NULLIF(BTRIM(tt.descripcion), ''), '—') AS tipo_tramite,
            i.nombres   AS inspector_nombre,
            i.apellidos AS inspector_apellido
        FROM tramite t
        JOIN electric_vehicles ev ON ev.id_ev = t.id_ev
        JOIN tipo_tramite       tt ON tt.id_tipo_tramite = t.id_tipo_tramite
        JOIN inspector          i  ON i.id_inspector = t.id_inspector
        ORDER BY t.fecha_tramite DESC
        LIMIT %s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (limit,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


# ── MÓDULO CONSULTAS ─────────────────────────────────────────────────────────

def consulta_por_vin(vin: str):
    """
    Consulta integral por VIN (exacto, normalizado a mayúsculas).
    Retorna (vehiculo, propietario_actual, tramites, cambios, error).

    - vehiculo: fila completa de electric_vehicles o None si el VIN no existe.
    - propietario_actual: datos del propietario según el trámite más reciente (id_propietario puede ser NULL).
    - tramites: historial joined con tipo_tramite, inspector, estado_vehiculo (fecha DESC).
    - cambios: historial_cambios joined con inspector (fecha_cambio DESC).
    """
    vin_norm = (vin or "").strip().upper()
    sql_ev = """
        SELECT id_ev, vin, make, model, model_year, electric_vehicle_type,
               city, county, state, postal_code, electric_range,
               electric_utility, legislative_district
        FROM electric_vehicles
        WHERE vin = %s;
    """
    sql_tram = """
        SELECT
            t.id_tramite,
            t.fecha_tramite,
            tt.nombre AS tipo_tramite,
            i.nombres AS inspector_nombres,
            i.apellidos AS inspector_apellidos,
            ev2.nombre AS estado
        FROM tramite t
        JOIN tipo_tramite tt ON tt.id_tipo_tramite = t.id_tipo_tramite
        JOIN inspector i ON i.id_inspector = t.id_inspector
        LEFT JOIN estado_vehiculo ev2 ON ev2.id_estado = t.id_estado
        WHERE t.id_ev = %s
        ORDER BY t.fecha_tramite DESC NULLS LAST, t.id_tramite DESC;
    """
    sql_hist = """
        SELECT
            h.fecha_cambio,
            h.campo_modificado,
            h.valor_anterior,
            h.valor_nuevo,
            i.nombres AS inspector_nombres,
            i.apellidos AS inspector_apellidos
        FROM historial_cambios h
        JOIN inspector i ON i.id_inspector = h.id_inspector
        WHERE h.id_ev = %s
        ORDER BY h.fecha_cambio DESC NULLS LAST;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql_ev, (vin_norm,))
        vehiculo = cur.fetchone()
        if not vehiculo:
            cur.close()
            conn.close()
            return None, None, [], [], None

        id_ev = vehiculo["id_ev"]
        cur.close()
        conn.close()

        propietario, err_prop = get_propietario_ultimo_tramite(id_ev)
        if err_prop:
            return None, None, [], [], err_prop

        conn = get_connection()
        cur = get_cursor(conn)

        cur.execute(sql_tram, (id_ev,))
        tramites = list(cur.fetchall())

        cur.execute(sql_hist, (id_ev,))
        cambios = list(cur.fetchall())

        cur.close()
        conn.close()
        return vehiculo, propietario, tramites, cambios, None
    except Exception as e:
        return None, None, [], [], str(e)


# ── CATÁLOGOS (CRUD sin eliminar) ────────────────────────────────────────────

CATALOG_PER_PAGE_DEFAULT = 20


# --- cargo ---
def list_cargo(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR COALESCE(descripcion,'') ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM cargo {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_cargo, nombre, descripcion FROM cargo {where} ORDER BY nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_cargo(id_cargo: int):
    sql = "SELECT id_cargo, nombre, descripcion FROM cargo WHERE id_cargo = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_cargo,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_cargo(data: dict):
    sql = "INSERT INTO cargo (nombre, descripcion) VALUES (%s, %s) RETURNING id_cargo;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (data.get("nombre", "").strip(), data.get("descripcion") or None))
        new_id = cur.fetchone()["id_cargo"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_cargo(id_cargo: int, data: dict):
    sql = "UPDATE cargo SET nombre=%s, descripcion=%s WHERE id_cargo=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("descripcion") or None,
            id_cargo,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- inspector (lista con nombre de cargo) ---
def list_inspector_catalog(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    base_from = """
        FROM inspector i
        LEFT JOIN cargo c ON c.id_cargo = i.id_cargo
    """
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = """WHERE i.nombres ILIKE %s OR i.apellidos ILIKE %s OR COALESCE(i.cedula,'') ILIKE %s
            OR COALESCE(i.email,'') ILIKE %s OR COALESCE(c.nombre,'') ILIKE %s"""
        pc = [like, like, like, like, like]
        pr = [like, like, like, like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    sql_rows = f"""
        SELECT i.id_inspector, i.nombres, i.apellidos, i.cedula, i.email, i.telefono,
               i.fecha_contratacion, i.id_cargo,
               c.nombre AS cargo_nombre
        {base_from}
        {where}
        ORDER BY i.apellidos, i.nombres
        LIMIT %s OFFSET %s;
    """
    sql_cnt = f"SELECT COUNT(*) AS cnt {base_from} {where};"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql_cnt, pc)
        total = cur.fetchone()["cnt"]
        cur.execute(sql_rows, pr)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_inspector_catalog(id_inspector: int):
    sql = """
        SELECT i.id_inspector, i.nombres, i.apellidos, i.cedula, i.email, i.telefono,
               i.fecha_contratacion, i.id_cargo,
               c.nombre AS cargo_nombre
        FROM inspector i
        LEFT JOIN cargo c ON c.id_cargo = i.id_cargo
        WHERE i.id_inspector = %s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_inspector,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def get_cargos_options():
    sql = "SELECT id_cargo, nombre FROM cargo ORDER BY nombre;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), None
    except Exception as e:
        return [], str(e)


def cedula_inspector_existe(cedula: str, excluir_id: int = None):
    if not cedula:
        return False, None
    if excluir_id:
        sql = "SELECT 1 FROM inspector WHERE cedula = %s AND id_inspector <> %s LIMIT 1;"
        params = (cedula.strip(), excluir_id)
    else:
        sql = "SELECT 1 FROM inspector WHERE cedula = %s LIMIT 1;"
        params = (cedula.strip(),)
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, params)
        ok = cur.fetchone() is not None
        cur.close()
        conn.close()
        return ok, None
    except Exception as e:
        return False, str(e)


def insert_inspector_catalog(data: dict):
    sql = """
        INSERT INTO inspector
            (nombres, apellidos, cedula, email, telefono, fecha_contratacion, id_cargo)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id_inspector;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombres", "").strip(),
            data.get("apellidos", "").strip(),
            data.get("cedula", "").strip() or None,
            data.get("email", "").strip() or None,
            data.get("telefono", "").strip() or None,
            data.get("fecha_contratacion") or None,
            data.get("id_cargo") or None,
        ))
        new_id = cur.fetchone()["id_inspector"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_inspector_catalog(id_inspector: int, data: dict):
    sql = """
        UPDATE inspector SET
            nombres=%s, apellidos=%s, cedula=%s, email=%s, telefono=%s,
            fecha_contratacion=%s, id_cargo=%s
        WHERE id_inspector=%s;
    """
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombres", "").strip(),
            data.get("apellidos", "").strip(),
            data.get("cedula", "").strip() or None,
            data.get("email", "").strip() or None,
            data.get("telefono", "").strip() or None,
            data.get("fecha_contratacion") or None,
            data.get("id_cargo") or None,
            id_inspector,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- tipo_tramite ---
def list_tipo_tramite(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR COALESCE(descripcion,'') ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM tipo_tramite {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_tipo_tramite, nombre, descripcion FROM tipo_tramite {where} ORDER BY nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_tipo_tramite(id_tipo: int):
    sql = "SELECT id_tipo_tramite, nombre, descripcion FROM tipo_tramite WHERE id_tipo_tramite = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_tipo,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_tipo_tramite(data: dict):
    sql = "INSERT INTO tipo_tramite (nombre, descripcion) VALUES (%s, %s) RETURNING id_tipo_tramite;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (data.get("nombre", "").strip(), data.get("descripcion") or None))
        new_id = cur.fetchone()["id_tipo_tramite"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_tipo_tramite(id_tipo: int, data: dict):
    sql = "UPDATE tipo_tramite SET nombre=%s, descripcion=%s WHERE id_tipo_tramite=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("descripcion") or None,
            id_tipo,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- estado_vehiculo ---
def list_estado_vehiculo(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR COALESCE(descripcion,'') ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM estado_vehiculo {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_estado, nombre, descripcion FROM estado_vehiculo {where} ORDER BY nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_estado_vehiculo(id_estado: int):
    sql = "SELECT id_estado, nombre, descripcion FROM estado_vehiculo WHERE id_estado = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_estado,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_estado_vehiculo(data: dict):
    sql = "INSERT INTO estado_vehiculo (nombre, descripcion) VALUES (%s, %s) RETURNING id_estado;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (data.get("nombre", "").strip(), data.get("descripcion") or None))
        new_id = cur.fetchone()["id_estado"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_estado_vehiculo(id_estado: int, data: dict):
    sql = "UPDATE estado_vehiculo SET nombre=%s, descripcion=%s WHERE id_estado=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("descripcion") or None,
            id_estado,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- tipo_vehiculo ---
def list_tipo_vehiculo(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR COALESCE(descripcion,'') ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM tipo_vehiculo {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_tipo_vehiculo, nombre, descripcion FROM tipo_vehiculo {where} ORDER BY nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_tipo_vehiculo(id_tv: int):
    sql = "SELECT id_tipo_vehiculo, nombre, descripcion FROM tipo_vehiculo WHERE id_tipo_vehiculo = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_tv,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_tipo_vehiculo(data: dict):
    sql = "INSERT INTO tipo_vehiculo (nombre, descripcion) VALUES (%s, %s) RETURNING id_tipo_vehiculo;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (data.get("nombre", "").strip(), data.get("descripcion") or None))
        new_id = cur.fetchone()["id_tipo_vehiculo"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_tipo_vehiculo(id_tv: int, data: dict):
    sql = "UPDATE tipo_vehiculo SET nombre=%s, descripcion=%s WHERE id_tipo_vehiculo=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("descripcion") or None,
            id_tv,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- empresa_electrica ---
def list_empresa_electrica(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR COALESCE(estado::text,'') ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM empresa_electrica {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_empresa, nombre, estado FROM empresa_electrica {where} ORDER BY nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_empresa_electrica(id_empresa: int):
    sql = "SELECT id_empresa, nombre, estado FROM empresa_electrica WHERE id_empresa = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_empresa,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_empresa_electrica(data: dict):
    sql = "INSERT INTO empresa_electrica (nombre, estado) VALUES (%s, %s) RETURNING id_empresa;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("estado") if data.get("estado") not in (None, "") else None,
        ))
        new_id = cur.fetchone()["id_empresa"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_empresa_electrica(id_empresa: int, data: dict):
    sql = "UPDATE empresa_electrica SET nombre=%s, estado=%s WHERE id_empresa=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (
            data.get("nombre", "").strip(),
            data.get("estado") if data.get("estado") not in (None, "") else None,
            id_empresa,
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


# --- distrito ---
def list_distrito(search: str = "", page: int = 1, per_page: int = CATALOG_PER_PAGE_DEFAULT):
    offset = (page - 1) * per_page
    where, pc, pr = "", [], []
    if search:
        like = f"%{search}%"
        where = "WHERE nombre ILIKE %s OR CAST(numero AS TEXT) ILIKE %s"
        pc = [like, like]
        pr = [like, like, per_page, offset]
    else:
        pr = [per_page, offset]
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(f"SELECT COUNT(*) AS cnt FROM distrito {where};", pc)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"SELECT id_distrito, numero, nombre FROM distrito {where} ORDER BY numero, nombre LIMIT %s OFFSET %s;",
            pr,
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return list(rows), total, None
    except Exception as e:
        return [], 0, str(e)


def get_distrito(id_distrito: int):
    sql = "SELECT id_distrito, numero, nombre FROM distrito WHERE id_distrito = %s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        cur.execute(sql, (id_distrito,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return row, None
    except Exception as e:
        return None, str(e)


def insert_distrito(data: dict):
    sql = "INSERT INTO distrito (numero, nombre) VALUES (%s, %s) RETURNING id_distrito;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        num = data.get("numero")
        if num is not None and str(num).strip() != "":
            num_val = int(num)
        else:
            num_val = None
        cur.execute(sql, (num_val, data.get("nombre", "").strip()))
        new_id = cur.fetchone()["id_distrito"]
        conn.commit()
        cur.close()
        conn.close()
        return new_id, None
    except Exception as e:
        return None, str(e)


def update_distrito(id_distrito: int, data: dict):
    sql = "UPDATE distrito SET numero=%s, nombre=%s WHERE id_distrito=%s;"
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        num = data.get("numero")
        if num is not None and str(num).strip() != "":
            num_val = int(num)
        else:
            num_val = None
        cur.execute(sql, (num_val, data.get("nombre", "").strip(), id_distrito))
        conn.commit()
        cur.close()
        conn.close()
        return True, None
    except Exception as e:
        return False, str(e)


def catalog_counts():
    """Totales por tabla para la página índice de catálogos."""
    sqls = [
        ("cargo", "SELECT COUNT(*) AS c FROM cargo"),
        ("inspector", "SELECT COUNT(*) AS c FROM inspector"),
        ("tipo_tramite", "SELECT COUNT(*) AS c FROM tipo_tramite"),
        ("estado_vehiculo", "SELECT COUNT(*) AS c FROM estado_vehiculo"),
        ("tipo_vehiculo", "SELECT COUNT(*) AS c FROM tipo_vehiculo"),
        ("empresa_electrica", "SELECT COUNT(*) AS c FROM empresa_electrica"),
        ("distrito", "SELECT COUNT(*) AS c FROM distrito"),
    ]
    out = {}
    try:
        conn = get_connection()
        cur = get_cursor(conn)
        for key, sql in sqls:
            cur.execute(sql)
            out[key] = cur.fetchone()["c"]
        cur.close()
        conn.close()
        return out, None
    except Exception as e:
        return {}, str(e)
