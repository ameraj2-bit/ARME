"""One-off: genera arme/app.py y meta desde dw_app.py."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_app = os.path.join(ROOT, "dw_app.py")
with open(src_app, encoding="utf-8") as f:
    text = f.read()


def extract_dict(name: str) -> str:
    m = re.search(rf"^{name} = \{{", text, re.M)
    if not m:
        raise SystemExit(f"missing {name}")
    start = m.start()
    depth = 0
    i = m.end() - 1
    while i < len(text):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
        i += 1
    raise SystemExit(f"unclosed {name}")


dims = extract_dict("DIMENSIONS")
cats = extract_dict("CATALOGS")
facts = extract_dict("FACTS")

for rel, content in [
    ("arme/dimensiones/meta.py", dims),
    ("arme/catalogo/meta.py", cats),
    ("arme/padron/meta.py", facts),
]:
    path = os.path.join(ROOT, rel)
    with open(path, "w", encoding="utf-8") as f:
        f.write('"""Metadatos CRUD del data warehouse."""\n\n')
        f.write(content)
        f.write("\n")

app_text = text
for block in (dims, cats, facts):
    app_text = app_text.replace(block + "\n\n", "")
    app_text = app_text.replace(block + "\n", "")

old_end = app_text.find("@app.context_processor")
app_body = app_text[old_end:]

header = '''"""
ARME — aplicación web (CRUD DW / padrón DOL en MonetDB).
Ejecutar: python run_arme.py  →  http://127.0.0.1:5051/
"""
import os

from flask import Flask, flash, redirect, render_template, request, url_for

from arme.catalogo.meta import CATALOGS
from arme.config import ARME_SECRET_KEY, ARME_STATIC, ARME_TEMPLATES
from arme.core.repository import (
    PER_PAGE_DEFAULT,
    count_table,
    delete_by_pk,
    get_by_pk,
    get_dashboard_stats,
    get_recent_flota,
    get_fact_flota_detalle_rows,
    get_fact_tramite_detalle_rows,
    get_tramite_operativo_detalle_rows,
    insert_row,
    save_tramite_operativo_from_flota,
    list_all_rows,
    list_fact_flota_page,
    list_fact_tramite_page,
    list_table_page,
    next_pk,
    pagination_info,
    update_row,
)
from arme.dimensiones.meta import DIMENSIONS
from arme.padron.meta import FACTS

'''

app_text = header + app_body
app_text = app_text.replace(
    "app = Flask(__name__)",
    "app = Flask(__name__, template_folder=ARME_TEMPLATES, static_folder=ARME_STATIC)",
)
app_text = app_text.replace(
    'app.secret_key = os.environ.get("DW_SECRET_KEY", "voltservice-dw-2026")',
    "app.secret_key = ARME_SECRET_KEY",
)
app_text = app_text.replace('render_template("dw/', 'render_template("arme/')
app_text = app_text.replace("from dw.synthetic_flota import", "from arme.padron.synthetic_flota import")
app_text = app_text.replace(
    'print(f"VoltService DW — http://127.0.0.1:{port}/")',
    'print(f"ARME — http://127.0.0.1:{port}/")',
)

out = os.path.join(ROOT, "arme", "app.py")
with open(out, "w", encoding="utf-8") as f:
    f.write(app_text)
print("Wrote", out)
