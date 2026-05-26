"""Metadatos CRUD del data warehouse."""

FACTS = {
    "flota": {
        "table": "fact_flota_electrica",
        "pk": "id_fact",
        "title": "Flota eléctrica",
        "icon": "bi-ev-station-fill",
        "search_col": "vin",
        "allow_write": True,
        "list_cols": [
            ("id_fact", "ID"),
            ("vin", "VIN"),
            ("marca_nombre", "Marca"),
            ("modelo_nombre", "Modelo"),
            ("tipo_ev_nombre", "Tipo EV"),
            ("electric_range", "Rango (mi)"),
            ("id_tiempo", "Año"),
            ("ubicacion_label", "Ubicación"),
        ],
    },
    "tramite": {
        "table": "fact_tramite",
        "pk": "id_fact_tramite",
        "title": "Trámites",
        "icon": "bi-clipboard-check-fill",
        "search_col": "vin",
        "list_cols": [
            ("id_fact_tramite", "ID"),
            ("fecha_tramite", "Fecha"),
            ("vin", "VIN"),
            ("tipo_nombre", "Tipo"),
            ("estado_nombre", "Estado"),
            ("inspector_nombre", "Inspector"),
            ("cantidad_tramites", "Cant."),
        ],
    },
}
