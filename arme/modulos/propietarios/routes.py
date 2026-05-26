"""Redirecciones al CRUD unificado de dimensiones (slug=propietario) + API búsqueda."""
from flask import Blueprint, jsonify, redirect, request, url_for

from arme.modulos.propietarios.repository import buscar_para_selector

bp = Blueprint("propietarios", __name__, url_prefix="/modulos/propietarios")


@bp.route("/")
def index():
    return redirect(url_for("dim_lista", slug="propietario"))


@bp.route("/nuevo")
def nuevo():
    return redirect(url_for("dim_nuevo", slug="propietario", **request.args.to_dict()))


@bp.route("/api/buscar")
def api_buscar():
    q = request.args.get("q", "").strip()
    limit = request.args.get("limit", 30, type=int)
    rows, err = buscar_para_selector(q, limit=limit)
    if err:
        return jsonify({"error": err}), 500
    return jsonify(
        {
            "items": [
                {
                    "id_propietario": r["id_propietario"],
                    "label": r.get("label"),
                    "nombres": r.get("nombres"),
                    "apellidos": r.get("apellidos"),
                    "cedula": r.get("cedula"),
                }
                for r in rows
            ],
            "q": q,
        }
    )


@bp.route("/<int:id_propietario>")
def detalle(id_propietario):
    return redirect(url_for("dim_detalle", slug="propietario", pk_val=id_propietario))


@bp.route("/<int:id_propietario>/editar")
def editar(id_propietario):
    return redirect(url_for("dim_editar", slug="propietario", pk_val=id_propietario))
