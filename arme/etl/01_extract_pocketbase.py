"""
Indicación 1 — EXTRAER DATASET DESDE POCKETBASE
Guarda JSON en data/raw/ (un archivo por colección).
"""
import json
import os
import sys

from pb_client import COLLECTIONS_DW, auth_session, fetch_all_records

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DIR = os.environ.get("RAW_DIR", os.path.join(ROOT, "data", "raw"))


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    print("Paso 1: extracción desde PocketBase")
    print(f"  Destino: {RAW_DIR}")

    session = auth_session()
    resumen = []

    for name in COLLECTIONS_DW:
        print(f"\n→ Colección: {name}")
        records = fetch_all_records(session, name)
        path = os.path.join(RAW_DIR, f"{name}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=0)
        resumen.append((name, len(records), path))
        print(f"  ✓ {len(records)} registros → {path}")

    print("\n--- Resumen extracción ---")
    for name, n, path in resumen:
        print(f"  {name}: {n} filas")
    print("\nSiguiente: python etl/02_to_parquet.py")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
