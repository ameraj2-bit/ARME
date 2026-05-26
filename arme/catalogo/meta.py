"""Metadatos CRUD del data warehouse."""

CATALOGS = {
    "marca": {
        "table": "dim_marca",
        "pk": "id_marca",
        "title": "Marca",
        "icon": "bi-tag-fill",
        "blurb": "Fabricantes: TESLA, NISSAN, FORD…",
        "search_col": "nombre",
        "fields": [
            ("id_marca", "ID", "pk", False),
            ("nombre", "Nombre", "text", True),
            ("nombre_normalizado", "Normalizado", "text", False),
            ("descripcion", "Descripción", "text", False),
        ],
    },
    "tipo_ev": {
        "table": "dim_tipo_ev",
        "pk": "id_tipo_ev",
        "title": "Tipo EV",
        "icon": "bi-lightning-charge",
        "blurb": "BEV, PHEV y otras clasificaciones",
        "search_col": "nombre",
        "fields": [
            ("id_tipo_ev", "ID", "pk", False),
            ("nombre", "Nombre", "text", True),
            ("descripcion", "Descripción", "text", False),
        ],
    },
    "cafv": {
        "table": "dim_cafv",
        "pk": "id_cafv",
        "title": "Elegibilidad CAFV",
        "icon": "bi-shield-check",
        "blurb": "Clean Alternative Fuel Vehicle",
        "search_col": "nombre",
        "fields": [
            ("id_cafv", "ID", "pk", False),
            ("nombre", "Nombre", "text", True),
            ("descripcion", "Descripción", "text", False),
        ],
    },
    "modelo": {
        "table": "dim_modelo",
        "pk": "id_modelo",
        "title": "Modelo",
        "icon": "bi-car-front",
        "blurb": "Modelo ligado a una marca",
        "search_col": "nombre",
        "fields": [
            ("id_modelo", "ID", "pk", False),
            ("id_marca", "Marca", "fk_marca", True),
            ("nombre", "Nombre del modelo", "text", True),
            ("descripcion", "Descripción", "text", False),
        ],
    },
    "estado_vehiculo": {
        "table": "dim_estado_vehiculo",
        "pk": "id_estado",
        "title": "Estado vehículo",
        "icon": "bi-circle-half",
        "blurb": "Activo, dado de baja y otros estados en trámites",
        "search_col": "nombre",
        "fields": [
            ("id_estado", "ID", "pk", False),
            ("nombre", "Nombre", "text", True),
            ("descripcion", "Descripción", "text", False),
        ],
    },
}
