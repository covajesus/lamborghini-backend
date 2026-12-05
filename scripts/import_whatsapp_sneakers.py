"""Import WhatsApp sneaker photos from Downloads into catalog + inventory.

Each WhatsApp timestamp group is ONE individual shoe (no fake color variants).
"""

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

# One product per shoe; photos under each glob belong only to that shoe.
GROUPS = [
    {
        "id": "sn-wa-01",
        "slug": "zapatilla-lamborghini-blanca-roja",
        "name": "Zapatilla Lamborghini Blanca Roja",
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
            "Logo dorado, media suela blanca y suela gum con script Lamborghini. Look heritage contemporáneo."
        ),
        "glob": "WhatsApp Image 2026-12-04 at 9.27.05 PM",
    },
    {
        "id": "sn-wa-05",
        "slug": "zapatilla-lamborghini-crema-navy",
        "name": "Zapatilla Lamborghini Crema Navy",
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
            # All photos for this individual shoe (no color splitting).
            urls = [copy_upload(path) for path in paths]
            product = ensure_variant_structure(
                Product(
                    id=None,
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
                    images=urls,
                    colors=[],
                    color_images={},
                    sizes=SIZES,
                    options=[{"key": "size", "label": "Talla", "values": list(SIZES)}],
                    featured=True,
                    active=True,
                )
            )
            # Force single-shoe shape even if helpers try to invent colors.
            product.colors = []
            product.color_images = {}
            product.options = [{"key": "size", "label": "Talla", "values": list(SIZES)}]
            product.variants = [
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
            product.images = urls
            product.image = urls[0]

            existing = session.scalar(select(ProductModel).where(ProductModel.slug == group["slug"]))
            row = product_to_model(product)
            if existing:
                existing.slug = row.slug
                existing.name = row.name
                existing.audience = row.audience
                existing.group_name = row.group_name
                existing.type = row.type
                existing.line = row.line
                existing.price = row.price
                existing.description = row.description
                existing.composition = row.composition
                existing.care = row.care
                existing.image = row.image
                existing.images = row.images
                existing.colors = row.colors
                existing.sizes = row.sizes
                existing.options = row.options
                existing.color_images = row.color_images
                existing.variants = row.variants
                existing.featured = row.featured
                existing.compare_at = row.compare_at
                existing.active = row.active
                session.add(existing)
                product_id = existing.id
                print("UPDATED", group["slug"], "id", product_id, "images", len(urls), "variants", len(product.variants))
            else:
                session.add(row)
                session.flush()
                product_id = row.id
                print("CREATED", group["slug"], "id", product_id, "images", len(urls))

            inv = session.scalar(
                select(InventoryItemModel).where(InventoryItemModel.product_id == product_id)
            )
            if inv:
                inv.active = True
                inv.quantity = max(int(inv.quantity or 0), 20)
            else:
                session.add(
                    inventory_to_model(
                        InventoryItem(
                            id=None,
                            product_id=int(product_id),
                            sku=f"LB-{str(group['id']).upper()}",
                            warehouse="Santiago",
                            quantity=20,
                            reserved=0,
                            average_cost=45000,
                            active=True,
                        )
                    )
                )
            created.append(product_id)
        session.commit()
        active = session.scalar(
            select(func.count()).select_from(ProductModel).where(ProductModel.active.is_(True))
        )
        print("DONE products", created, "active_total", active)


if __name__ == "__main__":
    main()
