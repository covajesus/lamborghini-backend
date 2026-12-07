from dataclasses import replace

from fastapi.testclient import TestClient

from app.api.deps import configure_repositories, get_checkout_session_repo, get_order_repo
from app.core.config import get_settings
from app.core.security import hash_password
from app.data.seed import seed_products
from app.data.seed_admin_resources import (
    seed_categories,
    seed_content_pages,
    seed_faqs,
    seed_inventory,
    seed_payments,
    seed_product_groups,
    seed_product_lines,
    seed_product_types,
    seed_roles,
    seed_settings,
    seed_slides,
    seed_staff_users,
)
from app.domain.entities import AdminUser
from app.main import create_app
from app.repositories.audit_log_repository import InMemoryAuditLogRepository
from app.repositories.checkout_session_repository import InMemoryCheckoutSessionRepository
from app.repositories.memory_repository import InMemoryRepository
from app.repositories.order_repository import InMemoryOrderRepository
from app.repositories.order_status_repository import InMemoryOrderStatusRepository
from app.repositories.product_repository import InMemoryProductRepository
from app.repositories.user_repository import InMemoryUserRepository
from app.services.payment_gateway_flex import PaymentGatewayFlexClient


def _settings_gateway_off():
    return [
        replace(row, value="false")
        if row.key == "payment_gateway_checkout_flex_enabled"
        else row
        for row in seed_settings()
    ]


def _settings_gateway_on():
    return [
        replace(row, value="true")
        if row.key == "payment_gateway_checkout_flex_enabled"
        else row
        for row in seed_settings()
    ]


def build_client(*, gateway_on: bool = False) -> TestClient:
    settings = get_settings()
    client = TestClient(create_app())
    configure_repositories(
        InMemoryProductRepository(seed_products()),
        InMemoryUserRepository(
            [
                AdminUser(
                    id=1,
                    email=settings.admin_email,
                    full_name="Store Admin",
                    hashed_password=hash_password(settings.admin_password),
                )
            ]
        ),
        inventory=InMemoryRepository(seed_inventory()),
        payments=InMemoryRepository(seed_payments()),
        staff_users=InMemoryRepository(seed_staff_users()),
        settings=InMemoryRepository(_settings_gateway_on() if gateway_on else _settings_gateway_off()),
        slides=InMemoryRepository(seed_slides()),
        categories=InMemoryRepository(seed_categories()),
        roles=InMemoryRepository(seed_roles()),
        pages=InMemoryRepository(seed_content_pages()),
        groups=InMemoryRepository(seed_product_groups()),
        types=InMemoryRepository(seed_product_types()),
        lines=InMemoryRepository(seed_product_lines()),
        faqs=InMemoryRepository(seed_faqs()),
        audit_logs=InMemoryAuditLogRepository(),
        orders=InMemoryOrderRepository(),
        checkout_sessions=InMemoryCheckoutSessionRepository(),
        order_statuses=InMemoryOrderStatusRepository(),
    )
    return client


def auth_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_checkout_creates_order_when_gateway_off() -> None:
    client = build_client(gateway_on=False)
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "+56911111111"},
            "address_id": 1,
            "address": {"street": "Los Leones 100", "commune": "Providencia"},
            "lines": [{"product_id": 1, "qty": 1, "unit_price": 99000, "name": "Gorra"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reference"].startswith("LB-")
    assert body["status"] == "simulated"
    assert body["order_id"]
    assert body["payment_session"] is None
    assert body["checkout_session_id"] is None

    orders = client.get("/api/v1/orders", headers=auth_headers(client))
    assert orders.status_code == 200
    assert any(row["reference"] == body["reference"] for row in orders.json())

    mine = client.get("/api/v1/storefront/orders", params={"email": "Ana@Example.com"})
    assert mine.status_code == 200
    match = next(row for row in mine.json() if row["reference"] == body["reference"])
    assert match["status"] == "simulated"
    assert match["lines"][0]["name"] == "Gorra"
    assert "provider_payload" not in match

    other = client.get("/api/v1/storefront/orders", params={"email": "otra@example.com"})
    assert other.status_code == 200
    assert other.json() == []


def test_checkout_with_gateway_does_not_create_order() -> None:
    client = build_client(gateway_on=True)

    class FakeFlex:
        script_url = "https://example.test/flex.js"

        def __init__(self, *_args, **_kwargs) -> None:
            pass

        def create_order(self, _body, idempotency_key=None):
            return {"order_id": "ext-pending-1", "redirect_url": "https://pay.example/x"}

    from app.api.routes import checkout as checkout_routes

    original = checkout_routes.get_checkout_service

    def service_with_fake(inventory_repo=None, order_repo=None, checkout_sessions=None,
                          order_statuses=None, settings_repo=None, audit_repo=None):
        from app.services.checkout_service import CheckoutService
        from app.services.inventory_service import InventoryService
        from app.api.deps import (
            get_audit_log_repo,
            get_checkout_session_repo,
            get_inventory_repo,
            get_order_repo,
            get_order_status_repo,
            get_setting_repo,
        )
        from app.core.config import get_settings as gs

        return CheckoutService(
            InventoryService(get_inventory_repo()),
            get_order_repo(),
            checkout_sessions=get_checkout_session_repo(),
            order_statuses=get_order_status_repo(),
            settings_repo=get_setting_repo(),
            audit_repo=get_audit_log_repo(),
            app_settings=gs(),
            gateway_client_factory=lambda s, sandbox: FakeFlex(),
        )

    # Direct service call path via complete endpoint with monkeypatched factory
    from app.services.checkout_service import CheckoutService
    from app.services.inventory_service import InventoryService
    from app.api.deps import (
        get_audit_log_repo,
        get_checkout_session_repo,
        get_inventory_repo,
        get_order_repo,
        get_order_status_repo,
        get_setting_repo,
    )

    service = CheckoutService(
        InventoryService(get_inventory_repo()),
        get_order_repo(),
        checkout_sessions=get_checkout_session_repo(),
        order_statuses=get_order_status_repo(),
        settings_repo=get_setting_repo(),
        audit_repo=get_audit_log_repo(),
        app_settings=get_settings(),
        gateway_client_factory=lambda s, sandbox: FakeFlex(),
    )
    from app.schemas.checkout import CheckoutCompleteRequest, CheckoutCustomerIn, CheckoutLineIn

    result = service.complete(
        CheckoutCompleteRequest(
            customer=CheckoutCustomerIn(name="Ana", email="ana@example.com", phone="56911111111"),
            lines=[CheckoutLineIn(product_id=1, qty=1, unit_price=99000, name="Gorra")],
        )
    )
    assert result.order_id is None
    assert result.status == "pending"
    assert result.checkout_session_id is not None
    assert result.payment_session is not None
    assert get_order_repo().list() == []
    session = get_checkout_session_repo().get_by_reference(result.reference)
    assert session is not None
    assert session.status == "pending"
    assert session.reservations


def test_webhook_confirm_creates_order_from_session() -> None:
    client = build_client(gateway_on=True)
    from app.services.checkout_service import CheckoutService
    from app.services.inventory_service import InventoryService
    from app.api.deps import (
        get_audit_log_repo,
        get_checkout_session_repo,
        get_inventory_repo,
        get_order_repo,
        get_order_status_repo,
        get_setting_repo,
    )
    from app.schemas.checkout import CheckoutCompleteRequest, CheckoutCustomerIn, CheckoutLineIn

    class FakeFlex:
        script_url = "https://example.test/flex.js"

        def create_order(self, _body, idempotency_key=None):
            return {"order_id": "ext-order-1", "redirect_url": "https://pay.example/x"}

    service = CheckoutService(
        InventoryService(get_inventory_repo()),
        get_order_repo(),
        checkout_sessions=get_checkout_session_repo(),
        order_statuses=get_order_status_repo(),
        settings_repo=get_setting_repo(),
        audit_repo=get_audit_log_repo(),
        app_settings=get_settings(),
        gateway_client_factory=lambda s, sandbox: FakeFlex(),
    )
    created = service.complete(
        CheckoutCompleteRequest(
            customer=CheckoutCustomerIn(name="Ana", email="ana@example.com", phone="56911111111"),
            lines=[CheckoutLineIn(product_id=1, qty=1, unit_price=99000)],
        )
    )
    assert created.order_id is None

    flex = PaymentGatewayFlexClient(get_settings(), sandbox=True)
    apikey = flex.expected_webhook_apikey(created.reference, "ext-order-1")
    confirm = client.post(
        "/api/v1/checkout/webhooks/confirm",
        headers={"Apikey": apikey},
        json={
            "order_id": "ext-order-1",
            "reference_id": created.reference,
            "amount": "99000",
        },
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "ok"

    listed = client.get("/api/v1/orders", headers=auth_headers(client)).json()
    row = next(item for item in listed if item["reference"] == created.reference)
    assert row["status"] == "paid"
    assert row["status_code"] == "paid"

    status = client.get(f"/api/v1/checkout/sessions/{created.reference}").json()
    assert status["order_id"]
    assert status["status"] == "paid"
    assert status["payment_pending"] is False


def test_webhook_apikey_hash() -> None:
    client = PaymentGatewayFlexClient(get_settings(), sandbox=True)
    expected = client.expected_webhook_apikey("ORD-1", "EXT-1")
    assert len(expected) == 64
    assert client.validate_webhook_apikey(expected, "ORD-1", "EXT-1")
    assert not client.validate_webhook_apikey("bad", "ORD-1", "EXT-1")


def test_list_order_statuses() -> None:
    client = build_client()
    response = client.get("/api/v1/orders/statuses", headers=auth_headers(client))
    assert response.status_code == 200
    codes = {row["code"] for row in response.json()}
    assert {"pending", "paid", "rejected", "simulated", "processing", "confirmed", "shipped", "returned"} <= codes
