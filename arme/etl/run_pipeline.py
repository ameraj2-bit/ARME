"""
Ejecuta las indicaciones 1 → 2 → 3 en orden.
  python etl/run_pipeline.py
"""
import subprocess
import sys
from pathlib import Path

ETL_DIR = Path(__file__).resolve().parent
ROOT = ETL_DIR.parent.parent


def run(script: str) -> None:
    path = ETL_DIR / script
    print(f"\n{'=' * 60}\n>>> {script}\n{'=' * 60}")
    r = subprocess.run([sys.executable, str(path)], cwd=str(ROOT))
    if r.returncode != 0:
        sys.exit(r.returncode)


def main():
    run("01_extract_pocketbase.py")
    run("02_to_parquet.py")
    run("03_load_monetdb.py")
    print("\nPipeline completo (MonetDB). Inicia ARME: python run_arme.py")


if __name__ == "__main__":
    main()
