from arme.modulos._stub import stub_blueprint

bp = stub_blueprint(
    __name__,
    "certificados",
    url_prefix="/modulos/certificados",
    title="Certificados",
    icon="bi-award-fill",
    blurb="Emisión de certificados PDF con código QR.",
)
