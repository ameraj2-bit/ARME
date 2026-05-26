from arme.modulos._stub import stub_blueprint

bp = stub_blueprint(
    __name__,
    "solicitudes",
    url_prefix="/modulos/solicitudes",
    title="Solicitudes",
    icon="bi-file-earmark-text-fill",
    blurb="Gestión de solicitudes y trámites (avance 50%).",
)
