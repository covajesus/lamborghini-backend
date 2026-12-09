from pydantic import BaseModel, EmailStr, Field, field_validator

from app.domain.phone import assert_checkout_phone


def _coerce_int_id(value) -> int:
    if value is None or value == "":
        return 0
    return int(value)


class CheckoutLineIn(BaseModel):
    """One cart line submitted at checkout."""

    product_id: int = Field(gt=0)
    qty: int = Field(ge=1)
    variant_id: str = ""
    unit_price: int = Field(default=0, ge=0)
    name: str = ""

    @field_validator("product_id", mode="before")
    @classmethod
    def coerce_product_id(cls, value):
        return _coerce_int_id(value)


class CheckoutCustomerIn(BaseModel):
    """Buyer contact captured at checkout."""

    name: str = Field(min_length=1, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=1, max_length=60)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = str(value or "").strip()
        assert_checkout_phone(cleaned)
        return cleaned


class CheckoutCompleteRequest(BaseModel):
    """Storefront checkout payload. Creates an order only when payment is final."""

    customer: CheckoutCustomerIn
    lines: list[CheckoutLineIn] = Field(min_length=1)
    address_id: int = 0
    address: dict = Field(default_factory=dict)
    reference: str = ""
    shipping: int = Field(default=0, ge=0)
    tax: int = Field(default=0, ge=0)

    @field_validator("address_id", mode="before")
    @classmethod
    def coerce_address_id(cls, value):
        return _coerce_int_id(value)


class CheckoutStockMove(BaseModel):
    """Inventory row touched by a completed (paid) checkout."""

    product_id: int
    inventory_id: int
    sku: str
    quantity: int
    remaining: int


class CheckoutPaymentSession(BaseModel):
    """Data needed by the storefront to open Checkout Flex."""

    provider: str
    sandbox: bool
    order_id: str
    redirect_url: str = ""
    script_url: str


class CheckoutCompleteResponse(BaseModel):
    """Result of storefront checkout. order_id is set only when payment is final."""

    reference: str
    status: str
    total: int
    order_id: int | None = None
    checkout_session_id: int | None = None
    decremented: list[CheckoutStockMove] = Field(default_factory=list)
    payment_session: CheckoutPaymentSession | None = None
    gateway_error: str = ""


class CheckoutStatusResponse(BaseModel):
    """Pollable checkout/order status for return URL handling."""

    reference: str
    status: str
    total: int = 0
    order_id: int | None = None
    checkout_session_id: int | None = None
    payment_pending: bool = False
