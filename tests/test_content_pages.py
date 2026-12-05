from fastapi.testclient import TestClient

from app.api.deps import configure_repositories
from app.core.config import get_settings
from app.core.security import hash_password
from app.data.seed import seed_admin, seed_products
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
    get_settings.cache_clear()
    admin = seed_admin()
    admin = AdminUser(
        id=admin.id,
        email=admin.email,
        full_name=admin.full_name,
        hashed_password=hash_password("Admin123!"),
        role=admin.role,
    )
    configure_repositories(
        InMemoryProductRepository(seed_products()),
        InMemoryUserRepository([admin]),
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


def test_storefront_lists_active_pages() -> None:
    client = _client()
    response = client.get("/api/v1/storefront/pages")
    assert response.status_code == 200
    pages = response.json()
    assert len(pages) >= 8
    assert {item["slug"] for item in pages} >= {
        "story",
        "stores",
        "shipping",
        "returns",
        "questions",
        "contact",
        "terms",
        "privacy",
    }


def test_storefront_page_by_slug_and_admin_update() -> None:
    client = _client()
    public = client.get("/api/v1/storefront/pages/story")
    assert public.status_code == 200
    assert public.json()["title"] == "Lifestyle, no el auto"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "Admin123!"},
    )
    token = login.json()["access_token"]
    page_id = public.json()["id"]
    updated = client.patch(
        f"/api/v1/pages/{page_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "Historia editada", "paragraphs": ["Nuevo párrafo."]},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Historia editada"

    refreshed = client.get("/api/v1/storefront/pages/story")
    assert refreshed.json()["title"] == "Historia editada"
    assert refreshed.json()["paragraphs"] == ["Nuevo párrafo."]
