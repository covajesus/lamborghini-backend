from app.domain.payment_gateways import PAYMENT_GATEWAYS, get_payment_gateway


def test_checkout_flex_gateway_is_registered():
    gateway = get_payment_gateway("checkout_flex")
    assert gateway is not None
    assert gateway.enabled_setting_key.endswith("_enabled")
    assert gateway.sandbox_setting_key.endswith("_sandbox")
    assert gateway.display_name == "Klap"


def test_payment_gateways_catalog_is_non_empty():
    assert len(PAYMENT_GATEWAYS) >= 1
