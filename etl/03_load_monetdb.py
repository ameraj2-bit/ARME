"""Compatibilidad: delega en arme.etl.03_load_monetdb.py"""
import runpy
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent / "arme" / "etl" / "03_load_monetdb.py"

if __name__ == "__main__":
    runpy.run_path(str(_TARGET), run_name="__main__")
