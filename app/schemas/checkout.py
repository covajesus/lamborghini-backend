from pydantic import BaseModel, EmailStr, Field


class CheckoutLineIn(BaseModel):
    """One cart line submitted at checkout."""

    product_id: str = Field(min_length=1)
    qty: int = Field(ge=1)
    variant_id: str = ""
    unit_price: int = Field(default=0, ge=0)
    name: str = ""


class CheckoutCustomerIn(BaseModel):
    """Buyer contact captured at checkout."""

    name: str = Field(min_length=1, max_length=160)
    email: EmailStr
    phone: str = Field(default="", max_length=60)


class CheckoutCompleteRequest(BaseModel):
    """Storefront checkout payload used to create an order and decrement stock."""

    customer: CheckoutCustomerIn
    lines: list[CheckoutLineIn] = Field(min_length=1)
    address_id: str = ""
    address: dict = Field(default_factory=dict)
    reference: str = ""
    shipping: int = Field(default=0, ge=0)
    tax: int = Field(default=0, ge=0)


class CheckoutStockMove(BaseModel):
    """Inventory row touched by a completed checkout."""

    product_id: str
    inventory_id: str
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
    """Result of a successful storefront checkout."""

    reference: str
    order_id: str
    status: str
    total: int
    decremented: list[CheckoutStockMove]
    payment_session: CheckoutPaymentSession | None = None
    gateway_error: str = ""
