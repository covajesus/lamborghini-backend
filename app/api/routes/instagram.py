"""Instagram / Meta CRM routes (OAuth, status, webhooks)."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.api.deps import get_current_admin, get_setting_repo
from app.core.config import get_settings
from app.domain.entities import AdminUser, Setting
from app.schemas.instagram import (
    InstagramAuthUrlRead,
    InstagramPageTokenConnect,
    InstagramReplyBody,
    InstagramSetupUpdate,
    InstagramStatusRead,
)
from app.services import instagram_inbox as inbox
from app.services import instagram_meta as ig

router = APIRouter(prefix="/instagram", tags=["instagram"])


def _upsert_setting(repo, *, key: str, label: str, value: str) -> None:
    rows = list(repo.list() or [])
    existing = next((item for item in rows if item.key == key), None)
    if existing and existing.id is not None:
        repo.update(existing.id, value=value, label=label, group="meta", active=True)
        return
    repo.create(
        Setting(
            key=key,
            label=label,
            value=value,
            group="meta",
            active=True,
        )
    )


@router.get("/status", response_model=InstagramStatusRead)
def instagram_status(
    settings_repo=Depends(get_setting_repo),
    _: AdminUser = Depends(get_current_admin),
) -> InstagramStatusRead:
    return InstagramStatusRead.model_validate(ig.connection_status(settings_repo, get_settings()))


@router.put("/setup", response_model=InstagramStatusRead)
def update_instagram_setup(
    payload: InstagramSetupUpdate,
    settings_repo=Depends(get_setting_repo),
    _: AdminUser = Depends(get_current_admin),
) -> InstagramStatusRead:
    app_id = payload.app_id.strip()
    app_secret = payload.app_secret.strip()
    config_id = payload.config_id.strip() or get_settings().meta_instagram_config_id.strip()
    verify_token = payload.verify_token.strip()
    page_id = payload.page_id.strip()

    if app_id:
        _upsert_setting(
            settings_repo,
            key=ig.SETTING_APP_ID,
            label="Meta App ID",
            value=app_id,
        )
    if app_secret:
        _upsert_setting(
            settings_repo,
            key=ig.SETTING_APP_SECRET,
            label="Meta App Secret",
            value=app_secret,
        )
    if config_id:
        _upsert_setting(
            settings_repo,
            key=ig.SETTING_CONFIG_ID,
            label="Instagram configuration ID",
            value=config_id,
        )
    if verify_token:
        _upsert_setting(
            settings_repo,
            key=ig.SETTING_VERIFY_TOKEN,
            label="Meta webhook verify token",
            value=verify_token,
        )
    if page_id:
        _upsert_setting(
            settings_repo,
            key=ig.SETTING_PAGE_ID,
            label="Facebook Page ID",
            value=page_id,
        )
    return InstagramStatusRead.model_validate(ig.connection_status(settings_repo, get_settings()))


@router.get("/auth-url", response_model=InstagramAuthUrlRead)
def instagram_auth_url(
    settings_repo=Depends(get_setting_repo),
    _: AdminUser = Depends(get_current_admin),
) -> InstagramAuthUrlRead:
    try:
        return InstagramAuthUrlRead(url=ig.build_auth_url(settings_repo=settings_repo, settings=get_settings()))
    except ig.InstagramConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/callback")
async def instagram_callback(
    code: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    settings_repo=Depends(get_setting_repo),
) -> RedirectResponse:
    cfg = get_settings()
    admin = (cfg.meta_admin_redirect or "").rstrip("/") or "https://admin.lamborghinichile.cl/settings"
    if error:
        qs = urlencode({"connected": "0", "error": error_description or error})
        return RedirectResponse(f"{admin}?{qs}")
    if not code:
        qs = urlencode({"connected": "0", "error": "missing_code"})
        return RedirectResponse(f"{admin}?{qs}")
    try:
        await ig.exchange_code_and_connect(code, settings_repo=settings_repo, settings=cfg)
        qs = urlencode({"connected": "1"})
        return RedirectResponse(f"{admin}?{qs}")
    except (ig.InstagramConfigError, ig.InstagramError) as exc:
        qs = urlencode({"connected": "0", "error": str(exc)[:300]})
        return RedirectResponse(f"{admin}?{qs}")


@router.delete("/disconnect")
def instagram_disconnect(_: AdminUser = Depends(get_current_admin)) -> dict[str, bool]:
    ig.clear_connection()
    return {"ok": True}


@router.post("/connect-page-token", response_model=InstagramStatusRead)
async def connect_instagram_page_token(
    payload: InstagramPageTokenConnect,
    settings_repo=Depends(get_setting_repo),
    _: AdminUser = Depends(get_current_admin),
) -> InstagramStatusRead:
    try:
        await ig.connect_with_page_token(
            page_id=payload.page_id,
            page_access_token=payload.page_access_token,
            ig_user_id=payload.ig_user_id,
            ig_username=payload.ig_username,
        )
    except ig.InstagramConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ig.InstagramError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return InstagramStatusRead.model_validate(ig.connection_status(settings_repo, get_settings()))


@router.post("/subscribe-webhooks")
async def subscribe_webhooks(
    _: AdminUser = Depends(get_current_admin),
) -> dict:
    try:
        return await ig.subscribe_page_webhooks()
    except ig.InstagramConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ig.InstagramError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/webhook")
def verify_webhook(
    request: Request,
    settings_repo=Depends(get_setting_repo),
) -> Response:
    params = request.query_params
    challenge = ig.verify_webhook_challenge(
        mode=str(params.get("hub.mode") or ""),
        token=str(params.get("hub.verify_token") or ""),
        challenge=str(params.get("hub.challenge") or ""),
        settings_repo=settings_repo,
        settings=get_settings(),
    )
    if challenge is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Webhook verification failed")
    return Response(content=challenge, media_type="text/plain")


@router.get("/inbox")
def get_inbox(
    type: str | None = Query(default=None, alias="type"),
    item_status: str | None = Query(default=None, alias="status"),
    _: AdminUser = Depends(get_current_admin),
) -> dict:
    items = inbox.list_inbox_page(item_type=type, status=item_status)
    return {"items": items, "count": len(items)}


@router.get("/inbox/thread/{peer_id}")
def get_inbox_thread(peer_id: str, _: AdminUser = Depends(get_current_admin)) -> dict:
    item = inbox.get_dm_thread_by_peer(peer_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversación no encontrada")
    payload = dict(item)
    payload["conversation"] = inbox.conversation_turns(item)
    payload["peer_id"] = peer_id
    return payload


@router.delete("/inbox/thread/{peer_id}")
def remove_inbox_thread(peer_id: str, _: AdminUser = Depends(get_current_admin)) -> dict:
    try:
        return inbox.delete_dm_thread_local(peer_id)
    except ig.InstagramError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inbox/{item_id}")
def get_inbox_item(item_id: str, _: AdminUser = Depends(get_current_admin)) -> dict:
    item = inbox.get_inbox_item(item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")
    payload = dict(item)
    payload["conversation"] = inbox.conversation_turns(item)
    return payload


@router.delete("/inbox/{item_id}")
def remove_inbox_item(item_id: str, _: AdminUser = Depends(get_current_admin)) -> dict[str, bool]:
    if not inbox.delete_inbox_item_local(item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")
    return {"ok": True}


@router.post("/inbox/{item_id}/reply")
async def reply_inbox_item(
    item_id: str,
    body: InstagramReplyBody,
    _: AdminUser = Depends(get_current_admin),
) -> dict:
    try:
        return await inbox.send_inbox_reply(item_id, body.message, source="human")
    except ig.InstagramConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ig.InstagramError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/sync-inbox")
async def sync_inbox(_: AdminUser = Depends(get_current_admin)) -> dict:
    warning = None
    try:
        comments = await inbox.sync_recent_comments()
    except ig.InstagramConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ig.InstagramError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    try:
        messages = await inbox.sync_recent_messages()
    except ig.InstagramError as exc:
        messages = []
        warning = str(exc)
    return {
        "comments": len(comments),
        "messages": len(messages),
        "synced": len(comments) + len(messages),
        "warning": warning,
    }


@router.post("/webhook")
async def receive_webhook(payload: dict) -> dict[str, bool]:
    try:
        await inbox.process_webhook_payload(payload)
    except Exception:  # noqa: BLE001
        import logging

        logging.getLogger(__name__).exception("instagram webhook processing failed")
    return {"ok": True}
