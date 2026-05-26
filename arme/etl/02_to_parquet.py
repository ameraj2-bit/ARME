"""
Indicación 2 — CONVERTIR EL DATASET EN ARCHIVO PARQUET (antes de cargar a MonetDB)
Lee data/raw/*.json y escribe data/stage/*.parquet
"""
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DIR = os.environ.get("RAW_DIR", os.path.join(ROOT, "data", "raw"))
PARQUET_DIR = os.environ.get("PARQUET_DIR", os.path.join(ROOT, "data", "stage"))


def _flatten_pb_record(rec: dict) -> dict:
    """Campos de negocio + id de PocketBase."""
    row = {"pb_id": rec.get("id")}
    for key, val in rec.items():
        if key.startswith("@") or key in ("collectionId", "collectionName", "expand"):
            continue
        if key == "id":
            continue
        row[key] = val
    return row


def json_to_parquet(name: str) -> tuple[int, str]:
    src = os.path.join(RAW_DIR, f"{name}.json")
    if not os.path.isfile(src):
        raise FileNotFoundError(f"No existe {src}. Ejecuta primero: python etl/01_extract_pocketbase.py")

    with open(src, encoding="utf-8") as f:
        records = json.load(f)

    if not records:
        df = pd.DataFrame()
    else:
        rows = [_flatten_pb_record(r) for r in records]
        df = pd.DataFrame(rows)

    dst = os.path.join(PARQUET_DIR, f"{name}.parquet")
    df.to_parquet(dst, index=False)
    return len(df), dst


def main():
    os.makedirs(PARQUET_DIR, exist_ok=True)
    print("Paso 2: conversión JSON → Parquet")
    print(f"  Origen: {RAW_DIR}")
    print(f"  Destino: {PARQUET_DIR}")

    if not os.path.isdir(RAW_DIR):
        print(f"ERROR: no hay carpeta {RAW_DIR}", file=sys.stderr)
        sys.exit(1)

    archivos = [f[:-5] for f in os.listdir(RAW_DIR) if f.endswith(".json")]
    if not archivos:
        print("ERROR: no hay .json en data/raw/", file=sys.stderr)
        sys.exit(1)

    for name in sorted(archivos):
        n, path = json_to_parquet(name)
        print(f"  ✓ {name}.parquet ({n} filas)")

    ev_pq = os.path.join(PARQUET_DIR, "electric_vehicles.parquet")
    if os.path.isfile(ev_pq):
        import pyarrow.parquet as pq

        cols = set(pq.read_schema(ev_pq).names)
        needed = {"vin", "make", "model", "model_year", "county", "city"}
        if not needed.issubset(cols):
            print(
                "\nAVISO: electric_vehicles.parquet no tiene columnas de negocio "
                f"(tiene {sorted(cols)}). PocketBase devolvió registros vacíos.\n"
                "  Regenera desde CSV: python etl/02b_rebuild_electric_parquet.py",
                file=sys.stderr,
            )
            sys.exit(1)

    print("\nSiguiente: python etl/03_load_monetdb.py")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
