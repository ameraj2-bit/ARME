"""Cliente PocketBase: autenticación y extracción paginada."""
import os
import time

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter

load_dotenv()

PB_URL = os.environ.get("PB_URL", "http://127.0.0.1:8090").rstrip("/")
PB_EMAIL = os.environ.get("PB_EMAIL", "")
PB_PASSWORD = os.environ.get("PB_PASSWORD", "")

# Colecciones que alimentan el DW (11 tablas MonetDB)
COLLECTIONS_DW = [
    "electric_vehicles",
    "tipo_tramite",
    "estado_vehiculo",
    "inspector",
    "propietario",
    "tramite",
]


def _request_with_retry(session, method, url, *, headers=None, json=None, params=None, max_retries=8):
    delay = 1.5
    last_exc = None
    for attempt in range(max_retries):
        try:
            fn = getattr(session, method.lower())
            kwargs = {"timeout": 120}
            if headers is not None:
                kwargs["headers"] = headers
            if json is not None:
                kwargs["json"] = json
            if params is not None:
                kwargs["params"] = params
            return fn(url, **kwargs)
        except (requests.exceptions.ConnectionError, OSError) as exc:
            last_exc = exc
            if attempt == max_retries - 1:
                raise last_exc
            time.sleep(delay)
            delay = min(delay * 1.5, 45.0)


def auth_session():
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=2, pool_maxsize=4, max_retries=0)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    if not PB_EMAIL or not PB_PASSWORD:
        raise RuntimeError("Define PB_EMAIL y PB_PASSWORD en .env")

    auth = _request_with_retry(
        session,
        "post",
        f"{PB_URL}/api/collections/_superusers/auth-with-password",
        json={"identity": PB_EMAIL, "password": PB_PASSWORD},
    )
    if auth.status_code != 200:
        raise RuntimeError(f"Auth PocketBase falló: {auth.status_code} {auth.text[:400]}")

    token = auth.json().get("token")
    if not token:
        raise RuntimeError("Respuesta de auth sin token")

    session.headers["Authorization"] = f"Bearer {token}"
    return session


def fetch_all_records(session, collection: str, per_page: int = 500) -> list[dict]:
    """Indicación 1: extraer todos los registros de una colección."""
    page = 1
    items: list[dict] = []
    while True:
        resp = _request_with_retry(
            session,
            "get",
            f"{PB_URL}/api/collections/{collection}/records",
            params={"page": page, "perPage": per_page},
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"Error leyendo {collection} pág. {page}: {resp.status_code} {resp.text[:300]}"
            )
        body = resp.json()
        batch = body.get("items") or []
        items.extend(batch)
        total_pages = body.get("totalPages") or 1
        if page >= total_pages:
            break
        page += 1
        if page % 10 == 0:
            print(f"  {collection}: página {page}/{total_pages} ({len(items)} registros)")
    return items
