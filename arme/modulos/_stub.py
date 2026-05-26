"""Blueprints «Próximamente» para módulos ARME aún no implementados."""
from flask import Blueprint, render_template


def stub_blueprint(
    import_name: str,
    name: str,
    *,
    url_prefix: str,
    title: str,
    icon: str = "bi-hourglass-split",
    blurb: str = "",
):
    bp = Blueprint(name, import_name, url_prefix=url_prefix)

    @bp.route("/")
    def proximamente():
        return render_template(
            "arme/modulos/proximamente.html",
            title=title,
            icon=icon,
            blurb=blurb,
            active_nav=f"mod_{name}",
        )

    return bp
