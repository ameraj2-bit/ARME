"""Rellena propietarios ETL vacíos con datos aleatorios en MonetDB."""
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from arme.core.database import get_connection

NOMBRES_M = [
    "Juan", "Carlos", "Luis", "José", "Miguel", "Andrés", "Diego", "Pablo",
    "Fernando", "Ricardo", "Roberto", "Daniel", "Jorge", "Francisco", "Manuel",
]
NOMBRES_F = [
    "María", "Ana", "Laura", "Carmen", "Patricia", "Rosa", "Elena", "Sofía",
    "Lucía", "Gabriela", "Daniela", "Andrea", "Paola", "Verónica", "Mónica",
]
APELLIDOS = [
    "García", "Rodríguez", "Martínez", "López", "González", "Pérez", "Sánchez",
    "Ramírez", "Torres", "Flores", "Rivera", "Gómez", "Díaz", "Morales", "Ortiz",
    "Castillo", "Vargas", "Romero", "Herrera", "Medina", "Aguilar", "Vega",
]
CIUDADES = [
    ("Guayaquil", "Guayas"),
    ("Quito", "Pichincha"),
    ("Cuenca", "Azuay"),
    ("Ambato", "Tungurahua"),
    ("Manta", "Manabí"),
    ("Loja", "Loja"),
    ("Machala", "El Oro"),
]


def gen_person(pid: int, used_cedulas: set[str]):
    fem = random.random() < 0.45
    nombres = random.choice(NOMBRES_F if fem else NOMBRES_M)
    ap1, ap2 = random.sample(APELLIDOS, 2)
    apellidos = f"{ap1} {ap2}"
    for _ in range(100):
        cedula = f"{random.randint(1, 24):02d}{random.randint(10000000, 99999999)}"
        if cedula not in used_cedulas:
            used_cedulas.add(cedula)
            break
    else:
        cedula = f"09{pid:08d}"[:10]
        used_cedulas.add(cedula)
    email = f"{nombres.lower().replace('á','a').replace('é','e')}.{ap1.lower()}{pid}@arme-demo.ec"
    telefono = f"09{random.randint(7, 9)}{random.randint(10000000, 99999999)}"
    ciudad, _ = random.choice(CIUDADES)
    direccion = f"Av. Principal {random.randint(100, 999)}, {ciudad}"
    return nombres, apellidos, cedula, email, telefono, direccion


def main():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id_propietario FROM dim_propietario
        WHERE nombres IS NULL
           OR CAST(nombres AS VARCHAR) = 'None'
           OR cedula = 'SIN-CEDULA'
        ORDER BY id_propietario
        """
    )
    ids = [int(r[0]) for r in cur.fetchall()]

    cur.execute(
        """
        SELECT cedula FROM dim_propietario
        WHERE cedula IS NOT NULL AND cedula != 'SIN-CEDULA'
        """
    )
    used = {str(r[0]) for r in cur.fetchall()}

    updated = 0
    for pid in ids:
        data = gen_person(pid, used)
        cur.execute(
            """
            UPDATE dim_propietario SET
                nombres = %s, apellidos = %s, cedula = %s,
                email = %s, telefono = %s, direccion = %s
            WHERE id_propietario = %s
            """,
            (*data, pid),
        )
        updated += 1

    conn.commit()
    cur.close()
    conn.close()
    print(f"Propietarios actualizados con datos aleatorios: {updated}")


if __name__ == "__main__":
    main()
