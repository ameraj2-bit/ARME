from arme.modulos._stub import stub_blueprint

bp = stub_blueprint(
    __name__,
    "reportes",
    url_prefix="/modulos/reportes",
    title="Reportes",
    icon="bi-bar-chart-fill",
    blurb="Dashboards e informes analíticos.",
)
