from dataclasses import replace

from fastapi.testclient import TestClient

from app.api.deps import configure_repositories, get_inventory_repo, get_reviews_repo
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
from app.domain.entities import AdminUser, ProductReview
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
    products = seed_products()
    target = next(item for item in products if item.id == "cap-01")
    reviews = list(seed_product_reviews())
    reviews.append(
        ProductReview(
            id="rev-soft-1",
            product_slug=target.slug,
            author="Tester",
            rating=5,
            title="Ok",
            body="Soft delete cascade",
            reviewed_at="2026-01-01",
            active=True,
        )
    )
    client = TestClient(create_app())
    configure_repositories(
        InMemoryProductRepository(products),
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
        reviews=InMemoryRepository(reviews),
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


def test_delete_product_is_soft_and_cascades() -> None:
    client = build_client()
    headers = auth_headers(client)
    product = next(item for item in seed_products() if item.id == "cap-01")

    before_categories = client.get("/api/v1/categories").json()
    assert len(before_categories) >= 1

    deleted = client.delete(f"/api/v1/products/{product.id}", headers=headers)
    assert deleted.status_code == 204

    public = client.get("/api/v1/products").json()
    assert all(row["id"] != product.id for row in public)

    by_slug = client.get(f"/api/v1/products/by-slug/{product.slug}")
    assert by_slug.status_code == 404

    admin_list = client.get("/api/v1/products?include_inactive=true", headers=headers).json()
    soft = next(row for row in admin_list if row["id"] == product.id)
    assert soft["active"] is False

    inventory = get_inventory_repo().list()
    linked_inventory = [row for row in inventory if row.product_id == product.id]
    assert linked_inventory
    assert all(row.active is False for row in linked_inventory)

    reviews = get_reviews_repo().list()
    linked_reviews = [row for row in reviews if row.product_slug == product.slug]
    assert linked_reviews
    assert all(row.active is False for row in linked_reviews)

    after_categories = client.get("/api/v1/categories").json()
    assert after_categories == before_categories


def test_generic_resource_delete_is_soft() -> None:
    client = build_client()
    headers = auth_headers(client)
    faqs = client.get("/api/v1/faqs", headers=headers).json()
    target = faqs[0]
    response = client.delete(f"/api/v1/faqs/{target['id']}", headers=headers)
    assert response.status_code == 204
    remaining_active = client.get("/api/v1/faqs").json()
    assert all(row["id"] != target["id"] for row in remaining_active)
    all_rows = client.get("/api/v1/faqs?include_inactive=true", headers=headers).json()
    soft = next(row for row in all_rows if row["id"] == target["id"])
    assert soft["active"] is False
