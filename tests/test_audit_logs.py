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
from app.repositories.product_repository import InMemoryProductRepository
from app.repositories.user_repository import InMemoryUserRepository


def build_client() -> TestClient:
    settings = get_settings()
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
        settings=InMemoryRepository(seed_settings()),
        slides=InMemoryRepository(seed_slides()),
        categories=InMemoryRepository(seed_categories()),
        roles=InMemoryRepository(seed_roles()),
        pages=InMemoryRepository(seed_content_pages()),
        groups=InMemoryRepository(seed_product_groups()),
        types=InMemoryRepository(seed_product_types()),
        lines=InMemoryRepository(seed_product_lines()),
        faqs=InMemoryRepository(seed_faqs()),
        audit_logs=InMemoryAuditLogRepository(),
    )
    return TestClient(create_app())


def auth_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_login_creates_audit_log() -> None:
    client = build_client()
    headers = auth_headers(client)
    response = client.get("/api/v1/audit-logs", headers=headers)
    assert response.status_code == 200
    rows = response.json()
    assert any(row["action"] == "login" and row["resource_type"] == "auth" for row in rows)


def test_failed_login_is_logged() -> None:
    client = build_client()
    client.post("/api/v1/auth/login", json={"email": "wrong@example.com", "password": "wrong-password"})
    headers = auth_headers(client)
    rows = client.get("/api/v1/audit-logs?action=login_failed", headers=headers).json()
    assert len(rows) >= 1
    assert rows[0]["actor_email"] == "wrong@example.com"


def test_inventory_mutation_is_logged() -> None:
    client = build_client()
    headers = auth_headers(client)
    inventory = client.get("/api/v1/inventory", headers=headers).json()
    item = inventory[0]
    patch = client.patch(
        f"/api/v1/inventory/{item['id']}",
        headers=headers,
        json={"incoming_quantity": 2, "unit_cost": 1000},
    )
    assert patch.status_code == 200
    rows = client.get("/api/v1/audit-logs?resource_type=inventory", headers=headers).json()
    assert any(row["action"] == "stock_in" and row["resource_id"] == item["id"] for row in rows)


def test_audit_logs_require_auth() -> None:
    client = build_client()
    assert client.get("/api/v1/audit-logs").status_code == 401
