from pydantic import BaseModel, Field


class OrderRead(BaseModel):
    """Admin / API order representation."""

    id: str
    reference: str
    created_at: str
    customer_name: str
    customer_email: str
    customer_phone: str = ""
    address_id: str = ""
    address_snapshot: dict = Field(default_factory=dict)
    lines: list[dict] = Field(default_factory=list)
    subtotal: int = 0
    shipping: int = 0
    tax: int = 0
    total: int = 0
    status: str
    payment_method: str = "simulated"
    payment_provider: str = ""
    external_order_id: str = ""
    redirect_url: str = ""
    provider_payload: dict = Field(default_factory=dict)
    active: bool = True
