"""Meta Instagram connection: OAuth, token store, webhook verification."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_read_user_content",
    "pages_manage_posts",
    "pages_manage_engagement",
    "instagram_basic",
    "instagram_manage_comments",
    "instagram_manage_messages",
    "instagram_content_publish",
    "pages_manage_metadata",
    "pages_messaging",
    "business_management",
]

MESSAGE_WEBHOOK_FIELDS = (
    "messages",
    "messaging_postbacks",
    "message_reads",
    "messaging_referrals",
    "message_reactions",
    "message_echoes",
)

SETTING_APP_ID = "meta_app_id"
SETTING_APP_SECRET = "meta_app_secret"
SETTING_CONFIG_ID = "meta_instagram_config_id"
SETTING_VERIFY_TOKEN = "meta_webhook_verify_token"


class InstagramConfigError(Exception):
    """Missing Meta credentials or connection."""


class InstagramError(Exception):
    """Graph API or OAuth failure."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.details = details


def _uploads_root() -> Path:
    return Path(__file__).resolve().parents[2] / "uploads"


def connection_path() -> Path:
    return _uploads_root() / "cache" / "instagram_connection.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _graph_base(settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    version = (cfg.graph_api_version or "v21.0").strip() or "v21.0"
    return f"https://graph.facebook.com/{version}"


def _setting_map(settings_repo) -> dict[str, str]:
    if settings_repo is None:
        return {}
    return {
        str(item.key): str(item.value or "")
        for item in (settings_repo.list() or [])
        if getattr(item, "key", None)
    }


def resolve_meta_credentials(settings_repo=None, settings: Settings | None = None) -> dict[str, str]:
    """
    Merge admin settings with .env defaults for Meta credentials.

    @param settings_repo: Optional settings repository
    @param settings: App settings
    @return: app_id, app_secret, config_id, verify_token, redirect_uri, admin_redirect
    """
    cfg = settings or get_settings()
    stored = _setting_map(settings_repo)
    return {
        "app_id": (stored.get(SETTING_APP_ID) or cfg.meta_app_id or "").strip(),
        "app_secret": (stored.get(SETTING_APP_SECRET) or cfg.meta_app_secret or "").strip(),
        "config_id": (stored.get(SETTING_CONFIG_ID) or cfg.meta_instagram_config_id or "").strip(),
        "verify_token": (stored.get(SETTING_VERIFY_TOKEN) or cfg.meta_webhook_verify_token or "").strip(),
        "redirect_uri": (cfg.meta_redirect_uri or "").strip(),
        "admin_redirect": (cfg.meta_admin_redirect or "").strip(),
    }


def meta_configured(settings_repo=None, settings: Settings | None = None) -> bool:
    creds = resolve_meta_credentials(settings_repo, settings)
    return bool(creds["app_id"] and creds["app_secret"])


def load_connection() -> dict[str, Any] | None:
    path = connection_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) and data.get("page_access_token") else None


def save_connection(data: dict[str, Any]) -> None:
    path = connection_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def clear_connection() -> None:
    path = connection_path()
    if path.exists():
        path.unlink()


def connection_status(settings_repo=None, settings: Settings | None = None) -> dict[str, Any]:
    cfg = settings or get_settings()
    creds = resolve_meta_credentials(settings_repo, cfg)
    conn = load_connection()
    configured = bool(creds["app_id"] and creds["app_secret"])
    return {
        "meta_configured": configured,
        "connected": bool(conn),
        "page_id": (conn or {}).get("page_id"),
        "page_name": (conn or {}).get("page_name"),
        "ig_user_id": (conn or {}).get("ig_user_id"),
        "ig_username": (conn or {}).get("ig_username"),
        "connected_at": (conn or {}).get("connected_at"),
        "app_id": creds["app_id"],
        "config_id": creds["config_id"],
        "has_app_secret": bool(creds["app_secret"]),
        "verify_token_set": bool(creds["verify_token"]),
        "redirect_uri": creds["redirect_uri"],
        "webhook_url": f"{cfg.public_api_base_url.rstrip('/')}/instagram/webhook",
        "login_url": build_auth_url(settings_repo=settings_repo, settings=cfg) if configured else "",
        "hint": None
        if configured
        else "Completa el App ID y el App Secret de Meta (paso 1).",
    }


def build_auth_url(
    *,
    state: str | None = None,
    settings_repo=None,
    settings: Settings | None = None,
) -> str:
    cfg = settings or get_settings()
    creds = resolve_meta_credentials(settings_repo, cfg)
    if not creds["app_id"] or not creds["app_secret"]:
        raise InstagramConfigError(
            "Meta no está configurado. Guarda META App ID y App Secret."
        )
    if not creds["redirect_uri"]:
        raise InstagramConfigError("Falta META_REDIRECT_URI en el servidor.")
    version = (cfg.graph_api_version or "v21.0").strip() or "v21.0"
    params: dict[str, str] = {
        "client_id": creds["app_id"],
        "redirect_uri": creds["redirect_uri"],
        "response_type": "code",
        "auth_type": "rerequest",
        "state": state or str(uuid.uuid4()),
    }
    config_id = creds["config_id"] or (cfg.meta_instagram_config_id or "").strip()
    if not config_id:
        raise InstagramConfigError(
            "Falta el identificador de configuración (config_id) de Instagram."
        )
    params["config_id"] = config_id
    return f"https://www.facebook.com/{version}/dialog/oauth?{urlencode(params)}"


async def _graph_get(path: str, token: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    query = dict(params or {})
    query["access_token"] = token
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.get(f"{_graph_base()}{path}", params=query)
    data = response.json() if response.content else {}
    if response.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
        err = (data or {}).get("error") or {}
        message = err.get("message") if isinstance(err, dict) else f"Graph GET {path} falló"
        raise InstagramError(str(message or f"Graph GET {path} falló"), details=data)
    return data if isinstance(data, dict) else {}


async def _graph_post(path: str, token: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = {**payload, "access_token": token}
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(f"{_graph_base()}{path}", data=body)
    data = response.json() if response.content else {}
    if response.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
        err = (data or {}).get("error") or {}
        message = err.get("message") if isinstance(err, dict) else f"Graph POST {path} falló"
        raise InstagramError(str(message or f"Graph POST {path} falló"), details=data)
    return data if isinstance(data, dict) else {}


async def exchange_code_and_connect(
    code: str,
    *,
    settings_repo=None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    creds = resolve_meta_credentials(settings_repo, cfg)
    if not creds["app_id"] or not creds["app_secret"]:
        raise InstagramConfigError("Meta no configurado")

    async with httpx.AsyncClient(timeout=45.0) as client:
        token_resp = await client.get(
            f"{_graph_base(cfg)}/oauth/access_token",
            params={
                "client_id": creds["app_id"],
                "client_secret": creds["app_secret"],
                "redirect_uri": creds["redirect_uri"],
                "code": code,
            },
        )
        short = token_resp.json() if token_resp.content else {}
        if token_resp.status_code >= 400 or (isinstance(short, dict) and short.get("error")):
            raise InstagramError("No se pudo canjear el code OAuth", details=short)
        user_token = short.get("access_token") if isinstance(short, dict) else None
        if not user_token:
            raise InstagramError("Token de usuario vacío", details=short)

        long_resp = await client.get(
            f"{_graph_base(cfg)}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": creds["app_id"],
                "client_secret": creds["app_secret"],
                "fb_exchange_token": user_token,
            },
        )
        long_data = long_resp.json() if long_resp.content else {}
        long_token = (
            long_data.get("access_token") if isinstance(long_data, dict) else None
        ) or user_token

    page_fields = "id,name,access_token,instagram_business_account{id,username}"
    page_list = await _list_facebook_pages(long_token, fields=page_fields)
    chosen = next((page for page in page_list if page.get("instagram_business_account")), None)
    if not chosen and page_list:
        chosen = page_list[0]

    if chosen:
        ig = chosen.get("instagram_business_account") or {}
        if not ig.get("id"):
            raise InstagramError(
                "Tu Facebook Page no tiene Instagram profesional vinculado. "
                "En Meta Business Suite → Configuración → Cuentas de Instagram, "
                "vincula la cuenta a esa Page y vuelve a conectar.",
                details=chosen,
            )
        conn = {
            "page_id": chosen.get("id"),
            "page_name": chosen.get("name"),
            "page_access_token": chosen.get("access_token"),
            "user_access_token": long_token,
            "ig_user_id": ig.get("id"),
            "ig_username": ig.get("username"),
            "connected_at": _now_iso(),
            "auth_mode": "facebook_page",
        }
        save_connection(conn)
        try:
            await subscribe_page_webhooks(conn)
        except InstagramError as exc:
            logger.warning("webhook subscribe after connect failed: %s", exc)
        return conn

    ig_direct = await _instagram_user_from_token(long_token, cfg)
    if ig_direct:
        conn = {
            "page_id": "",
            "page_name": "",
            "page_access_token": long_token,
            "user_access_token": long_token,
            "ig_user_id": ig_direct.get("user_id") or ig_direct.get("id"),
            "ig_username": ig_direct.get("username"),
            "connected_at": _now_iso(),
            "auth_mode": "instagram_login",
        }
        save_connection(conn)
        return conn

    raise InstagramError(
        "No se encontró una Facebook Page con Instagram. "
        "1) Crea o usa una Facebook Page. "
        "2) Pasa Instagram a cuenta profesional. "
        "3) Vincúlala a la Page en Meta Business Suite. "
        "4) En la configuración de login de Meta, agrega esa Page como activo. "
        "5) Inicia sesión con un Facebook que sea administrador de la Page."
    )


async def _list_facebook_pages(token: str, *, fields: str) -> list[dict[str, Any]]:
    """Collect Pages from /me/accounts (and nested me.accounts if needed)."""
    collected: list[dict[str, Any]] = []
    try:
        pages = await _graph_get("/me/accounts", token, {"fields": fields, "limit": 100})
        collected.extend(pages.get("data") or [])
    except InstagramError as exc:
        logger.warning("me/accounts failed: %s", exc)

    if collected:
        return collected

    try:
        me = await _graph_get("/me", token, {"fields": f"id,name,accounts{{{fields}}}"})
        nested = ((me.get("accounts") or {}).get("data")) or []
        collected.extend(nested)
    except InstagramError as exc:
        logger.warning("me?fields=accounts failed: %s", exc)
    return collected


async def _instagram_user_from_token(token: str, settings: Settings) -> dict[str, Any] | None:
    """
    Fallback when Login for Business returns an Instagram-scoped token without Pages.
    """
    version = (settings.graph_api_version or "v21.0").strip() or "v21.0"
    url = f"https://graph.instagram.com/{version}/me"
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.get(
                url,
                params={
                    "fields": "user_id,username,name,account_type",
                    "access_token": token,
                },
            )
        data = response.json() if response.content else {}
        if response.status_code >= 400 or not isinstance(data, dict) or data.get("error"):
            return None
        if data.get("user_id") or data.get("id") or data.get("username"):
            return data
    except Exception as exc:  # noqa: BLE001
        logger.warning("instagram me fallback failed: %s", exc)
    return None


async def subscribe_page_webhooks(conn: dict[str, Any] | None = None) -> dict[str, Any]:
    current = conn or load_connection()
    if not current:
        raise InstagramConfigError("Instagram no está conectado.")
    page_id = current.get("page_id")
    token = current.get("page_access_token")
    if not page_id or not token:
        raise InstagramConfigError("Falta la página de Facebook conectada.")
    result = await _graph_post(
        f"/{page_id}/subscribed_apps",
        token,
        {"subscribed_fields": ",".join(MESSAGE_WEBHOOK_FIELDS)},
    )
    return {"ok": True, "result": result}


def verify_webhook_challenge(
    *,
    mode: str,
    token: str,
    challenge: str,
    settings_repo=None,
    settings: Settings | None = None,
) -> str | None:
    creds = resolve_meta_credentials(settings_repo, settings)
    expected = creds["verify_token"]
    if mode == "subscribe" and expected and token == expected:
        return challenge
    return None
