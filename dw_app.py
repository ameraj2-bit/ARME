"""
Compatibilidad: la aplicación vive en arme.app.
Preferir: python run_arme.py
"""
import os

from arme.app import app

if __name__ == "__main__":
    port = int(os.environ.get("ARME_PORT", os.environ.get("DW_PORT", "5051")))
    print(f"ARME — http://127.0.0.1:{port}/  (usa run_arme.py)")
    app.run(debug=True, port=port)
