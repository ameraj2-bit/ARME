"""
Crea tablas dim_marca, dim_tipo_ev, dim_cafv, dim_modelo y las puebla desde dim_vehiculo.

Uso: python etl/06_setup_catalog_dimensions.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arme.core.database import execute_sql_file, get_connection  # noqa: E402

DDL = os.path.join(ROOT, "warehouse", "ddl", "02_add_catalog_dimensions.sql")


def _s(val):
    if val is None:
        return None
    t = str(val).strip()
    return t if t else None


def _run_alters_safe(cur):
    """Idempotente: columnas en dim_vehiculo y FK de modelo."""
    alters = [
        "ALTER TABLE dim_vehiculo ADD COLUMN id_marca INTEGER",
        "ALTER TABLE dim_vehiculo ADD COLUMN id_tipo_ev INTEGER",
        "ALTER TABLE dim_vehiculo ADD COLUMN id_cafv INTEGER",
        "ALTER TABLE dim_vehiculo ADD COLUMN id_modelo INTEGER",
    ]
    for sql in alters:
        try:
            cur.execute(sql)
        except Exception:
            pass
    try:
        cur.execute(
            """ALTER TABLE dim_modelo ADD CONSTRAINT fk_modelo_marca
               FOREIGN KEY (id_marca) REFERENCES dim_marca (id_marca)"""
        )
    except Exception:
        pass


def populate(cur):
    cur.execute("SELECT COUNT(*) FROM dim_marca")
    if cur.fetchone()[0] > 0:
        print("  Catálogos ya tienen datos; omitiendo población.")
        return

    cur.execute(
        "SELECT DISTINCT make FROM dim_vehiculo WHERE make IS NOT NULL ORDER BY make"
    )
    map_marca = {}
    for i, (nombre,) in enumerate(cur.fetchall(), start=1):
        n = _s(nombre)
        if not n:
            continue
        cur.execute(
            "INSERT INTO dim_marca (id_marca, nombre, nombre_normalizado) VALUES (%s, %s, %s)",
            (i, n, n.upper()),
        )
        map_marca[n] = i
    print(f"  dim_marca: {len(map_marca)} filas")

    cur.execute(
        """SELECT DISTINCT electric_vehicle_type FROM dim_vehiculo
           WHERE electric_vehicle_type IS NOT NULL ORDER BY 1"""
    )
    map_tipo = {}
    for i, (nombre,) in enumerate(cur.fetchall(), start=1):
        n = _s(nombre)
        if not n:
            continue
        cur.execute(
            "INSERT INTO dim_tipo_ev (id_tipo_ev, nombre) VALUES (%s, %s)",
            (i, n),
        )
        map_tipo[n] = i
    print(f"  dim_tipo_ev: {len(map_tipo)} filas")

    cur.execute(
        """SELECT DISTINCT cafv_eligibility FROM dim_vehiculo
           WHERE cafv_eligibility IS NOT NULL ORDER BY 1"""
    )
    map_cafv = {}
    for i, (nombre,) in enumerate(cur.fetchall(), start=1):
        n = _s(nombre)
        if not n:
            continue
        cur.execute(
            "INSERT INTO dim_cafv (id_cafv, nombre) VALUES (%s, %s)",
            (i, n),
        )
        map_cafv[n] = i
    print(f"  dim_cafv: {len(map_cafv)} filas")

    cur.execute(
        """SELECT DISTINCT make, model FROM dim_vehiculo
           WHERE make IS NOT NULL AND model IS NOT NULL
           ORDER BY make, model"""
    )
    map_modelo = {}
    mid = 0
    for make, model in cur.fetchall():
        mk, md = _s(make), _s(model)
        if not mk or not md:
            continue
        key = (mk, md)
        if key in map_modelo:
            continue
        id_marca = map_marca.get(mk)
        mid += 1
        cur.execute(
            "INSERT INTO dim_modelo (id_modelo, id_marca, nombre) VALUES (%s, %s, %s)",
            (mid, id_marca, md),
        )
        map_modelo[key] = mid
    print(f"  dim_modelo: {len(map_modelo)} filas")

    cur.execute("SELECT id_vehiculo, make, model, electric_vehicle_type, cafv_eligibility FROM dim_vehiculo")
    updated = 0
    for id_veh, make, model, tipo, cafv in cur.fetchall():
        cur.execute(
            """UPDATE dim_vehiculo SET id_marca=%s, id_tipo_ev=%s, id_cafv=%s, id_modelo=%s
               WHERE id_vehiculo=%s""",
            (
                map_marca.get(_s(make)),
                map_tipo.get(_s(tipo)),
                map_cafv.get(_s(cafv)),
                map_modelo.get((_s(make), _s(model))) if make and model else None,
                id_veh,
            ),
        )
        updated += 1
    print(f"  dim_vehiculo: FK actualizadas en {updated} filas")


def main():
    print("Configurando dimensiones de catalogo...")
    conn = get_connection()
    cur = conn.cursor()
    try:
        execute_sql_file(conn, DDL)
        _run_alters_safe(cur)
        conn.commit()
        populate(cur)
        conn.commit()
        print("\nListo. Abre http://127.0.0.1:5051/catalogo")
    except Exception as exc:
        conn.rollback()
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
