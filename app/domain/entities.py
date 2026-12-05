from dataclasses import dataclass, field
from enum import StrEnum


class Audience(StrEnum):
    MEN = "men"
    WOMEN = "women"
    ACCESSORIES = "accessories"


@dataclass(slots=True)
class Product:
    """
    Sellable catalog item.

    Prices are stored as integer CLP without decimals.
    """

    id: str
    slug: str
    name: str
    audience: Audience
    group: str
    type: str
    line: str
    price: int
    description: str
    composition: str
    care: str
    image: str
    images: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    sizes: list[str] = field(default_factory=list)
    options: list[dict] = field(default_factory=list)
    color_images: dict[str, list[str]] = field(default_factory=dict)
    variants: list[dict] = field(default_factory=list)
    featured: bool = False
    compare_at: int | None = None
    active: bool = True


@dataclass(slots=True)
class AdminUser:
    """Back-office user authenticated through JWT-protected routes."""

    id: str
    email: str
    full_name: str
    hashed_password: str
    role: str = "admin"


@dataclass(slots=True)
class InventoryItem:
    """Stock row linked to a catalog product."""

    id: str
    product_id: str
    sku: str
    warehouse: str
    quantity: int
    reserved: int = 0
    average_cost: float = 0.0
    active: bool = True


@dataclass(slots=True)
class Payment:
    """Payment / order settlement record."""

    id: str
    reference: str
    customer_name: str
    amount: int
    method: str
    status: str
    paid_at: str
    active: bool = True
    provider: str = ""
    external_id: str = ""
    customer_email: str = ""
    customer_phone: str = ""
    redirect_url: str = ""
    provider_payload: dict = field(default_factory=dict)


@dataclass(slots=True)
class StaffUser:
    """Operative user managed from the admin Users module."""

    id: str
    full_name: str
    email: str
    role: str
    phone: str = ""
    active: bool = True


@dataclass(slots=True)
class Role:
    """Admin role with dynamic permissions and a unique badge color."""

    id: str
    key: str
    name: str
    description: str
    color: str
    permissions: list[str]
    is_system: bool = False
    active: bool = True


@dataclass(slots=True)
class Setting:
    """Key/value configuration entry for the storefront/admin."""

    id: str
    key: str
    label: str
    value: str
    group: str = "general"
    active: bool = True


@dataclass(slots=True)
class Slide:
    """Home hero carousel slide managed from the admin."""

    id: str
    sort_order: int
    kicker: str
    title: str
    text: str
    cta_label: str
    cta_to: str
    image: str
    image_position: str = "center center"
    active: bool = True


@dataclass(slots=True)
class Category:
    """Shop category shown on the storefront and used by products."""

    id: str
    slug: str
    name: str
    line: str
    image: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ContentPage:
    """Editable storefront information page (footer / help content)."""

    id: str
    slug: str
    name: str
    kicker: str
    title: str
    paragraphs: list[str] = field(default_factory=list)
    boutiques: list[dict] = field(default_factory=list)
    faqs: list[dict] = field(default_factory=list)
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class FaqItem:
    """Single FAQ question/answer shown on the storefront help page."""

    id: str
    topic: str
    question: str
    answer: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductReview:
    """Storefront product rating and comment."""

    id: str
    product_slug: str
    author: str
    rating: int
    title: str
    body: str
    reviewed_at: str
    active: bool = True


@dataclass(slots=True)
class ProductGroup:
    """Product group taxonomy (e.g. Cabeza, Calzado)."""

    id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductType:
    """Product type taxonomy (e.g. Gorra, Zapatillas)."""

    id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductLine:
    """Product line taxonomy (e.g. caps, footwear)."""

    id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class Region:
    """Chile administrative region."""

    id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class Commune:
    """Chile commune belonging to a region."""

    id: str
    region_id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class StreetSuggestion:
    """Street autocomplete suggestion for a commune."""

    id: str
    commune_id: str
    street: str
    active: bool = True


@dataclass(slots=True)
class CustomerAddress:
    """Saved storefront shipping address keyed by customer email."""

    id: str
    email: str
    recipient_name: str
    street: str
    region_id: str
    commune_id: str
    phone: str = ""
    label: str = ""
    is_default: bool = False
    created_at: str = ""
    active: bool = True


@dataclass(slots=True)
class AuditLog:
    """Append-only admin/store activity record for audit trails."""

    id: str
    created_at: str
    action: str
    resource_type: str
    summary: str
    actor_id: str = ""
    actor_email: str = ""
    resource_id: str = ""
    metadata: dict = field(default_factory=dict)
    ip_address: str = ""


@dataclass(slots=True)
class Order:
    """Persisted storefront purchase (payment may be simulated or via gateway)."""

    id: str
    reference: str
    created_at: str
    customer_name: str
    customer_email: str
    total: int
    status: str
    lines: list[dict] = field(default_factory=list)
    customer_phone: str = ""
    address_id: str = ""
    address_snapshot: dict = field(default_factory=dict)
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    payment_method: str = "simulated"
    payment_provider: str = ""
    external_order_id: str = ""
    redirect_url: str = ""
    provider_payload: dict = field(default_factory=dict)
    active: bool = True
