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
    id: int | None = None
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

    email: str
    full_name: str
    hashed_password: str
    id: int | None = None
    role: str = "admin"


@dataclass(slots=True)
class InventoryItem:
    """Stock row linked to a catalog product."""

    product_id: int
    sku: str
    warehouse: str
    quantity: int
    id: int | None = None
    reserved: int = 0
    average_cost: float = 0.0
    active: bool = True


@dataclass(slots=True)
class Payment:
    """Payment / order settlement record."""

    reference: str
    customer_name: str
    amount: int
    method: str
    status: str
    paid_at: str
    id: int | None = None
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

    full_name: str
    email: str
    role: str
    id: int | None = None
    phone: str = ""
    active: bool = True


@dataclass(slots=True)
class Role:
    """Admin role with dynamic permissions and a unique badge color."""

    key: str
    name: str
    description: str
    color: str
    permissions: list[str]
    id: int | None = None
    is_system: bool = False
    active: bool = True


@dataclass(slots=True)
class Setting:
    """Key/value configuration entry for the storefront/admin."""

    key: str
    label: str
    value: str
    id: int | None = None
    group: str = "general"
    active: bool = True


@dataclass(slots=True)
class Slide:
    """Home hero carousel slide managed from the admin."""

    sort_order: int
    kicker: str
    title: str
    text: str
    cta_label: str
    cta_to: str
    image: str
    id: int | None = None
    image_position: str = "center center"
    active: bool = True


@dataclass(slots=True)
class Category:
    """Shop category shown on the storefront and used by products."""

    slug: str
    name: str
    line: str
    image: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ContentPage:
    """Editable storefront information page (footer / help content)."""

    slug: str
    name: str
    kicker: str
    title: str
    id: int | None = None
    paragraphs: list[str] = field(default_factory=list)
    boutiques: list[dict] = field(default_factory=list)
    faqs: list[dict] = field(default_factory=list)
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class FaqItem:
    """Single FAQ question/answer shown on the storefront help page."""

    topic: str
    question: str
    answer: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductReview:
    """Storefront product rating and comment."""

    product_slug: str
    author: str
    rating: int
    title: str
    body: str
    reviewed_at: str
    id: int | None = None
    active: bool = True


@dataclass(slots=True)
class ProductGroup:
    """Product group taxonomy (e.g. Cabeza, Calzado)."""

    slug: str
    name: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductType:
    """Product type taxonomy (e.g. Gorra, Zapatillas)."""

    slug: str
    name: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class ProductLine:
    """Product line taxonomy (e.g. caps, footwear)."""

    slug: str
    name: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class Region:
    """Chile administrative region."""

    slug: str
    name: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class Commune:
    """Chile commune belonging to a region."""

    region_id: int
    slug: str
    name: str
    id: int | None = None
    sort_order: int = 0
    active: bool = True


@dataclass(slots=True)
class StreetSuggestion:
    """Street autocomplete suggestion for a commune."""

    commune_id: int
    street: str
    id: int | None = None
    active: bool = True


@dataclass(slots=True)
class CustomerAddress:
    """Saved storefront shipping address keyed by customer email."""

    email: str
    recipient_name: str
    street: str
    region_id: int
    commune_id: int
    id: int | None = None
    phone: str = ""
    label: str = ""
    is_default: bool = False
    created_at: str = ""
    active: bool = True


@dataclass(slots=True)
class AuditLog:
    """Append-only admin/store activity record for audit trails."""

    created_at: str
    action: str
    resource_type: str
    summary: str
    id: int | None = None
    actor_id: int = 0
    actor_email: str = ""
    resource_id: int = 0
    metadata: dict = field(default_factory=dict)
    ip_address: str = ""


@dataclass(slots=True)
class OrderStatus:
    """Catalog row for order lifecycle status."""

    code: str
    name: str
    id: int | None = None
    color_tip: str = "info"
    sort_order: int = 0
    is_terminal: bool = False
    is_open: bool = False
    allows_manual: bool = False
    active: bool = True


@dataclass(slots=True)
class Order:
    """Persisted storefront purchase (payment may be simulated or via gateway)."""

    reference: str
    created_at: str
    customer_name: str
    customer_email: str
    total: int
    status: str
    id: int | None = None
    lines: list[dict] = field(default_factory=list)
    customer_phone: str = ""
    address_id: int = 0
    address_snapshot: dict = field(default_factory=dict)
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    status_id: int | None = None
    status_code: str = ""
    status_name: str = ""
    status_color_tip: str = "info"
    payment_method: str = "simulated"
    payment_provider: str = ""
    external_order_id: str = ""
    redirect_url: str = ""
    provider_payload: dict = field(default_factory=dict)
    receipt_filename: str = ""
    active: bool = True

    @property
    def has_receipt(self) -> bool:
        return bool(self.receipt_filename)


@dataclass(slots=True)
class CheckoutSession:
    """Pending checkout before payment confirmation creates an Order."""

    reference: str
    created_at: str
    customer_name: str
    customer_email: str
    total: int
    status: str = "pending"
    id: int | None = None
    customer_phone: str = ""
    address_id: int = 0
    address_snapshot: dict = field(default_factory=dict)
    lines: list[dict] = field(default_factory=list)
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    payment_provider: str = ""
    external_order_id: str = ""
    redirect_url: str = ""
    provider_payload: dict = field(default_factory=dict)
    reservations: list[dict] = field(default_factory=list)
    order_id: int = 0
    active: bool = True
