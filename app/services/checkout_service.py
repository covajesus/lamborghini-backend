import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.config import Settings, get_settings
from app.domain.entities import AuditLog, CheckoutSession, Order
from app.domain.payment_gateways import get_payment_gateway
from app.domain.phone import assert_checkout_phone
from app.schemas.admin_resources import InventoryUpdate
from app.schemas.checkout import (
    CheckoutCompleteRequest,
    CheckoutCompleteResponse,
    CheckoutPaymentSession,
    CheckoutStatusResponse,
    CheckoutStockMove,
)
from app.services.email_service import EmailService
from app.services.inventory_service import InventoryService
from app.services.payment_gateway_flex import PaymentGatewayFlexClient, PaymentGatewayFlexError

logger = logging.getLogger(__name__)

_GATEWAY_PAID_STATUSES = {"completed", "paid", "approved", "success", "confirmed"}
_GATEWAY_REJECTED_STATUSES = {"rejected", "cancelled", "canceled", "failed", "expired", "void"}


def _stamp_inventory(lines: list[dict], stock_rows: list[dict]) -> list[dict]:
    """Copy inventory ids onto order lines so a later return restocks the same row."""
    by_product: dict[int, int] = {}
    for row in stock_rows:
        product_id = int(row.get("product_id") or 0)
        inventory_id = int(row.get("inventory_id") or 0)
        if product_id and inventory_id and product_id not in by_product:
            by_product[product_id] = inventory_id
    stamped: list[dict] = []
    for line in lines:
        copy = dict(line)
        inventory_id = by_product.get(int(copy.get("product_id") or 0))
        if inventory_id:
            copy["inventory_id"] = inventory_id
        stamped.append(copy)
    return stamped


def _setting_truthy(settings_repo: Any, key: str, default: bool = False) -> bool:
    if settings_repo is None:
        return default
    for row in settings_repo.list():
        if getattr(row, "key", None) == key:
            return str(getattr(row, "value", "")).strip().lower() in {"1", "true", "yes", "on"}
    return default


class CheckoutService:
    """
    Storefront checkout.

    With gateway on: persists a checkout_session and opens payment; Order is created only on paid.
    With gateway off: creates a simulated Order immediately and decrements stock.
    """

    def __init__(
        self,
        inventory: InventoryService,
        orders: Any,
        *,
        checkout_sessions: Any | None = None,
        order_statuses: Any | None = None,
        settings_repo: Any | None = None,
        audit_repo: Any | None = None,
        app_settings: Settings | None = None,
        gateway_client_factory=None,
        email_service: EmailService | None = None,
    ) -> None:
        self._inventory = inventory
        self._orders = orders
        self._sessions = checkout_sessions
        self._statuses = order_statuses
        self._settings_repo = settings_repo
        self._audit_repo = audit_repo
        self._app_settings = app_settings or get_settings()
        self._gateway_client_factory = gateway_client_factory
        self._email = email_service or EmailService(self._app_settings)

    def _status_by_code(self, code: str):
        if self._statuses is None:
            return None
        return self._statuses.get_by_code(code)

    def _apply_status(self, order: Order, code: str) -> Order:
        status = self._status_by_code(code)
        if status is None:
            order.status = code
            order.status_code = code
            return order
        order.status = status.code
        order.status_code = status.code
        order.status_name = status.name
        order.status_id = status.id
        return order

    def complete(self, payload: CheckoutCompleteRequest) -> CheckoutCompleteResponse:
        needed: dict[str, int] = defaultdict(int)
        for line in payload.lines:
            needed[int(line.product_id)] += int(line.qty)

        # Validate stock availability up front (reserve or decrement later).
        plan: list[tuple[int, int, Any]] = []
        for product_id, qty in needed.items():
            item = self._inventory.find_stock_row(product_id, required_qty=qty)
            plan.append((product_id, qty, item))

        reference = (payload.reference or "").strip() or f"LB-{uuid4().hex[:6].upper()}"
        lines = [
            {
                "product_id": int(line.product_id),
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

        if not gateway_enabled:
            return self._complete_simulated(
                payload=payload,
                reference=reference,
                lines=lines,
                plan=plan,
                subtotal=subtotal,
                shipping=shipping,
                tax=tax,
                total=total,
            )

        if self._sessions is None:
            raise RuntimeError("Checkout session repository is not configured")

        reservations: list[dict] = []
        for product_id, qty, item in plan:
            updated = self._inventory.reserve_stock(item.id, qty)
            reservations.append(
                {
                    "product_id": product_id,
                    "inventory_id": int(updated.id),
                    "sku": updated.sku,
                    "quantity": qty,
                }
            )

        session = CheckoutSession(
            reference=reference,
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name=payload.customer.name.strip(),
            customer_email=str(payload.customer.email).strip().lower(),
            customer_phone=payload.customer.phone.strip(),
            address_id=int(payload.address_id or 0),
            address_snapshot=dict(payload.address or {}),
            lines=lines,
            subtotal=subtotal,
            shipping=shipping,
            tax=tax,
            total=total,
            status="pending",
            payment_provider="checkout_flex",
            reservations=reservations,
        )
        session = self._sessions.create(session)

        payment_session: CheckoutPaymentSession | None = None
        gateway_error = ""
        try:
            payment_session = self._start_gateway_payment(session, sandbox=sandbox)
        except PaymentGatewayFlexError as exc:
            gateway_error = str(exc)
            self._release_reservations(reservations)
            self._sessions.update(
                session.id,
                status="rejected",
                provider_payload={"error": gateway_error},
                reservations=[],
            )
            raise ValueError(gateway_error) from exc

        self._record_audit_session(payload, session)
        return CheckoutCompleteResponse(
            reference=session.reference,
            status="pending",
            total=session.total,
            order_id=None,
            checkout_session_id=session.id,
            decremented=[],
            payment_session=payment_session,
            gateway_error=gateway_error,
        )

    def _complete_simulated(
        self,
        *,
        payload: CheckoutCompleteRequest,
        reference: str,
        lines: list[dict],
        plan: list[tuple[int, int, Any]],
        subtotal: int,
        shipping: int,
        tax: int,
        total: int,
    ) -> CheckoutCompleteResponse:
        moves: list[CheckoutStockMove] = []
        for product_id, qty, item in plan:
            updated = self._inventory.update_item(
                item.id,
                InventoryUpdate(outgoing_quantity=qty),
            )
            moves.append(
                CheckoutStockMove(
                    product_id=product_id,
                    inventory_id=int(updated.id),
                    sku=updated.sku,
                    quantity=qty,
                    remaining=updated.quantity,
                )
            )
        lines = _stamp_inventory(
            lines,
            [{"product_id": move.product_id, "inventory_id": move.inventory_id} for move in moves],
        )

        order = Order(
            id=None,
            reference=reference,
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name=payload.customer.name.strip(),
            customer_email=str(payload.customer.email).strip().lower(),
            customer_phone=payload.customer.phone.strip(),
            address_id=int(payload.address_id or 0),
            address_snapshot=dict(payload.address or {}),
            lines=lines,
            subtotal=subtotal,
            shipping=shipping,
            tax=tax,
            total=total,
            status="simulated",
            payment_method="simulated",
            payment_provider="",
        )
        order = self._apply_status(order, "simulated")
        order = self._orders.create(order)
        self._record_audit_order(payload, order, moves)
        try:
            self._email.send_order_received(order)
        except Exception:
            pass
        return CheckoutCompleteResponse(
            reference=order.reference,
            status=order.status_code or order.status,
            total=order.total,
            order_id=order.id,
            checkout_session_id=None,
            decremented=moves,
            payment_session=None,
            gateway_error="",
        )

    def _start_gateway_payment(
        self, session: CheckoutSession, *, sandbox: bool
    ) -> CheckoutPaymentSession:
        client: PaymentGatewayFlexClient = self._gateway_client(sandbox=sandbox)

        name_parts = session.customer_name.split(None, 1)
        first_name = name_parts[0] if name_parts else "Cliente"
        last_name = name_parts[1] if len(name_parts) > 1 else "-"
        phone = assert_checkout_phone(session.customer_phone)
        methods = [
            part.strip()
            for part in self._app_settings.payment_gateway_flex_methods.split(",")
            if part.strip()
        ] or ["tarjetas"]

        api_base = self._app_settings.public_api_base_url.rstrip("/")
        storefront = self._app_settings.storefront_base_url.rstrip("/")
        body = {
            "reference_id": session.reference,
            "user": {
                "email": session.customer_email,
                "first_name": first_name,
                "last_name": last_name,
                "phone": phone,
                "country": "CL",
            },
            "amount": {
                "currency": "CLP",
                "total": max(50, int(session.total)),
                "details": {
                    "subtotal": max(0, int(session.subtotal)),
                    "tax": max(0, int(session.tax)),
                },
            },
            "methods": methods,
            "items": [
                {
                    "name": str(line.get("name") or line.get("product_id") or "Producto")[:120],
                    "code": str(line.get("product_id") or "SKU")[:64],
                    "price": int(line.get("line_total") or 0),
                    "unit_price": int(line.get("unit_price") or 0),
                    "quantity": int(line.get("qty") or 1),
                }
                for line in session.lines
            ],
            "description": f"Compra {session.reference}",
            "customs": [
                {"key": "tarjetas_expiration_minutes", "value": "30"},
                {"key": "notify_payment_user", "value": "false"},
            ],
            "urls": {
                "return_url": f"{storefront}/checkout?payment=return&ref={session.reference}",
                "cancel_url": f"{storefront}/checkout?payment=cancel&ref={session.reference}",
            },
            "webhooks": {
                "webhook_confirm": f"{api_base}/checkout/webhooks/confirm",
                "webhook_reject": f"{api_base}/checkout/webhooks/reject",
            },
        }
        provider = client.create_order(body, idempotency_key=str(uuid4()))
        external_id = str(provider.get("order_id") or "")
        redirect_url = str(provider.get("redirect_url") or "")
        self._sessions.update(
            session.id,
            external_order_id=external_id,
            redirect_url=redirect_url,
            provider_payload=dict(provider),
            status="pending",
            payment_provider="checkout_flex",
        )
        return CheckoutPaymentSession(
            provider="checkout_flex",
            sandbox=sandbox,
            order_id=external_id,
            redirect_url=redirect_url,
            script_url=client.script_url,
        )

    def get_status(self, reference: str, *, reconcile: bool = False) -> CheckoutStatusResponse:
        if reconcile:
            self.reconcile_reference(reference)
        order = self._orders.get_by_reference(reference)
        if order:
            code = order.status_code or order.status
            return CheckoutStatusResponse(
                reference=order.reference,
                status=code,
                total=order.total,
                order_id=order.id,
                checkout_session_id=None,
                payment_pending=False,
            )
        if self._sessions is not None:
            session = self._sessions.get_by_reference(reference)
            if session:
                return CheckoutStatusResponse(
                    reference=session.reference,
                    status=session.status,
                    total=session.total,
                    order_id=(session.order_id or None) or None,
                    checkout_session_id=session.id,
                    payment_pending=session.status == "pending",
                )
        raise LookupError("Checkout not found")

    def mark_paid(self, *, reference_id: str, external_order_id: str, payload: dict) -> Order:
        existing = self._orders.get_by_reference(reference_id) or self._orders.get_by_external_id(
            external_order_id
        )
        if existing and (existing.status_code or existing.status) == "paid":
            return existing

        session = None
        if self._sessions is not None:
            session = self._sessions.get_by_reference(reference_id) or self._sessions.get_by_external_id(
                external_order_id
            )
        if session is None and existing is None:
            raise LookupError("Checkout session not found")

        if existing and session is None:
            updated = self._orders.update(
                existing.id,
                status="paid",
                status_id=(self._status_by_code("paid").id if self._status_by_code("paid") else None),
                external_order_id=external_order_id or existing.external_order_id,
                provider_payload={**(existing.provider_payload or {}), "confirm": payload},
            )
            try:
                self._email.send_payment_confirmed(updated)
            except Exception:
                pass
            return updated

        assert session is not None
        if session.status == "completed" and session.order_id:
            order = self._orders.get_by_id(session.order_id)
            if order:
                return order

        moves = self._commit_reservations(session.reservations)
        paid_lines = _stamp_inventory(
            list(session.lines or []),
            [
                {"product_id": row.get("product_id"), "inventory_id": row.get("inventory_id")}
                for row in (session.reservations or [])
            ],
        )
        order = Order(
            id=None,
            reference=session.reference,
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name=session.customer_name,
            customer_email=session.customer_email,
            customer_phone=session.customer_phone,
            address_id=session.address_id,
            address_snapshot=dict(session.address_snapshot or {}),
            lines=paid_lines,
            subtotal=session.subtotal,
            shipping=session.shipping,
            tax=session.tax,
            total=session.total,
            status="paid",
            payment_method="checkout_flex",
            payment_provider="checkout_flex",
            external_order_id=external_order_id or session.external_order_id,
            redirect_url=session.redirect_url,
            provider_payload={**(session.provider_payload or {}), "confirm": payload},
        )
        order = self._apply_status(order, "paid")
        order = self._orders.create(order)
        self._sessions.update(
            session.id,
            status="completed",
            order_id=order.id,
            external_order_id=order.external_order_id,
            provider_payload=order.provider_payload,
            reservations=[],
        )
        self._record_audit_order_from_session(session, order, moves)
        try:
            self._email.send_order_received(order)
            self._email.send_payment_confirmed(order)
        except Exception:
            pass
        return order

    def mark_rejected(self, *, reference_id: str, external_order_id: str, payload: dict) -> None:
        if self._sessions is not None:
            session = self._sessions.get_by_reference(reference_id) or self._sessions.get_by_external_id(
                external_order_id
            )
            if session:
                if session.status in {"completed", "rejected"}:
                    return
                self._release_reservations(session.reservations)
                self._sessions.update(
                    session.id,
                    status="rejected",
                    external_order_id=external_order_id or session.external_order_id,
                    provider_payload={**(session.provider_payload or {}), "reject": payload},
                    reservations=[],
                )
                return

        order = self._orders.get_by_reference(reference_id) or self._orders.get_by_external_id(
            external_order_id
        )
        if not order:
            raise LookupError("Checkout session not found")
        code = order.status_code or order.status
        if code in {"paid", "rejected"}:
            return
        status = self._status_by_code("rejected")
        self._orders.update(
            order.id,
            status="rejected",
            status_id=status.id if status else None,
            external_order_id=external_order_id or order.external_order_id,
            provider_payload={**(order.provider_payload or {}), "reject": payload},
        )
        try:
            refreshed = self._orders.get_by_id(order.id) or order
            self._email.send_payment_rejected(refreshed)
        except Exception:
            pass

    def reconcile_reference(self, reference: str) -> None:
        """Ask Klap for a pending checkout and apply paid or rejected when the webhook was missed."""
        needle = (reference or "").strip()
        if not needle or self._sessions is None:
            return
        existing = self._orders.get_by_reference(needle)
        if existing and (existing.status_code or existing.status) not in {"", "pending"}:
            return
        session = self._sessions.get_by_reference(needle)
        if session is None or session.status != "pending" or not session.external_order_id:
            return
        self._apply_gateway_status(session)

    def reconcile_pending_sessions(self) -> int:
        """
        Poll every pending gateway session.

        @return: Number of sessions moved to paid or rejected
        """
        if self._sessions is None:
            return 0
        updated = 0
        for session in self._sessions.list():
            if session.status != "pending" or not session.external_order_id:
                continue
            if self._apply_gateway_status(session):
                updated += 1
        return updated

    def _apply_gateway_status(self, session: CheckoutSession) -> bool:
        client = self._gateway_client(sandbox=self._gateway_sandbox())
        if not hasattr(client, "get_order"):
            return False
        try:
            payload = client.get_order(session.external_order_id)
        except Exception:
            logger.exception("gateway status lookup failed reference=%s", session.reference)
            return False
        status = str(payload.get("status") or payload.get("payment_status") or "").strip().lower()
        if status in _GATEWAY_PAID_STATUSES:
            self.mark_paid(
                reference_id=session.reference,
                external_order_id=session.external_order_id,
                payload=payload,
            )
            return True
        if status in _GATEWAY_REJECTED_STATUSES:
            self.mark_rejected(
                reference_id=session.reference,
                external_order_id=session.external_order_id,
                payload=payload,
            )
            return True
        return False

    def _gateway_sandbox(self) -> bool:
        gateway = get_payment_gateway("checkout_flex")
        if gateway is None:
            return True
        return _setting_truthy(self._settings_repo, gateway.sandbox_setting_key, default=True)

    def _gateway_client(self, *, sandbox: bool) -> Any:
        factory = self._gateway_client_factory or (
            lambda settings, sandbox_flag: PaymentGatewayFlexClient(settings, sandbox=sandbox_flag)
        )
        return factory(self._app_settings, sandbox)

    def _commit_reservations(self, reservations: list[dict]) -> list[CheckoutStockMove]:
        moves: list[CheckoutStockMove] = []
        for row in reservations or []:
            inventory_id = row.get("inventory_id")
            qty = int(row.get("quantity") or 0)
            if not inventory_id or qty <= 0:
                continue
            updated = self._inventory.commit_reservation(inventory_id, qty)
            moves.append(
                CheckoutStockMove(
                    product_id=int(row.get('product_id') or 0),
                    inventory_id=int(updated.id),
                    sku=updated.sku,
                    quantity=qty,
                    remaining=updated.quantity,
                )
            )
        return moves

    def _release_reservations(self, reservations: list[dict]) -> None:
        for row in reservations or []:
            inventory_id = row.get("inventory_id")
            qty = int(row.get("quantity") or 0)
            if not inventory_id or qty <= 0:
                continue
            try:
                self._inventory.release_reservation(inventory_id, qty)
            except Exception:
                pass

    def _record_audit_session(self, payload: CheckoutCompleteRequest, session: CheckoutSession) -> None:
        if self._audit_repo is None:
            return
        self._audit_repo.create(
            AuditLog(
                id=None,
                created_at=datetime.now(timezone.utc).isoformat(),
                action="create",
                resource_type="checkout_sessions",
                summary=f"Started checkout {session.reference} (pending payment)",
                actor_email=session.customer_email,
                resource_id=int(session.id or 0),
                metadata={"reference": session.reference, "total": session.total},
            )
        )

    def _record_audit_order(
        self,
        payload: CheckoutCompleteRequest,
        order: Order,
        moves: list[CheckoutStockMove],
    ) -> None:
        if self._audit_repo is None:
            return
        self._audit_repo.create(
            AuditLog(
                id=None,
                created_at=datetime.now(timezone.utc).isoformat(),
                action="create",
                resource_type="orders",
                summary=f"Created order {order.reference} ({order.status_code or order.status})",
                actor_email=order.customer_email,
                resource_id=int(order.id or 0),
                metadata={"reference": order.reference, "total": order.total},
            )
        )
        for move in moves:
            self._audit_repo.create(
                AuditLog(
                    id=None,
                    created_at=datetime.now(timezone.utc).isoformat(),
                    action="stock_out",
                    resource_type="inventory",
                    summary=f"Checkout {order.reference}: -{move.quantity} of {move.sku}",
                    actor_email=str(payload.customer.email).strip().lower(),
                    resource_id=int(move.inventory_id or 0),
                    metadata={
                        "reference": order.reference,
                        "product_id": move.product_id,
                        "quantity": move.quantity,
                        "source": "checkout",
                    },
                )
            )

    def _record_audit_order_from_session(
        self,
        session: CheckoutSession,
        order: Order,
        moves: list[CheckoutStockMove],
    ) -> None:
        if self._audit_repo is None:
            return
        self._audit_repo.create(
            AuditLog(
                id=None,
                created_at=datetime.now(timezone.utc).isoformat(),
                action="create",
                resource_type="orders",
                summary=f"Created order {order.reference} from paid checkout session",
                actor_email=order.customer_email,
                resource_id=int(order.id or 0),
                metadata={
                    "reference": order.reference,
                    "total": order.total,
                    "checkout_session_id": session.id,
                },
            )
        )
        for move in moves:
            self._audit_repo.create(
                AuditLog(
                    id=None,
                    created_at=datetime.now(timezone.utc).isoformat(),
                    action="stock_out",
                    resource_type="inventory",
                    summary=f"Checkout {order.reference}: -{move.quantity} of {move.sku}",
                    actor_email=order.customer_email,
                    resource_id=int(move.inventory_id or 0),
                    metadata={
                        "reference": order.reference,
                        "product_id": move.product_id,
                        "quantity": move.quantity,
                        "source": "checkout",
                    },
                )
            )
