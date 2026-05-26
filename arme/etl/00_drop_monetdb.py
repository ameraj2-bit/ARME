"""
Borra las 11 tablas en MonetDB (equivalente a 00_drop_11_tablas.sql).
No requiere mclient — solo Python + pymonetdb.

  python etl/00_drop_monetdb.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DDL_DROP = os.path.join(ROOT, "warehouse", "ddl", "00_drop_11_tablas.sql")

from arme.core.database import execute_sql_file, get_connection, rollback_quiet  # noqa: E402


def main():
    print("Eliminando tablas del DW en MonetDB...")
    conn = get_connection()
    rollback_quiet(conn)
    if os.path.isfile(DDL_DROP):
        execute_sql_file(conn, DDL_DROP)
    else:
        tables = [
            "fact_tramite",
            "fact_flota_electrica",
            "stg_electric_vehicles",
            "dim_propietario",
            "dim_inspector",
            "dim_estado_vehiculo",
            "dim_tipo_tramite",
            "dim_utility",
            "dim_vehiculo",
            "dim_ubicacion",
            "dim_tiempo",
        ]
        cur = conn.cursor()
        for t in tables:
            try:
                cur.execute(f"DROP TABLE IF EXISTS {t}")
                conn.commit()
                print(f"  ✓ DROP {t}")
            except Exception as exc:
                rollback_quiet(conn)
                print(f"  — {t}: {exc}")
        cur.close()
    conn.close()
    print("Listo. Ahora: python etl/03_load_monetdb.py")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
