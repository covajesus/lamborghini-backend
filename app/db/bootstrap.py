from dataclasses import replace

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.data.seed import seed_admin, seed_products
from app.data.seed_admin_resources import (
    seed_categories,
    seed_content_pages,
    seed_faqs,
    seed_inventory,
    seed_payments,
    seed_product_reviews,
    seed_product_groups,
    seed_product_lines,
    seed_product_types,
    seed_roles,
    seed_settings,
    seed_slides,
    seed_staff_users,
)
from app.db.mappers import (
    admin_to_model,
    category_to_model,
    commune_to_model,
    content_page_to_model,
    faq_to_model,
    inventory_to_model,
    payment_to_model,
    product_review_to_model,
    product_group_to_model,
    product_line_to_model,
    product_to_model,
    product_type_to_model,
    region_to_model,
    role_to_model,
    setting_to_model,
    slide_to_model,
    staff_to_model,
    street_suggestion_to_model,
)
from app.db.models import (
    AdminUserModel,
    CategoryModel,
    CommuneModel,
    ContentPageModel,
    FaqItemModel,
    InventoryItemModel,
    PaymentModel,
    ProductReviewModel,
    ProductGroupModel,
    ProductLineModel,
    ProductModel,
    ProductTypeModel,
    RegionModel,
    RoleModel,
    SettingModel,
    SlideModel,
    StaffUserModel,
    StreetSuggestionModel,
)
from app.repositories.location_repository import seed_location_entities


def _without_id(item):
    """Let AUTO_INCREMENT assign PKs for new seed rows."""
    if getattr(item, "id", None) is None:
        return item
    return replace(item, id=None)


def seed_database_if_empty(session_factory: sessionmaker[Session]) -> None:
    """
    Insert default catalog/admin data when business keys are missing.

    After UUID→int remapping, seed numeric ids no longer match existing rows,
    so emptiness checks use stable keys (slug/key/email/product_id).
    """
    with session_factory() as session:
        existing_product_slugs = set(session.scalars(select(ProductModel.slug)).all())
        for item in seed_products():
            if item.slug not in existing_product_slugs:
                session.add(product_to_model(_without_id(item)))
                existing_product_slugs.add(item.slug)

        admin_count = session.scalar(select(func.count()).select_from(AdminUserModel)) or 0
        if admin_count == 0:
            session.add(admin_to_model(_without_id(seed_admin())))

        existing_inventory_product_ids = set(
            session.scalars(select(InventoryItemModel.product_id)).all()
        )
        # Map seed product slug → current DB id for inventory rows.
        slug_to_id = {
            slug: pid
            for slug, pid in session.execute(select(ProductModel.slug, ProductModel.id)).all()
        }
        for item in seed_inventory():
            # seed inventory still references sequential product ids from seed_products;
            # resolve via seed product list order when possible.
            seed_products_list = seed_products()
            product = next((p for p in seed_products_list if p.id == item.product_id), None)
            real_product_id = slug_to_id.get(product.slug) if product else None
            if real_product_id is None:
                continue
            if real_product_id in existing_inventory_product_ids:
                continue
            session.add(
                inventory_to_model(
                    replace(_without_id(item), product_id=real_product_id)
                )
            )
            existing_inventory_product_ids.add(real_product_id)

        payment_count = session.scalar(select(func.count()).select_from(PaymentModel)) or 0
        if payment_count == 0:
            session.add_all([payment_to_model(_without_id(item)) for item in seed_payments()])

        staff_count = session.scalar(select(func.count()).select_from(StaffUserModel)) or 0
        if staff_count == 0:
            session.add_all([staff_to_model(_without_id(item)) for item in seed_staff_users()])

        existing_setting_keys = set(session.scalars(select(SettingModel.key)).all())
        for item in seed_settings():
            if item.key not in existing_setting_keys:
                session.add(setting_to_model(_without_id(item)))
                existing_setting_keys.add(item.key)

        slide_count = session.scalar(select(func.count()).select_from(SlideModel)) or 0
        if slide_count == 0:
            session.add_all([slide_to_model(_without_id(item)) for item in seed_slides()])

        category_count = session.scalar(select(func.count()).select_from(CategoryModel)) or 0
        if category_count == 0:
            session.add_all([category_to_model(_without_id(item)) for item in seed_categories()])
        else:
            existing_category_slugs = set(session.scalars(select(CategoryModel.slug)).all())
            for item in seed_categories():
                if item.slug not in existing_category_slugs:
                    session.add(category_to_model(_without_id(item)))
                    existing_category_slugs.add(item.slug)

        role_count = session.scalar(select(func.count()).select_from(RoleModel)) or 0
        if role_count == 0:
            session.add_all([role_to_model(_without_id(item)) for item in seed_roles()])

        existing_page_slugs = set(session.scalars(select(ContentPageModel.slug)).all())
        for item in seed_content_pages():
            if item.slug not in existing_page_slugs:
                session.add(content_page_to_model(_without_id(item)))
                existing_page_slugs.add(item.slug)

        existing_group_slugs = set(session.scalars(select(ProductGroupModel.slug)).all())
        for item in seed_product_groups():
            if item.slug not in existing_group_slugs:
                session.add(product_group_to_model(_without_id(item)))
                existing_group_slugs.add(item.slug)

        existing_type_slugs = set(session.scalars(select(ProductTypeModel.slug)).all())
        for item in seed_product_types():
            if item.slug not in existing_type_slugs:
                session.add(product_type_to_model(_without_id(item)))
                existing_type_slugs.add(item.slug)

        existing_line_slugs = set(session.scalars(select(ProductLineModel.slug)).all())
        for item in seed_product_lines():
            if item.slug not in existing_line_slugs:
                session.add(product_line_to_model(_without_id(item)))
                existing_line_slugs.add(item.slug)

        faq_count = session.scalar(select(func.count()).select_from(FaqItemModel)) or 0
        if faq_count == 0:
            session.add_all([faq_to_model(_without_id(item)) for item in seed_faqs()])

        review_count = session.scalar(select(func.count()).select_from(ProductReviewModel)) or 0
        if review_count == 0:
            session.add_all(
                [product_review_to_model(_without_id(item)) for item in seed_product_reviews()]
            )

        regions, communes, streets = seed_location_entities()
        region_count = session.scalar(select(func.count()).select_from(RegionModel)) or 0
        if region_count == 0:
            session.add_all([region_to_model(_without_id(item)) for item in regions])
        commune_count = session.scalar(select(func.count()).select_from(CommuneModel)) or 0
        if commune_count == 0:
            session.add_all([commune_to_model(_without_id(item)) for item in communes])
        street_count = session.scalar(select(func.count()).select_from(StreetSuggestionModel)) or 0
        if street_count == 0:
            session.add_all(
                [street_suggestion_to_model(_without_id(item)) for item in streets]
            )

        session.commit()
