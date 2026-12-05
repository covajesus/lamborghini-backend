"""Sync WhatsApp sneakers to production media + DB without duplicate colors/photos."""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import ProductModel
from app.db.session import get_session_factory

DOWNLOADS = Path.home() / "Downloads"
UPLOAD_ROOT = Path(__file__).resolve().parents[1] / "uploads" / "products"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
API = "https://api.lamborghinichile.cl/api/v1"

GROUPS = [
    {
        "id": "sn-wa-01",
        "slug": "zapatilla-lamborghini-blanca-roja",
        "name": "Zapatilla Lamborghini Blanca Roja",
        "description": (
            "Zapatilla lifestyle Automobili Lamborghini en cuero blanco con acento rojo en el talón, "
            "escudo dorado en lengüeta y lettering en suela. Detalle de bandera italiana en el costado."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.02 PM",
    },
    {
        "id": "sn-wa-02",
        "slug": "zapatilla-lamborghini-blanca-gris",
        "name": "Zapatilla Lamborghini Blanca Gris",
        "description": (
            "Zapatilla mesh y gamuza en blanco/gris con crestón Lamborghini en oro. "
            "Media suela chunky con detalle salpicado y suela con script embutido."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.03 PM",
    },
    {
        "id": "sn-wa-03",
        "slug": "zapatilla-lamborghini-mocha-crema",
        "name": "Zapatilla Lamborghini Mocha Crema",
        "description": (
            "Colorway tierra: gamuza mocha, paneles crema y acentos negros. "
            "Escudo metálico lateral, lengüeta con bull shield y suela con lettering Lamborghini."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.04 PM",
    },
    {
        "id": "sn-wa-04",
        "slug": "zapatilla-lamborghini-oliva-tan",
        "name": "Zapatilla Lamborghini Oliva Tan",
        "description": (
            "Zapatilla oliva y tan con mezcla de gamuza y textil. "
            "Logo dorado, media suela blanca y suela gum con script Lamborghini."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.05 PM",
    },
    {
        "id": "sn-wa-05",
        "slug": "zapatilla-lamborghini-crema-navy",
        "name": "Zapatilla Lamborghini Crema Navy",
        "description": (
            "Upper crema con cordones y talón navy, línea roja de acento y escudos Lamborghini. "
            "Suela navy con lettering."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.06 PM",
    },
]

SIZES = ["39", "40", "41", "42", "43", "44"]
CARE = "Limpiar con paño seco. No lavar en lavadora. Secar al aire, lejos del calor."
PRICE = 99990
EMAIL = "admin@example.com"
PASSWORD = "Admin123!"


def collect_unique_images(prefix: str) -> list[Path]:
    """Collect jpeg paths for a shoe, deduped by file content hash."""
    seen: set[str] = set()
    unique: list[Path] = []
    for path in sorted(DOWNLOADS.glob(f"{prefix}*.jpeg")):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen:
            print("SKIP duplicate file", path.name)
            continue
        seen.add(digest)
        unique.append(path)
    return unique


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
    # Keep a local copy under the returned filename for future syncs.
    local_name = Path(url).name
    dest = UPLOAD_ROOT / local_name
    if not dest.exists():
        dest.write_bytes(path.read_bytes())
    print("UP", path.name, "->", url)
    return url


def main() -> None:
    settings = get_settings()
    print("DB", settings.database_url.split("@")[-1])
    token = login()
    cache: dict[str, str] = {}
    sf = get_session_factory()
    with sf() as session:
        for group in GROUPS:
            files = collect_unique_images(group["glob"])
            if not files:
                print("SKIP no images", group["id"])
                continue
            urls: list[str] = []
            seen_urls: set[str] = set()
            for file_path in files:
                url = upload_image(token, file_path, cache)
                if url in seen_urls:
                    print("SKIP duplicate url", url)
                    continue
                seen_urls.add(url)
                urls.append(url)

            row = session.get(ProductModel, group["id"])
            if not row:
                row = ProductModel(id=group["id"])
                session.add(row)

            row.slug = group["slug"]
            row.name = group["name"]
            row.audience = "men"
            row.group_name = "Calzado"
            row.type = "Zapatillas"
            row.line = "footwear"
            row.price = PRICE
            row.description = group["description"]
            row.composition = "Cuero, gamuza, textil y suela de goma"
            row.care = CARE
            row.image = urls[0]
            row.images = urls  # all unique photos for this one shoe
            row.colors = []  # individual shoe: no color picker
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
            row.featured = True
            row.compare_at = None
            row.active = True
            print(
                "PRODUCT",
                group["id"],
                "photos",
                len(urls),
                "colors",
                row.colors,
                "option_keys",
                [item["key"] for item in row.options],
            )
        session.commit()

    # Verify from DB
    with sf() as session:
        rows = session.scalars(select(ProductModel).where(ProductModel.id.like("sn-wa-%"))).all()
        total = 0
        for row in rows:
            imgs = list(row.images or [])
            total += len(imgs)
            print(
                "CHECK",
                row.id,
                "images",
                len(imgs),
                "unique",
                len(set(imgs)),
                "colors",
                row.colors,
            )
        print("DONE total_unique_slots", total)


if __name__ == "__main__":
    main()
