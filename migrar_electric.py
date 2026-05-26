import csv
import os
import sys
import time

import requests
from requests.adapters import HTTPAdapter

PB_URL = os.environ.get("PB_URL", "http://127.0.0.1:8090")
PB_EMAIL = os.environ.get("PB_EMAIL", "ameraj2@uteq.edu.ec")
PB_PASSWORD = os.environ.get("PB_PASSWORD", "Wangyibo05")

CSV_PATH = os.environ.get(
    "ELECTRIC_CSV_PATH",
    r"C:\Users\PC\Desktop\Materias 6to\Construcción de software\Electric_Vehicle_Population_Data_20260507.csv",
)


def _parse_int(value):
    """Entero para campos numéricos de PocketBase; vacío o inválido -> None."""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def _request_with_retry(session, method, url, *, headers=None, json=None, max_retries=12):
    """Una sola conexión TCP reutilizable evita agotar puertos efímeros en Windows (WinError 10048)."""
    delay = 2.0
    last_exc = None
    for attempt in range(max_retries):
        try:
            fn = session.post if method.upper() == "POST" else session.get
            kwargs = {"timeout": 120}
            if headers is not None:
                kwargs["headers"] = headers
            if json is not None:
                kwargs["json"] = json
            return fn(url, **kwargs)
        except (requests.exceptions.ConnectionError, OSError) as exc:
            last_exc = exc
            if attempt == max_retries - 1:
                raise last_exc
            time.sleep(delay)
            delay = min(delay * 1.4, 60.0)


def main():
    session = requests.Session()
    # Un solo pool evita abrir miles de sockets hacia 127.0.0.1:8090
    adapter = HTTPAdapter(pool_connections=1, pool_maxsize=1, max_retries=0)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    auth = _request_with_retry(
        session,
        "POST",
        f"{PB_URL}/api/collections/_superusers/auth-with-password",
        headers=None,
        json={"identity": PB_EMAIL, "password": PB_PASSWORD},
    )
    if auth.status_code != 200:
        print("Error de autenticación:", auth.status_code, auth.text[:500], file=sys.stderr)
        sys.exit(1)
    token = auth.json().get("token")
    if not token:
        print("Respuesta de auth sin token:", auth.text[:500], file=sys.stderr)
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    if not os.path.isfile(CSV_PATH):
        print(f"No existe el CSV: {CSV_PATH}", file=sys.stderr)
        sys.exit(1)

    print("Iniciando migración de electric_vehicles...")

    exitosos = 0
    errores = 0
    primeros_errores = []

    url = f"{PB_URL}/api/collections/electric_vehicles/records"

    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            data = {
                "vin": (row.get("VIN (1-10)") or "").strip(),
                "county": (row.get("County") or "").strip(),
                "city": (row.get("City") or "").strip(),
                "state": (row.get("State") or "").strip(),
                "postal_code": (row.get("Postal Code") or "").strip(),
                "model_year": _parse_int(row.get("Model Year")),
                "make": (row.get("Make") or "").strip(),
                "model": (row.get("Model") or "").strip(),
                "electric_vehicle_type": (row.get("Electric Vehicle Type") or "").strip(),
                "cafv_eligibility": (
                    row.get("Clean Alternative Fuel Vehicle (CAFV) Eligibility") or ""
                ).strip(),
                "electric_range": _parse_int(row.get("Electric Range")),
                "legislative_district": _parse_int(row.get("Legislative District")),
                "dol_vehicle_id": _parse_int(row.get("DOL Vehicle ID")),
                "vehicle_location": (row.get("Vehicle Location") or "").strip(),
                "electric_utility": (row.get("Electric Utility") or "").strip(),
                "census_tract": (row.get("2020 Census Tract") or "").strip(),
            }

            resp = _request_with_retry(session, "POST", url, headers=headers, json=data)

            if resp.status_code in (200, 201):
                exitosos += 1
            else:
                errores += 1
                if len(primeros_errores) < 5:
                    try:
                        body = resp.json()
                    except Exception:
                        body = resp.text[:300]
                    primeros_errores.append((i + 1, resp.status_code, body))

            if (i + 1) % 1000 == 0:
                print(f"  Procesados: {i + 1} registros... (ok={exitosos}, err={errores})")

    print(f"\n{exitosos} registros migrados correctamente")
    print(f"{errores} filas con error de API")
    if primeros_errores:
        print("\nPrimeros errores (índice fila, código, cuerpo):")
        for item in primeros_errores:
            print(" ", item)
    print("Listo.")


if __name__ == "__main__":
    main()
