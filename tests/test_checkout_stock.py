from dataclasses import replace

from fastapi.testclient import TestClient

from app.api.deps import configure_repositories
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


def test_checkout_decrements_stock() -> None:
    client = build_client()
    before = next(item for item in client.get("/api/v1/inventory", headers=auth_headers(client)).json() if item["product_id"] == "cap-01")
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "+56911111111"},
            "address_id": "addr-1",
            "lines": [{"product_id": "cap-01", "qty": 2, "variant_id": "v1", "unit_price": 99000, "name": "Gorra"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reference"].startswith("LB-")
    assert body["decremented"][0]["product_id"] == "cap-01"
    assert body["decremented"][0]["quantity"] == 2
    assert body["decremented"][0]["remaining"] == before["quantity"] - 2

    after = next(item for item in client.get("/api/v1/inventory", headers=auth_headers(client)).json() if item["product_id"] == "cap-01")
    assert after["quantity"] == before["quantity"] - 2


def test_checkout_rejects_insufficient_stock() -> None:
    client = build_client()
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com", "phone": "+56911111111"},
            "lines": [{"product_id": "cap-01", "qty": 9999}],
        },
    )
    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]


def test_checkout_aggregates_variant_lines_by_product() -> None:
    client = build_client()
    before = next(item for item in client.get("/api/v1/inventory", headers=auth_headers(client)).json() if item["product_id"] == "sn-01")
    response = client.post(
        "/api/v1/checkout/complete",
        json={
            "customer": {"name": "Ana Pérez", "email": "ana@example.com"},
            "lines": [
                {"product_id": "sn-01", "qty": 1, "variant_id": "a"},
                {"product_id": "sn-01", "qty": 2, "variant_id": "b"},
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["decremented"][0]["quantity"] == 3
    after = next(item for item in client.get("/api/v1/inventory", headers=auth_headers(client)).json() if item["product_id"] == "sn-01")
    assert after["quantity"] == before["quantity"] - 3


def test_seed_inventory_covers_all_products() -> None:
    product_ids = {item.id for item in seed_products()}
    inventory_ids = {item.product_id for item in seed_inventory()}
    assert product_ids == inventory_ids
