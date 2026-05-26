"""Actualiza ROOT e imports en arme/etl/*.py."""
import os
import re

ETL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arme", "etl")

ROOT_LINE = (
    'ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))'
)

for name in os.listdir(ETL_DIR):
    if not name.endswith(".py") or name == "monetdb_conn.py":
        continue
    path = os.path.join(ETL_DIR, name)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(
        r"ROOT = os\.path\.dirname\(os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)",
        ROOT_LINE,
        text,
    )
    text = re.sub(
        r"sys\.path\.insert\(0, os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)\n",
        "",
        text,
    )
    text = re.sub(
        r"sys\.path\.insert\(0, os\.path\.join\(ROOT, [\"']etl[\"']\)\)\n",
        "",
        text,
    )
    text = text.replace("from monetdb_conn import", "from arme.core.database import")
    if name == "run_pipeline.py":
        text = text.replace("ETL_DIR.parent", "ETL_DIR.parent.parent")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("fixed", name)
