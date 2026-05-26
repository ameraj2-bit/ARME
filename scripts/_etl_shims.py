"""Genera shims en etl/ que delegan en arme/etl/."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ETL_OLD = os.path.join(ROOT, "etl")
ETL_NEW = os.path.join(ROOT, "arme", "etl")

SHIM = '''"""Compatibilidad: delega en arme.etl.{target}"""
import runpy
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent / "arme" / "etl" / "{target}"

if __name__ == "__main__":
    runpy.run_path(str(_TARGET), run_name="__main__")
'''

MONETDB_SHIM = '''"""Compatibilidad: usar arme.core.database."""
from arme.core.database import (  # noqa: F401
    commit_with_retry,
    execute_sql_file,
    get_connection,
    rollback_quiet,
    table_exists,
)
'''

for name in os.listdir(ETL_NEW):
    if not name.endswith(".py") or name == "__init__.py":
        continue
    path = os.path.join(ETL_OLD, name)
    if name == "monetdb_conn.py":
        with open(path, "w", encoding="utf-8") as f:
            f.write(MONETDB_SHIM)
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(SHIM.format(target=name))
    print("shim", name)
