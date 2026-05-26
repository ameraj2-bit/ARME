"""Rutas del módulo Vehículos: lookup VIN en padrón DOL y alta manual."""
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from arme.config import PER_PAGE_DEFAULT
from arme.modulos.vehiculos import repository as repo
from arme.core.repository import assign_propietario_to_flota
from arme.padron.flota_manual import (
    flota_form_lookups,
    flota_form_template_ctx,
    save_manual_flota,
)


def _vehiculos_form_kw(lookups, data, modo):
    return flota_form_template_ctx(
        lookups,
        data,
        modo,
        inspector_api=url_for("api_buscar_inspector"),
        propietario_api=url_for("propietarios.api_buscar"),
    )

bp = Blueprint("vehiculos", __name__, url_prefix="/modulos/vehiculos")
PER_PAGE = PER_PAGE_DEFAULT


def _vin_from_detail_rows(detail_rows: list[dict]) -> str:
    for row in detail_rows:
        if row.get("label") == "VIN":
            v = str(row.get("value", "")).strip().upper()
            return v if v and v != "—" else ""
    return ""


@bp.route("/")
def index():
    """Consulta VIN en el padrón DOL."""
    vin = request.args.get("vin", "").strip().upper()
    resultado = None
    if vin:
        resultado, err = repo.consulta_padron_vin(vin)
        if err:
            flash(f"Error al consultar padrón: {err}", "danger")
        elif not resultado:
            flash(f"El VIN {vin} no está en el padrón DOL. Puede registrarlo manualmente.", "warning")

    manual_rows, manual_total, err_m = repo.list_manual_flota(page=1, per_page=5)
    if err_m:
        flash(f"Error al listar altas manuales: {err_m}", "danger")

    return render_template(
        "arme/modulos/vehiculos/index.html",
        vin=vin,
        resultado=resultado,
        manual_recientes=manual_rows,
        manual_total=manual_total,
        active_nav="mod_vehiculos",
    )


@bp.route("/consulta", methods=["POST"])
def consulta():
    vin = request.form.get("vin", "").strip().upper()
    if not vin:
        flash("Ingrese un VIN para consultar.", "danger")
        return redirect(url_for("vehiculos.index"))
    return redirect(url_for("vehiculos.index", vin=vin))


@bp.route("/manuales")
def manuales():
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    rows, total, err = repo.list_manual_flota(search=search, page=page, per_page=PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    pager = repo.pager(total, page, PER_PAGE)
    return render_template(
        "arme/modulos/vehiculos/manuales.html",
        rows=rows,
        search=search,
        pager=pager,
        total=total,
        active_nav="mod_vehiculos",
    )


@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    vin_prefill = request.args.get("vin", "").strip().upper()

    if request.method == "POST":
        lookups = flota_form_lookups()
        vin = request.form.get("vin", "").strip().upper()
        existe, err_v = repo.vin_exists(vin)
        if err_v:
            flash(f"Error al verificar VIN: {err_v}", "danger")
            return render_template(
                "arme/modulos/vehiculos/form.html",
                modo="nuevo",
                data=request.form,
                active_nav="mod_vehiculos",
                **_vehiculos_form_kw(lookups, request.form, "nuevo"),
            )
        if existe:
            flash(f"El VIN {vin} ya existe en el padrón.", "danger")
            return redirect(url_for("vehiculos.index", vin=vin))

        id_fact, err = save_manual_flota(request.form)
        if err and not id_fact:
            flash(err, "danger")
            return render_template(
                "arme/modulos/vehiculos/form.html",
                modo="nuevo",
                data=request.form,
                active_nav="mod_vehiculos",
                **_vehiculos_form_kw(lookups, request.form, "nuevo"),
            )
        if err:
            flash(err, "warning")
        else:
            flash("Vehículo registrado manualmente en el padrón (origen=manual).", "success")
        return redirect(url_for("vehiculos.detalle", id_fact=id_fact, vin=vin))

    data = {"vin": vin_prefill, "cantidad_vehiculos": 1} if vin_prefill else {"cantidad_vehiculos": 1}
    if vin_prefill:
        existe, _ = repo.vin_exists(vin_prefill)
        if existe:
            flash(f"El VIN {vin_prefill} ya está en el padrón.", "info")
            return redirect(url_for("vehiculos.index", vin=vin_prefill))

    try:
        lookups = flota_form_lookups()
    except Exception as exc:
        flash(f"Error al cargar catálogos: {exc}", "danger")
        lookups = {
            "tiempos": [], "ubicaciones": [], "utilities": [], "marcas": [], "modelos": [],
            "tipos_ev": [], "cafvs": [], "inspectores": [], "propietarios": [],
            "tipos_tramite": [], "estados": [],
        }

    return render_template(
        "arme/modulos/vehiculos/form.html",
        modo="nuevo",
        data=data,
        active_nav="mod_vehiculos",
        **_vehiculos_form_kw(lookups, data, "nuevo"),
    )


@bp.route("/<int:id_fact>/asignar-propietario", methods=["POST"])
def asignar_propietario(id_fact):
    vin_busqueda = request.form.get("vin_busqueda", "").strip().upper()
    raw = request.form.get("id_propietario", "").strip()
    if not raw:
        flash("Seleccione un propietario.", "danger")
        return redirect(url_for("vehiculos.detalle", id_fact=id_fact, vin=vin_busqueda or None))
    try:
        id_prop = int(raw)
    except ValueError:
        flash("Propietario no válido.", "danger")
        return redirect(url_for("vehiculos.detalle", id_fact=id_fact, vin=vin_busqueda or None))

    vin_flota = request.form.get("vin_flota", "").strip().upper() or vin_busqueda
    err = assign_propietario_to_flota(id_fact, vin_flota, id_prop)
    if err:
        flash(f"No se pudo vincular el propietario: {err}", "danger")
    else:
        flash("Propietario vinculado al vehículo.", "success")
    return redirect(url_for("vehiculos.detalle", id_fact=id_fact, vin=vin_busqueda or None))


@bp.route("/<int:id_fact>")
def detalle(id_fact):
    from arme.core.repository import get_fact_flota_detalle_rows, get_tramite_operativo_for_flota, get_by_pk

    detail_rows, err = get_fact_flota_detalle_rows(id_fact)
    if err:
        flash(f"Error: {err}", "danger")
        return redirect(url_for("vehiculos.index"))
    if not detail_rows:
        flash("Vehículo no encontrado.", "warning")
        return redirect(url_for("vehiculos.index"))

    tram, _ = get_tramite_operativo_for_flota(id_fact)
    propietario = None
    if tram and tram.get("id_propietario"):
        propietario, _ = get_by_pk("dim_propietario", "id_propietario", tram["id_propietario"])

    origen = next((r["value"] for r in detail_rows if r["label"] == "Origen"), "—")
    vin_busqueda = request.args.get("vin", "").strip().upper() or _vin_from_detail_rows(detail_rows)
    vin_flota = _vin_from_detail_rows(detail_rows)

    return render_template(
        "arme/modulos/vehiculos/detalle.html",
        id_fact=id_fact,
        detail_rows=detail_rows,
        propietario=propietario,
        tramite=tram,
        origen=origen,
        vin_busqueda=vin_busqueda,
        vin_flota=vin_flota,
        propietarios_api_url=url_for("propietarios.api_buscar"),
        active_nav="mod_vehiculos",
    )


@bp.route("/api/vin/<vin>")
def api_vin(vin):
    resultado, err = repo.consulta_padron_vin(vin)
    if err:
        return jsonify({"error": err}), 500
    if not resultado:
        return jsonify({"found": False, "vin": repo.normalize_vin(vin)}), 404
    prop = resultado.get("propietario")
    return jsonify(
        {
            "found": True,
            "id_fact": resultado["id_fact"],
            "vin": resultado["vin"],
            "origen": resultado["origen"],
            "propietario": (
                {
                    "id_propietario": prop["id_propietario"],
                    "nombres": prop.get("nombres"),
                    "apellidos": prop.get("apellidos"),
                    "cedula": prop.get("cedula"),
                }
                if prop
                else None
            ),
        }
    )
