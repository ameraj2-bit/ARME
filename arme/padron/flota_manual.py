"""Alta/edición manual en fact_flota_electrica (origen=manual) y trámite operativo."""
from arme.core.repository import (
    get_tramite_operativo_for_flota,
    insert_row,
    list_all_rows,
    next_pk,
    save_tramite_operativo_from_flota,
)


def flota_form_lookups():
    """Catálogos y dimensiones para formularios de flota."""
    tiempos, _ = list_all_rows("dim_tiempo", "anio DESC")
    ubicaciones, _ = list_all_rows("dim_ubicacion", "city, state")
    utilities, _ = list_all_rows("dim_utility", "electric_utility")
    marcas, _ = list_all_rows("dim_marca", "nombre")
    modelos, _ = list_all_rows("dim_modelo", "nombre")
    tipos_ev, _ = list_all_rows("dim_tipo_ev", "nombre")
    cafvs, _ = list_all_rows("dim_cafv", "nombre")
    inspectores, _ = list_all_rows("dim_inspector", "apellidos, nombres")
    propietarios, _ = list_all_rows("dim_propietario", "apellidos, nombres")
    tipos_tramite, _ = list_all_rows("dim_tipo_tramite", "nombre")
    estados, _ = list_all_rows("dim_estado_vehiculo", "nombre")
    marca_nombre = {m["id_marca"]: m["nombre"] for m in marcas}
    for mo in modelos:
        mo["marca_label"] = marca_nombre.get(mo.get("id_marca"), "?")
    for ins in inspectores:
        ins["label"] = (
            f"{ins.get('nombres') or ''} {ins.get('apellidos') or ''}".strip()
            or f"ID {ins['id_inspector']}"
        )
    for p in propietarios:
        p["label"] = (
            f"{p.get('nombres') or ''} {p.get('apellidos') or ''} ({p.get('cedula') or '—'})".strip()
        )
    return {
        "tiempos": tiempos,
        "ubicaciones": ubicaciones,
        "utilities": utilities,
        "marcas": marcas,
        "modelos": modelos,
        "tipos_ev": tipos_ev,
        "cafvs": cafvs,
        "inspectores": inspectores,
        "propietarios": propietarios,
        "tipos_tramite": tipos_tramite,
        "estados": estados,
    }


def tramite_picker_init(data: dict, modo: str, lookups: dict) -> dict:
    """Valores iniciales y listas estáticas para selectores con filtro del trámite."""
    data = data or {}
    inspectores = lookups.get("inspectores") or []
    propietarios = lookups.get("propietarios") or []
    tipos_tramite = lookups.get("tipos_tramite") or []
    estados = lookups.get("estados") or []

    ins_id = data.get("id_inspector")
    ins_label = ""
    if ins_id is not None:
        for i in inspectores:
            if i.get("id_inspector") == ins_id:
                ins_label = i.get("label") or ""
                break

    prop_id = data.get("id_propietario")
    prop_label = ""
    if prop_id is not None:
        for p in propietarios:
            if p.get("id_propietario") == prop_id:
                prop_label = p.get("label") or ""
                break

    tipo_id = data.get("id_tipo_tramite")
    tipo_label = ""
    if tipo_id is not None:
        for t in tipos_tramite:
            if t.get("id_tipo_tramite") == tipo_id:
                tipo_label = t.get("nombre") or ""
                break
    elif modo == "nuevo":
        for t in tipos_tramite:
            nombre = (t.get("nombre") or "").lower()
            if "registro" in nombre:
                tipo_id = t.get("id_tipo_tramite")
                tipo_label = t.get("nombre") or ""
                break

    estado_id = data.get("id_estado")
    estado_label = ""
    if estado_id is not None:
        for e in estados:
            if e.get("id_estado") == estado_id:
                estado_label = e.get("nombre") or ""
                break
    elif modo == "nuevo":
        for e in estados:
            nombre = (e.get("nombre") or "").lower()
            if "activo" in nombre:
                estado_id = e.get("id_estado")
                estado_label = e.get("nombre") or ""
                break

    return {
        "picker_inspector_id": ins_id or "",
        "picker_inspector_label": ins_label,
        "picker_prop_id": prop_id or "",
        "picker_prop_label": prop_label,
        "picker_tipo_id": tipo_id or "",
        "picker_tipo_label": tipo_label,
        "picker_estado_id": estado_id or "",
        "picker_estado_label": estado_label,
        "picker_tipos_tramite": [
            {"id": t["id_tipo_tramite"], "label": t.get("nombre") or ""}
            for t in tipos_tramite
        ],
        "picker_estados": [
            {"id": e["id_estado"], "label": e.get("nombre") or ""} for e in estados
        ],
    }


def flota_form_template_ctx(
    lookups: dict,
    data: dict,
    modo: str,
    *,
    inspector_api: str,
    propietario_api: str,
) -> dict:
    """Contexto completo para plantillas de alta/edición de flota (incluye pickers)."""
    return {
        **lookups,
        **tramite_picker_init(data or {}, modo, lookups),
        "picker_inspector_api": inspector_api,
        "picker_propietario_api": propietario_api,
    }


def parse_tramite_sidecar(form):
    """Campos del trámite operativo (fact_tramite)."""

    def _int_opt(name):
        raw = form.get(name, "").strip()
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    id_inspector = _int_opt("id_inspector")
    if not id_inspector:
        return None, "Debe seleccionar un inspector."

    obs = form.get("observaciones", "").strip() or None
    return {
        "id_inspector": id_inspector,
        "id_propietario": _int_opt("id_propietario"),
        "id_tipo_tramite": _int_opt("id_tipo_tramite"),
        "id_estado": _int_opt("id_estado"),
        "observaciones": obs,
    }, None


def merge_tramite_into_form_data(data: dict, id_fact: int, vin: str | None = None) -> dict:
    tram, _ = get_tramite_operativo_for_flota(id_fact, vin)
    if not tram:
        return data
    merged = dict(data)
    for key in (
        "id_inspector",
        "id_propietario",
        "id_tipo_tramite",
        "id_estado",
        "observaciones",
        "id_fact_tramite",
    ):
        if tram.get(key) is not None:
            merged[key] = tram[key]
    return merged


def parse_flota_form(form, for_insert: bool):
    vin = form.get("vin", "").strip().upper()
    if not vin:
        return None, None, "El VIN es obligatorio."

    def _int_opt(name):
        raw = form.get(name, "").strip()
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    cols = [
        "vin",
        "dol_vehicle_id",
        "id_tiempo",
        "id_ubicacion",
        "id_utility",
        "id_marca",
        "id_modelo",
        "id_tipo_ev",
        "id_cafv",
        "id_vehiculo",
        "electric_range",
        "cantidad_vehiculos",
    ]
    vals = [
        vin,
        _int_opt("dol_vehicle_id"),
        _int_opt("id_tiempo"),
        _int_opt("id_ubicacion"),
        _int_opt("id_utility"),
        _int_opt("id_marca"),
        _int_opt("id_modelo"),
        _int_opt("id_tipo_ev"),
        _int_opt("id_cafv"),
        None,
        _int_opt("electric_range"),
        _int_opt("cantidad_vehiculos") or 1,
    ]
    if for_insert:
        cols.insert(0, "id_fact")
        vals.insert(0, next_pk("fact_flota_electrica", "id_fact"))
        cols.append("origen")
        vals.append("manual")
    return cols, vals, None


def save_manual_flota(form) -> tuple[int | None, str | None]:
    """Inserta flota manual + trámite operativo. Retorna (id_fact, error)."""
    cols, vals, err = parse_flota_form(form, for_insert=True)
    if err:
        return None, err
    tram, err_tram = parse_tramite_sidecar(form)
    if err_tram:
        return None, err_tram

    ok, err_db = insert_row("fact_flota_electrica", cols, vals)
    if err_db or not ok:
        return None, err_db or "No se pudo insertar la flota."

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
        return id_fact, f"Flota guardada, pero falló el trámite: {err_tram_db}"
    return id_fact, None
