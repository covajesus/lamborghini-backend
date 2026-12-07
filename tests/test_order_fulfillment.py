import importlib.util
from datetime import datetime, timezone
from pathlib import Path

_checkout = importlib.util.spec_from_file_location(
    "order_checkout_helpers",
    Path(__file__).with_name("test_orders_checkout.py"),
)
_checkout_module = importlib.util.module_from_spec(_checkout)
_checkout.loader.exec_module(_checkout_module)
auth_headers = _checkout_module.auth_headers
build_client = _checkout_module.build_client

from app.api.deps import get_inventory_repo, get_order_repo, get_order_status_repo
from app.domain.entities import Order
from app.services.email_templates import render_payment_confirmed, render_refund_issued
from app.services.inventory_service import InventoryService
from app.services.order_fulfillment_service import OrderFulfillmentService
from app.services.payment_gateway_flex import PaymentGatewayFlexError


def _place_simulated(client):
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "+56911111111"},
            "address_id": 1,
            "address": {
                "street": "Los Leones 100",
                "commune_name": "Providencia",
                "region_name": "Región Metropolitana",
            },
            "lines": [{"product_id": 1, "qty": 2, "unit_price": 99000, "name": "Gorra"}],
        },
    )
    assert response.status_code == 200
    return response.json()


def test_payment_confirmed_template_includes_logo_and_copy() -> None:
    _subject, text, html = render_payment_confirmed(
        customer_name="Ana",
        reference="LB-1",
        total=99000,
        lines=[{"name": "Gorra", "qty": 1, "unit_price": 99000, "line_total": 99000}],
        storefront_url="https://lamborghinichile.cl",
    )
    assert "Tu pago ha sido confirmado" in text
    assert "logo-lamborghini.svg" in html
    assert "Gorra" in html


def test_status_change_emails_and_return_restocks() -> None:
    client = build_client(gateway_on=False)
    placed = _place_simulated(client)
    order_id = placed["order_id"]
    headers = auth_headers(client)
    stock_rows = [item for item in get_inventory_repo().list() if int(item.product_id) == 1]
    assert stock_rows
    before = stock_rows[0]
    qty_after_sale = int(before.quantity)

    shipped = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers=headers,
        json={"status_code": "shipped"},
    )
    assert shipped.status_code == 200
    assert shipped.json()["status_code"] == "shipped"
    assert shipped.json()["status_name"] == "Enviado"

    returned = client.post(f"/api/v1/orders/{order_id}/return", headers=headers)
    assert returned.status_code == 200
    body = returned.json()
    assert body["status_code"] == "returned"
    assert body["status_name"] == "Devuelto"
    assert body["address_snapshot"]["street"] == "Los Leones 100"
    after = next(item for item in get_inventory_repo().list() if int(item.id) == int(before.id))
    assert int(after.quantity) == qty_after_sale + 2

    again = client.post(f"/api/v1/orders/{order_id}/return", headers=headers)
    assert again.status_code == 409
    still = next(item for item in get_inventory_repo().list() if int(item.id) == int(before.id))
    assert int(still.quantity) == qty_after_sale + 2


def test_refund_email_names_the_amount_and_klap() -> None:
    _subject, text, html = render_refund_issued(
        customer_name="Ana",
        reference="LB-7F25EE",
        total=118988,
        storefront_url="https://lamborghinichile.cl",
        via_gateway=True,
    )
    assert "Reembolso" in _subject
    assert "118.988" in text
    assert "Klap" in html


def test_return_of_klap_order_refunds_before_marking_returned() -> None:
    build_client(gateway_on=True)
    stock = next(item for item in get_inventory_repo().list() if int(item.product_id) == 1)
    order = get_order_repo().create(
        Order(
            reference="LB-REFUND",
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name="Ana Pérez",
            customer_email="ana@example.com",
            total=99000,
            status="paid",
            status_code="paid",
            lines=[
                {
                    "product_id": 1,
                    "qty": 1,
                    "name": "Zapatilla",
                    "unit_price": 99000,
                    "line_total": 99000,
                    "inventory_id": stock.id,
                }
            ],
            payment_method="checkout_flex",
            payment_provider="checkout_flex",
            external_order_id="klap-order-1",
        )
    )
    calls: list[str] = []

    def refund(external_order_id: str) -> dict:
        calls.append(external_order_id)
        return {"status": "completed", "type": "refund", "amount": 99000}

    service = OrderFulfillmentService(
        get_order_repo(),
        get_order_status_repo(),
        InventoryService(get_inventory_repo()),
        refund_gateway=refund,
    )
    updated = service.return_order(order.id)
    assert calls == ["klap-order-1"]
    assert updated.status_code == "returned" or updated.status == "returned"
    assert updated.provider_payload["klap_refunded"] is True

    def fail(_external_order_id: str) -> dict:
        raise PaymentGatewayFlexError("no")

    blocked = get_order_repo().create(
        Order(
            reference="LB-NOREFUND",
            created_at=datetime.now(timezone.utc).isoformat(),
            customer_name="Ana Pérez",
            customer_email="ana@example.com",
            total=99000,
            status="paid",
            status_code="paid",
            payment_method="checkout_flex",
            external_order_id="klap-order-2",
        )
    )
    failing = OrderFulfillmentService(
        get_order_repo(),
        get_order_status_repo(),
        InventoryService(get_inventory_repo()),
        refund_gateway=fail,
    )
    try:
        failing.return_order(blocked.id)
        raised = False
    except ValueError:
        raised = True
    assert raised
    kept = get_order_repo().get_by_id(blocked.id)
    assert (kept.status_code or kept.status) == "paid"


def test_reconcile_paid_gateway_status_creates_order() -> None:
    from app.api.deps import (
        get_audit_log_repo,
        get_checkout_session_repo,
        get_inventory_repo,
        get_order_repo,
        get_order_status_repo,
        get_setting_repo,
    )
    from app.core.config import get_settings
    from app.schemas.checkout import CheckoutCompleteRequest, CheckoutCustomerIn, CheckoutLineIn
    from app.services.checkout_service import CheckoutService
    from app.services.inventory_service import InventoryService

    build_client(gateway_on=True)

    class FakeFlex:
        script_url = "https://example.test/flex.js"

        def create_order(self, _body, idempotency_key=None):
            return {"order_id": "ext-poll-1", "redirect_url": "https://pay.example/x"}

        def get_order(self, order_id):
            assert order_id == "ext-poll-1"
            return {"order_id": order_id, "status": "completed"}

    service = CheckoutService(
        InventoryService(get_inventory_repo()),
        get_order_repo(),
        checkout_sessions=get_checkout_session_repo(),
        order_statuses=get_order_status_repo(),
        settings_repo=get_setting_repo(),
        audit_repo=get_audit_log_repo(),
        app_settings=get_settings(),
        gateway_client_factory=lambda _settings, _sandbox: FakeFlex(),
    )
    created = service.complete(
        CheckoutCompleteRequest(
            customer=CheckoutCustomerIn(name="Ana", email="ana@example.com", phone="56911111111"),
            lines=[CheckoutLineIn(product_id=1, qty=1, unit_price=99000, name="Gorra")],
        )
    )
    assert get_order_repo().get_by_reference(created.reference) is None
    service.reconcile_reference(created.reference)
    order = get_order_repo().get_by_reference(created.reference)
    assert order is not None
    assert (order.status_code or order.status) == "paid"
