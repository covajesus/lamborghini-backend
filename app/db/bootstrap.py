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


def seed_database_if_empty(session_factory: sessionmaker[Session]) -> None:
    """
    Insert default catalog/admin data when tables are empty.

    @param session_factory: SQLAlchemy session factory
    @return: None
    """
    with session_factory() as session:
        existing_product_ids = set(session.scalars(select(ProductModel.id)).all())
        for item in seed_products():
            if item.id not in existing_product_ids:
                session.add(product_to_model(item))

        admin_count = session.scalar(select(func.count()).select_from(AdminUserModel)) or 0
        if admin_count == 0:
            session.add(admin_to_model(seed_admin()))

        existing_inventory_product_ids = set(session.scalars(select(InventoryItemModel.product_id)).all())
        for item in seed_inventory():
            if item.product_id not in existing_inventory_product_ids:
                session.add(inventory_to_model(item))
                existing_inventory_product_ids.add(item.product_id)

        payment_count = session.scalar(select(func.count()).select_from(PaymentModel)) or 0
        if payment_count == 0:
            session.add_all([payment_to_model(item) for item in seed_payments()])

        staff_count = session.scalar(select(func.count()).select_from(StaffUserModel)) or 0
        if staff_count == 0:
            session.add_all([staff_to_model(item) for item in seed_staff_users()])

        existing_setting_ids = set(session.scalars(select(SettingModel.id)).all())
        for item in seed_settings():
            if item.id not in existing_setting_ids:
                session.add(setting_to_model(item))

        slide_count = session.scalar(select(func.count()).select_from(SlideModel)) or 0
        if slide_count == 0:
            session.add_all([slide_to_model(item) for item in seed_slides()])

        category_count = session.scalar(select(func.count()).select_from(CategoryModel)) or 0
        if category_count == 0:
            session.add_all([category_to_model(item) for item in seed_categories()])

        role_count = session.scalar(select(func.count()).select_from(RoleModel)) or 0
        if role_count == 0:
            session.add_all([role_to_model(item) for item in seed_roles()])

        existing_page_ids = set(session.scalars(select(ContentPageModel.id)).all())
        for item in seed_content_pages():
            if item.id not in existing_page_ids:
                session.add(content_page_to_model(item))

        existing_group_ids = set(session.scalars(select(ProductGroupModel.id)).all())
        for item in seed_product_groups():
            if item.id not in existing_group_ids:
                session.add(product_group_to_model(item))

        existing_type_ids = set(session.scalars(select(ProductTypeModel.id)).all())
        for item in seed_product_types():
            if item.id not in existing_type_ids:
                session.add(product_type_to_model(item))

        existing_line_ids = set(session.scalars(select(ProductLineModel.id)).all())
        for item in seed_product_lines():
            if item.id not in existing_line_ids:
                session.add(product_line_to_model(item))

        existing_faq_ids = set(session.scalars(select(FaqItemModel.id)).all())
        for item in seed_faqs():
            if item.id not in existing_faq_ids:
                session.add(faq_to_model(item))

        existing_review_ids = set(session.scalars(select(ProductReviewModel.id)).all())
        for item in seed_product_reviews():
            if item.id not in existing_review_ids:
                session.add(product_review_to_model(item))

        regions, communes, streets = seed_location_entities()
        region_count = session.scalar(select(func.count()).select_from(RegionModel)) or 0
        if region_count == 0:
            session.add_all([region_to_model(item) for item in regions])
        commune_count = session.scalar(select(func.count()).select_from(CommuneModel)) or 0
        if commune_count == 0:
            session.add_all([commune_to_model(item) for item in communes])
        street_count = session.scalar(select(func.count()).select_from(StreetSuggestionModel)) or 0
        if street_count == 0:
            session.add_all([street_suggestion_to_model(item) for item in streets])

        session.commit()
