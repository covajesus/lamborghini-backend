from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import (
    get_current_admin,
    get_inventory_repo,
    get_order_repo,
    get_order_status_repo,
    get_setting_repo,
)
from app.domain.entities import AdminUser
from app.schemas.order import OrderRead, OrderStatusRead, OrderStatusUpdate
from app.core.config import get_settings
from app.domain.payment_gateways import get_payment_gateway
from app.services.checkout_service import _setting_truthy
from app.services.email_service import EmailService
from app.services.inventory_service import InventoryService
from app.services.order_fulfillment_service import OrderFulfillmentService
from app.services.order_receipt_service import save_order_receipt
from app.services.payment_gateway_flex import PaymentGatewayFlexClient

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/statuses", response_model=list[OrderStatusRead])
def list_order_statuses(
    repo=Depends(get_order_status_repo),
    _: AdminUser = Depends(get_current_admin),
) -> list[OrderStatusRead]:
    return [OrderStatusRead.model_validate(item, from_attributes=True) for item in repo.list()]


@router.get("", response_model=list[OrderRead])
def list_orders(
    repo=Depends(get_order_repo),
    _: AdminUser = Depends(get_current_admin),
) -> list[OrderRead]:
    return [OrderRead.model_validate(item, from_attributes=True) for item in repo.list()]


def _refund_klap_order(external_order_id: str, settings_repo) -> dict:
    gateway = get_payment_gateway("checkout_flex")
    sandbox = True
    if gateway is not None:
        sandbox = _setting_truthy(settings_repo, gateway.sandbox_setting_key, default=True)
    return PaymentGatewayFlexClient(get_settings(), sandbox=sandbox).refund_order(external_order_id)


def get_order_fulfillment_service(
    orders=Depends(get_order_repo),
    statuses=Depends(get_order_status_repo),
    inventory_repo=Depends(get_inventory_repo),
    settings_repo=Depends(get_setting_repo),
) -> OrderFulfillmentService:
    return OrderFulfillmentService(
        orders,
        statuses,
        InventoryService(inventory_repo),
        email=EmailService(),
        refund_gateway=lambda external_order_id: _refund_klap_order(external_order_id, settings_repo),
    )


@router.patch("/{order_id}/status", response_model=OrderRead)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    service: OrderFulfillmentService = Depends(get_order_fulfillment_service),
    _: AdminUser = Depends(get_current_admin),
) -> OrderRead:
    try:
        item = service.change_status(order_id, payload.status_code)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return OrderRead.model_validate(item, from_attributes=True)


@router.post("/{order_id}/return", response_model=OrderRead)
def return_order(
    order_id: int,
    service: OrderFulfillmentService = Depends(get_order_fulfillment_service),
    _: AdminUser = Depends(get_current_admin),
) -> OrderRead:
    try:
        item = service.return_order(order_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return OrderRead.model_validate(item, from_attributes=True)


@router.post("/{order_id}/receipt", response_model=OrderRead)
async def upload_order_receipt(
    order_id: int,
    file: UploadFile = File(...),
    repo=Depends(get_order_repo),
    _: AdminUser = Depends(get_current_admin),
) -> OrderRead:
    content = await file.read()
    try:
        item = save_order_receipt(repo, order_id, file.filename or "", content)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return OrderRead.model_validate(item, from_attributes=True)


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: int,
    repo=Depends(get_order_repo),
    _: AdminUser = Depends(get_current_admin),
) -> OrderRead:
    item = repo.get_by_id(order_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return OrderRead.model_validate(item, from_attributes=True)
