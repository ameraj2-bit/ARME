"""
Regenera electric_vehicles.parquet con columnas completas.

Usar si el Parquet solo tiene pb_id (PocketBase devolvió registros vacíos en la API).
Origen: CSV del dataset (misma ruta que migrar_electric.py) o JSON raw si trae campos.

  python etl/02b_rebuild_electric_parquet.py
"""
import csv
import json
import os
import sys

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PARQUET_DIR = os.environ.get("PARQUET_DIR", os.path.join(ROOT, "data", "stage"))
RAW_JSON = os.path.join(ROOT, "data", "raw", "electric_vehicles.json")
CSV_PATH = os.environ.get(
    "ELECTRIC_CSV_PATH",
    r"C:\Users\PC\Desktop\Materias 6to\Construcción de software\Electric_Vehicle_Population_Data_20260507.csv",
)


def _parse_int(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def from_csv() -> pd.DataFrame:
    if not os.path.isfile(CSV_PATH):
        raise FileNotFoundError(f"No existe CSV: {CSV_PATH}")
    rows = []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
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
            )
    return pd.DataFrame(rows)


def from_json_if_rich() -> pd.DataFrame | None:
    if not os.path.isfile(RAW_JSON):
        return None
    with open(RAW_JSON, encoding="utf-8") as f:
        records = json.load(f)
    if not records:
        return None
    keys = set(records[0].keys()) - {"id", "collectionId", "collectionName", "expand"}
    if not keys:
        return None
    rows = []
    for rec in records:
        row = {"pb_id": rec.get("id")}
        for k in keys:
            row[k] = rec.get(k)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    os.makedirs(PARQUET_DIR, exist_ok=True)
    dst = os.path.join(PARQUET_DIR, "electric_vehicles.parquet")

    df = from_json_if_rich()
    source = "PocketBase JSON"
    if df is None or "vin" not in df.columns:
        print("JSON de PB sin campos de negocio; usando CSV...")
        df = from_csv()
        source = "CSV"

    df.to_parquet(dst, index=False)
    print(f"Listo: {dst}")
    print(f"  Origen: {source}")
    print(f"  Filas: {len(df)}")
    print(f"  Columnas: {list(df.columns)}")
    print("\nSiguiente:")
    print("  python etl/00_drop_monetdb.py")
    print("  python -u etl/03_load_monetdb.py")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
