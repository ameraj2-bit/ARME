import requests
print("Iniciando script...")
PB_URL = "http://127.0.0.1:8090"
PB_EMAIL = "ameraj2@uteq.edu.ec"
PB_PASSWORD = "Wangyibo05"

# Autenticarse
auth = requests.post(f"{PB_URL}/api/collections/_superusers/auth-with-password", json={
    "identity": PB_EMAIL,
    "password": PB_PASSWORD
})
print("Auth response:", auth.status_code, auth.json())
token = auth.json().get("token") or auth.json().get("data", {}).get("token")
headers = {"Authorization": f"Bearer {token}"}

# Definición de colecciones
colecciones = [
    {
        "name": "cargo",
        "type": "base",
        "schema": [
            {"name": "nombre", "type": "text", "required": True},
            {"name": "descripcion", "type": "text"}
        ]
    },
    {
        "name": "estado_vehiculo",
        "type": "base",
        "schema": [
            {"name": "nombre", "type": "text", "required": True},
            {"name": "descripcion", "type": "text"}
        ]
    },
    {
        "name": "tipo_tramite",
        "type": "base",
        "schema": [
            {"name": "nombre", "type": "text", "required": True},
            {"name": "descripcion", "type": "text"}
        ]
    },
    {
        "name": "tipo_vehiculo",
        "type": "base",
        "schema": [
            {"name": "nombre", "type": "text", "required": True},
            {"name": "descripcion", "type": "text"}
        ]
    },
    {
        "name": "empresa_electrica",
        "type": "base",
        "schema": [
            {"name": "nombre", "type": "text", "required": True},
            {"name": "estado", "type": "text"}
        ]
    },
    {
        "name": "distrito",
        "type": "base",
        "schema": [
            {"name": "numero", "type": "number"},
            {"name": "nombre", "type": "text"}
        ]
    },
    {
        "name": "inspector",
        "type": "base",
        "schema": [
            {"name": "nombres", "type": "text", "required": True},
            {"name": "apellidos", "type": "text", "required": True},
            {"name": "cedula", "type": "text", "required": True},
            {"name": "email", "type": "text"},
            {"name": "telefono", "type": "text"},
            {"name": "fecha_contratacion", "type": "text"},
            {"name": "id_cargo", "type": "text"}
        ]
    },
    {
        "name": "propietario",
        "type": "base",
        "schema": [
            {"name": "nombres", "type": "text", "required": True},
            {"name": "apellidos", "type": "text", "required": True},
            {"name": "cedula", "type": "text", "required": True},
            {"name": "email", "type": "text"},
            {"name": "telefono", "type": "text"},
            {"name": "direccion", "type": "text"},
            {"name": "fecha_registro", "type": "text"}
        ]
    },
    {
        "name": "tramite",
        "type": "base",
        "schema": [
            {"name": "fecha_tramite", "type": "text"},
            {"name": "observaciones", "type": "text"},
            {"name": "id_ev", "type": "text"},
            {"name": "id_propietario", "type": "text"},
            {"name": "id_inspector", "type": "text"},
            {"name": "id_tipo_tramite", "type": "text"},
            {"name": "id_estado", "type": "text"}
        ]
    },
    {
        "name": "historial_cambios",
        "type": "base",
        "schema": [
            {"name": "fecha_cambio", "type": "text"},
            {"name": "campo_modificado", "type": "text"},
            {"name": "valor_anterior", "type": "text"},
            {"name": "valor_nuevo", "type": "text"},
            {"name": "id_ev", "type": "text"},
            {"name": "id_inspector", "type": "text"}
        ]
    },
    {
        "name": "electric_vehicles",
        "type": "base",
        "schema": [
            {"name": "vin", "type": "text"},
            {"name": "county", "type": "text"},
            {"name": "city", "type": "text"},
            {"name": "state", "type": "text"},
            {"name": "postal_code", "type": "text"},
            {"name": "model_year", "type": "number"},
            {"name": "make", "type": "text"},
            {"name": "model", "type": "text"},
            {"name": "electric_vehicle_type", "type": "text"},
            {"name": "cafv_eligibility", "type": "text"},
            {"name": "electric_range", "type": "number"},
            {"name": "legislative_district", "type": "number"},
            {"name": "dol_vehicle_id", "type": "number"},
            {"name": "vehicle_location", "type": "text"},
            {"name": "electric_utility", "type": "text"},
            {"name": "census_tract", "type": "text"}
        ]
    }
]

# Crear colecciones
for col in colecciones:
    resp = requests.post(f"{PB_URL}/api/collections", json=col, headers=headers)
    if resp.status_code == 200:
        print(f"✅ Colección '{col['name']}' creada")
    else:
        print(f"❌ Error en '{col['name']}': {resp.json()}")

print("\n¡Listo! Todas las colecciones fueron creadas.")