"""Import WhatsApp sneaker photos from Downloads into catalog + inventory."""

from __future__ import annotations

from pathlib import Path
from shutil import copy2
from uuid import uuid4

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.mappers import inventory_to_model, product_to_model
from app.db.models import InventoryItemModel, ProductModel
from app.db.session import get_session_factory
from app.domain.entities import Audience, InventoryItem, Product
from app.services.product_variants import ensure_variant_structure

DOWNLOADS = Path.home() / "Downloads"
UPLOAD_ROOT = Path(__file__).resolve().parents[1] / "uploads" / "products"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)

GROUPS = [
    {
        "id": "sn-wa-01",
        "slug": "zapatilla-lamborghini-blanca-roja",
        "name": "Zapatilla Lamborghini Blanca Roja",
        "colors": ["Blanco", "Rojo"],
        "description": (
            "Zapatilla lifestyle Automobili Lamborghini en cuero blanco con acento rojo en el talón, "
            "escudo dorado en lengüeta y lettering en suela. Detalle de bandera italiana en el costado. "
            "Diseño premium para uso diario."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.02 PM",
    },
    {
        "id": "sn-wa-02",
        "slug": "zapatilla-lamborghini-blanca-gris",
        "name": "Zapatilla Lamborghini Blanca Gris",
        "colors": ["Blanco", "Gris"],
        "description": (
            "Zapatilla mesh y gamuza en blanco/gris con crestón Lamborghini en oro. "
            "Media suela chunky con detalle salpicado y suela con script embutido. Estilo urbano de lujo."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.03 PM",
    },
    {
        "id": "sn-wa-03",
        "slug": "zapatilla-lamborghini-mocha-crema",
        "name": "Zapatilla Lamborghini Mocha Crema",
        "colors": ["Mocha", "Crema"],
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
        "colors": ["Oliva", "Tan"],
        "description": (
            "Zapatilla oliva y tan con mezcla de gamuza y textil. "
            "Logo dorado, media suela blanca y suela gum con script Lamborghini. Look heritage contemporáneo."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.05 PM",
    },
    {
        "id": "sn-wa-05",
        "slug": "zapatilla-lamborghini-crema-navy",
        "name": "Zapatilla Lamborghini Crema Navy",
        "colors": ["Crema", "Navy"],
        "description": (
            "Upper crema con cordones y talón navy, línea roja de acento y escudos Lamborghini. "
            "Suela navy con lettering. Elegante y deportiva a la vez."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.06 PM",
    },
]

SIZES = ["39", "40", "41", "42", "43", "44"]
CARE = "Limpiar con paño seco. No lavar en lavadora. Secar al aire, lejos del calor."
PRICE = 99990


def collect_images(prefix: str) -> list[Path]:
    return sorted(DOWNLOADS.glob(f"{prefix}*.jpeg"))


def copy_upload(src: Path) -> str:
    name = f"{uuid4().hex}.jpg"
    dest = UPLOAD_ROOT / name
    copy2(src, dest)
    return f"/media/uploads/products/{name}"


def main() -> None:
    settings = get_settings()
    print("DB", settings.database_url.split("@")[-1])
    sf = get_session_factory()
    created: list[str] = []
    with sf() as session:
        for group in GROUPS:
            paths = collect_images(group["glob"])
            if not paths:
                print("SKIP no images", group["id"], group["glob"])
                continue
            urls = [copy_upload(path) for path in paths]
            product = ensure_variant_structure(
                Product(
                    id=group["id"],
                    slug=group["slug"],
                    name=group["name"],
                    audience=Audience.MEN,
                    group="Calzado",
                    type="Zapatillas",
                    line="footwear",
                    price=PRICE,
                    description=group["description"],
                    composition="Cuero, gamuza, textil y suela de goma",
                    care=CARE,
                    image=urls[0],
                    images=urls[:4],
                    colors=group["colors"],
                    sizes=SIZES,
                    featured=True,
                    active=True,
                )
            )
            existing = session.get(ProductModel, group["id"])
            row = product_to_model(product)
            if existing:
                for column in ProductModel.__table__.columns:
                    setattr(existing, column.name, getattr(row, column.name))
                session.add(existing)
                print("UPDATED", group["id"], "images", len(urls))
            else:
                session.add(row)
                print("CREATED", group["id"], "images", len(urls))

            inv = session.scalar(
                select(InventoryItemModel).where(InventoryItemModel.product_id == group["id"])
            )
            if inv:
                inv.active = True
                inv.quantity = max(int(inv.quantity or 0), 20)
            else:
                session.add(
                    inventory_to_model(
                        InventoryItem(
                            id=f"inv-{group['id']}",
                            product_id=group["id"],
                            sku=f"LB-{group['id'].upper()}",
                            warehouse="Santiago",
                            quantity=20,
                            reserved=0,
                            average_cost=45000,
                            active=True,
                        )
                    )
                )
            created.append(group["id"])
        session.commit()
        active = session.scalar(
            select(func.count()).select_from(ProductModel).where(ProductModel.active.is_(True))
        )
        print("DONE products", created, "active_total", active)


if __name__ == "__main__":
    main()
