from typing import Any

from app.db.models import (
    AdminUserModel,
    AuditLogModel,
    CategoryModel,
    CheckoutSessionModel,
    OrderLineModel,
    OrderModel,
    OrderStatusModel,
    CommuneModel,
    ContentPageModel,
    CustomerAddressModel,
    FaqItemModel,
    InventoryItemModel,
    PaymentModel,
    ProductGroupModel,
    ProductLineModel,
    ProductModel,
    ProductReviewModel,
    ProductTypeModel,
    RegionModel,
    RoleModel,
    SettingModel,
    SlideModel,
    StaffUserModel,
    StreetSuggestionModel,
)
from app.domain.entities import (
    AdminUser,
    Audience,
    AuditLog,
    Category,
    CheckoutSession,
    Order,
    OrderStatus,
    Commune,
    ContentPage,
    CustomerAddress,
    FaqItem,
    InventoryItem,
    Payment,
    Product,
    ProductGroup,
    ProductLine,
    ProductReview,
    ProductType,
    Region,
    StreetSuggestion,
    Role,
    Setting,
    Slide,
    StaffUser,
)
from app.services.product_variants import as_image_list, ensure_variant_structure


def _with_id(kwargs: dict[str, Any], entity_id: int | None) -> dict[str, Any]:
    """Include id only when already assigned (non-null, non-zero)."""
    if entity_id is not None and int(entity_id) != 0:
        kwargs["id"] = int(entity_id)
    return kwargs


def product_to_entity(row: ProductModel) -> Product:
    """
    @param row: ORM product row
    @return: Domain Product
    """
    raw_color_images = dict(getattr(row, "color_images", None) or {})
    product = Product(
        id=row.id,
        slug=row.slug,
        name=row.name,
        audience=Audience(row.audience),
        group=row.group_name,
        type=row.type,
        line=row.line,
        price=row.price,
        description=row.description,
        composition=row.composition,
        care=row.care,
        image=row.image,
        images=as_image_list(getattr(row, "images", None) or []),
        colors=list(row.colors or []),
        sizes=list(row.sizes or []),
        options=list(getattr(row, "options", None) or []),
        color_images={str(key): as_image_list(value) for key, value in raw_color_images.items()},
        variants=list(getattr(row, "variants", None) or []),
        featured=row.featured,
        compare_at=row.compare_at,
        active=row.active,
    )
    return ensure_variant_structure(product)


def product_to_model(entity: Product) -> ProductModel:
    """
    @param entity: Domain Product
    @return: ORM product row
    """
    normalized = ensure_variant_structure(entity)
    return ProductModel(
        **_with_id(
            {
                "slug": normalized.slug,
                "name": normalized.name,
                "audience": normalized.audience.value
                if isinstance(normalized.audience, Audience)
                else str(normalized.audience),
                "group_name": normalized.group,
                "type": normalized.type,
                "line": normalized.line,
                "price": normalized.price,
                "description": normalized.description,
                "composition": normalized.composition,
                "care": normalized.care,
                "image": normalized.image,
                "images": list(normalized.images),
                "colors": list(normalized.colors),
                "sizes": list(normalized.sizes),
                "options": list(normalized.options),
                "color_images": dict(normalized.color_images),
                "variants": list(normalized.variants),
                "featured": normalized.featured,
                "compare_at": normalized.compare_at,
                "active": normalized.active,
            },
            normalized.id,
        )
    )


def admin_to_entity(row: AdminUserModel) -> AdminUser:
    """
    @param row: ORM admin user row
    @return: Domain AdminUser
    """
    return AdminUser(
        id=row.id,
        email=row.email,
        full_name=row.full_name,
        hashed_password=row.hashed_password,
        role=row.role,
    )


def admin_to_model(entity: AdminUser) -> AdminUserModel:
    """
    @param entity: Domain AdminUser
    @return: ORM admin user row
    """
    return AdminUserModel(
        **_with_id(
            {
                "email": entity.email,
                "full_name": entity.full_name,
                "hashed_password": entity.hashed_password,
                "role": entity.role,
            },
            entity.id,
        )
    )


def inventory_to_entity(row: InventoryItemModel) -> InventoryItem:
    """
    @param row: ORM inventory row
    @return: Domain InventoryItem
    """
    return InventoryItem(
        id=row.id,
        product_id=row.product_id,
        sku=row.sku,
        warehouse=row.warehouse,
        quantity=row.quantity,
        reserved=row.reserved,
        average_cost=float(row.average_cost or 0),
        active=row.active,
    )


def inventory_to_model(entity: InventoryItem) -> InventoryItemModel:
    """
    @param entity: Domain InventoryItem
    @return: ORM inventory row
    """
    return InventoryItemModel(
        **_with_id(
            {
                "product_id": int(entity.product_id),
                "sku": entity.sku,
                "warehouse": entity.warehouse,
                "quantity": entity.quantity,
                "reserved": entity.reserved,
                "average_cost": float(entity.average_cost or 0),
                "active": entity.active,
            },
            entity.id,
        )
    )


def payment_to_entity(row: PaymentModel) -> Payment:
    """
    @param row: ORM payment row
    @return: Domain Payment
    """
    return Payment(
        id=row.id,
        reference=row.reference,
        customer_name=row.customer_name,
        amount=row.amount,
        method=row.method,
        status=row.status,
        paid_at=row.paid_at,
        active=row.active,
        provider=getattr(row, "provider", "") or "",
        external_id=getattr(row, "external_id", "") or "",
        customer_email=getattr(row, "customer_email", "") or "",
        customer_phone=getattr(row, "customer_phone", "") or "",
        redirect_url=getattr(row, "redirect_url", "") or "",
        provider_payload=dict(getattr(row, "provider_payload", None) or {}),
    )


def payment_to_model(entity: Payment) -> PaymentModel:
    """
    @param entity: Domain Payment
    @return: ORM payment row
    """
    return PaymentModel(
        **_with_id(
            {
                "reference": entity.reference,
                "customer_name": entity.customer_name,
                "amount": entity.amount,
                "method": entity.method,
                "status": entity.status,
                "paid_at": entity.paid_at,
                "active": entity.active,
                "provider": entity.provider or "",
                "external_id": entity.external_id or "",
                "customer_email": entity.customer_email or "",
                "customer_phone": entity.customer_phone or "",
                "redirect_url": entity.redirect_url or "",
                "provider_payload": dict(entity.provider_payload or {}),
            },
            entity.id,
        )
    )


def staff_to_entity(row: StaffUserModel) -> StaffUser:
    """
    @param row: ORM staff user row
    @return: Domain StaffUser
    """
    return StaffUser(
        id=row.id,
        full_name=row.full_name,
        email=row.email,
        role=row.role,
        phone=row.phone,
        active=row.active,
    )


def staff_to_model(entity: StaffUser) -> StaffUserModel:
    """
    @param entity: Domain StaffUser
    @return: ORM staff user row
    """
    return StaffUserModel(
        **_with_id(
            {
                "full_name": entity.full_name,
                "email": entity.email,
                "role": entity.role,
                "phone": entity.phone,
                "active": entity.active,
            },
            entity.id,
        )
    )


def role_to_entity(row: RoleModel) -> Role:
    """
    @param row: ORM role row
    @return: Domain Role
    """
    return Role(
        id=row.id,
        key=row.key,
        name=row.name,
        description=row.description or "",
        color=row.color,
        permissions=list(row.permissions or []),
        is_system=bool(row.is_system),
        active=bool(row.active),
    )


def role_to_model(entity: Role) -> RoleModel:
    """
    @param entity: Domain Role
    @return: ORM role row
    """
    return RoleModel(
        **_with_id(
            {
                "key": entity.key,
                "name": entity.name,
                "description": entity.description,
                "color": entity.color,
                "permissions": list(entity.permissions or []),
                "is_system": entity.is_system,
                "active": entity.active,
            },
            entity.id,
        )
    )


def setting_to_entity(row: SettingModel) -> Setting:
    """
    @param row: ORM setting row
    @return: Domain Setting
    """
    return Setting(
        id=row.id,
        key=row.key,
        label=row.label,
        value=row.value,
        group=row.group_name,
        active=row.active,
    )


def setting_to_model(entity: Setting) -> SettingModel:
    """
    @param entity: Domain Setting
    @return: ORM setting row
    """
    return SettingModel(
        **_with_id(
            {
                "key": entity.key,
                "label": entity.label,
                "value": entity.value,
                "group_name": entity.group,
                "active": entity.active,
            },
            entity.id,
        )
    )


def slide_to_entity(row: SlideModel) -> Slide:
    """
    @param row: ORM slide row
    @return: Domain Slide
    """
    return Slide(
        id=row.id,
        sort_order=row.sort_order,
        kicker=row.kicker,
        title=row.title,
        text=row.text,
        cta_label=row.cta_label,
        cta_to=row.cta_to,
        image=row.image,
        image_position=row.image_position,
        active=row.active,
    )


def slide_to_model(entity: Slide) -> SlideModel:
    """
    @param entity: Domain Slide
    @return: ORM slide row
    """
    return SlideModel(
        **_with_id(
            {
                "sort_order": entity.sort_order,
                "kicker": entity.kicker,
                "title": entity.title,
                "text": entity.text,
                "cta_label": entity.cta_label,
                "cta_to": entity.cta_to,
                "image": entity.image,
                "image_position": entity.image_position,
                "active": entity.active,
            },
            entity.id,
        )
    )


def category_to_entity(row: CategoryModel) -> Category:
    """
    @param row: ORM category row
    @return: Domain Category
    """
    return Category(
        id=row.id,
        slug=row.slug,
        name=row.name,
        line=row.line,
        image=row.image,
        sort_order=row.sort_order,
        active=row.active,
    )


def category_to_model(entity: Category) -> CategoryModel:
    """
    @param entity: Domain Category
    @return: ORM category row
    """
    return CategoryModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "line": entity.line,
                "image": entity.image,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def content_page_to_entity(row: ContentPageModel) -> ContentPage:
    """
    @param row: ORM content page row
    @return: Domain ContentPage
    """
    return ContentPage(
        id=row.id,
        slug=row.slug,
        name=row.name,
        kicker=row.kicker,
        title=row.title,
        paragraphs=list(row.paragraphs or []),
        boutiques=list(row.boutiques or []),
        faqs=list(row.faqs or []),
        sort_order=row.sort_order,
        active=row.active,
    )


def content_page_to_model(entity: ContentPage) -> ContentPageModel:
    """
    @param entity: Domain ContentPage
    @return: ORM content page row
    """
    return ContentPageModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "kicker": entity.kicker,
                "title": entity.title,
                "paragraphs": list(entity.paragraphs or []),
                "boutiques": list(entity.boutiques or []),
                "faqs": list(entity.faqs or []),
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def faq_to_entity(row: FaqItemModel) -> FaqItem:
    return FaqItem(
        id=row.id,
        topic=row.topic,
        question=row.question,
        answer=row.answer,
        sort_order=row.sort_order,
        active=row.active,
    )


def faq_to_model(entity: FaqItem) -> FaqItemModel:
    return FaqItemModel(
        **_with_id(
            {
                "topic": entity.topic,
                "question": entity.question,
                "answer": entity.answer,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def product_review_to_entity(row: ProductReviewModel) -> ProductReview:
    return ProductReview(
        id=row.id,
        product_slug=row.product_slug,
        author=row.author,
        rating=row.rating,
        title=row.title,
        body=row.body,
        reviewed_at=row.reviewed_at,
        active=row.active,
    )


def product_review_to_model(entity: ProductReview) -> ProductReviewModel:
    return ProductReviewModel(
        **_with_id(
            {
                "product_slug": entity.product_slug,
                "author": entity.author,
                "rating": entity.rating,
                "title": entity.title,
                "body": entity.body,
                "reviewed_at": entity.reviewed_at,
                "active": entity.active,
            },
            entity.id,
        )
    )


def product_group_to_entity(row: ProductGroupModel) -> ProductGroup:
    return ProductGroup(
        id=row.id,
        slug=row.slug,
        name=row.name,
        sort_order=row.sort_order,
        active=row.active,
    )


def product_group_to_model(entity: ProductGroup) -> ProductGroupModel:
    return ProductGroupModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def product_type_to_entity(row: ProductTypeModel) -> ProductType:
    return ProductType(
        id=row.id,
        slug=row.slug,
        name=row.name,
        sort_order=row.sort_order,
        active=row.active,
    )


def product_type_to_model(entity: ProductType) -> ProductTypeModel:
    return ProductTypeModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def product_line_to_entity(row: ProductLineModel) -> ProductLine:
    return ProductLine(
        id=row.id,
        slug=row.slug,
        name=row.name,
        sort_order=row.sort_order,
        active=row.active,
    )


def product_line_to_model(entity: ProductLine) -> ProductLineModel:
    return ProductLineModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def region_to_entity(row: RegionModel) -> Region:
    return Region(
        id=row.id,
        slug=row.slug,
        name=row.name,
        sort_order=row.sort_order,
        active=row.active,
    )


def region_to_model(entity: Region) -> RegionModel:
    return RegionModel(
        **_with_id(
            {
                "slug": entity.slug,
                "name": entity.name,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def commune_to_entity(row: CommuneModel) -> Commune:
    return Commune(
        id=row.id,
        region_id=row.region_id,
        slug=row.slug,
        name=row.name,
        sort_order=row.sort_order,
        active=row.active,
    )


def commune_to_model(entity: Commune) -> CommuneModel:
    return CommuneModel(
        **_with_id(
            {
                "region_id": int(entity.region_id),
                "slug": entity.slug,
                "name": entity.name,
                "sort_order": entity.sort_order,
                "active": entity.active,
            },
            entity.id,
        )
    )


def street_suggestion_to_entity(row: StreetSuggestionModel) -> StreetSuggestion:
    return StreetSuggestion(
        id=row.id,
        commune_id=row.commune_id,
        street=row.street,
        active=row.active,
    )


def street_suggestion_to_model(entity: StreetSuggestion) -> StreetSuggestionModel:
    return StreetSuggestionModel(
        **_with_id(
            {
                "commune_id": int(entity.commune_id),
                "street": entity.street,
                "active": entity.active,
            },
            entity.id,
        )
    )


def customer_address_to_entity(row: CustomerAddressModel) -> CustomerAddress:
    return CustomerAddress(
        id=row.id,
        email=row.email,
        recipient_name=row.recipient_name,
        street=row.street,
        region_id=row.region_id,
        commune_id=row.commune_id,
        phone=row.phone,
        label=row.label,
        is_default=row.is_default,
        created_at=row.created_at,
        active=row.active,
    )


def customer_address_to_model(entity: CustomerAddress) -> CustomerAddressModel:
    return CustomerAddressModel(
        **_with_id(
            {
                "email": entity.email,
                "recipient_name": entity.recipient_name,
                "street": entity.street,
                "region_id": int(entity.region_id),
                "commune_id": int(entity.commune_id),
                "phone": entity.phone,
                "label": entity.label,
                "is_default": entity.is_default,
                "created_at": entity.created_at,
                "active": entity.active,
            },
            entity.id,
        )
    )


def audit_log_to_entity(row: AuditLogModel) -> AuditLog:
    return AuditLog(
        id=row.id,
        created_at=row.created_at,
        action=row.action,
        resource_type=row.resource_type,
        summary=row.summary,
        actor_id=int(row.actor_id or 0),
        actor_email=row.actor_email,
        resource_id=int(row.resource_id or 0),
        metadata=dict(row.metadata_json or {}),
        ip_address=row.ip_address,
    )


def audit_log_to_model(entity: AuditLog) -> AuditLogModel:
    return AuditLogModel(
        **_with_id(
            {
                "created_at": entity.created_at,
                "action": entity.action,
                "resource_type": entity.resource_type,
                "resource_id": int(entity.resource_id or 0),
                "actor_id": int(entity.actor_id or 0),
                "actor_email": entity.actor_email,
                "summary": entity.summary,
                "metadata_json": dict(entity.metadata or {}),
                "ip_address": entity.ip_address,
            },
            entity.id,
        )
    )


def order_status_to_entity(row: OrderStatusModel) -> OrderStatus:
    return OrderStatus(
        id=row.id,
        code=row.code,
        name=row.name,
        color_tip=getattr(row, "color_tip", None) or "info",
        sort_order=row.sort_order,
        is_terminal=bool(row.is_terminal),
        is_open=bool(getattr(row, "is_open", False)),
        allows_manual=bool(getattr(row, "allows_manual", False)),
        active=bool(row.active),
    )


def order_status_to_model(entity: OrderStatus) -> OrderStatusModel:
    return OrderStatusModel(
        **_with_id(
            {
                "code": entity.code,
                "name": entity.name,
                "color_tip": entity.color_tip or "info",
                "sort_order": entity.sort_order,
                "is_terminal": entity.is_terminal,
                "is_open": entity.is_open,
                "allows_manual": entity.allows_manual,
                "active": entity.active,
            },
            entity.id,
        )
    )


def order_line_models(lines: list[dict]) -> list[OrderLineModel]:
    """Build normalized line rows. The order_id is filled by the relationship."""
    models: list[OrderLineModel] = []
    for line in lines or []:
        qty = int(line.get("qty") or line.get("quantity") or 1)
        unit = int(line.get("unit_price") or 0)
        inventory = line.get("inventory_id")
        models.append(
            OrderLineModel(
                product_id=int(line.get("product_id") or 0),
                variant_id=str(line.get("variant_id") or ""),
                name=str(line.get("name") or ""),
                qty=qty,
                unit_price=unit,
                line_total=int(line.get("line_total") or unit * qty),
                inventory_id=int(inventory) if inventory else None,
            )
        )
    return models


def _lines_from_order_row(row: OrderModel) -> list[dict]:
    stored = list(getattr(row, "line_rows", None) or [])
    if stored:
        return [
            {
                "product_id": line.product_id,
                "variant_id": line.variant_id,
                "name": line.name,
                "qty": line.qty,
                "unit_price": line.unit_price,
                "line_total": line.line_total,
                "inventory_id": line.inventory_id,
            }
            for line in stored
        ]
    return []


def order_to_entity(row: OrderModel, status_row=None) -> Order:
    from app.domain.order_statuses import order_status_color_tip, order_status_label_es

    status_code = (status_row.code if status_row is not None else None) or row.status or ""
    status_name = (
        (status_row.name if status_row is not None else "")
        or order_status_label_es(status_code)
    )
    status_id = status_row.id if status_row is not None else row.status_id
    color_tip = (
        (getattr(status_row, "color_tip", None) if status_row is not None else None)
        or order_status_color_tip(status_code)
    )
    return Order(
        id=row.id,
        reference=row.reference,
        created_at=row.created_at,
        customer_name=row.customer_name,
        customer_email=row.customer_email,
        total=row.total,
        status=status_code,
        lines=_lines_from_order_row(row),
        customer_phone=row.customer_phone,
        address_id=int(row.address_id or 0),
        address_snapshot=dict(row.address_snapshot or {}),
        subtotal=row.subtotal,
        shipping=row.shipping,
        tax=row.tax,
        status_id=status_id,
        status_code=status_code,
        status_name=status_name,
        status_color_tip=color_tip,
        payment_method=row.payment_method,
        payment_provider=row.payment_provider,
        external_order_id=row.external_order_id,
        redirect_url=row.redirect_url,
        provider_payload=dict(row.provider_payload or {}),
        receipt_filename=str(getattr(row, "receipt_filename", "") or ""),
        active=row.active,
    )


def order_to_model(entity: Order) -> OrderModel:
    return OrderModel(
        **_with_id(
            {
                "reference": entity.reference,
                "created_at": entity.created_at,
                "customer_name": entity.customer_name,
                "customer_email": entity.customer_email,
                "customer_phone": entity.customer_phone,
                "address_id": int(entity.address_id or 0),
                "address_snapshot": dict(entity.address_snapshot or {}),
                "subtotal": entity.subtotal,
                "shipping": entity.shipping,
                "tax": entity.tax,
                "total": entity.total,
                "status": entity.status_code or entity.status,
                "status_id": entity.status_id,
                "payment_method": entity.payment_method,
                "payment_provider": entity.payment_provider,
                "external_order_id": entity.external_order_id,
                "redirect_url": entity.redirect_url,
                "provider_payload": dict(entity.provider_payload or {}),
                "receipt_filename": entity.receipt_filename or "",
                "active": entity.active,
            },
            entity.id,
        )
    )


def checkout_session_to_entity(row: CheckoutSessionModel) -> CheckoutSession:
    return CheckoutSession(
        id=row.id,
        reference=row.reference,
        created_at=row.created_at,
        customer_name=row.customer_name,
        customer_email=row.customer_email,
        total=row.total,
        status=row.status,
        customer_phone=row.customer_phone,
        address_id=int(row.address_id or 0),
        address_snapshot=dict(row.address_snapshot or {}),
        lines=list(row.lines or []),
        subtotal=row.subtotal,
        shipping=row.shipping,
        tax=row.tax,
        payment_provider=row.payment_provider,
        external_order_id=row.external_order_id,
        redirect_url=row.redirect_url,
        provider_payload=dict(row.provider_payload or {}),
        reservations=list(row.reservations or []),
        order_id=int(row.order_id or 0),
        active=row.active,
    )


def checkout_session_to_model(entity: CheckoutSession) -> CheckoutSessionModel:
    return CheckoutSessionModel(
        **_with_id(
            {
                "reference": entity.reference,
                "created_at": entity.created_at,
                "customer_name": entity.customer_name,
                "customer_email": entity.customer_email,
                "customer_phone": entity.customer_phone,
                "address_id": int(entity.address_id or 0),
                "address_snapshot": dict(entity.address_snapshot or {}),
                "lines": list(entity.lines or []),
                "subtotal": entity.subtotal,
                "shipping": entity.shipping,
                "tax": entity.tax,
                "total": entity.total,
                "status": entity.status,
                "payment_provider": entity.payment_provider,
                "external_order_id": entity.external_order_id,
                "redirect_url": entity.redirect_url,
                "provider_payload": dict(entity.provider_payload or {}),
                "reservations": list(entity.reservations or []),
                "order_id": int(entity.order_id) or None,
                "active": entity.active,
            },
            entity.id,
        )
    )
