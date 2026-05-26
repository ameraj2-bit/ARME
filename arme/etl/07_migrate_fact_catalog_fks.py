"""
Agrega columnas de catalogo en fact_flota y rellena desde dim_vehiculo + catalogos.

Uso: python etl/07_migrate_fact_catalog_fks.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arme.core.database import get_connection  # noqa: E402


def _safe_alter(cur, sql):
    try:
        cur.execute(sql)
        return True
    except Exception:
        return False


def main():
    print("Migrando fact_flota -> catalogos (marca, modelo, tipo EV, CAFV)...")
    conn = get_connection()
    cur = conn.cursor()
    try:
        for col in ("id_marca", "id_modelo", "id_tipo_ev", "id_cafv"):
            _safe_alter(cur, f"ALTER TABLE fact_flota_electrica ADD COLUMN {col} INTEGER")
        conn.commit()

        cur.execute(
            """
            UPDATE fact_flota_electrica AS f
            SET id_marca = m.id_marca,
                id_modelo = mo.id_modelo,
                id_tipo_ev = te.id_tipo_ev,
                id_cafv = c.id_cafv
            FROM dim_vehiculo AS v
            LEFT JOIN dim_marca AS m ON m.nombre = v.make
            LEFT JOIN dim_modelo AS mo ON mo.id_marca = m.id_marca AND mo.nombre = v.model
            LEFT JOIN dim_tipo_ev AS te ON te.nombre = v.electric_vehicle_type
            LEFT JOIN dim_cafv AS c ON c.nombre = v.cafv_eligibility
            WHERE v.id_vehiculo = f.id_vehiculo
            """
        )
        conn.commit()
        print(f"  [OK] Filas actualizadas desde dim_vehiculo: {cur.rowcount}")
        print("\nListo. Reinicia dw_app.py si estaba en ejecucion.")
    except Exception as exc:
        conn.rollback()
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
