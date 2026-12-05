from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_audit_log_service, get_current_admin, get_inventory_repo
from app.api.routes.audit_logs import client_ip
from app.domain.entities import AdminUser
from app.schemas.admin_resources import InventoryCreate, InventoryRead, InventoryUpdate
from app.services.audit_log_service import AuditLogService
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["inventory"])


def get_inventory_service(repo=Depends(get_inventory_repo)) -> InventoryService:
    """
    @param repo: Inventory repository
    @return: Inventory service
    """
    return InventoryService(repo)


@router.get("", response_model=list[InventoryRead])
def list_inventory(
    service: InventoryService = Depends(get_inventory_service),
    _: object = Depends(get_current_admin),
):
    return [InventoryRead.model_validate(item, from_attributes=True) for item in service.list_items()]


@router.get("/{item_id}", response_model=InventoryRead)
def get_inventory(
    item_id: str,
    service: InventoryService = Depends(get_inventory_service),
    _: object = Depends(get_current_admin),
):
    item = service.get_item(item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return InventoryRead.model_validate(item, from_attributes=True)


@router.post("", response_model=InventoryRead, status_code=status.HTTP_201_CREATED)
def create_inventory(
    payload: InventoryCreate,
    request: Request,
    service: InventoryService = Depends(get_inventory_service),
    admin: AdminUser = Depends(get_current_admin),
    audit: AuditLogService = Depends(get_audit_log_service),
):
    try:
        created = service.create_item(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    audit.record(
        action="create",
        resource_type="inventory",
        resource_id=created.id,
        summary=f"Created inventory SKU {created.sku}",
        actor=admin,
        metadata={"sku": created.sku, "quantity": created.quantity, "warehouse": created.warehouse},
        ip_address=client_ip(request),
    )
    return InventoryRead.model_validate(created, from_attributes=True)


@router.patch("/{item_id}", response_model=InventoryRead)
def update_inventory(
    item_id: str,
    payload: InventoryUpdate,
    request: Request,
    service: InventoryService = Depends(get_inventory_service),
    admin: AdminUser = Depends(get_current_admin),
    audit: AuditLogService = Depends(get_audit_log_service),
):
    changes = payload.model_dump(exclude_unset=True)
    try:
        updated = service.update_item(item_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    action = "update"
    if changes.get("incoming_quantity"):
        action = "stock_in"
    elif changes.get("outgoing_quantity"):
        action = "stock_out"
    audit.record(
        action=action,
        resource_type="inventory",
        resource_id=item_id,
        summary=f"Updated inventory {updated.sku} (qty {updated.quantity})",
        actor=admin,
        metadata={"fields": sorted(changes.keys()), "quantity": updated.quantity},
        ip_address=client_ip(request),
    )
    return InventoryRead.model_validate(updated, from_attributes=True)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_inventory(
    item_id: str,
    request: Request,
    service: InventoryService = Depends(get_inventory_service),
    admin: AdminUser = Depends(get_current_admin),
    audit: AuditLogService = Depends(get_audit_log_service),
):
    try:
        service.delete_item(item_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found") from exc
    audit.record(
        action="delete",
        resource_type="inventory",
        resource_id=item_id,
        summary=f"Deleted inventory item {item_id}",
        actor=admin,
        ip_address=client_ip(request),
    )
