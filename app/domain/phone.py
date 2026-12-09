"""Checkout phone rules shared with the payment gateway (Klap: 6–15 digits)."""

from __future__ import annotations

PHONE_MIN_DIGITS = 6
PHONE_MAX_DIGITS = 15


def phone_digits(value: str | None) -> str:
    """
    Keep only decimal digits from a phone string.

    @param value: Raw phone input
    @return: Digits only
    """
    return "".join(ch for ch in str(value or "") if ch.isdigit())


def assert_checkout_phone(value: str | None) -> str:
    """
    Validate a checkout phone for Klap (6–15 digits).

    @param value: Raw phone input
    @return: Digits-only phone ready for the gateway
    @raises ValueError: When the digit count is out of range
    """
    digits = phone_digits(value)
    length = len(digits)
    if length < PHONE_MIN_DIGITS or length > PHONE_MAX_DIGITS:
        raise ValueError(
            f"El teléfono debe tener entre {PHONE_MIN_DIGITS} y {PHONE_MAX_DIGITS} dígitos"
        )
    return digits
