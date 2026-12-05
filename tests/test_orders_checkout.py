from dataclasses import replace

from fastapi.testclient import TestClient

from app.api.deps import configure_repositories, get_order_repo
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
from app.repositories.memory_repository import InMemoryRepository
from app.repositories.order_repository import InMemoryOrderRepository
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


def build_client() -> TestClient:
    settings = get_settings()
    client = TestClient(create_app())
    # Re-bind after lifespan so tests control gateway/settings/orders.
    configure_repositories(
        InMemoryProductRepository(seed_products()),
        InMemoryUserRepository(
            [
                AdminUser(
                    id="admin-1",
                    email=settings.admin_email,
                    full_name="Store Admin",
                    hashed_password=hash_password(settings.admin_password),
                )
            ]
        ),
        inventory=InMemoryRepository(seed_inventory()),
        payments=InMemoryRepository(seed_payments()),
        staff_users=InMemoryRepository(seed_staff_users()),
        settings=InMemoryRepository(_settings_gateway_off()),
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
    )
    return client


def auth_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_checkout_persists_order_when_gateway_off() -> None:
    client = build_client()
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "+56911111111"},
            "address_id": "addr-1",
            "address": {"street": "Los Leones 100", "commune": "Providencia"},
            "lines": [{"product_id": "cap-01", "qty": 1, "unit_price": 99000, "name": "Gorra"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reference"].startswith("LB-")
    assert body["status"] == "simulated"
    assert body["payment_session"] is None

    orders = client.get("/api/v1/orders", headers=auth_headers(client))
    assert orders.status_code == 200
    assert any(row["reference"] == body["reference"] for row in orders.json())


def test_webhook_apikey_hash() -> None:
    client = PaymentGatewayFlexClient(get_settings(), sandbox=True)
    expected = client.expected_webhook_apikey("ORD-1", "EXT-1")
    assert len(expected) == 64
    assert client.validate_webhook_apikey(expected, "ORD-1", "EXT-1")
    assert not client.validate_webhook_apikey("bad", "ORD-1", "EXT-1")


def test_mark_paid_via_webhook() -> None:
    client = build_client()
    created = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "56911111111"},
            "lines": [{"product_id": "cap-01", "qty": 1, "unit_price": 99000}],
        },
    ).json()

    order = get_order_repo().get_by_reference(created["reference"])
    get_order_repo().update(order.id, external_order_id="ext-order-1", status="pending")

    flex = PaymentGatewayFlexClient(get_settings(), sandbox=True)
    apikey = flex.expected_webhook_apikey(created["reference"], "ext-order-1")
    confirm = client.post(
        "/api/v1/checkout/webhooks/confirm",
        headers={"Apikey": apikey},
        json={
            "order_id": "ext-order-1",
            "reference_id": created["reference"],
            "amount": "99000",
        },
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "ok"

    listed = client.get("/api/v1/orders", headers=auth_headers(client)).json()
    row = next(item for item in listed if item["reference"] == created["reference"])
    assert row["status"] == "paid"
