from pydantic import BaseModel, Field


class OrderStatusUpdate(BaseModel):
    """Admin request to move an order to a fulfillment status."""

    status_code: str = Field(min_length=1, max_length=40)


class OrderStatusRead(BaseModel):
    """Catalog status for admin selects / labels."""

    id: int
    code: str
    name: str
    color_tip: str = "info"
    sort_order: int = 0
    is_terminal: bool = False
    is_open: bool = False
    allows_manual: bool = False
    active: bool = True


class StorefrontOrderLineRead(BaseModel):
    """One line shown to the customer on their orders page."""

    name: str = ""
    qty: int = 0
    unit_price: int = 0
    line_total: int = 0


class StorefrontOrderRead(BaseModel):
    """Customer-facing order. Omits gateway secrets."""

    reference: str
    created_at: str
    customer_name: str = ""
    customer_phone: str = ""
    address_line: str = ""
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    total: int
    status: str
    status_name: str = ""
    status_color_tip: str = "info"
    has_receipt: bool = False
    lines: list[StorefrontOrderLineRead] = Field(default_factory=list)


class OrderRead(BaseModel):
    """Admin / API order representation."""

    id: int
    reference: str
    created_at: str
    customer_name: str
    customer_email: str
    customer_phone: str = ""
    address_id: int = 0
    address_snapshot: dict = Field(default_factory=dict)
    lines: list[dict] = Field(default_factory=list)
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    total: int = 0
    status: str
    status_id: int | None = None
    status_code: str = ""
    status_name: str = ""
    status_color_tip: str = "info"
    payment_method: str = "simulated"
    payment_provider: str = ""
    external_order_id: str = ""
    redirect_url: str = ""
    provider_payload: dict = Field(default_factory=dict)
    has_receipt: bool = False
    active: bool = True
