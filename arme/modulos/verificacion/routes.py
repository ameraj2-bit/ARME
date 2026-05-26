from arme.modulos._stub import stub_blueprint

bp = stub_blueprint(
    __name__,
    "verificacion",
    url_prefix="/modulos/verificacion",
    title="Verificación técnica",
    icon="bi-clipboard2-check-fill",
)
