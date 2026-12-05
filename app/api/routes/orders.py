from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_admin, get_order_repo
from app.domain.entities import AdminUser
from app.schemas.order import OrderRead

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=list[OrderRead])
def list_orders(
    repo=Depends(get_order_repo),
    _: AdminUser = Depends(get_current_admin),
) -> list[OrderRead]:
    return [OrderRead.model_validate(item, from_attributes=True) for item in repo.list()]


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: str,
    repo=Depends(get_order_repo),
    _: AdminUser = Depends(get_current_admin),
) -> OrderRead:
    item = repo.get_by_id(order_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return OrderRead.model_validate(item, from_attributes=True)
