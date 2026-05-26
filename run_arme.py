"""
Punto de entrada ARME (sustituye dw_app.py).
  python run_arme.py  →  http://127.0.0.1:5051/
"""
import os

from arme.app import app

if __name__ == "__main__":
    port = int(os.environ.get("ARME_PORT", os.environ.get("DW_PORT", "5051")))
    print(f"ARME — http://127.0.0.1:{port}/")
    app.run(debug=True, port=port)
