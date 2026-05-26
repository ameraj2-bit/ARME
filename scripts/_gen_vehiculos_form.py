from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "arme/web/templates/arme/fact_form.html").read_text(encoding="utf-8")
start = src.index('<form method="post">')
end = src.index("</form>") + len("</form>")
form = src[start:end]
cut = form.rfind('<motion class="d-flex flex-wrap gap-2')
if cut == -1:
    cut = form.rfind('<div class="d-flex flex-wrap gap-2')
form_body = form[:cut].rstrip()

out = """{% extends "arme/base_dw.html" %}
{% block title %}Alta manual vehículo — ARME{% endblock %}
{% block content %}
<div class="mb-4">
    <a href="{{ url_for('vehiculos.index') }}" class="btn btn-sm btn-outline-secondary mb-2"><i class="bi bi-arrow-left"></i> Volver</a>
    <h1 class="dw-page-title h4 mb-0">Alta manual en padrón</h1>
    <p class="text-muted small mb-0">Se guardará con <code>origen=manual</code> en <code>fact_flota_electrica</code>.</p>
</div>
<div class="row justify-content-center">
<div class="col-lg-9">
<div class="alert alert-info small">Vincule un propietario en el trámite operativo.
    <a href="{{ url_for('propietarios.nuevo') }}">Crear propietario</a> ·
    <a href="{{ url_for('propietarios.index') }}">Buscar existente</a>
</div>
<div class="card dw-form-card">
<div class="card-header py-2 fw-semibold">Datos del vehículo</div>
<div class="card-body p-4">
"""
out += form_body
out += """
<div class="d-flex gap-2 pt-3 border-top mt-2">
<button type="submit" class="btn btn-primary">Registrar vehículo</button>
<a href="{{ url_for('vehiculos.index') }}" class="btn btn-outline-secondary">Cancelar</a>
</div>
</form>
</div></div></motion></div></div>
{% endblock %}
"""
out = out.replace("</motion>", "</div>").replace("<motion", "<div")
(ROOT / "arme/web/templates/arme/modulos/vehiculos/form.html").write_text(out, encoding="utf-8")
print("ok")
