from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.config import Settings, get_settings
from app.domain.entities import AuditLog, Order
from app.domain.payment_gateways import get_payment_gateway
from app.schemas.admin_resources import InventoryUpdate
from app.schemas.checkout import (
    CheckoutCompleteRequest,
    CheckoutCompleteResponse,
    CheckoutPaymentSession,
    CheckoutStockMove,
)
from app.services.email_service import EmailService
from app.services.inventory_service import InventoryService
from app.services.payment_gateway_flex import PaymentGatewayFlexClient, PaymentGatewayFlexError


def _setting_truthy(settings_repo: Any, key: str, default: bool = False) -> bool:
    if settings_repo is None:
        return default
    for row in settings_repo.list():
        if getattr(row, "key", None) == key:
            return str(getattr(row, "value", "")).strip().lower() in {"1", "true", "yes", "on"}
    return default


class CheckoutService:
    """Storefront checkout: persist order, decrement stock, optionally open gateway sandbox/live."""

    def __init__(
        self,
        inventory: InventoryService,
        orders: Any,
        *,
        settings_repo: Any | None = None,
        audit_repo: Any | None = None,
        app_settings: Settings | None = None,
        gateway_client_factory=None,
        email_service: EmailService | None = None,
    ) -> None:
        self._inventory = inventory
        self._orders = orders
        self._settings_repo = settings_repo
        self._audit_repo = audit_repo
        self._app_settings = app_settings or get_settings()
        self._gateway_client_factory = gateway_client_factory
        self._email = email_service or EmailService(self._app_settings)

    def complete(self, payload: CheckoutCompleteRequest) -> CheckoutCompleteResponse:
        needed: dict[str, int] = defaultdict(int)
        for line in payload.lines:
            needed[line.product_id] += int(line.qty)

        plan: list[tuple[str, int, Any]] = []
        for product_id, qty in needed.items():
            item = self._inventory.find_stock_row(product_id, required_qty=qty)
            plan.append((product_id, qty, item))

        moves: list[CheckoutStockMove] = []
        for product_id, qty, item in plan:
            updated = self._inventory.update_item(
                item.id,
                InventoryUpdate(outgoing_quantity=qty),
            )
            moves.append(
                CheckoutStockMove(
                    product_id=product_id,
                    inventory_id=updated.id,
                    sku=updated.sku,
                    quantity=qty,
                    remaining=updated.quantity,
                )
            )

        reference = (payload.reference or "").strip() or f"LB-{uuid4().hex[:6].upper()}"
        lines = [
            {
                "product_id": line.product_id,
                "variant_id": line.variant_id,
                "qty": line.qty,
                "unit_price": line.unit_price,
                "name": line.name,
                "line_total": int(line.unit_price) * int(line.qty),
            }
            for line in payload.lines
        ]
        subtotal = sum(int(line["line_total"]) for line in lines)
        shipping = int(payload.shipping or 0)
        tax = int(payload.tax or 0)
        total = subtotal + shipping + tax

        gateway = get_payment_gateway("checkout_flex")
        gateway_enabled = bool(
            gateway
            and _setting_truthy(self._settings_repo, gateway.enabled_setting_key, default=True)
        )
        sandbox = bool(
            gateway
            and _setting_truthy(self._settings_repo, gateway.sandbox_setting_key, default=True)
        )

        order = Order(
            id=str(uuid4()),
            reference=reference,
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name=payload.customer.name.strip(),
            customer_email=str(payload.customer.email).strip().lower(),
            customer_phone=payload.customer.phone.strip(),
            address_id=payload.address_id or "",
            address_snapshot=dict(payload.address or {}),
            lines=lines,
            subtotal=subtotal,
            shipping=shipping,
            tax=tax,
            total=total,
            status="simulated" if not gateway_enabled else "pending",
            payment_method="simulated" if not gateway_enabled else "checkout_flex",
            payment_provider="checkout_flex" if gateway_enabled else "",
        )
        order = self._orders.create(order)

        payment_session: CheckoutPaymentSession | None = None
        gateway_error = ""
        if gateway_enabled:
            try:
                payment_session = self._start_gateway_payment(order, sandbox=sandbox)
            except PaymentGatewayFlexError as exc:
                gateway_error = str(exc)
                self._orders.update(
                    order.id,
                    status="pending",
                    provider_payload={"error": gateway_error},
                )

        self._record_audit(payload, order, moves)
        refreshed = self._orders.get_by_id(order.id) or order
        try:
            self._email.send_order_received(refreshed)
        except Exception:
            pass
        return CheckoutCompleteResponse(
            reference=refreshed.reference,
            order_id=refreshed.id,
            status=refreshed.status,
            total=refreshed.total,
            decremented=moves,
            payment_session=payment_session,
            gateway_error=gateway_error,
        )

    def _start_gateway_payment(self, order: Order, *, sandbox: bool) -> CheckoutPaymentSession:
        factory = self._gateway_client_factory or (
            lambda s, sandbox_flag: PaymentGatewayFlexClient(s, sandbox=sandbox_flag)
        )
        client: PaymentGatewayFlexClient = factory(self._app_settings, sandbox)

        name_parts = order.customer_name.split(None, 1)
        first_name = name_parts[0] if name_parts else "Cliente"
        last_name = name_parts[1] if len(name_parts) > 1 else "-"
        phone = "".join(ch for ch in order.customer_phone if ch.isdigit()) or "56900000000"
        methods = [
            part.strip()
            for part in self._app_settings.payment_gateway_flex_methods.split(",")
            if part.strip()
        ] or ["tarjetas"]

        api_base = self._app_settings.public_api_base_url.rstrip("/")
        storefront = self._app_settings.storefront_base_url.rstrip("/")
        body = {
            "reference_id": order.reference,
            "user": {
                "email": order.customer_email,
                "first_name": first_name,
                "last_name": last_name,
                "phone": phone,
                "country": "CL",
            },
            "amount": {
                "currency": "CLP",
                "total": max(50, int(order.total)),
                "details": {
                    "subtotal": max(0, int(order.subtotal)),
                    "tax": max(0, int(order.tax)),
                },
            },
            "methods": methods,
            "items": [
                {
                    "name": (line.get("name") or line.get("product_id") or "Producto")[:120],
                    "code": str(line.get("product_id") or "SKU")[:64],
                    "price": int(line.get("line_total") or 0),
                    "unit_price": int(line.get("unit_price") or 0),
                    "quantity": int(line.get("qty") or 1),
                }
                for line in order.lines
            ],
            "description": f"Compra {order.reference}",
            "customs": [
                {"key": "tarjetas_expiration_minutes", "value": "30"},
                {"key": "notify_payment_user", "value": "false"},
            ],
            "urls": {
                "return_url": f"{storefront}/checkout?payment=return&ref={order.reference}",
                "cancel_url": f"{storefront}/checkout?payment=cancel&ref={order.reference}",
            },
            "webhooks": {
                "webhook_confirm": f"{api_base}/checkout/webhooks/confirm",
                "webhook_reject": f"{api_base}/checkout/webhooks/reject",
            },
        }
        provider = client.create_order(body, idempotency_key=str(uuid4()))
        external_id = str(provider.get("order_id") or "")
        redirect_url = str(provider.get("redirect_url") or "")
        self._orders.update(
            order.id,
            external_order_id=external_id,
            redirect_url=redirect_url,
            provider_payload=dict(provider),
            status="pending",
            payment_provider="checkout_flex",
            payment_method="checkout_flex",
        )
        return CheckoutPaymentSession(
            provider="checkout_flex",
            sandbox=sandbox,
            order_id=external_id,
            redirect_url=redirect_url,
            script_url=client.script_url,
        )

    def mark_paid(self, *, reference_id: str, external_order_id: str, payload: dict) -> Order:
        order = self._orders.get_by_reference(reference_id) or self._orders.get_by_external_id(
            external_order_id
        )
        if not order:
            raise LookupError("Order not found")
        if order.status == "paid":
            return order
        updated = self._orders.update(
            order.id,
            status="paid",
            external_order_id=external_order_id or order.external_order_id,
            provider_payload={**(order.provider_payload or {}), "confirm": payload},
        )
        try:
            self._email.send_payment_confirmed(updated)
        except Exception:
            pass
        return updated

    def mark_rejected(self, *, reference_id: str, external_order_id: str, payload: dict) -> Order:
        order = self._orders.get_by_reference(reference_id) or self._orders.get_by_external_id(
            external_order_id
        )
        if not order:
            raise LookupError("Order not found")
        if order.status in {"paid", "rejected"}:
            return order
        updated = self._orders.update(
            order.id,
            status="rejected",
            external_order_id=external_order_id or order.external_order_id,
            provider_payload={**(order.provider_payload or {}), "reject": payload},
        )
        try:
            self._email.send_payment_rejected(updated)
        except Exception:
            pass
        return updated

    def _record_audit(
        self,
        payload: CheckoutCompleteRequest,
        order: Order,
        moves: list[CheckoutStockMove],
    ) -> None:
        if self._audit_repo is None:
            return
        self._audit_repo.create(
            AuditLog(
                id=str(uuid4()),
                created_at=datetime.now(timezone.utc).isoformat(),
                action="create",
                resource_type="orders",
                summary=f"Created order {order.reference} ({order.status})",
                actor_email=order.customer_email,
                resource_id=order.id,
                metadata={"reference": order.reference, "total": order.total},
            )
        )
        for move in moves:
            self._audit_repo.create(
                AuditLog(
                    id=str(uuid4()),
                    created_at=datetime.now(timezone.utc).isoformat(),
                    action="stock_out",
                    resource_type="inventory",
                    summary=f"Checkout {order.reference}: -{move.quantity} of {move.sku}",
                    actor_email=str(payload.customer.email).strip().lower(),
                    resource_id=move.inventory_id,
                    metadata={
                        "reference": order.reference,
                        "product_id": move.product_id,
                        "quantity": move.quantity,
                        "source": "checkout",
                    },
                )
            )
