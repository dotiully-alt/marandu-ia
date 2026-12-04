"""Publica en Instagram el último carrusel generado (API oficial de Meta).
Necesita: IG_USER_ID, IG_TOKEN y GITHUB_REPOSITORY (lo pone GitHub solo).
Las imágenes se sirven desde el propio repositorio (debe ser público)."""
import os, sys, time, requests
from pathlib import Path

API = "https://graph.instagram.com/v21.0"
UID, TOKEN = os.environ["IG_USER_ID"], os.environ["IG_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]
RAMA = os.environ.get("GITHUB_REF_NAME", "main")

carpeta = Path("salida") / Path("salida/ULTIMO").read_text().strip()
imgs = sorted(carpeta.glob("*.jpg"))
caption = (carpeta / "caption.txt").read_text(encoding="utf-8")
base = f"https://raw.githubusercontent.com/{REPO}/{RAMA}/{carpeta.as_posix()}"

def post(ruta, **datos):
    r = requests.post(f"{API}/{ruta}", data={**datos, "access_token": TOKEN}, timeout=60)
    if r.status_code != 200:
        sys.exit(f"Error de Instagram: {r.text}")
    return r.json()["id"]

def esperar(cid):
    for _ in range(30):
        st = requests.get(f"{API}/{cid}", params={"fields": "status_code", "access_token": TOKEN}).json()
        if st.get("status_code") == "FINISHED":
            return
        time.sleep(5)
    sys.exit(f"Contenedor {cid} no quedó listo")

hijos = []
for im in imgs:
    cid = post(f"{UID}/media", image_url=f"{base}/{im.name}", is_carousel_item="true")
    esperar(cid); hijos.append(cid)
car = post(f"{UID}/media", media_type="CAROUSEL", children=",".join(hijos), caption=caption)
esperar(car)
print("Publicado:", post(f"{UID}/media_publish", creation_id=car))
