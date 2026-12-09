from fastapi import APIRouter

from app.api.routes import (
    audit_logs,
    auth,
    categories,
    checkout,
    faqs,
    health,
    instagram,
    inventory,
    locations,
    orders,
    pages,
    products,
    reviews,
    roles,
    slides,
    storefront_orders,
    storefront_settings,
    uploads,
)
from app.api.routes.admin_resources import payments_router, settings_router, users_router
from app.api.routes.catalog_taxonomy import groups_router, lines_router, types_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(products.router)
api_router.include_router(slides.router)
api_router.include_router(categories.router)
api_router.include_router(groups_router)
api_router.include_router(types_router)
api_router.include_router(lines_router)
api_router.include_router(faqs.router)
api_router.include_router(reviews.router)
api_router.include_router(uploads.router)
api_router.include_router(storefront_settings.router)
api_router.include_router(storefront_orders.router)
api_router.include_router(locations.router)
api_router.include_router(checkout.router)
api_router.include_router(orders.router)
api_router.include_router(pages.storefront_router)
api_router.include_router(pages.admin_router)
api_router.include_router(inventory.router)
api_router.include_router(payments_router)
api_router.include_router(users_router)
api_router.include_router(roles.router)
api_router.include_router(settings_router)
api_router.include_router(audit_logs.router)
api_router.include_router(instagram.router)
