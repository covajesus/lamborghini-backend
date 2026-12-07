from app.api.deps import get_inventory_repo
from app.services.email_templates import render_payment_confirmed
from tests.test_orders_checkout import auth_headers, build_client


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
