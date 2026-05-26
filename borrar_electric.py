import requests

PB_URL = "http://127.0.0.1:8090"
PB_EMAIL = "ameraj2@uteq.edu.ec"
PB_PASSWORD = "Wangyibo05"

# Autenticarse
auth = requests.post(f"{PB_URL}/api/collections/_superusers/auth-with-password", json={
    "identity": PB_EMAIL,
    "password": PB_PASSWORD
})
token = auth.json()["token"]
headers = {"Authorization": f"Bearer {token}"}

session = requests.Session()
session.headers.update(headers)

print("Borrando registros de electric_vehicles...")
borrados = 0

while True:
    resp = session.get(f"{PB_URL}/api/collections/electric_vehicles/records?perPage=500")
    items = resp.json().get("items", [])
    if not items:
        break
    for item in items:
        session.delete(f"{PB_URL}/api/collections/electric_vehicles/records/{item['id']}")
        borrados += 1
    print(f"  Borrados: {borrados}...")

print(f"✅ {borrados} registros eliminados")