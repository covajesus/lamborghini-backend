"""Create one individual product per WhatsApp sneaker photo (no color variants, no grouping)."""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.db.mappers import inventory_to_model
from app.db.models import InventoryItemModel, ProductModel
from app.db.session import get_session_factory
from app.domain.entities import InventoryItem

DOWNLOADS = Path.home() / "Downloads"
UPLOAD_ROOT = Path(__file__).resolve().parents[1] / "uploads" / "products"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
API = "https://api.lamborghinichile.cl/api/v1"

# All Dec-4 WhatsApp sneaker shoots in Downloads (individual shoes, not galleries).
PHOTO_GLOBS = [
    "WhatsApp Image 2026-12-04 at 9.27.02 PM",
    "WhatsApp Image 2026-12-04 at 9.27.03 PM",
    "WhatsApp Image 2026-12-04 at 9.27.04 PM",
    "WhatsApp Image 2026-12-04 at 9.27.05 PM",
    "WhatsApp Image 2026-12-04 at 9.27.06 PM",
]

SIZES = ["39", "40", "41", "42", "43", "44"]
CARE = "Limpiar con paño seco. No lavar en lavadora. Secar al aire, lejos del calor."
PRICE = 99990
EMAIL = "admin@example.com"
PASSWORD = "Admin123!"
OLD_GROUP_IDS = [f"sn-wa-0{i}" for i in range(1, 6)]


def collect_unique_photos() -> list[Path]:
    seen: set[str] = set()
    photos: list[Path] = []
    for prefix in PHOTO_GLOBS:
        for path in sorted(DOWNLOADS.glob(f"{prefix}*.jpeg")):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in seen:
                print("SKIP duplicate bytes", path.name)
                continue
            seen.add(digest)
            photos.append(path)
    return photos


def login() -> str:
    payload = json.dumps({"email": EMAIL, "password": PASSWORD}).encode()
    req = urllib.request.Request(
        f"{API}/auth/login",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    token = data.get("access_token") or data.get("token")
    if not token:
        raise RuntimeError(f"login failed: {data}")
    return token


def upload_image(token: str, path: Path, cache: dict[str, str]) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest in cache:
        return cache[digest]

    boundary = f"----lb{uuid4().hex}"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{API}/uploads/image?folder=products",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="ignore")
        raise RuntimeError(f"upload failed {path.name}: {exc.code} {detail}") from exc
    url = data.get("url")
    if not url:
        raise RuntimeError(f"upload missing url for {path.name}: {data}")
    cache[digest] = url
    dest = UPLOAD_ROOT / Path(url).name
    if not dest.exists():
        dest.write_bytes(path.read_bytes())
    print("UP", path.name, "->", url)
    return url


def main() -> None:
    settings = get_settings()
    print("DB", settings.database_url.split("@")[-1])
    photos = collect_unique_photos()
    print("PHOTOS", len(photos))
    token = login()
    cache: dict[str, str] = {}
    sf = get_session_factory()

    with sf() as session:
        # Soft-delete the old 5 grouped products so the shop is not stuck on "mismas 5".
        for old_id in OLD_GROUP_IDS:
            row = session.get(ProductModel, old_id)
            if row:
                row.active = False
                session.add(row)
                print("ARCHIVE", old_id)

        for index, path in enumerate(photos, start=1):
            product_id = f"sn-wa-{index:02d}"
            slug = f"zapatilla-lamborghini-{index:02d}"
            name = f"Zapatilla Lamborghini {index:02d}"
            url = upload_image(token, path, cache)

            row = session.get(ProductModel, product_id)
            if not row:
                row = ProductModel(id=product_id)
                session.add(row)

            row.slug = slug
            row.name = name
            row.audience = "men"
            row.group_name = "Calzado"
            row.type = "Zapatillas"
            row.line = "footwear"
            row.price = PRICE
            row.description = (
                "Zapatilla Automobili Lamborghini. Pieza individual de la colección lifestyle. "
                "Escudo Lamborghini y acabados premium."
            )
            row.composition = "Cuero, gamuza, textil y suela de goma"
            row.care = CARE
            row.image = url
            row.images = [url]  # one photo = one product
            row.colors = []
            row.color_images = {}
            row.sizes = list(SIZES)
            row.options = [{"key": "size", "label": "Talla", "values": list(SIZES)}]
            row.variants = [
                {
                    "id": str(uuid4()),
                    "attributes": {"size": size},
                    "price": None,
                    "compare_at": None,
                    "image": None,
                    "active": True,
                }
                for size in SIZES
            ]
            row.featured = index <= 8
            row.compare_at = None
            row.active = True

            inv = session.scalar(
                select(InventoryItemModel).where(InventoryItemModel.product_id == product_id)
            )
            if inv:
                inv.active = True
                inv.quantity = max(int(inv.quantity or 0), 10)
            else:
                session.add(
                    inventory_to_model(
                        InventoryItem(
                            id=f"inv-{product_id}",
                            product_id=product_id,
                            sku=f"LB-{product_id.upper()}",
                            warehouse="Santiago",
                            quantity=10,
                            reserved=0,
                            average_cost=45000,
                            active=True,
                        )
                    )
                )
            print("PRODUCT", product_id, name, url)

        session.commit()

    with sf() as session:
        active = session.scalars(
            select(ProductModel).where(ProductModel.active.is_(True), ProductModel.id.like("sn-wa-%"))
        ).all()
        print("DONE active_sneakers", len(active))
        for row in active:
            print(" ", row.id, row.name, "images", len(row.images or []), "colors", row.colors)


if __name__ == "__main__":
    main()
