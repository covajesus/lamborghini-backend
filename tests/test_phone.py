import pytest
from pydantic import ValidationError

from app.domain.phone import assert_checkout_phone, phone_digits
from app.schemas.checkout import CheckoutCustomerIn


def test_phone_digits_strips_formatting() -> None:
    assert phone_digits("+56 9 7635 7193") == "56976357193"
    assert phone_digits("abc") == ""


def test_assert_checkout_phone_enforces_klap_range() -> None:
    assert assert_checkout_phone("912345678") == "912345678"
    with pytest.raises(ValueError, match="6 y 15"):
        assert_checkout_phone("12345")
    with pytest.raises(ValueError, match="6 y 15"):
        assert_checkout_phone("")


def test_checkout_customer_rejects_short_phone() -> None:
    with pytest.raises(ValidationError):
        CheckoutCustomerIn(name="Ana", email="ana@example.com", phone="12345")
    customer = CheckoutCustomerIn(name="Ana", email="ana@example.com", phone="+56 9 1111 1111")
    assert customer.phone == "+56 9 1111 1111"
