"""Asigna fecha_registro a propietarios que la tienen vacía (demo / ETL sin fecha)."""
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from arme.core.database import get_connection


def main():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id_propietario FROM dim_propietario
        WHERE fecha_registro IS NULL
        ORDER BY id_propietario
        """
    )
    ids = [int(r[0]) for r in cur.fetchall()]
    today = date.today()
    start = today - timedelta(days=730)
    updated = 0
    for pid in ids:
        days = (today - start).days
        fr = start + timedelta(days=random.randint(0, days))
        cur.execute(
            "UPDATE dim_propietario SET fecha_registro = %s WHERE id_propietario = %s",
            (fr, pid),
        )
        updated += 1
    conn.commit()
    cur.close()
    conn.close()
    print(f"fecha_registro asignada a {updated} propietario(s).")


if __name__ == "__main__":
    main()
