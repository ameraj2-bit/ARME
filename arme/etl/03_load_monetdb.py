"""
Indicación 3 — CARGAR DESDE PARQUET HACIA MONETDB
Indicación 4 — POBLAR TABLAS DE DIMENSIONES Y HECHOS (11 tablas)

Requisito: MonetDB en marcha y base creada (MONETDB_DATABASE en .env).
"""
import os
import sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PARQUET_DIR = os.environ.get("PARQUET_DIR", os.path.join(ROOT, "data", "stage"))
DDL_PATH = os.path.join(ROOT, "warehouse", "ddl", "01_create_11_tablas.sql")
DDL_CATALOG = os.path.join(ROOT, "warehouse", "ddl", "02_add_catalog_dimensions.sql")

from arme.core.database import (  # noqa: E402
    commit_with_retry,
    execute_sql_file,
    get_connection,
    rollback_quiet,
    table_exists,
)



def _s(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return str(val).strip()


def _int(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def _clave_ubicacion(row) -> str:
    return "|".join(
        [
            _s(row.get("county")),
            _s(row.get("city")),
            _s(row.get("state")),
            _s(row.get("postal_code")),
            str(_int(row.get("legislative_district")) or ""),
            _s(row.get("census_tract")),
            _s(row.get("vehicle_location")),
        ]
    )


def _clave_vehiculo(row) -> str:
    return "|".join(
        [
            _s(row.get("make")),
            _s(row.get("model")),
            str(_int(row.get("model_year")) or ""),
            _s(row.get("electric_vehicle_type")),
            _s(row.get("cafv_eligibility")),
        ]
    )


def _truncate_all(conn):
    """Vacía tablas en orden hijo → padre (hechos antes que dimensiones)."""
    rollback_quiet(conn)
    tables = [
        "fact_tramite",
        "fact_flota_electrica",
        "stg_electric_vehicles",
        "dim_propietario",
        "dim_inspector",
        "dim_estado_vehiculo",
        "dim_tipo_tramite",
        "dim_utility",
        "dim_modelo",
        "dim_marca",
        "dim_tipo_ev",
        "dim_cafv",
        "dim_vehiculo",
        "dim_ubicacion",
        "dim_tiempo",
    ]
    cur = conn.cursor()
    for t in tables:
        try:
            if table_exists(conn, t):
                cur.execute(f"DELETE FROM {t}")
                commit_with_retry(conn)
        except Exception:
            rollback_quiet(conn)
    cur.close()


def _read_parquet(name: str) -> pd.DataFrame:
    path = os.path.join(PARQUET_DIR, f"{name}.parquet")
    if not os.path.isfile(path):
        return pd.DataFrame()
    return pd.read_parquet(path)


BATCH_SIZE = int(os.environ.get("ETL_BATCH_SIZE", "20000"))


def _series_str(col: pd.Series) -> pd.Series:
    return col.fillna("").astype(str).str.strip()


def _series_int_nullable(col: pd.Series) -> list:
    nums = pd.to_numeric(col, errors="coerce")
    out = []
    for v in nums:
        if pd.isna(v):
            out.append(None)
        else:
            try:
                out.append(int(v))
            except (ValueError, TypeError):
                out.append(None)
    return out


def _none_if_empty(val) -> str | None:
    s = _s(val)
    return s if s else None


def _staging_rows_from_chunk(chunk: pd.DataFrame) -> list[tuple]:
    """Construye tuplas de inserción en bloque (más rápido que fila a fila)."""
    empty = pd.Series([pd.NA] * len(chunk), index=chunk.index)
    col = lambda name: _series_str(chunk[name]) if name in chunk.columns else empty
    return list(
        zip(
            col("vin").replace("", pd.NA),
            col("county").replace("", pd.NA),
            col("city").replace("", pd.NA),
            col("state").replace("", pd.NA),
            col("postal_code").replace("", pd.NA),
            _series_int_nullable(chunk["model_year"] if "model_year" in chunk.columns else empty),
            col("make").replace("", pd.NA),
            col("model").replace("", pd.NA),
            col("electric_vehicle_type").replace("", pd.NA),
            col("cafv_eligibility").replace("", pd.NA),
            _series_int_nullable(
                chunk["electric_range"] if "electric_range" in chunk.columns else empty
            ),
            _series_int_nullable(
                chunk["legislative_district"] if "legislative_district" in chunk.columns else empty
            ),
            _series_int_nullable(
                chunk["dol_vehicle_id"] if "dol_vehicle_id" in chunk.columns else empty
            ),
            col("vehicle_location").replace("", pd.NA),
            col("electric_utility").replace("", pd.NA),
            col("census_tract").replace("", pd.NA),
        )
    )


def load_staging(conn, df: pd.DataFrame) -> int:
    cur = conn.cursor()
    sql = """
        INSERT INTO stg_electric_vehicles (
            vin, county, city, state, postal_code, model_year, make, model,
            electric_vehicle_type, cafv_eligibility, electric_range,
            legislative_district, dol_vehicle_id, vehicle_location,
            electric_utility, census_tract
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    total = len(df)
    print(f"  Cargando stg_electric_vehicles ({total} filas, lotes de {BATCH_SIZE})...", flush=True)
    for start in range(0, total, BATCH_SIZE):
        chunk = df.iloc[start : start + BATCH_SIZE]
        rows = _staging_rows_from_chunk(chunk)
        cur.executemany(sql, rows)
        commit_with_retry(conn)
        done = min(start + BATCH_SIZE, total)
        print(f"    staging: {done}/{total} ({100 * done // total}%)", flush=True)
    cur.close()
    return total


def _df_with_keys(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    leg = pd.to_numeric(df.get("legislative_district"), errors="coerce")
    leg_str = leg.apply(lambda v: "" if pd.isna(v) else str(int(v)))
    my = pd.to_numeric(df.get("model_year"), errors="coerce")
    my_str = my.apply(lambda v: "" if pd.isna(v) else str(int(v)))
    out["_clave_ubic"] = (
        _series_str(df["county"])
        + "|"
        + _series_str(df["city"])
        + "|"
        + _series_str(df["state"])
        + "|"
        + _series_str(df["postal_code"])
        + "|"
        + leg_str
        + "|"
        + _series_str(df["census_tract"])
        + "|"
        + _series_str(df["vehicle_location"])
    )
    out["_clave_veh"] = (
        _series_str(df["make"])
        + "|"
        + _series_str(df["model"])
        + "|"
        + my_str
        + "|"
        + _series_str(df["electric_vehicle_type"])
        + "|"
        + _series_str(df["cafv_eligibility"])
    )
    return out


def _require_columns(df: pd.DataFrame, cols: list[str], context: str):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise RuntimeError(
            f"{context}: faltan columnas {missing} en el Parquet. "
            "Ejecuta: python etl/02b_rebuild_electric_parquet.py"
        )


def build_dims_from_staging(conn, df: pd.DataFrame) -> dict:
    """Retorna mapas clave -> id para ubicacion, vehiculo, utility, tiempo."""
    _require_columns(
        df,
        ["model_year", "county", "city", "make", "model", "electric_utility"],
        "Dimensiones",
    )
    print("  Construyendo dimensiones desde staging...", flush=True)
    cur = conn.cursor()
    dfx = _df_with_keys(df)

    # dim_tiempo
    map_tiempo = {}
    years = sorted({int(y) for y in dfx["model_year"].dropna().unique() if _int(y)})
    for y in years:
        tid = y
        tri = 4
        sem = 2
        cur.execute(
            "INSERT INTO dim_tiempo (id_tiempo, anio, trimestre, semestre, etiqueta_anio) VALUES (%s, %s, %s, %s, %s)",
            (tid, y, tri, sem, str(y)),
        )
        map_tiempo[y] = tid
    commit_with_retry(conn)

    # dim_ubicacion
    map_ubic = {}
    ubic_unique = dfx.drop_duplicates(subset=["_clave_ubic"], keep="first")
    for i, (_, r) in enumerate(ubic_unique.iterrows(), start=1):
        clave = r["_clave_ubic"]
        iid = i
        cur.execute(
            """INSERT INTO dim_ubicacion (
                id_ubicacion, county, city, state, postal_code,
                legislative_district, census_tract, vehicle_location, clave_ubicacion
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                iid,
                _s(r.get("county")) or None,
                _s(r.get("city")) or None,
                _s(r.get("state")) or None,
                _s(r.get("postal_code")) or None,
                _int(r.get("legislative_district")),
                _s(r.get("census_tract")) or None,
                _s(r.get("vehicle_location")) or None,
                clave,
            ),
        )
        map_ubic[clave] = iid
    commit_with_retry(conn)

    # dim_vehiculo
    map_veh = {}
    veh_unique = dfx.drop_duplicates(subset=["_clave_veh"], keep="first")
    for i, (_, r) in enumerate(veh_unique.iterrows(), start=1):
        clave = r["_clave_veh"]
        iid = i
        cur.execute(
            """INSERT INTO dim_vehiculo (
                id_vehiculo, make, model, model_year, electric_vehicle_type,
                cafv_eligibility, clave_vehiculo
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                iid,
                _s(r.get("make")) or None,
                _s(r.get("model")) or None,
                _int(r.get("model_year")),
                _s(r.get("electric_vehicle_type")) or None,
                _s(r.get("cafv_eligibility")) or None,
                clave,
            ),
        )
        map_veh[clave] = iid
    commit_with_retry(conn)

    # dim_utility
    map_util = {}
    utilities = sorted(
        {
            _s(v)
            for v in dfx["electric_utility"].dropna().unique()
            if _s(v)
        }
    )
    for i, name in enumerate(utilities, start=1):
        cur.execute(
            "INSERT INTO dim_utility (id_utility, electric_utility, nombre_normalizado) VALUES (%s, %s, %s)",
            (i, name, name.upper()),
        )
        map_util[name] = i

    commit_with_retry(conn)
    cur.close()
    return {"tiempo": map_tiempo, "ubicacion": map_ubic, "vehiculo": map_veh, "utility": map_util}


def build_catalog_maps(conn, df: pd.DataFrame) -> dict:
    """Crea dim_marca, dim_tipo_ev, dim_cafv, dim_modelo y devuelve mapas para el hecho flota."""
    execute_sql_file(conn, DDL_CATALOG)
    dfx = _df_with_keys(df)
    cur = conn.cursor()

    map_marca = {}
    for i, name in enumerate(
        sorted({_s(v) for v in dfx["make"].dropna().unique() if _s(v)}), start=1
    ):
        cur.execute(
            "INSERT INTO dim_marca (id_marca, nombre, nombre_normalizado) VALUES (%s, %s, %s)",
            (i, name, name.upper()),
        )
        map_marca[name] = i

    map_tipo = {}
    for i, name in enumerate(
        sorted({_s(v) for v in dfx["electric_vehicle_type"].dropna().unique() if _s(v)}),
        start=1,
    ):
        cur.execute(
            "INSERT INTO dim_tipo_ev (id_tipo_ev, nombre) VALUES (%s, %s)",
            (i, name),
        )
        map_tipo[name] = i

    map_cafv = {}
    for i, name in enumerate(
        sorted({_s(v) for v in dfx["cafv_eligibility"].dropna().unique() if _s(v)}),
        start=1,
    ):
        cur.execute(
            "INSERT INTO dim_cafv (id_cafv, nombre) VALUES (%s, %s)",
            (i, name),
        )
        map_cafv[name] = i

    map_modelo = {}
    mid = 0
    pairs = dfx[["make", "model"]].drop_duplicates()
    for _, r in pairs.iterrows():
        mk, md = _s(r.get("make")), _s(r.get("model"))
        if not mk or not md:
            continue
        key = (mk, md)
        if key in map_modelo:
            continue
        mid += 1
        cur.execute(
            "INSERT INTO dim_modelo (id_modelo, id_marca, nombre) VALUES (%s, %s, %s)",
            (mid, map_marca.get(mk), md),
        )
        map_modelo[key] = mid

    commit_with_retry(conn)
    cur.close()
    print(
        f"  [OK] catalogos: marca={len(map_marca)}, modelo={len(map_modelo)}, "
        f"tipo_ev={len(map_tipo)}, cafv={len(map_cafv)}"
    )
    return {"marca": map_marca, "modelo": map_modelo, "tipo": map_tipo, "cafv": map_cafv}


def load_dim_catalog(conn, table: str, pk: str, df: pd.DataFrame, mapping: list[tuple[str, str]]):
    """mapping: [(col_parquet, col_tabla), ...] incluye pb_id si aplica."""
    if df.empty:
        return
    cur = conn.cursor()
    cols = [pk] + [c[1] for c in mapping]
    placeholders = ", ".join(["%s"] * len(cols))
    col_list = ", ".join(cols)
    sql = f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})"

    for i, (_, r) in enumerate(df.iterrows(), start=1):
        vals = [i]
        for src, _dst in mapping:
            v = r.get(src)
            if _dst in ("fecha_contratacion", "fecha_registro") and v:
                vals.append(str(v)[:10] if v else None)
            else:
                vals.append(_s(v) or None if v is not None and not (isinstance(v, float) and pd.isna(v)) else None)
        # pb_id from parquet
        if "pb_id" in [c[1] for c in mapping]:
            pass
        cur.execute(sql, tuple(vals))
    commit_with_retry(conn)
    cur.close()


def load_dims_from_parquet(conn):
    """Dims 6-9 desde catálogos PocketBase (parquet)."""
    cur = conn.cursor()

    df_tt = _read_parquet("tipo_tramite")
    for i, (_, r) in enumerate(df_tt.iterrows(), start=1):
        cur.execute(
            "INSERT INTO dim_tipo_tramite (id_tipo_tramite, nombre, descripcion, pb_id) VALUES (%s, %s, %s, %s)",
            (i, _s(r.get("nombre")) or "—", _s(r.get("descripcion")) or None, _s(r.get("pb_id")) or None),
        )
    pb_tipo = {_s(r.get("pb_id")): i for i, (_, r) in enumerate(df_tt.iterrows(), start=1)}

    df_ev = _read_parquet("estado_vehiculo")
    for i, (_, r) in enumerate(df_ev.iterrows(), start=1):
        cur.execute(
            "INSERT INTO dim_estado_vehiculo (id_estado, nombre, descripcion, pb_id) VALUES (%s, %s, %s, %s)",
            (i, _s(r.get("nombre")) or "—", _s(r.get("descripcion")) or None, _s(r.get("pb_id")) or None),
        )
    pb_estado = {_s(r.get("pb_id")): i for i, (_, r) in enumerate(df_ev.iterrows(), start=1)}

    df_ins = _read_parquet("inspector")
    for i, (_, r) in enumerate(df_ins.iterrows(), start=1):
        fc = r.get("fecha_contratacion")
        cur.execute(
            """INSERT INTO dim_inspector (
                id_inspector, nombres, apellidos, cedula, email, telefono,
                fecha_contratacion, id_cargo_ref, pb_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                i,
                _s(r.get("nombres")) or None,
                _s(r.get("apellidos")) or None,
                _s(r.get("cedula")) or None,
                _s(r.get("email")) or None,
                _s(r.get("telefono")) or None,
                str(fc)[:10] if fc and not (isinstance(fc, float) and pd.isna(fc)) else None,
                _s(r.get("id_cargo")) or None,
                _s(r.get("pb_id")) or None,
            ),
        )
    pb_inspector = {_s(r.get("pb_id")): i for i, (_, r) in enumerate(df_ins.iterrows(), start=1)}

    df_prop = _read_parquet("propietario")
    for i, (_, r) in enumerate(df_prop.iterrows(), start=1):
        fr = r.get("fecha_registro")
        cur.execute(
            """INSERT INTO dim_propietario (
                id_propietario, nombres, apellidos, cedula, email, telefono,
                direccion, fecha_registro, pb_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                i,
                _s(r.get("nombres")) or None,
                _s(r.get("apellidos")) or None,
                _s(r.get("cedula")) or "SIN-CEDULA",
                _s(r.get("email")) or None,
                _s(r.get("telefono")) or None,
                _s(r.get("direccion")) or None,
                str(fr)[:10] if fr and not (isinstance(fr, float) and pd.isna(fr)) else None,
                _s(r.get("pb_id")) or None,
            ),
        )
    pb_prop = {_s(r.get("pb_id")): i for i, (_, r) in enumerate(df_prop.iterrows(), start=1)}

    commit_with_retry(conn)
    cur.close()
    return pb_tipo, pb_estado, pb_inspector, pb_prop


def load_fact_flota(conn, df: pd.DataFrame, maps: dict) -> dict:
    """Retorna mapa vin -> id_fact."""
    cur = conn.cursor()
    catalog = maps.get("catalog") or {}
    marca_map = catalog.get("marca", {})
    modelo_map = catalog.get("modelo", {})
    tipo_map = catalog.get("tipo", {})
    cafv_map = catalog.get("cafv", {})
    sql = """
        INSERT INTO fact_flota_electrica (
            id_fact, vin, dol_vehicle_id, id_tiempo, id_ubicacion,
            id_vehiculo, id_utility, id_marca, id_modelo, id_tipo_ev, id_cafv,
            electric_range, cantidad_vehiculos
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1)
    """
    dfx = _df_with_keys(df)
    vin_s = _series_str(dfx["vin"])
    mask = vin_s.ne("")
    dfx = dfx.loc[mask]
    vin_list = vin_s.loc[mask].tolist()
    n = len(dfx)
    print(f"  Cargando fact_flota_electrica ({n} filas, lotes de {BATCH_SIZE})...", flush=True)

    years = pd.to_numeric(dfx["model_year"], errors="coerce")
    id_tiempo = years.map(maps["tiempo"])
    id_ubic = dfx["_clave_ubic"].map(maps["ubicacion"])
    id_veh = dfx["_clave_veh"].map(maps["vehiculo"])
    util = _series_str(dfx["electric_utility"])
    id_util = util.map(maps["utility"]).where(util.ne(""), None)
    mk = _series_str(dfx["make"])
    md = _series_str(dfx["model"])
    tipo = _series_str(dfx["electric_vehicle_type"])
    cafv = _series_str(dfx["cafv_eligibility"])
    id_marca = mk.map(marca_map)
    id_modelo = pd.Series(
        [modelo_map.get((a, b)) for a, b in zip(mk, md)],
        index=dfx.index,
    )
    id_tipo = tipo.map(tipo_map)
    id_cafv = cafv.map(cafv_map)
    dol_ids = _series_int_nullable(dfx["dol_vehicle_id"])
    ranges = _series_int_nullable(dfx["electric_range"])

    all_rows = list(
        zip(
            range(1, n + 1),
            vin_list,
            dol_ids,
            id_tiempo.tolist(),
            id_ubic.tolist(),
            id_veh.tolist(),
            id_util.tolist(),
            id_marca.tolist(),
            id_modelo.tolist(),
            id_tipo.tolist(),
            id_cafv.tolist(),
            ranges,
        )
    )
    vin_to_fact = dict(zip(vin_list, range(1, n + 1)))

    for start in range(0, n, BATCH_SIZE):
        batch_rows = all_rows[start : start + BATCH_SIZE]
        cur.executemany(sql, batch_rows)
        commit_with_retry(conn)
        done = min(start + BATCH_SIZE, n)
        print(f"    fact_flota: {done}/{n} ({100 * done // n}%)...", flush=True)

    cur.close()
    print(f"    fact_flota: {n} filas insertadas", flush=True)
    return vin_to_fact


def load_fact_tramite(conn, maps_pb, vin_to_fact: dict, df_ev: pd.DataFrame):
    pb_ev_to_vin = {}
    if "pb_id" in df_ev.columns:
        for _, r in df_ev.iterrows():
            pb = _s(r.get("pb_id"))
            vin = _s(r.get("vin"))
            if pb and vin:
                pb_ev_to_vin[pb] = vin

    pb_tipo, pb_estado, pb_inspector, pb_prop = maps_pb
    df = _read_parquet("tramite")
    if df.empty:
        return 0

    cur = conn.cursor()
    n = 0
    for i, (_, r) in enumerate(df.iterrows(), start=1):
        n += 1
        pb_ev = _s(r.get("id_ev"))
        vin = pb_ev_to_vin.get(pb_ev, "")
        id_fact_flota = vin_to_fact.get(vin)

        ft = _s(r.get("fecha_tramite"))
        try:
            fecha = pd.to_datetime(ft).to_pydatetime() if ft else None
        except Exception:
            fecha = None

        id_tiempo = fecha.year if fecha else None
        cur.execute(
            """INSERT INTO fact_tramite (
                id_fact_tramite, id_tramite_negocio, fecha_tramite, id_tiempo,
                id_tipo_tramite, id_estado, id_inspector, id_propietario,
                vin, id_fact_flota, cantidad_tramites, observaciones, pb_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, %s, %s)""",
            (
                i,
                i,
                fecha,
                id_tiempo,
                pb_tipo.get(_s(r.get("id_tipo_tramite"))),
                pb_estado.get(_s(r.get("id_estado"))),
                pb_inspector.get(_s(r.get("id_inspector"))),
                pb_prop.get(_s(r.get("id_propietario"))),
                vin or None,
                id_fact_flota,
                _s(r.get("observaciones")) or None,
                _s(r.get("pb_id")) or None,
            ),
        )
    commit_with_retry(conn)
    cur.close()
    return n


def _configure_stdout():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main():
    _configure_stdout()
    ev_path = os.path.join(PARQUET_DIR, "electric_vehicles.parquet")
    if not os.path.isfile(ev_path):
        print("ERROR: falta electric_vehicles.parquet. Ejecuta 01 y 02 antes.", file=sys.stderr)
        sys.exit(1)

    print("Paso 3-4: carga Parquet -> MonetDB (dimensiones + hechos)")
    conn = get_connection()

    if os.path.isfile(DDL_PATH):
        print("  Aplicando DDL...")
        execute_sql_file(conn, DDL_PATH)
        if not table_exists(conn, "dim_tiempo"):
            raise RuntimeError(
                "Tras el DDL no existe dim_tiempo. Revisa warehouse/ddl/01_create_11_tablas.sql"
            )
        print("  [OK] DDL aplicado (staging -> dimensiones -> hechos -> FK)")

    rollback_quiet(conn)
    print("  Limpiando tablas...")
    _truncate_all(conn)

    df_ev = _read_parquet("electric_vehicles")
    max_rows = os.environ.get("ETL_MAX_ROWS", "").strip()
    if max_rows.isdigit():
        n_cap = int(max_rows)
        df_ev = df_ev.head(n_cap)
        print(f"  (ETL_MAX_ROWS={n_cap} - carga parcial para prueba)")
    print(f"  electric_vehicles: {len(df_ev)} filas a cargar")

    n_stg = load_staging(conn, df_ev)
    print(f"  [OK] stg_electric_vehicles: {n_stg} filas")

    maps = build_dims_from_staging(conn, df_ev)
    print(
        f"  [OK] dimensiones desde staging: tiempo={len(maps['tiempo'])}, "
        f"ubicacion={len(maps['ubicacion'])}, vehiculo={len(maps['vehiculo'])}, "
        f"utility={len(maps['utility'])}"
    )

    maps["catalog"] = build_catalog_maps(conn, df_ev)

    maps_pb = load_dims_from_parquet(conn)
    print("  [OK] dimensiones catalogo (tipo_tramite, estado, inspector, propietario)")

    vin_map = load_fact_flota(conn, df_ev, maps)
    print(f"  [OK] fact_flota_electrica: {len(vin_map)} filas")

    n_tr = load_fact_tramite(conn, maps_pb, vin_map, df_ev)
    print(f"  [OK] fact_tramite: {n_tr} filas")

    conn.close()
    print("\nListo. Siguiente: python dw_app.py")
    print("  (CRUD sobre dimensiones y hechos - indicacion 5)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
