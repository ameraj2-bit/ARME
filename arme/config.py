"""Rutas y configuración de la aplicación ARME."""
import os

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PACKAGE_DIR)

ARME_TEMPLATES = os.path.join(PACKAGE_DIR, "web", "templates")
ARME_STATIC = os.path.join(PACKAGE_DIR, "web", "static")

ARME_SECRET_KEY = os.environ.get(
    "ARME_SECRET_KEY",
    os.environ.get("DW_SECRET_KEY", "arme-voltservice-2026"),
)

PER_PAGE_DEFAULT = 20
