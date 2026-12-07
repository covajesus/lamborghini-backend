"""Admin order status changes and returns that restock inventory."""

from __future__ import annotations

import logging
from collections.abc import Callable

from app.domain.entities import Order
from app.services.email_service import EmailService
from app.services.inventory_service import InventoryService

logger = logging.getLogger(__name__)


class OrderFulfillmentService:
    """Move a paid order through fulfillment and restore stock on return."""

    def __init__(
        self,
        orders,
        statuses,
        inventory: InventoryService,
        email: EmailService | None = None,
        refund_gateway: Callable[[str], dict] | None = None,
    ) -> None:
        self._orders = orders
        self._statuses = statuses
        self._inventory = inventory
        self._email = email or EmailService()
        self._refund_gateway = refund_gateway

    def change_status(self, order_id: int, status_code: str) -> Order:
        """
        @param order_id: Order primary key
        @param status_code: Target English status code
        @return: Updated order
        """
        order = self._orders.get_by_id(int(order_id))
        if not order:
            raise LookupError("Order not found")
        code = (status_code or "").strip().lower()
        status = self._statuses.get_by_code(code) if self._statuses is not None else None
        if status is None or not status.active or not status.allows_manual:
            raise ValueError("Este estado no se puede asignar manualmente")
        current = (order.status_code or order.status or "").strip().lower()
        current_status = self._statuses.get_by_code(current) if self._statuses is not None else None
        if current_status is None or current_status.is_terminal or not current_status.is_open:
            raise ValueError("Este pedido no admite cambio de estado")
        if current == code:
            return order

        payload = dict(order.provider_payload or {})
        refunded_now = False
        if code == "returned":
            refunded_now = self._refund_gateway_payment(order, payload)
            if not payload.get("inventory_restored"):
                self._restock(order)
                payload["inventory_restored"] = True

        updated = self._orders.update(
            order.id,
            status=status.code,
            status_id=status.id,
            provider_payload=payload,
        )
        try:
            if code == "returned":
                self._email.send_refund_issued(updated, via_gateway=refunded_now or bool(payload.get("klap_refunded")))
            else:
                self._email.send_status_changed(updated)
        except Exception:
            logger.exception("status email failed order=%s", order.reference)
        return updated

    def return_order(self, order_id: int) -> Order:
        """
        Mark the order returned and increase inventory once.

        @param order_id: Order primary key
        @return: Updated order
        """
        return self.change_status(order_id, "returned")

    def _refund_gateway_payment(self, order: Order, payload: dict) -> bool:
        """
        Ask Klap to return the full charge. Simulated orders skip the gateway.

        @param order: Order being returned
        @param payload: Provider payload mutated with the refund result
        @return: True when this call refunded the Klap charge
        """
        method = (order.payment_method or order.payment_provider or "").strip().lower()
        if method not in {"checkout_flex", "klap"}:
            return False
        if payload.get("klap_refunded"):
            return False
        external_id = (order.external_order_id or "").strip()
        if not external_id:
            raise ValueError("Este pedido no tiene el identificador de Klap para reembolsar")
        if self._refund_gateway is None:
            raise ValueError("No hay conexión con Klap para reembolsar")
        try:
            result = self._refund_gateway(external_id)
        except Exception as exc:
            raise ValueError("Klap no pudo reembolsar el pago. El pedido sigue sin devolución.") from exc
        payload["klap_refunded"] = True
        if isinstance(result, dict):
            payload["klap_refund"] = {
                key: result.get(key)
                for key in ("status", "type", "amount", "mc_code", "refundable_amount")
                if key in result
            }
        return True

    def _restock(self, order: Order) -> None:
        for line in order.lines or []:
            qty = int(line.get("qty") or line.get("quantity") or 0)
            product_id = int(line.get("product_id") or 0)
            if qty <= 0 or product_id <= 0:
                continue
            raw_inventory = line.get("inventory_id")
            inventory_id = int(raw_inventory) if raw_inventory else None
            self._inventory.restock_product(product_id, qty, inventory_id=inventory_id)
