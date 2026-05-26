from arme.modulos._stub import stub_blueprint

bp = stub_blueprint(
    __name__,
    "usuarios",
    url_prefix="/modulos/usuarios",
    title="Usuarios y roles",
    icon="bi-shield-lock-fill",
    blurb="Autenticación y control de acceso por rol.",
)
