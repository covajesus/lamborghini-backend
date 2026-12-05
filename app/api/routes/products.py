from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import get_audit_log_service, get_current_admin, get_product_service
from app.api.routes.audit_logs import client_ip
from app.domain.entities import AdminUser, Audience, Product
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.services.audit_log_service import AuditLogService
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


def to_read(product: Product) -> ProductRead:
    """
    Map a domain Product to the API response schema.

    @param product: Domain Product entity
    @return: ProductRead response DTO
    """
    return ProductRead.model_validate(product, from_attributes=True)


@router.get("", response_model=list[ProductRead])
def list_products(
    audience: Audience | None = Query(default=None),
    include_inactive: bool = Query(default=False),
    service: ProductService = Depends(get_product_service),
) -> list[ProductRead]:
    return [to_read(item) for item in service.list_products(audience, include_inactive=include_inactive)]


@router.get("/by-slug/{slug}", response_model=ProductRead)
def get_by_slug(slug: str, service: ProductService = Depends(get_product_service)) -> ProductRead:
    try:
        return to_read(service.get_by_slug(slug))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found") from exc


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: str, service: ProductService = Depends(get_product_service)) -> ProductRead:
    try:
        return to_read(service.get_product(product_id))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found") from exc


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    service: ProductService = Depends(get_product_service),
    audit: AuditLogService = Depends(get_audit_log_service),
) -> ProductRead:
    try:
        created = service.create_product(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    audit.record(
        action="create",
        resource_type="products",
        resource_id=created.id,
        summary=f"Created product {created.name}",
        actor=admin,
        metadata={"slug": created.slug},
        ip_address=client_ip(request),
    )
    return to_read(created)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: str,
    payload: ProductUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    service: ProductService = Depends(get_product_service),
    audit: AuditLogService = Depends(get_audit_log_service),
) -> ProductRead:
    changes = payload.model_dump(exclude_unset=True)
    try:
        updated = service.update_product(product_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found") from exc
    audit.record(
        action="update",
        resource_type="products",
        resource_id=product_id,
        summary=f"Updated product {updated.name}",
        actor=admin,
        metadata={"fields": sorted(changes.keys())},
        ip_address=client_ip(request),
    )
    return to_read(updated)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: str,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    service: ProductService = Depends(get_product_service),
    audit: AuditLogService = Depends(get_audit_log_service),
) -> None:
    try:
        service.delete_product(product_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found") from exc
    audit.record(
        action="delete",
        resource_type="products",
        resource_id=product_id,
        summary=f"Soft-deleted product {product_id} (and linked inventory/reviews)",
        actor=admin,
        metadata={"soft_delete": True},
        ip_address=client_ip(request),
    )
