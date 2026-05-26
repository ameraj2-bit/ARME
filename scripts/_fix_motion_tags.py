import re
from pathlib import Path

for p in Path(__file__).resolve().parents[1].joinpath("arme/web/templates/arme/modulos").rglob("*.html"):
    t = p.read_text(encoding="utf-8")
    n = t.replace("</motion>", "</div>")
    n = re.sub(r"<motion\b", "<div", n)
    if n != t:
        p.write_text(n, encoding="utf-8")
        print("fixed", p)
