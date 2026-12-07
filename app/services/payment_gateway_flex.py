"""Checkout Flex (provider) HTTP client — sandbox/live from config + admin switches."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import Settings


class PaymentGatewayFlexError(RuntimeError):
    """Raised when the payment gateway rejects or fails an order create call."""


class PaymentGatewayFlexClient:
    """Creates Checkout Flex orders and validates webhook signatures."""

    def __init__(self, settings: Settings, *, sandbox: bool = True) -> None:
        self._settings = settings
        self._sandbox = sandbox

    @property
    def orders_url(self) -> str:
        if self._sandbox:
            return self._settings.payment_gateway_flex_orders_url_sandbox
        return self._settings.payment_gateway_flex_orders_url_live

    @property
    def script_url(self) -> str:
        if self._sandbox:
            return self._settings.payment_gateway_flex_script_url_sandbox
        return self._settings.payment_gateway_flex_script_url_live

    @property
    def api_key(self) -> str:
        return self._settings.payment_gateway_flex_api_key

    def create_order(self, payload: dict[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        """
        POST /payment-gateway/v1/orders

        @param payload: Provider order body
        @param idempotency_key: Unique key per attempt
        @return: Provider JSON (expects order_id, redirect_url, status)
        """
        headers = {
            "Content-Type": "application/json",
            "Apikey": self.api_key,
            "Idempotency-Key": idempotency_key or str(uuid4()),
        }
        with httpx.Client(timeout=30.0) as client:
            response = client.post(self.orders_url, json=payload, headers=headers)
        if response.status_code not in (200, 201):
            raise PaymentGatewayFlexError(
                f"Gateway order failed ({response.status_code}): {response.text[:500]}"
            )
        data = response.json()
        if not data.get("order_id"):
            raise PaymentGatewayFlexError("Gateway response missing order_id")
        return data

    def get_order(self, order_id: str) -> dict[str, Any]:
        """
        GET the provider order so a missed webhook can still confirm payment.

        @param order_id: Provider order id stored on the checkout session
        @return: Provider JSON (expects a status field)
        """
        external_id = (order_id or "").strip()
        if not external_id:
            raise PaymentGatewayFlexError("Gateway order id is empty")
        url = f"{self.orders_url.rstrip('/')}/{external_id}"
        headers = {"Accept": "application/json", "Apikey": self.api_key}
        with httpx.Client(timeout=20.0) as client:
            response = client.get(url, headers=headers)
        if response.status_code not in (200, 201):
            raise PaymentGatewayFlexError(
                f"Gateway status failed ({response.status_code}): {response.text[:500]}"
            )
        data = response.json()
        if not isinstance(data, dict):
            raise PaymentGatewayFlexError("Gateway status response is not an object")
        return data

    def refund_order(self, order_id: str, *, amount: int | None = None) -> dict[str, Any]:
        """
        POST /payment-gateway/v1/orders/{id}/refund.

        No amount means a full refund. A smaller amount is a partial refund.

        @param order_id: Provider order id
        @param amount: CLP amount, or None for the full charge
        @return: Provider refund JSON
        """
        external_id = (order_id or "").strip()
        if not external_id:
            raise PaymentGatewayFlexError("Gateway order id is empty")
        url = f"{self.orders_url.rstrip('/')}/{external_id}/refund"
        body: dict[str, Any] = {} if amount is None else {"amount": int(amount)}
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Apikey": self.api_key,
        }
        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=body, headers=headers)
        if response.status_code not in (200, 201):
            raise PaymentGatewayFlexError(
                f"Gateway refund failed ({response.status_code}): {response.text[:500]}"
            )
        data = response.json()
        if not isinstance(data, dict):
            raise PaymentGatewayFlexError("Gateway refund response is not an object")
        return data

    def expected_webhook_apikey(self, reference_id: str, order_id: str) -> str:
        """
        SHA-256(reference_id + order_id + private_api_key) per integration guide.
        """
        raw = f"{reference_id}{order_id}{self.api_key}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def validate_webhook_apikey(self, header_value: str, reference_id: str, order_id: str) -> bool:
        expected = self.expected_webhook_apikey(reference_id, order_id)
        return (header_value or "").strip().lower() == expected.lower()
