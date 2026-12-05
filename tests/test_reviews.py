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
    seed_product_reviews,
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
        reviews=InMemoryRepository(seed_product_reviews()),
    )
    return TestClient(create_app())


def test_list_reviews_by_product_slug():
    client = _client()
    response = client.get("/api/v1/reviews", params={"product_slug": "zapatilla-crema-oliva"})
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) >= 1
    assert all(row["product_slug"] == "zapatilla-crema-oliva" for row in rows)
    assert all(1 <= row["rating"] <= 5 for row in rows)
