import os

from flask import Flask, render_template, flash, request, redirect, url_for, Response, jsonify
from database import (
    get_dashboard_stats, get_ultimos_tramites,
    # trámites
    get_tramites, get_tramite_by_id,
    # vehículos
    get_vehiculos, get_vehiculo_by_id, get_vehiculo_by_vin, get_inspectores,
    vin_existe, insertar_vehiculo, actualizar_vehiculo, dar_de_baja_vehiculo,
    # propietarios
    get_propietarios, buscar_propietarios_para_selector, get_propietario_by_id,
    get_propietario_ultimo_tramite, cedula_existe,
    insertar_propietario, actualizar_propietario,
    get_vehiculos_de_propietario, cambio_propietario,
    # catálogos
    catalog_counts,
    list_cargo, get_cargo, insert_cargo, update_cargo,
    list_inspector_catalog, get_inspector_catalog, get_cargos_options,
    cedula_inspector_existe, insert_inspector_catalog, update_inspector_catalog,
    list_tipo_tramite, get_tipo_tramite, insert_tipo_tramite, update_tipo_tramite,
    list_estado_vehiculo, get_estado_vehiculo, insert_estado_vehiculo, update_estado_vehiculo,
    list_tipo_vehiculo, get_tipo_vehiculo, insert_tipo_vehiculo, update_tipo_vehiculo,
    list_empresa_electrica, get_empresa_electrica, insert_empresa_electrica, update_empresa_electrica,
    list_distrito, get_distrito, insert_distrito, update_distrito,
    # consultas
    consulta_por_vin,
)

app = Flask(__name__)
app.secret_key = "ev-reg-secret-key-2024"

PER_PAGE = 10  # filas por página en la lista de vehículos
CATALOG_PER_PAGE = 20


def _propietario_resumen_formulario(id_propietario):
    """Campos mínimos para mostrar la selección actual en el formulario de vehículo."""
    if not id_propietario:
        return None
    row, err = get_propietario_by_id(id_propietario)
    if err or not row:
        return None
    return {
        "id_propietario": row["id_propietario"],
        "nombres": row["nombres"],
        "apellidos": row["apellidos"],
        "cedula": row["cedula"],
    }


@app.route("/api/propietarios/buscar")
def api_propietarios_buscar():
    """Sugerencias JSON para selector de propietario (formulario vehículo)."""
    limit = request.args.get("limit", default=40, type=int)
    texto = request.args.get("q", "").strip()
    rows, err = buscar_propietarios_para_selector(texto, limit=limit)
    if err:
        return jsonify({"results": [], "error": err}), 500
    if len(texto) < 2:
        return jsonify({"results": [], "necesita_mas_caracteres": True})
    out = [
        {
            "id_propietario": r["id_propietario"],
            "nombres": r["nombres"] or "",
            "apellidos": r["apellidos"] or "",
            "cedula": r["cedula"] or "",
        }
        for r in rows
    ]
    return jsonify({"results": out})


# ── DASHBOARD ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    stats = get_dashboard_stats()
    if stats["error"]:
        flash(f"Error al consultar la base de datos: {stats['error']}", "danger")

    tramites, err_tramites = get_ultimos_tramites(5)
    if err_tramites:
        flash(f"Error al cargar los últimos trámites: {err_tramites}", "danger")

    return render_template(
        "index.html",
        active_page="dashboard",
        stats=stats,
        tramites=tramites,
    )


# ── VEHÍCULOS ────────────────────────────────────────────────────────────────

@app.route("/vehiculos")
def vehiculos_lista():
    search   = request.args.get("q", "").strip()
    page     = max(1, request.args.get("page", 1, type=int))
    rows, total, err = get_vehiculos(search=search, page=page, per_page=PER_PAGE)
    if err:
        flash(f"Error al cargar vehículos: {err}", "danger")

    total_pages = max(1, -(-total // PER_PAGE))  # ceil division
    return render_template(
        "vehiculos/lista.html",
        active_page="vehiculos",
        vehiculos=rows,
        search=search,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/vehiculos/nuevo", methods=["GET", "POST"])
def vehiculos_nuevo():
    inspectores, err_i = get_inspectores()
    if err_i:
        flash(f"Error al cargar inspectores: {err_i}", "danger")

    if request.method == "POST":
        data = {
            "vin":                    request.form.get("vin", "").strip().upper(),
            "make":                   request.form.get("make", "").strip(),
            "model":                  request.form.get("model", "").strip(),
            "model_year":             request.form.get("model_year", "").strip(),
            "electric_vehicle_type":  request.form.get("electric_vehicle_type", "").strip(),
            "city":                   request.form.get("city", "").strip(),
            "county":                 request.form.get("county", "").strip(),
            "state":                  request.form.get("state", "").strip(),
            "postal_code":            request.form.get("postal_code", "").strip(),
            "electric_range":         request.form.get("electric_range") or None,
            "electric_utility":       request.form.get("electric_utility", "").strip(),
            "legislative_district":   request.form.get("legislative_district") or None,
            "id_propietario":         request.form.get("id_propietario", type=int),
            "id_inspector":           request.form.get("id_inspector", type=int),
        }
        id_inspector = data["id_inspector"]
        id_propietario = data["id_propietario"]
        pref_prop = _propietario_resumen_formulario(id_propietario)

        # Validaciones básicas
        if not data["vin"]:
            flash("El VIN es obligatorio.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=pref_prop)

        existe, err_v = vin_existe(data["vin"])
        if err_v:
            flash(f"Error al verificar VIN: {err_v}", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=pref_prop)
        if existe:
            flash(f"El VIN {data['vin']} ya está registrado.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=pref_prop)

        if id_propietario and not pref_prop:
            flash("El propietario seleccionado no es válido.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=None)

        if not id_inspector:
            flash("Debe seleccionar un inspector.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=pref_prop)

        id_ev, err_ins = insertar_vehiculo(data, id_inspector, id_propietario=id_propietario)
        if err_ins:
            flash(f"Error al registrar el vehículo: {err_ins}", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="nuevo", data=data, inspectores=inspectores,
                                   propietario_seleccionado=pref_prop)

        flash(f"Vehículo {data['vin']} registrado correctamente.", "success")
        return redirect(url_for("vehiculos_lista"))

    return render_template("vehiculos/form.html", active_page="vehiculos",
                           modo="nuevo", data={}, inspectores=inspectores,
                           propietario_seleccionado=None)


@app.route("/vehiculos/<int:id_ev>/editar", methods=["GET", "POST"])
def vehiculos_editar(id_ev):
    vehiculo, err_v = get_vehiculo_by_id(id_ev)
    if err_v or not vehiculo:
        flash("Vehículo no encontrado.", "danger")
        return redirect(url_for("vehiculos_lista"))

    inspectores, err_i = get_inspectores()
    if err_i:
        flash(f"Error al cargar inspectores: {err_i}", "danger")

    if request.method == "POST":
        old_row, err_ot = get_propietario_ultimo_tramite(id_ev)
        if err_ot:
            flash(f"Error al leer propietario actual: {err_ot}", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=dict(vehiculo), id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=None)
        old_id_prop = old_row["id_propietario"] if old_row else None

        data = {
            "vin":                    request.form.get("vin", "").strip().upper(),
            "make":                   request.form.get("make", "").strip(),
            "model":                  request.form.get("model", "").strip(),
            "model_year":             request.form.get("model_year", "").strip(),
            "electric_vehicle_type":  request.form.get("electric_vehicle_type", "").strip(),
            "city":                   request.form.get("city", "").strip(),
            "county":                 request.form.get("county", "").strip(),
            "state":                  request.form.get("state", "").strip(),
            "postal_code":            request.form.get("postal_code", "").strip(),
            "electric_range":         request.form.get("electric_range") or None,
            "electric_utility":       request.form.get("electric_utility", "").strip(),
            "legislative_district":   request.form.get("legislative_district") or None,
            "id_propietario":         request.form.get("id_propietario", type=int),
            "id_inspector":           request.form.get("id_inspector", type=int),
        }
        id_inspector = data["id_inspector"]
        new_id_prop = data["id_propietario"]
        pref_prop = _propietario_resumen_formulario(new_id_prop)

        if not data["vin"]:
            flash("El VIN es obligatorio.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=pref_prop)

        existe, err_dup = vin_existe(data["vin"], excluir_id=id_ev)
        if err_dup:
            flash(f"Error al verificar VIN: {err_dup}", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=pref_prop)
        if existe:
            flash(f"El VIN {data['vin']} ya pertenece a otro vehículo.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=pref_prop)

        if new_id_prop and not pref_prop:
            flash("El propietario seleccionado no es válido.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=None)

        if not id_inspector:
            flash("Debe seleccionar el inspector que realiza el cambio.", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=pref_prop)

        ok, err_upd = actualizar_vehiculo(id_ev, data, id_inspector)
        if not ok:
            flash(f"Error al actualizar el vehículo: {err_upd}", "danger")
            return render_template("vehiculos/form.html", active_page="vehiculos",
                                   modo="editar", data=data, id_ev=id_ev,
                                   inspectores=inspectores, propietario_seleccionado=pref_prop)

        flash(f"Vehículo {data['vin']} actualizado correctamente.", "success")
        if new_id_prop != old_id_prop:
            ok_cp, err_cp = cambio_propietario(id_ev, new_id_prop, id_inspector)
            if ok_cp:
                flash("Se registró el propietario en trámites (cambio de propietario).", "info")
            else:
                flash(f"No se pudo registrar el cambio de propietario en trámites: {err_cp}", "warning")

        return redirect(url_for("vehiculos_lista"))

    data = dict(vehiculo)
    row_p, err_pu = get_propietario_ultimo_tramite(id_ev)
    if err_pu:
        flash(f"Error al cargar propietario del vehículo: {err_pu}", "danger")
    elif row_p is not None and row_p.get("id_propietario") is not None:
        data["id_propietario"] = row_p["id_propietario"]
    else:
        data["id_propietario"] = None

    return render_template("vehiculos/form.html", active_page="vehiculos",
                           modo="editar", data=data, id_ev=id_ev,
                           inspectores=inspectores,
                           propietario_seleccionado=_propietario_resumen_formulario(
                               data.get("id_propietario")
                           ))


@app.route("/vehiculos/<int:id_ev>/baja", methods=["GET", "POST"])
def vehiculos_baja(id_ev):
    vehiculo, err_v = get_vehiculo_by_id(id_ev)
    if err_v or not vehiculo:
        flash("Vehículo no encontrado.", "danger")
        return redirect(url_for("vehiculos_lista"))

    inspectores, err_i = get_inspectores()
    if err_i:
        flash(f"Error al cargar inspectores: {err_i}", "danger")

    if request.method == "POST":
        id_inspector = request.form.get("id_inspector", type=int)
        if not id_inspector:
            flash("Debe seleccionar el inspector que autoriza la baja.", "danger")
            return render_template("vehiculos/baja.html", active_page="vehiculos",
                                   vehiculo=vehiculo, inspectores=inspectores)

        ok, err_b = dar_de_baja_vehiculo(id_ev, id_inspector)
        if not ok:
            flash(f"Error al dar de baja el vehículo: {err_b}", "danger")
            return render_template("vehiculos/baja.html", active_page="vehiculos",
                                   vehiculo=vehiculo, inspectores=inspectores)

        flash(f"Vehículo {vehiculo['vin']} dado de baja correctamente.", "success")
        return redirect(url_for("vehiculos_lista"))

    return render_template("vehiculos/baja.html", active_page="vehiculos",
                           vehiculo=vehiculo, inspectores=inspectores)


# ── PROPIETARIOS ─────────────────────────────────────────────────────────────

@app.route("/propietarios")
def propietarios_lista():
    search = request.args.get("q", "").strip()
    page   = max(1, request.args.get("page", 1, type=int))
    rows, total, err = get_propietarios(search=search, page=page, per_page=PER_PAGE)
    if err:
        flash(f"Error al cargar propietarios: {err}", "danger")

    total_pages = max(1, -(-total // PER_PAGE))
    return render_template(
        "propietarios/lista.html",
        active_page="propietarios",
        propietarios=rows,
        search=search,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/propietarios/nuevo", methods=["GET", "POST"])
def propietarios_nuevo():
    if request.method == "POST":
        data = {
            "nombres":    request.form.get("nombres", "").strip(),
            "apellidos":  request.form.get("apellidos", "").strip(),
            "cedula":     request.form.get("cedula", "").strip(),
            "email":      request.form.get("email", "").strip() or None,
            "telefono":   request.form.get("telefono", "").strip() or None,
            "direccion":  request.form.get("direccion", "").strip() or None,
        }

        if not data["nombres"] or not data["apellidos"] or not data["cedula"]:
            flash("Nombres, apellidos y cédula son obligatorios.", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="nuevo", data=data)

        existe, err_c = cedula_existe(data["cedula"])
        if err_c:
            flash(f"Error al verificar cédula: {err_c}", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="nuevo", data=data)
        if existe:
            flash(f"La cédula {data['cedula']} ya está registrada.", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="nuevo", data=data)

        id_p, err_ins = insertar_propietario(data)
        if err_ins:
            flash(f"Error al registrar propietario: {err_ins}", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="nuevo", data=data)

        flash(f"Propietario {data['nombres']} {data['apellidos']} registrado correctamente.", "success")
        return redirect(url_for("propietarios_lista"))

    return render_template("propietarios/form.html", active_page="propietarios",
                           modo="nuevo", data={})


@app.route("/propietarios/<int:id_propietario>/editar", methods=["GET", "POST"])
def propietarios_editar(id_propietario):
    propietario, err_p = get_propietario_by_id(id_propietario)
    if err_p or not propietario:
        flash("Propietario no encontrado.", "danger")
        return redirect(url_for("propietarios_lista"))

    if request.method == "POST":
        data = {
            "nombres":    request.form.get("nombres", "").strip(),
            "apellidos":  request.form.get("apellidos", "").strip(),
            "cedula":     request.form.get("cedula", "").strip(),
            "email":      request.form.get("email", "").strip() or None,
            "telefono":   request.form.get("telefono", "").strip() or None,
            "direccion":  request.form.get("direccion", "").strip() or None,
        }

        if not data["nombres"] or not data["apellidos"] or not data["cedula"]:
            flash("Nombres, apellidos y cédula son obligatorios.", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="editar", data=data, id_propietario=id_propietario)

        existe, err_c = cedula_existe(data["cedula"], excluir_id=id_propietario)
        if err_c:
            flash(f"Error al verificar cédula: {err_c}", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="editar", data=data, id_propietario=id_propietario)
        if existe:
            flash(f"La cédula {data['cedula']} ya pertenece a otro propietario.", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="editar", data=data, id_propietario=id_propietario)

        ok, err_upd = actualizar_propietario(id_propietario, data)
        if not ok:
            flash(f"Error al actualizar propietario: {err_upd}", "danger")
            return render_template("propietarios/form.html", active_page="propietarios",
                                   modo="editar", data=data, id_propietario=id_propietario)

        flash(f"Propietario actualizado correctamente.", "success")
        return redirect(url_for("propietarios_detalle", id_propietario=id_propietario))

    return render_template("propietarios/form.html", active_page="propietarios",
                           modo="editar", data=dict(propietario),
                           id_propietario=id_propietario)


@app.route("/propietarios/<int:id_propietario>")
def propietarios_detalle(id_propietario):
    propietario, err_p = get_propietario_by_id(id_propietario)
    if err_p or not propietario:
        flash("Propietario no encontrado.", "danger")
        return redirect(url_for("propietarios_lista"))

    vehiculos, err_v = get_vehiculos_de_propietario(id_propietario)
    if err_v:
        flash(f"Error al cargar vehículos del propietario: {err_v}", "danger")

    return render_template(
        "propietarios/detalle.html",
        active_page="propietarios",
        propietario=propietario,
        vehiculos=vehiculos,
    )


@app.route("/propietarios/<int:id_propietario>/cambio-propietario", methods=["GET", "POST"])
def propietarios_cambio(id_propietario):
    propietario, err_p = get_propietario_by_id(id_propietario)
    if err_p or not propietario:
        flash("Propietario no encontrado.", "danger")
        return redirect(url_for("propietarios_lista"))

    inspectores, err_i = get_inspectores()
    if err_i:
        flash(f"Error al cargar inspectores: {err_i}", "danger")

    vehiculo_encontrado = None

    if request.method == "POST":
        accion = request.form.get("accion")

        # Paso 1: buscar vehículo por VIN
        if accion == "buscar":
            vin = request.form.get("vin", "").strip().upper()
            if not vin:
                flash("Ingrese un VIN para buscar.", "danger")
            else:
                veh, err_veh = get_vehiculo_by_vin(vin)
                if err_veh:
                    flash(f"Error al buscar vehículo: {err_veh}", "danger")
                elif not veh:
                    flash(f"No se encontró ningún vehículo con VIN {vin}.", "danger")
                else:
                    vehiculo_encontrado = dict(veh)
            return render_template(
                "propietarios/cambio.html",
                active_page="propietarios",
                propietario=propietario,
                inspectores=inspectores,
                vehiculo_encontrado=vehiculo_encontrado,
                vin_buscado=request.form.get("vin", ""),
            )

        # Paso 2: confirmar cambio
        if accion == "confirmar":
            id_ev        = request.form.get("id_ev", type=int)
            id_inspector = request.form.get("id_inspector", type=int)

            if not id_ev or not id_inspector:
                flash("Datos incompletos para realizar el cambio.", "danger")
                return redirect(url_for("propietarios_cambio", id_propietario=id_propietario))

            ok, err_c = cambio_propietario(id_ev, id_propietario, id_inspector)
            if not ok:
                flash(f"Error al registrar el cambio de propietario: {err_c}", "danger")
                return redirect(url_for("propietarios_cambio", id_propietario=id_propietario))

            flash("Cambio de propietario registrado correctamente.", "success")
            return redirect(url_for("propietarios_detalle", id_propietario=id_propietario))

    return render_template(
        "propietarios/cambio.html",
        active_page="propietarios",
        propietario=propietario,
        inspectores=inspectores,
        vehiculo_encontrado=None,
        vin_buscado="",
    )


# ── TRÁMITES ─────────────────────────────────────────────────────────────────

@app.route("/evreg-comprueba")
def evreg_comprueba():
    """Texto plano: confirma que el navegador habla con ESTE proceso (evita 404 por otro servidor en :5000)."""
    ok = any(r.rule == "/tramites" for r in app.url_map.iter_rules())
    body = f"EV-REG OK\nPID: {os.getpid()}\nRuta /tramites registrada: {'si' if ok else 'no'}\n"
    return Response(body, mimetype="text/plain; charset=utf-8")


@app.route("/tramites")
def tramites_lista():
    print(f">>> EV-REG GET /tramites (pid={os.getpid()})", flush=True)
    search = request.args.get("q", "").strip()
    page   = max(1, request.args.get("page", 1, type=int))
    rows, total, err = get_tramites(search=search, page=page, per_page=PER_PAGE)
    if err:
        flash(f"Error al cargar trámites: {err}", "danger")

    total_pages = max(1, -(-total // PER_PAGE))
    return render_template(
        "tramites/lista.html",
        active_page="tramites",
        tramites=rows,
        search=search,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/tramites/<int:id_tramite>")
def tramites_detalle(id_tramite):
    tramite, err = get_tramite_by_id(id_tramite)
    if err or not tramite:
        flash("Trámite no encontrado.", "danger")
        return redirect(url_for("tramites_lista"))

    return render_template(
        "tramites/detalle.html",
        active_page="tramites",
        tramite=tramite,
    )


# ── CONSULTAS ─────────────────────────────────────────────────────────────────


@app.route("/consultas", methods=["GET", "POST"])
def consultas_buscar():
    vin = ""
    if request.method == "POST":
        vin = request.form.get("vin", "").strip()
    else:
        vin = request.args.get("vin", "").strip()

    if not vin:
        return render_template(
            "consultas/buscar.html",
            active_page="consultas",
            vin_busqueda="",
            vehiculo=None,
            propietario=None,
            tramites=[],
            cambios=[],
            busqueda_realizada=False,
        )

    vehiculo, propietario, tramites, cambios, err = consulta_por_vin(vin)
    if err:
        flash(f"Error al consultar: {err}", "danger")
        return render_template(
            "consultas/buscar.html",
            active_page="consultas",
            vin_busqueda=vin,
            vehiculo=None,
            propietario=None,
            tramites=[],
            cambios=[],
            busqueda_realizada=True,
        )

    if not vehiculo:
        flash("No se encontró un vehículo registrado con ese VIN.", "danger")
        return render_template(
            "consultas/buscar.html",
            active_page="consultas",
            vin_busqueda=vin,
            vehiculo=None,
            propietario=None,
            tramites=[],
            cambios=[],
            busqueda_realizada=True,
        )

    return render_template(
        "consultas/buscar.html",
        active_page="consultas",
        vin_busqueda=vin.strip().upper(),
        vehiculo=vehiculo,
        propietario=propietario,
        tramites=tramites,
        cambios=cambios,
        busqueda_realizada=True,
    )


# ── CATÁLOGOS ──────────────────────────────────────────────────────────────────


@app.route("/catalogos")
def catalogos_index():
    counts, err = catalog_counts()
    if err:
        flash(f"Error al cargar totales de catálogos: {err}", "danger")
        counts = {}
    return render_template("catalogos/index.html", active_page="catalogos", counts=counts)


# --- cargo ---
@app.route("/catalogos/cargo")
def catalogos_cargo_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_cargo(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/cargo/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/cargo/nuevo", methods=["GET", "POST"])
def catalogos_cargo_nuevo():
    if request.method == "POST":
        data = {
            "nombre": request.form.get("nombre", "").strip(),
            "descripcion": request.form.get("descripcion", "").strip() or None,
        }
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/cargo/form.html", active_page="catalogos", modo="nuevo", data=data)
        nid, err = insert_cargo(data)
        if err:
            flash(f"Error al guardar: {err}", "danger")
            return render_template("catalogos/cargo/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Cargo registrado.", "success")
        return redirect(url_for("catalogos_cargo_lista"))
    return render_template("catalogos/cargo/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/cargo/<int:id_cargo>/editar", methods=["GET", "POST"])
def catalogos_cargo_editar(id_cargo):
    row, err = get_cargo(id_cargo)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_cargo_lista"))
    if request.method == "POST":
        data = {
            "nombre": request.form.get("nombre", "").strip(),
            "descripcion": request.form.get("descripcion", "").strip() or None,
        }
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/cargo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_cargo=id_cargo,
            )
        ok, err_u = update_cargo(id_cargo, data)
        if err_u:
            flash(f"Error al guardar: {err_u}", "danger")
            return render_template(
                "catalogos/cargo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_cargo=id_cargo,
            )
        flash("Cargo actualizado.", "success")
        return redirect(url_for("catalogos_cargo_lista"))
    return render_template(
        "catalogos/cargo/form.html",
        active_page="catalogos",
        modo="editar",
        data=dict(row),
        id_cargo=id_cargo,
    )


def _parse_inspector_form():
    idc = request.form.get("id_cargo")
    try:
        id_cargo = int(idc) if idc and str(idc).strip() else None
    except ValueError:
        id_cargo = None
    fc = request.form.get("fecha_contratacion", "").strip()
    return {
        "nombres": request.form.get("nombres", "").strip(),
        "apellidos": request.form.get("apellidos", "").strip(),
        "cedula": request.form.get("cedula", "").strip() or None,
        "email": request.form.get("email", "").strip() or None,
        "telefono": request.form.get("telefono", "").strip() or None,
        "fecha_contratacion": fc or None,
        "id_cargo": id_cargo,
    }


# --- inspector ---
@app.route("/catalogos/inspector")
def catalogos_inspector_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_inspector_catalog(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/inspector/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/inspector/nuevo", methods=["GET", "POST"])
def catalogos_inspector_nuevo():
    cargos, err_c = get_cargos_options()
    if err_c:
        flash(f"Error al cargar cargos: {err_c}", "danger")
        cargos = []
    if request.method == "POST":
        data = _parse_inspector_form()
        if not data["nombres"] or not data["apellidos"]:
            flash("Nombres y apellidos son obligatorios.", "danger")
            return render_template(
                "catalogos/inspector/form.html",
                active_page="catalogos",
                modo="nuevo",
                data=data,
                cargos=cargos,
            )
        if data["cedula"]:
            ex, er = cedula_inspector_existe(data["cedula"])
            if er:
                flash(er, "danger")
                return render_template(
                    "catalogos/inspector/form.html",
                    active_page="catalogos",
                    modo="nuevo",
                    data=data,
                    cargos=cargos,
                )
            if ex:
                flash("Ya existe un inspector con esa cédula.", "danger")
                return render_template(
                    "catalogos/inspector/form.html",
                    active_page="catalogos",
                    modo="nuevo",
                    data=data,
                    cargos=cargos,
                )
        nid, err = insert_inspector_catalog(data)
        if err:
            flash(f"Error al guardar: {err}", "danger")
            return render_template(
                "catalogos/inspector/form.html",
                active_page="catalogos",
                modo="nuevo",
                data=data,
                cargos=cargos,
            )
        flash("Inspector registrado.", "success")
        return redirect(url_for("catalogos_inspector_lista"))
    return render_template(
        "catalogos/inspector/form.html",
        active_page="catalogos",
        modo="nuevo",
        data={},
        cargos=cargos,
    )


@app.route("/catalogos/inspector/<int:id_inspector>/editar", methods=["GET", "POST"])
def catalogos_inspector_editar(id_inspector):
    row, err = get_inspector_catalog(id_inspector)
    cargos, err_c = get_cargos_options()
    if err_c:
        flash(f"Error al cargar cargos: {err_c}", "danger")
        cargos = []
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_inspector_lista"))
    if request.method == "POST":
        data = _parse_inspector_form()
        if not data["nombres"] or not data["apellidos"]:
            flash("Nombres y apellidos son obligatorios.", "danger")
            return render_template(
                "catalogos/inspector/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                cargos=cargos,
                id_inspector=id_inspector,
            )
        if data["cedula"]:
            ex, er = cedula_inspector_existe(data["cedula"], excluir_id=id_inspector)
            if er:
                flash(er, "danger")
                return render_template(
                    "catalogos/inspector/form.html",
                    active_page="catalogos",
                    modo="editar",
                    data=data,
                    cargos=cargos,
                    id_inspector=id_inspector,
                )
            if ex:
                flash("Ya existe otro inspector con esa cédula.", "danger")
                return render_template(
                    "catalogos/inspector/form.html",
                    active_page="catalogos",
                    modo="editar",
                    data=data,
                    cargos=cargos,
                    id_inspector=id_inspector,
                )
        ok, err_u = update_inspector_catalog(id_inspector, data)
        if err_u:
            flash(f"Error al guardar: {err_u}", "danger")
            return render_template(
                "catalogos/inspector/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                cargos=cargos,
                id_inspector=id_inspector,
            )
        flash("Inspector actualizado.", "success")
        return redirect(url_for("catalogos_inspector_lista"))
    d = dict(row)
    if d.get("fecha_contratacion"):
        d["fecha_contratacion"] = d["fecha_contratacion"].strftime("%Y-%m-%d") if hasattr(
            d["fecha_contratacion"], "strftime"
        ) else str(d["fecha_contratacion"])[:10]
    return render_template(
        "catalogos/inspector/form.html",
        active_page="catalogos",
        modo="editar",
        data=d,
        cargos=cargos,
        id_inspector=id_inspector,
    )


# --- tipo_tramite ---
@app.route("/catalogos/tipo_tramite")
def catalogos_tipo_tramite_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_tipo_tramite(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/tipo_tramite/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/tipo_tramite/nuevo", methods=["GET", "POST"])
def catalogos_tipo_tramite_nuevo():
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/tipo_tramite/form.html", active_page="catalogos", modo="nuevo", data=data)
        _, err = insert_tipo_tramite(data)
        if err:
            flash(f"Error: {err}", "danger")
            return render_template("catalogos/tipo_tramite/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Tipo de trámite registrado.", "success")
        return redirect(url_for("catalogos_tipo_tramite_lista"))
    return render_template("catalogos/tipo_tramite/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/tipo_tramite/<int:id_tipo_tramite>/editar", methods=["GET", "POST"])
def catalogos_tipo_tramite_editar(id_tipo_tramite):
    row, err = get_tipo_tramite(id_tipo_tramite)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_tipo_tramite_lista"))
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/tipo_tramite/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_tipo_tramite=id_tipo_tramite,
            )
        ok, err_u = update_tipo_tramite(id_tipo_tramite, data)
        if err_u:
            flash(f"Error: {err_u}", "danger")
            return render_template(
                "catalogos/tipo_tramite/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_tipo_tramite=id_tipo_tramite,
            )
        flash("Actualizado.", "success")
        return redirect(url_for("catalogos_tipo_tramite_lista"))
    return render_template(
        "catalogos/tipo_tramite/form.html",
        active_page="catalogos",
        modo="editar",
        data=dict(row),
        id_tipo_tramite=id_tipo_tramite,
    )


# --- estado_vehiculo ---
@app.route("/catalogos/estado_vehiculo")
def catalogos_estado_vehiculo_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_estado_vehiculo(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/estado_vehiculo/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/estado_vehiculo/nuevo", methods=["GET", "POST"])
def catalogos_estado_vehiculo_nuevo():
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/estado_vehiculo/form.html", active_page="catalogos", modo="nuevo", data=data)
        _, err = insert_estado_vehiculo(data)
        if err:
            flash(f"Error: {err}", "danger")
            return render_template("catalogos/estado_vehiculo/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Estado registrado.", "success")
        return redirect(url_for("catalogos_estado_vehiculo_lista"))
    return render_template("catalogos/estado_vehiculo/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/estado_vehiculo/<int:id_estado>/editar", methods=["GET", "POST"])
def catalogos_estado_vehiculo_editar(id_estado):
    row, err = get_estado_vehiculo(id_estado)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_estado_vehiculo_lista"))
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/estado_vehiculo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_estado=id_estado,
            )
        ok, err_u = update_estado_vehiculo(id_estado, data)
        if err_u:
            flash(f"Error: {err_u}", "danger")
            return render_template(
                "catalogos/estado_vehiculo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_estado=id_estado,
            )
        flash("Actualizado.", "success")
        return redirect(url_for("catalogos_estado_vehiculo_lista"))
    return render_template(
        "catalogos/estado_vehiculo/form.html",
        active_page="catalogos",
        modo="editar",
        data=dict(row),
        id_estado=id_estado,
    )


# --- tipo_vehiculo ---
@app.route("/catalogos/tipo_vehiculo")
def catalogos_tipo_vehiculo_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_tipo_vehiculo(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/tipo_vehiculo/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/tipo_vehiculo/nuevo", methods=["GET", "POST"])
def catalogos_tipo_vehiculo_nuevo():
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/tipo_vehiculo/form.html", active_page="catalogos", modo="nuevo", data=data)
        _, err = insert_tipo_vehiculo(data)
        if err:
            flash(f"Error: {err}", "danger")
            return render_template("catalogos/tipo_vehiculo/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Tipo de vehículo registrado.", "success")
        return redirect(url_for("catalogos_tipo_vehiculo_lista"))
    return render_template("catalogos/tipo_vehiculo/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/tipo_vehiculo/<int:id_tipo_vehiculo>/editar", methods=["GET", "POST"])
def catalogos_tipo_vehiculo_editar(id_tipo_vehiculo):
    row, err = get_tipo_vehiculo(id_tipo_vehiculo)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_tipo_vehiculo_lista"))
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "descripcion": request.form.get("descripcion", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/tipo_vehiculo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_tipo_vehiculo=id_tipo_vehiculo,
            )
        ok, err_u = update_tipo_vehiculo(id_tipo_vehiculo, data)
        if err_u:
            flash(f"Error: {err_u}", "danger")
            return render_template(
                "catalogos/tipo_vehiculo/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_tipo_vehiculo=id_tipo_vehiculo,
            )
        flash("Actualizado.", "success")
        return redirect(url_for("catalogos_tipo_vehiculo_lista"))
    return render_template(
        "catalogos/tipo_vehiculo/form.html",
        active_page="catalogos",
        modo="editar",
        data=dict(row),
        id_tipo_vehiculo=id_tipo_vehiculo,
    )


# --- empresa_electrica ---
@app.route("/catalogos/empresa_electrica")
def catalogos_empresa_electrica_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_empresa_electrica(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/empresa_electrica/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/empresa_electrica/nuevo", methods=["GET", "POST"])
def catalogos_empresa_electrica_nuevo():
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "estado": request.form.get("estado", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/empresa_electrica/form.html", active_page="catalogos", modo="nuevo", data=data)
        _, err = insert_empresa_electrica(data)
        if err:
            flash(f"Error: {err}", "danger")
            return render_template("catalogos/empresa_electrica/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Empresa registrada.", "success")
        return redirect(url_for("catalogos_empresa_electrica_lista"))
    return render_template("catalogos/empresa_electrica/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/empresa_electrica/<int:id_empresa>/editar", methods=["GET", "POST"])
def catalogos_empresa_electrica_editar(id_empresa):
    row, err = get_empresa_electrica(id_empresa)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_empresa_electrica_lista"))
    if request.method == "POST":
        data = {"nombre": request.form.get("nombre", "").strip(), "estado": request.form.get("estado", "").strip() or None}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/empresa_electrica/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_empresa=id_empresa,
            )
        ok, err_u = update_empresa_electrica(id_empresa, data)
        if err_u:
            flash(f"Error: {err_u}", "danger")
            return render_template(
                "catalogos/empresa_electrica/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_empresa=id_empresa,
            )
        flash("Actualizado.", "success")
        return redirect(url_for("catalogos_empresa_electrica_lista"))
    r = dict(row)
    if r.get("estado") is not None and not isinstance(r["estado"], str):
        r["estado"] = str(r["estado"])
    return render_template(
        "catalogos/empresa_electrica/form.html",
        active_page="catalogos",
        modo="editar",
        data=r,
        id_empresa=id_empresa,
    )


# --- distrito ---
@app.route("/catalogos/distrito")
def catalogos_distrito_lista():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    rows, total, err = list_distrito(search=search, page=page, per_page=CATALOG_PER_PAGE)
    if err:
        flash(f"Error: {err}", "danger")
    tp = max(1, -(-total // CATALOG_PER_PAGE))
    return render_template(
        "catalogos/distrito/lista.html",
        active_page="catalogos",
        rows=rows,
        search=search,
        page=page,
        total_pages=tp,
        total=total,
    )


@app.route("/catalogos/distrito/nuevo", methods=["GET", "POST"])
def catalogos_distrito_nuevo():
    if request.method == "POST":
        data = {"numero": request.form.get("numero"), "nombre": request.form.get("nombre", "").strip()}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template("catalogos/distrito/form.html", active_page="catalogos", modo="nuevo", data=data)
        _, err = insert_distrito(data)
        if err:
            flash(f"Error: {err}", "danger")
            return render_template("catalogos/distrito/form.html", active_page="catalogos", modo="nuevo", data=data)
        flash("Distrito registrado.", "success")
        return redirect(url_for("catalogos_distrito_lista"))
    return render_template("catalogos/distrito/form.html", active_page="catalogos", modo="nuevo", data={})


@app.route("/catalogos/distrito/<int:id_distrito>/editar", methods=["GET", "POST"])
def catalogos_distrito_editar(id_distrito):
    row, err = get_distrito(id_distrito)
    if err or not row:
        flash("Registro no encontrado.", "danger")
        return redirect(url_for("catalogos_distrito_lista"))
    if request.method == "POST":
        data = {"numero": request.form.get("numero"), "nombre": request.form.get("nombre", "").strip()}
        if not data["nombre"]:
            flash("El nombre es obligatorio.", "danger")
            return render_template(
                "catalogos/distrito/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_distrito=id_distrito,
            )
        ok, err_u = update_distrito(id_distrito, data)
        if err_u:
            flash(f"Error: {err_u}", "danger")
            return render_template(
                "catalogos/distrito/form.html",
                active_page="catalogos",
                modo="editar",
                data=data,
                id_distrito=id_distrito,
            )
        flash("Actualizado.", "success")
        return redirect(url_for("catalogos_distrito_lista"))
    d = dict(row)
    return render_template(
        "catalogos/distrito/form.html",
        active_page="catalogos",
        modo="editar",
        data=d,
        id_distrito=id_distrito,
    )


def _first_free_port(host: str, candidates: list[int]) -> int:
    """El primer puerto de la lista que se pueda abrir (Windows suele tener 5000/5050 ocupados)."""
    import socket

    for p in candidates:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    raise SystemExit(
        "No hay puerto libre entre los probados. Cierra otras ventanas donde ejecutaste python app.py "
        "y vuelve a intentar."
    )


if __name__ == "__main__":
    _rules = [r.rule for r in app.url_map.iter_rules()]
    print("EV-REG cargado desde:", __file__)
    print("Ruta /tramites:", "OK" if "/tramites" in _rules else "FALTA")
    _host = "127.0.0.1"

    # Orden: preferido por variable de entorno → 5050 → siguientes libres (si algo ya usa 5050, no revienta)
    _want = os.environ.get("EVREG_PORT", "").strip()
    if _want.isdigit():
        candidates = [int(_want)] + [5050, 5051, 5052, 5053, 8080]
    else:
        candidates = [5050, 5051, 5052, 5053, 5054, 8080]

    _port = _first_free_port(_host, candidates)
    if _want.isdigit() and int(_want) != _port:
        print()
        print(f"*** El puerto {_want} estaba ocupado; EV-REG usa {_port} ***")
        print()

    print()
    print(">>> Entra en el navegador (copia la línea del puerto que ves aquí):")
    print(f"    http://{_host}:{_port}/")
    print(f"    http://{_host}:{_port}/tramites")
    print()

    app.run(debug=True, use_reloader=False, host=_host, port=_port)
