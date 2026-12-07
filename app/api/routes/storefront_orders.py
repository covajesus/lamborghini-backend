from fastapi import APIRouter, Depends, Query

from app.api.deps import get_order_repo
from app.schemas.order import StorefrontOrderLineRead, StorefrontOrderRead

router = APIRouter(prefix="/storefront", tags=["storefront"])


def _line_read(line: dict) -> StorefrontOrderLineRead:
    qty = int(line.get("qty") or 0)
    unit_price = int(line.get("unit_price") or 0)
    line_total = int(line.get("line_total") or (qty * unit_price))
    return StorefrontOrderLineRead(
        name=str(line.get("name") or ""),
        qty=qty,
        unit_price=unit_price,
        line_total=line_total,
    )


@router.get("/orders", response_model=list[StorefrontOrderRead])
def list_storefront_orders(
    email: str = Query(..., min_length=3, max_length=160),
    repo=Depends(get_order_repo),
) -> list[StorefrontOrderRead]:
    """
    Orders placed with this customer email.

    @param email: Storefront session email
    @return: Orders newest first, without gateway secrets
    """
    rows = []
    for item in repo.list_by_email(email):
        code = item.status_code or item.status
        rows.append(
            StorefrontOrderRead(
                reference=item.reference,
                created_at=item.created_at,
                total=int(item.total or 0),
                status=code,
                status_name=item.status_name or code,
                lines=[_line_read(line) for line in (item.lines or []) if isinstance(line, dict)],
            )
        )
    return rows
