from pydantic import BaseModel, Field


class OrderStatusRead(BaseModel):
    """Catalog status for admin selects / labels."""

    id: int
    code: str
    name: str
    color_tip: str = "info"
    sort_order: int = 0
    is_terminal: bool = False
    active: bool = True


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
    active: bool = True
