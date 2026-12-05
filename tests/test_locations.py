from fastapi.testclient import TestClient

from app.api.deps import configure_repositories
from app.core.config import get_settings
from app.core.security import hash_password
from app.data.seed import seed_admin, seed_products
from app.data.seed_admin_resources import (
    seed_categories,
    seed_content_pages,
    seed_faqs,
    seed_inventory,
    seed_payments,
    seed_product_groups,
    seed_product_lines,
    seed_product_types,
    seed_product_reviews,
    seed_roles,
    seed_settings,
    seed_slides,
    seed_staff_users,
)
from app.domain.entities import AdminUser
from app.main import create_app
from app.repositories.location_repository import InMemoryLocationRepository, seed_location_entities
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
    regions, communes, streets = seed_location_entities()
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
        reviews=InMemoryRepository(seed_product_reviews()),
        locations=InMemoryLocationRepository(regions, communes, streets),
    )
    return TestClient(create_app())


def test_list_regions_and_communes_cascade():
    client = _client()
    regions = client.get("/api/v1/locations/regions").json()
    assert len(regions) >= 16
    rm = next(item for item in regions if "Metropolitana" in item["name"])
    communes = client.get("/api/v1/locations/communes", params={"region_id": rm["id"]}).json()
    assert any(item["name"] == "Las Condes" for item in communes)
    assert all(item["region_id"] == rm["id"] for item in communes)


def test_street_autocomplete_filters_by_commune_and_query():
    client = _client()
    regions = client.get("/api/v1/locations/regions").json()
    rm = next(item for item in regions if "Metropolitana" in item["name"])
    communes = client.get("/api/v1/locations/communes", params={"region_id": rm["id"]}).json()
    las_condes = next(item for item in communes if item["name"] == "Las Condes")
    hits = client.get(
        "/api/v1/locations/streets",
        params={"commune_id": las_condes["id"], "q": "apo"},
    ).json()
    assert hits
    assert all("Apoquindo" in item["street"] or "apo" in item["street"].lower() for item in hits)
    empty = client.get(
        "/api/v1/locations/streets",
        params={"commune_id": las_condes["id"], "q": "x"},
    ).json()
    assert empty == []


def test_customer_address_default_on_create_and_switch():
    client = _client()
    regions = client.get("/api/v1/locations/regions").json()
    rm = next(item for item in regions if "Metropolitana" in item["name"])
    communes = client.get("/api/v1/locations/communes", params={"region_id": rm["id"]}).json()
    las_condes = next(item for item in communes if item["name"] == "Las Condes")
    vitacura = next(item for item in communes if item["name"] == "Vitacura")
    payload = {
        "email": "cliente@example.com",
        "recipient_name": "Ana Pérez",
        "phone": "+56911111111",
        "street": "Avenida Apoquindo 3000",
        "region_id": rm["id"],
        "commune_id": las_condes["id"],
        "label": "Casa",
        "is_default": True,
    }
    first = client.post("/api/v1/storefront/addresses", json=payload)
    assert first.status_code == 201
    assert first.json()["is_default"] is True
    assert first.json()["commune_name"] == "Las Condes"

    second = client.post(
        "/api/v1/storefront/addresses",
        json={
            **payload,
            "street": "Avenida Vitacura 5000",
            "commune_id": vitacura["id"],
            "label": "Oficina",
            "is_default": True,
        },
    )
    assert second.status_code == 201
    assert second.json()["is_default"] is True

    listed = client.get("/api/v1/storefront/addresses", params={"email": "cliente@example.com"}).json()
    assert len(listed) == 2
    defaults = [item for item in listed if item["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == second.json()["id"]

    switched = client.patch(
        f"/api/v1/storefront/addresses/{first.json()['id']}/default",
        json={"email": "cliente@example.com"},
    )
    assert switched.status_code == 200
    assert switched.json()["is_default"] is True
    listed_again = client.get("/api/v1/storefront/addresses", params={"email": "cliente@example.com"}).json()
    assert sum(1 for item in listed_again if item["is_default"]) == 1
    assert next(item for item in listed_again if item["is_default"])["id"] == first.json()["id"]
