from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.api.deps import get_order_repo
from app.schemas.order import StorefrontOrderLineRead, StorefrontOrderRead
from app.services.order_receipt_service import receipt_file

router = APIRouter(prefix="/storefront", tags=["storefront"])


def _address_line(snapshot: dict) -> str:
    if not isinstance(snapshot, dict):
        return ""
    parts = [snapshot.get("street"), snapshot.get("commune_name"), snapshot.get("region_name")]
    return ", ".join(str(part).strip() for part in parts if str(part or "").strip())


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
                customer_name=item.customer_name or "",
                customer_phone=item.customer_phone or "",
                address_line=_address_line(item.address_snapshot),
                subtotal=int(item.subtotal or 0),
                shipping=int(item.shipping or 0),
                tax=int(item.tax or 0),
                total=int(item.total or 0),
                status=code,
                status_name=item.status_name or code,
                status_color_tip=item.status_color_tip or "info",
                has_receipt=bool(item.has_receipt),
                lines=[_line_read(line) for line in (item.lines or []) if isinstance(line, dict)],
            )
        )
    return rows


@router.get("/orders/{reference}/receipt")
def download_storefront_receipt(
    reference: str,
    email: str = Query(..., min_length=3, max_length=160),
    repo=Depends(get_order_repo),
) -> FileResponse:
    """
    Download the boleta uploaded by the admin for this customer order.

    @param reference: Order reference
    @param email: Storefront session email
    @return: Receipt file
    """
    item = repo.get_by_reference(reference)
    if not item or not item.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    if item.customer_email.strip().lower() != email.strip().lower():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    path = receipt_file(item)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    return FileResponse(path, filename=f"boleta-{item.reference}{path.suffix}")
