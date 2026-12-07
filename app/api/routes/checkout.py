from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.deps import (
    get_audit_log_repo,
    get_checkout_session_repo,
    get_inventory_repo,
    get_order_repo,
    get_order_status_repo,
    get_setting_repo,
)
from app.core.config import get_settings
from app.domain.payment_gateways import get_payment_gateway
from app.schemas.checkout import (
    CheckoutCompleteRequest,
    CheckoutCompleteResponse,
    CheckoutStatusResponse,
)
from app.services.checkout_service import CheckoutService, _setting_truthy
from app.services.inventory_service import InventoryService
from app.services.payment_gateway_flex import PaymentGatewayFlexClient

router = APIRouter(prefix="/checkout", tags=["checkout"])


def get_checkout_service(
    inventory_repo=Depends(get_inventory_repo),
    order_repo=Depends(get_order_repo),
    checkout_sessions=Depends(get_checkout_session_repo),
    order_statuses=Depends(get_order_status_repo),
    settings_repo=Depends(get_setting_repo),
    audit_repo=Depends(get_audit_log_repo),
) -> CheckoutService:
    return CheckoutService(
        InventoryService(inventory_repo),
        order_repo,
        checkout_sessions=checkout_sessions,
        order_statuses=order_statuses,
        settings_repo=settings_repo,
        audit_repo=audit_repo,
        app_settings=get_settings(),
    )


@router.post("/complete", response_model=CheckoutCompleteResponse)
def complete_checkout(
    payload: CheckoutCompleteRequest,
    service: CheckoutService = Depends(get_checkout_service),
) -> CheckoutCompleteResponse:
    """
    Start checkout: creates an Order only when payment is final (simulated or webhook paid).
    With gateway on, creates a pending checkout_session and returns a payment session.
    """
    try:
        return service.complete(payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/sessions/{reference}", response_model=CheckoutStatusResponse)
def checkout_session_status(
    reference: str,
    service: CheckoutService = Depends(get_checkout_service),
) -> CheckoutStatusResponse:
    """Poll checkout/order status by business reference (return URL)."""
    try:
        return service.get_status(reference, reconcile=True)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _flex_client_from_settings(settings_repo) -> PaymentGatewayFlexClient:
    gateway = get_payment_gateway("checkout_flex")
    sandbox = True
    if gateway:
        sandbox = _setting_truthy(settings_repo, gateway.sandbox_setting_key, default=True)
    return PaymentGatewayFlexClient(get_settings(), sandbox=sandbox)


@router.post("/webhooks/confirm")
async def webhook_confirm(
    request: Request,
    service: CheckoutService = Depends(get_checkout_service),
    settings_repo=Depends(get_setting_repo),
    apikey: str | None = Header(default=None, alias="Apikey"),
):
    payload = await request.json()
    reference_id = str(payload.get("reference_id") or "")
    order_id = str(payload.get("order_id") or "")
    client = _flex_client_from_settings(settings_repo)
    if not client.validate_webhook_apikey(apikey or "", reference_id, order_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Apikey")
    try:
        service.mark_paid(reference_id=reference_id, external_order_id=order_id, payload=payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return {"status": "ok"}


@router.post("/webhooks/reject")
async def webhook_reject(
    request: Request,
    service: CheckoutService = Depends(get_checkout_service),
    settings_repo=Depends(get_setting_repo),
    apikey: str | None = Header(default=None, alias="Apikey"),
):
    payload = await request.json()
    reference_id = str(payload.get("reference_id") or "")
    order_id = str(payload.get("order_id") or "")
    client = _flex_client_from_settings(settings_repo)
    if not client.validate_webhook_apikey(apikey or "", reference_id, order_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Apikey")
    try:
        service.mark_rejected(reference_id=reference_id, external_order_id=order_id, payload=payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"status": "ok"}


async def payment_reconcile_loop() -> None:
    """Background poll of pending Klap orders when the confirm webhook does not arrive."""
    import asyncio
    import logging

    from app.api.deps import (
        get_audit_log_repo,
        get_checkout_session_repo,
        get_inventory_repo,
        get_order_repo,
        get_order_status_repo,
        get_setting_repo,
    )
    from app.core.config import get_settings
    from app.services.checkout_service import CheckoutService
    from app.services.inventory_service import InventoryService

    log = logging.getLogger(__name__)
    while True:
        seconds = max(0, int(get_settings().payment_status_poll_seconds or 0))
        if seconds <= 0:
            return
        await asyncio.sleep(seconds)
        try:
            service = CheckoutService(
                InventoryService(get_inventory_repo()),
                get_order_repo(),
                checkout_sessions=get_checkout_session_repo(),
                order_statuses=get_order_status_repo(),
                settings_repo=get_setting_repo(),
                audit_repo=get_audit_log_repo(),
                app_settings=get_settings(),
            )
            updated = service.reconcile_pending_sessions()
            if updated:
                log.info("klap reconcile updated %s checkout session(s)", updated)
        except Exception:
            log.exception("klap reconcile failed")
