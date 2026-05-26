"""
ARME — aplicación web (CRUD DW / padrón DOL en MonetDB).
Ejecutar: python run_arme.py  →  http://127.0.0.1:5051/
"""
import os
from datetime import date

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for

from arme.catalogo.meta import CATALOGS
from arme.config import ARME_SECRET_KEY, ARME_STATIC, ARME_TEMPLATES
from arme.core.repository import (
    PER_PAGE_DEFAULT,
    _display_val,
    assign_propietario_to_flota,
    count_table,
    delete_by_pk,
    get_by_pk,
    get_dashboard_stats,
    get_recent_flota,
    get_fact_flota_detalle_rows,
    get_fact_tramite_detalle_rows,
    get_tramite_operativo_detalle_rows,
    insert_row,
    save_tramite_operativo_from_flota,
    list_all_rows,
    list_fact_flota_page,
    list_fact_tramite_page,
    list_table_page,
    next_pk,
    pagination_info,
    update_row,
)
from arme.dimensiones.meta import DIMENSIONS
from arme.padron.meta import FACTS

app = Flask(__name__, template_folder=ARME_TEMPLATES, static_folder=ARME_STATIC)
app.secret_key = ARME_SECRET_KEY
PER_PAGE = int(
    os.environ.get("ARME_PER_PAGE", os.environ.get("DW_PER_PAGE", str(PER_PAGE_DEFAULT)))
)


@app.context_processor
def inject_globals():
    return {
        "dimensions": DIMENSIONS,
        "catalogs": CATALOGS,
        "facts": FACTS,
        "monetdb_database": os.environ.get("MONETDB_DATABASE", "ev_reg_dw"),
        "per_page": PER_PAGE,
        "dw_fields_for_form": _fields_for_form,
        "dw_fields_for_list": _fields_for_list,
    }


def _fields_for_form(meta, modo: str):
    """Campos visibles en formulario (sin PK en alta ni campos internos)."""
    pk = meta["pk"]
    out = []
    for name, label, ftype, required in meta["fields"]:
        if ftype in ("hidden", "system"):
            continue
        if ftype == "pk" or name == pk:
            if modo == "editar":
                out.append((name, label, "pk", required))
            continue
        out.append((name, label, ftype, required))
    return out


def _fields_for_list(meta):
    """Columnas en tablas listado (sin campos internos)."""
    pk = meta["pk"]
    return [
        f
        for f in meta["fields"]
        if f[0] != pk and f[2] != "hidden"
    ]


def _dim_detail_rows(meta, row: dict) -> list[dict]:
    """Filas etiqueta/valor para pantalla de detalle de dimensión."""
    return [
        {"label": label, "value": _display_val(row.get(name))}
        for name, label, ftype, _ in meta["fields"]
        if ftype != "hidden"
    ]


def _safe_next_url(next_url: str | None, default: str) -> str:
    """Solo permite rutas relativas internas (evita open redirect)."""
    if not next_url:
        return default
    path = next_url.strip()
    if path.startswith("/") and not path.startswith("//"):
        return path
    return default


def _clave_ubicacion_from_form(form) -> str:
    def _s(key):
        return (form.get(key) or "").strip()

    return "|".join(
        [
            _s("county"),
            _s("city"),
            _s("state"),
            _s("postal_code"),
            _s("legislative_district") or "",
            _s("census_tract"),
            _s("vehicle_location"),
        ]
    )


def _parse_form_fields(meta, form, for_insert: bool):
    cols, vals = [], []
    pk = meta["pk"]
    for name, _label, ftype, required in meta["fields"]:
        if ftype in ("hidden", "system") or ftype == "pk" or name == pk:
            if for_insert and name == pk:
                cols.append(name)
                vals.append(next_pk(meta["table"], pk))
            continue
        raw = form.get(name, "").strip()
        if required and not raw:
            return None, None, f"El campo {_label} es obligatorio."
        if ftype in ("number", "fk_marca"):
            vals.append(int(raw) if raw else None)
        else:
            vals.append(raw or None)
        cols.append(name)

    if for_insert and meta["table"] == "dim_propietario":
        if "fecha_registro" in cols:
            idx = cols.index("fecha_registro")
            if not vals[idx]:
                vals[idx] = date.today()
        else:
            cols.append("fecha_registro")
            vals.append(date.today())

    if meta["table"] == "dim_ubicacion":
        clave = _clave_ubicacion_from_form(form)
        if not clave.replace("|", "").strip():
            return None, None, "Indique al menos ciudad o estado para generar la clave de ubicación."
        if "clave_ubicacion" in cols:
            idx = cols.index("clave_ubicacion")
            vals[idx] = clave
        else:
            cols.append("clave_ubicacion")
            vals.append(clave)

    return cols, vals, None


def _paginate_url(endpoint, page, **kwargs):
    kwargs["page"] = page
    return url_for(endpoint, **kwargs)


@app.route("/")
def dw_dashboard():
    stats, err = get_dashboard_stats()
    if err:
        flash(f"Error al leer estadísticas: {err}", "danger")
    recent, err2 = get_recent_flota(10)
    if err2:
        flash(f"Error al leer últimos registros: {err2}", "danger")
    return render_template(
        "arme/dashboard.html",
        stats=stats,
        recent=recent,
        active_nav="dashboard",
    )


def _catalog_extras(slug):
    if slug == "modelo":
        marcas, err = list_all_rows("dim_marca", "nombre")
        return {"marcas": marcas, "marcas_err": err}
    return {}


@app.route("/catalogo")
def catalogo_index():
    counts = {}
    for slug, m in CATALOGS.items():
        n, _ = count_table(m["table"])
        counts[slug] = n
    return render_template(
        "arme/catalogo/index.html",
        active_nav="catalogo",
        catalog_counts=counts,
    )


@app.route("/catalogo/<slug>")
def catalog_lista(slug):
    meta = CATALOGS.get(slug)
    if not meta:
        flash("Catálogo no encontrado.", "danger")
        return redirect(url_for("catalogo_index"))
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    rows, total, err = list_table_page(
        meta["table"],
        meta["pk"],
        page=page,
        per_page=PER_PAGE,
        search_col=meta.get("search_col"),
        search=search,
    )
    if err:
        flash(f"Error MonetDB: {err}", "danger")
    pager = pagination_info(total, page, PER_PAGE)
    return render_template(
        "arme/catalogo/lista.html",
        meta=meta,
        slug=slug,
        rows=rows,
        search=search,
        pager=pager,
        total=total,
        list_endpoint="catalog_lista",
        active_nav=f"catalog_{slug}",
    )


@app.route("/catalogo/<slug>/nuevo", methods=["GET", "POST"])
def catalog_nuevo(slug):
    meta = CATALOGS.get(slug)
    if not meta:
        return redirect(url_for("catalogo_index"))
    extras = _catalog_extras(slug)
    if request.method == "POST":
        cols, vals, err = _parse_form_fields(meta, request.form, for_insert=True)
        if err:
            flash(err, "danger")
            return render_template(
                "arme/catalogo/form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                active_nav=f"catalog_{slug}",
                **extras,
            )
        _, err_db = insert_row(meta["table"], cols, vals)
        if err_db:
            flash(f"Error: {err_db}", "danger")
            return render_template(
                "arme/catalogo/form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                active_nav=f"catalog_{slug}",
                **extras,
            )
        flash("Registro creado correctamente.", "success")
        return redirect(url_for("catalog_lista", slug=slug))
    return render_template(
        "arme/catalogo/form.html",
        meta=meta,
        slug=slug,
        modo="nuevo",
        data={},
        active_nav=f"catalog_{slug}",
        **extras,
    )


@app.route("/catalogo/<slug>/<int:pk_val>/editar", methods=["GET", "POST"])
def catalog_editar(slug, pk_val):
    meta = CATALOGS.get(slug)
    if not meta:
        return redirect(url_for("catalogo_index"))
    pk = meta["pk"]
    extras = _catalog_extras(slug)
    if request.method == "POST":
        cols, vals, err = _parse_form_fields(meta, request.form, for_insert=False)
        if err:
            flash(err, "danger")
            row, _ = get_by_pk(meta["table"], pk, pk_val)
            return render_template(
                "arme/catalogo/form.html",
                meta=meta,
                slug=slug,
                modo="editar",
                data=row or {},
                pk_val=pk_val,
                active_nav=f"catalog_{slug}",
                **extras,
            )
        _, err_db = update_row(meta["table"], pk, pk_val, cols, vals)
        if err_db:
            flash(f"Error: {err_db}", "danger")
        else:
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for("catalog_lista", slug=slug))
    row, err = get_by_pk(meta["table"], pk, pk_val)
    if err:
        flash(f"Error: {err}", "danger")
        return redirect(url_for("catalog_lista", slug=slug))
    if not row:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("catalog_lista", slug=slug))
    return render_template(
        "arme/catalogo/form.html",
        meta=meta,
        slug=slug,
        modo="editar",
        data=row,
        pk_val=pk_val,
        active_nav=f"catalog_{slug}",
        **extras,
    )


@app.route("/catalogo/<slug>/<int:pk_val>/eliminar", methods=["POST"])
def catalog_eliminar(slug, pk_val):
    meta = CATALOGS.get(slug)
    if not meta:
        return redirect(url_for("catalogo_index"))
    if not meta.get("allow_delete"):
        flash(
            "No se puede eliminar: este catálogo puede estar en uso por la flota u otros registros. "
            "Solo edición o desactivación lógica.",
            "warning",
        )
        return redirect(url_for("catalog_lista", slug=slug))
    _, err = delete_by_pk(meta["table"], meta["pk"], pk_val)
    if err:
        flash(f"No se pudo eliminar: {err}", "danger")
    else:
        flash("Registro eliminado correctamente.", "success")
    return redirect(url_for("catalog_lista", slug=slug))


def _dim_active_nav(slug: str) -> str:
    """Propietarios vive en Módulos ARME; el resto en menú Dimensiones."""
    if slug == "propietario":
        return "mod_propietarios"
    return f"dim_{slug}"


@app.route("/dim/<slug>")
def dim_lista(slug):
    meta = DIMENSIONS.get(slug)
    if not meta:
        flash("Dimensión no encontrada.", "danger")
        return redirect(url_for("dw_dashboard"))
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    rows, total, err = list_table_page(
        meta["table"],
        meta["pk"],
        page=page,
        per_page=PER_PAGE,
        search_col=meta.get("search_col"),
        search_cols=meta.get("search_cols"),
        search=search,
    )
    if err:
        flash(f"Error MonetDB: {err}", "danger")
    pager = pagination_info(total, page, PER_PAGE)
    return render_template(
        "arme/lista.html",
        meta=meta,
        slug=slug,
        rows=rows,
        search=search,
        pager=pager,
        list_endpoint="dim_lista",
        active_nav=_dim_active_nav(slug),
    )


@app.route("/dim/<slug>/<int:pk_val>")
def dim_detalle(slug, pk_val):
    meta = DIMENSIONS.get(slug)
    if not meta:
        flash("Dimensión no encontrada.", "danger")
        return redirect(url_for("dw_dashboard"))
    row, err = get_by_pk(meta["table"], meta["pk"], pk_val)
    if err:
        flash(f"Error MonetDB: {err}", "danger")
        return redirect(url_for("dim_lista", slug=slug))
    if not row:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("dim_lista", slug=slug))

    vehiculos = []
    if slug == "propietario":
        from arme.modulos.propietarios.repository import get_vehiculos_de_propietario

        vehiculos, err_v = get_vehiculos_de_propietario(pk_val)
        if err_v:
            flash(f"Error al cargar vehículos: {err_v}", "warning")

    return render_template(
        "arme/dim_detalle.html",
        meta=meta,
        slug=slug,
        pk_val=pk_val,
        detail_rows=_dim_detail_rows(meta, row),
        vehiculos=vehiculos,
        active_nav=_dim_active_nav(slug),
    )


@app.route("/dim/<slug>/nuevo", methods=["GET", "POST"])
def dim_nuevo(slug):
    meta = DIMENSIONS.get(slug)
    if not meta:
        return redirect(url_for("dw_dashboard"))
    pk = meta["pk"]
    next_url = _safe_next_url(
        request.args.get("next") or request.form.get("next"),
        url_for("dim_lista", slug=slug),
    )
    vincular_id_fact = request.args.get("vincular_id_fact") or request.form.get("vincular_id_fact")
    vincular_vin = (request.args.get("vincular_vin") or request.form.get("vincular_vin") or "").strip().upper()

    if request.method == "POST":
        cols, vals, err = _parse_form_fields(meta, request.form, for_insert=True)
        if err:
            flash(err, "danger")
            return render_template(
                "arme/form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                next_url=next_url,
                vincular_id_fact=vincular_id_fact,
                vincular_vin=vincular_vin,
                active_nav=_dim_active_nav(slug),
            )
        _, err_db = insert_row(meta["table"], cols, vals)
        if err_db:
            flash(f"Error: {err_db}", "danger")
            return render_template(
                "arme/form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                next_url=next_url,
                vincular_id_fact=vincular_id_fact,
                vincular_vin=vincular_vin,
                active_nav=_dim_active_nav(slug),
            )
        new_pk = vals[cols.index(pk)] if pk in cols else None
        if slug == "propietario" and vincular_id_fact and new_pk:
            try:
                err_v = assign_propietario_to_flota(
                    int(vincular_id_fact), vincular_vin, int(new_pk)
                )
                if err_v:
                    flash(f"Propietario creado, pero no se vinculó al vehículo: {err_v}", "warning")
                else:
                    flash("Propietario creado y vinculado al vehículo.", "success")
                return redirect(
                    url_for(
                        "vehiculos.detalle",
                        id_fact=int(vincular_id_fact),
                        vin=vincular_vin or None,
                    )
                )
            except ValueError:
                pass
        flash("Registro creado correctamente.", "success")
        return redirect(next_url)
    return render_template(
        "arme/form.html",
        meta=meta,
        slug=slug,
        modo="nuevo",
        data={},
        next_url=next_url,
        vincular_id_fact=vincular_id_fact,
        vincular_vin=vincular_vin,
        active_nav=_dim_active_nav(slug),
    )


@app.route("/dim/<slug>/<int:pk_val>/editar", methods=["GET", "POST"])
def dim_editar(slug, pk_val):
    meta = DIMENSIONS.get(slug)
    if not meta:
        return redirect(url_for("dw_dashboard"))
    pk = meta["pk"]
    if request.method == "POST":
        cols, vals, err = _parse_form_fields(meta, request.form, for_insert=False)
        if err:
            flash(err, "danger")
            row, _ = get_by_pk(meta["table"], pk, pk_val)
            return render_template(
                "arme/form.html",
                meta=meta,
                slug=slug,
                modo="editar",
                data=row or {},
                pk_val=pk_val,
                active_nav=_dim_active_nav(slug),
            )
        _, err_db = update_row(meta["table"], pk, pk_val, cols, vals)
        if err_db:
            flash(f"Error: {err_db}", "danger")
        else:
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for("dim_lista", slug=slug))
    row, err = get_by_pk(meta["table"], pk, pk_val)
    if err:
        flash(f"Error: {err}", "danger")
        return redirect(url_for("dim_lista", slug=slug))
    if not row:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("dim_lista", slug=slug))
    return render_template(
        "arme/form.html",
        meta=meta,
        slug=slug,
        modo="editar",
        data=row,
        pk_val=pk_val,
        active_nav=_dim_active_nav(slug),
    )


@app.route("/dim/<slug>/<int:pk_val>/eliminar", methods=["POST"])
def dim_eliminar(slug, pk_val):
    meta = DIMENSIONS.get(slug)
    if not meta:
        return redirect(url_for("dw_dashboard"))
    if not meta.get("allow_delete"):
        flash(
            "No se puede eliminar: esta dimensión puede estar en uso por flota, trámites u otros datos.",
            "warning",
        )
        return redirect(url_for("dim_lista", slug=slug))
    _, err = delete_by_pk(meta["table"], meta["pk"], pk_val)
    if err:
        flash(f"No se pudo eliminar: {err}", "danger")
    else:
        flash("Registro eliminado correctamente.", "success")
    return redirect(url_for("dim_lista", slug=slug))


from arme.padron.flota_manual import (
    flota_form_lookups as _flota_form_lookups,
    flota_form_template_ctx as _flota_form_template_ctx,
    merge_tramite_into_form_data as _merge_tramite_into_form_data,
    parse_flota_form as _parse_flota_form,
    parse_tramite_sidecar as _parse_tramite_sidecar,
)


def _flota_form_kw(lookups, data, modo):
    return _flota_form_template_ctx(
        lookups,
        data,
        modo,
        inspector_api=url_for("api_buscar_inspector"),
        propietario_api=url_for("propietarios.api_buscar"),
    )


@app.route("/api/buscar/inspector")
def api_buscar_inspector():
    from arme.core.catalog_search import buscar_inspectores

    q = request.args.get("q", "").strip()
    limit = request.args.get("limit", 40, type=int)
    rows, err = buscar_inspectores(q, limit=limit)
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"items": rows, "q": q})


@app.route("/fact/<slug>")
def fact_lista(slug):
    meta = FACTS.get(slug)
    if not meta:
        return redirect(url_for("dw_dashboard"))
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    if slug == "tramite":
        rows, total, err = list_fact_tramite_page(
            page=page, per_page=PER_PAGE, search=search
        )
    elif slug == "flota":
        rows, total, err = list_fact_flota_page(
            page=page, per_page=PER_PAGE, search=search
        )
    else:
        rows, total, err = list_table_page(
            meta["table"],
            meta["pk"],
            page=page,
            per_page=PER_PAGE,
            search_col=meta.get("search_col"),
            search=search,
        )
    if err:
        flash(f"Error MonetDB: {err}", "danger")
    pager = pagination_info(total, page, PER_PAGE)
    return render_template(
        "arme/fact_lista.html",
        meta=meta,
        slug=slug,
        rows=rows,
        search=search,
        pager=pager,
        list_endpoint="fact_lista",
        active_nav=f"fact_{slug}",
    )


@app.route("/fact/<slug>/nuevo", methods=["GET", "POST"])
def fact_nuevo(slug):
    meta = FACTS.get(slug)
    if not meta or slug != "flota":
        flash("El alta manual solo está disponible para Flota eléctrica.", "warning")
        return redirect(url_for("fact_lista", slug=slug or "flota"))
    lookups = _flota_form_lookups()
    if request.method == "POST":
        cols, vals, err = _parse_flota_form(request.form, for_insert=True)
        tram, err_tram = _parse_tramite_sidecar(request.form)
        if err:
            flash(err, "danger")
            return render_template(
                "arme/fact_form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                active_nav=f"fact_{slug}",
                **_flota_form_kw(lookups, request.form, "nuevo"),
            )
        if err_tram:
            flash(err_tram, "danger")
            return render_template(
                "arme/fact_form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                active_nav=f"fact_{slug}",
                **_flota_form_kw(lookups, request.form, "nuevo"),
            )
        _, err_db = insert_row(meta["table"], cols, vals)
        if err_db:
            flash(f"Error al guardar en MonetDB: {err_db}", "danger")
            return render_template(
                "arme/fact_form.html",
                meta=meta,
                slug=slug,
                modo="nuevo",
                data=request.form,
                active_nav=f"fact_{slug}",
                **_flota_form_kw(lookups, request.form, "nuevo"),
            )
        id_fact = vals[cols.index("id_fact")]
        vin = vals[cols.index("vin")]
        id_tiempo = vals[cols.index("id_tiempo")] if "id_tiempo" in cols else None
        err_tram_db = save_tramite_operativo_from_flota(
            id_fact_flota=id_fact,
            vin=vin,
            id_tiempo=id_tiempo,
            is_new_flota=True,
            **tram,
        )
        if err_tram_db:
            flash(f"Flota guardada, pero falló el trámite: {err_tram_db}", "warning")
        else:
            flash("Vehículo y trámite operativo registrados en MonetDB.", "success")
        return redirect(url_for("fact_lista", slug=slug))
    return render_template(
        "arme/fact_form.html",
        meta=meta,
        slug=slug,
        modo="nuevo",
        data={"cantidad_vehiculos": 1},
        active_nav=f"fact_{slug}",
        **_flota_form_kw(lookups, {"cantidad_vehiculos": 1}, "nuevo"),
    )


@app.route("/fact/<slug>/<int:pk_val>/editar", methods=["GET", "POST"])
def fact_editar(slug, pk_val):
    meta = FACTS.get(slug)
    if not meta or slug != "flota":
        return redirect(url_for("fact_lista", slug=slug or "flota"))
    pk = meta["pk"]
    lookups = _flota_form_lookups()
    if request.method == "POST":
        cols, vals, err = _parse_flota_form(request.form, for_insert=False)
        tram, err_tram = _parse_tramite_sidecar(request.form)
        if err:
            flash(err, "danger")
            row, _ = get_by_pk(meta["table"], pk, pk_val)
            return render_template(
                "arme/fact_form.html",
                meta=meta,
                slug=slug,
                modo="editar",
                data=row or {},
                pk_val=pk_val,
                active_nav=f"fact_{slug}",
                **_flota_form_kw(lookups, row or {}, "editar"),
            )
        if err_tram:
            flash(err_tram, "danger")
            row, _ = get_by_pk(meta["table"], pk, pk_val)
            merged = _merge_tramite_into_form_data(row or {}, pk_val)
            return render_template(
                "arme/fact_form.html",
                meta=meta,
                slug=slug,
                modo="editar",
                data=merged,
                pk_val=pk_val,
                active_nav=f"fact_{slug}",
                **_flota_form_kw(lookups, merged, "editar"),
            )
        _, err_db = update_row(meta["table"], pk, pk_val, cols, vals)
        if err_db:
            flash(f"Error: {err_db}", "danger")
        else:
            vin = vals[cols.index("vin")]
            id_tiempo = vals[cols.index("id_tiempo")] if "id_tiempo" in cols else None
            err_tram_db = save_tramite_operativo_from_flota(
                id_fact_flota=pk_val,
                vin=vin,
                id_tiempo=id_tiempo,
                is_new_flota=False,
                **tram,
            )
            if err_tram_db:
                flash(f"Flota actualizada, pero falló el trámite: {err_tram_db}", "warning")
            else:
                flash("Flota y trámite operativo actualizados en MonetDB.", "success")
            return redirect(url_for("fact_detalle", slug=slug, pk_val=pk_val))
    row, err = get_by_pk(meta["table"], pk, pk_val)
    if err:
        flash(f"Error: {err}", "danger")
        return redirect(url_for("fact_lista", slug=slug))
    if not row:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("fact_lista", slug=slug))
    data = _merge_tramite_into_form_data(row, pk_val, row.get("vin"))
    return render_template(
        "arme/fact_form.html",
        meta=meta,
        slug=slug,
        modo="editar",
        data=data,
        pk_val=pk_val,
        active_nav=f"fact_{slug}",
        **_flota_form_kw(lookups, data, "editar"),
    )


@app.route("/fact/<slug>/<int:pk_val>")
def fact_detalle(slug, pk_val):
    meta = FACTS.get(slug)
    if not meta:
        return redirect(url_for("dw_dashboard"))
    detail_rows, err = [], None
    tramite_rows = []
    if slug == "flota":
        detail_rows, err = get_fact_flota_detalle_rows(pk_val)
        if not err:
            tramite_rows, _ = get_tramite_operativo_detalle_rows(pk_val)
            tramite_rows = [r for r in tramite_rows if r["label"] != "VIN"]
    elif slug == "tramite":
        detail_rows, err = get_fact_tramite_detalle_rows(pk_val)
    else:
        row, err = get_by_pk(meta["table"], meta["pk"], pk_val)
        if row:
            detail_rows = [
                {"label": k, "value": v if v is not None else "—"}
                for k, v in row.items()
                if k != "pb_id" and not k.endswith("_pb")
            ]

    if err:
        flash(f"Error: {err}", "danger")
        return redirect(url_for("fact_lista", slug=slug))
    if not detail_rows:
        flash("Registro no encontrado.", "warning")
        return redirect(url_for("fact_lista", slug=slug))

    back_url = url_for("fact_lista", slug=slug)
    back_label = "Volver a la lista"
    if request.args.get("from_modulo") == "vehiculos":
        vin_ret = request.args.get("vin", "").strip().upper()
        if not vin_ret:
            for row in detail_rows:
                if row.get("label") == "VIN":
                    v = str(row.get("value", "")).strip().upper()
                    if v and v != "—":
                        vin_ret = v
                    break
        back_url = url_for("vehiculos.index", vin=vin_ret) if vin_ret else url_for("vehiculos.index")
        back_label = "Volver a consulta VIN"

    return render_template(
        "arme/fact_detalle.html",
        meta=meta,
        slug=slug,
        pk_val=pk_val,
        detail_rows=detail_rows,
        tramite_rows=tramite_rows,
        back_url=back_url,
        back_label=back_label,
        active_nav=f"fact_{slug}",
    )


@app.route("/administracion")
def administracion_index():
    from arme.padron.synthetic_flota import ensure_origen_column, get_flota_origen_stats

    ensure_origen_column()
    stats, err = get_flota_origen_stats()
    if err:
        flash(f"Error al leer estadísticas: {err}", "danger")
    return render_template(
        "arme/administracion/index.html",
        stats=stats,
        max_generate=200_000,
        active_nav="administracion",
    )


@app.route("/administracion/generar", methods=["POST"])
def administracion_generar():
    from arme.padron.synthetic_flota import generate_synthetic_flota

    try:
        count = int(request.form.get("cantidad", "10000"))
    except ValueError:
        count = 10000
    inserted, err = generate_synthetic_flota(count)
    if err:
        flash(f"No se pudo generar: {err}", "danger")
    else:
        flash(
            f"Se generaron {inserted} registros sintéticos en flota (VIN prefijo SYN, origen=sintetico).",
            "success",
        )
    return redirect(url_for("administracion_index"))


@app.route("/administracion/eliminar-sinteticos", methods=["POST"])
def administracion_eliminar_sinteticos():
    from arme.padron.synthetic_flota import delete_synthetic_flota

    deleted, err = delete_synthetic_flota()
    if err:
        flash(f"Error al eliminar: {err}", "danger")
    else:
        flash(
            f"Se eliminaron {deleted} registros sintéticos. Se conservan los del ETL y las altas manuales.",
            "success",
        )
    return redirect(url_for("administracion_index"))


def _register_module_blueprints():
    from arme.modulos.beneficios.routes import bp as beneficios_bp
    from arme.modulos.certificados.routes import bp as certificados_bp
    from arme.modulos.propietarios.routes import bp as propietarios_bp
    from arme.modulos.reportes.routes import bp as reportes_bp
    from arme.modulos.solicitudes.routes import bp as solicitudes_bp
    from arme.modulos.usuarios.routes import bp as usuarios_bp
    from arme.modulos.vehiculos.routes import bp as vehiculos_bp
    from arme.modulos.verificacion.routes import bp as verificacion_bp

    for bp in (
        propietarios_bp,
        vehiculos_bp,
        solicitudes_bp,
        verificacion_bp,
        certificados_bp,
        beneficios_bp,
        reportes_bp,
        usuarios_bp,
    ):
        app.register_blueprint(bp)


_register_module_blueprints()


if __name__ == "__main__":
    port = int(os.environ.get("DW_PORT", "5051"))
    print(f"ARME — http://127.0.0.1:{port}/")
    app.run(debug=True, port=port)
