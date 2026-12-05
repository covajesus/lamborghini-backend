"""Catalog of installable payment gateways (provider-agnostic)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PaymentGatewayDefinition:
    """Installable payment gateway metadata."""

    code: str
    display_name: str
    description: str
    enabled_setting_key: str
    sandbox_setting_key: str
    installable: bool = True


# Provider brand labels are UI-facing; codes stay generic for multi-gateway support.
PAYMENT_GATEWAYS: tuple[PaymentGatewayDefinition, ...] = (
    PaymentGatewayDefinition(
        code="checkout_flex",
        display_name="Klap",
        description="Checkout Flex: tarjetas y medios habilitados por el comercio.",
        enabled_setting_key="payment_gateway_checkout_flex_enabled",
        sandbox_setting_key="payment_gateway_checkout_flex_sandbox",
    ),
)


def get_payment_gateway(code: str) -> PaymentGatewayDefinition | None:
    """
    @param code: Gateway code
    @return: Gateway definition or None
    """
    return next((item for item in PAYMENT_GATEWAYS if item.code == code), None)
