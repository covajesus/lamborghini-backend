from fastapi.testclient import TestClient

from app.api.deps import configure_repositories
from app.core.config import get_settings
from app.core.security import hash_password
from app.data.seed import seed_products
from app.data.seed_admin_resources import (
    seed_categories,
    seed_content_pages,
    seed_inventory,
    seed_payments,
    seed_faqs,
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
from app.repositories.memory_repository import InMemoryRepository
from app.repositories.product_repository import InMemoryProductRepository
from app.repositories.user_repository import InMemoryUserRepository


def _client() -> TestClient:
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
    )
    return TestClient(create_app())


def _admin_token(client: TestClient) -> str:
    settings = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def test_list_groups_public() -> None:
    client = _client()
    response = client.get("/api/v1/groups")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 1
    assert payload[0]["slug"]
    assert payload[0]["name"]


def test_admin_create_update_delete_type() -> None:
    client = _client()
    token = _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/types",
        headers=headers,
        json={"slug": "chaqueta", "name": "Chaqueta", "sort_order": 20, "active": True},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert created.json()["name"] == "Chaqueta"

    updated = client.patch(
        f"/api/v1/types/{item_id}",
        headers=headers,
        json={"name": "Chaqueta racing"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Chaqueta racing"

    deleted = client.delete(f"/api/v1/types/{item_id}", headers=headers)
    assert deleted.status_code == 204


def test_admin_create_line() -> None:
    client = _client()
    token = _admin_token(client)
    created = client.post(
        "/api/v1/lines",
        headers={"Authorization": f"Bearer {token}"},
        json={"slug": "racing", "name": "Racing", "sort_order": 5, "active": True},
    )
    assert created.status_code == 201
    assert created.json()["slug"] == "racing"
