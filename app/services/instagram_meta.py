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
SETTING_PAGE_ID = "meta_facebook_page_id"
SETTING_IG_USER_ID = "meta_instagram_user_id"
DEFAULT_IG_USER_ID = "17841466083721856"
DEFAULT_IG_USERNAME = "lamborghinichile"
DEFAULT_PAGE_ID = "1525110467347200"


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
        "page_id": (
            stored.get(SETTING_PAGE_ID)
            or getattr(cfg, "meta_facebook_page_id", "")
            or DEFAULT_PAGE_ID
        ).strip(),
        "ig_user_id": (stored.get(SETTING_IG_USER_ID) or DEFAULT_IG_USER_ID).strip(),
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
        "preferred_page_id": creds["page_id"],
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

    preferred_page = (creds.get("page_id") or DEFAULT_PAGE_ID).strip()
    preferred_ig = (creds.get("ig_user_id") or DEFAULT_IG_USER_ID).strip()
    conn = await _resolve_connection_from_token(
        long_token,
        app_id=creds["app_id"],
        app_secret=creds["app_secret"],
        preferred_page_id=preferred_page,
        preferred_ig_user_id=preferred_ig,
        settings=cfg,
    )
    if not conn:
        raise InstagramError(
            "Meta no entregó la Page en este login. "
            "En CRM → Instagram guarda el Page ID, luego usa "
            "«Conectar con token de Page» (Graph API Explorer → User/Page token EAA…). "
            f"Config login: {creds.get('config_id') or ''}."
        )
    save_connection(conn)
    if conn.get("page_id") and conn.get("page_access_token"):
        try:
            await subscribe_page_webhooks(conn)
        except InstagramError as exc:
            logger.warning("webhook subscribe after connect failed: %s", exc)
    return conn


def _connection_payload(
    *,
    page_id: str,
    page_name: str,
    page_access_token: str,
    user_access_token: str,
    ig_user_id: str,
    ig_username: str,
    auth_mode: str,
) -> dict[str, Any]:
    return {
        "page_id": page_id or "",
        "page_name": page_name or "",
        "page_access_token": page_access_token or user_access_token,
        "user_access_token": user_access_token,
        "ig_user_id": ig_user_id or DEFAULT_IG_USER_ID,
        "ig_username": (ig_username or DEFAULT_IG_USERNAME).lstrip("@"),
        "connected_at": _now_iso(),
        "auth_mode": auth_mode,
    }


async def _resolve_connection_from_token(
    long_token: str,
    *,
    app_id: str,
    app_secret: str,
    preferred_page_id: str = "",
    preferred_ig_user_id: str = "",
    settings: Settings,
) -> dict[str, Any] | None:
    """Find Page+IG from classic pages, Business assets, or Login-for-Business grants."""
    page_fields = "id,name,access_token,instagram_business_account{id,username}"
    preferred = (preferred_page_id or DEFAULT_PAGE_ID).strip()
    fallback_ig = (preferred_ig_user_id or DEFAULT_IG_USER_ID).strip()

    if preferred:
        try:
            page = await _graph_get(f"/{preferred}", long_token, {"fields": page_fields})
            ig = page.get("instagram_business_account") or {}
            if page.get("id"):
                return _connection_payload(
                    page_id=str(page.get("id")),
                    page_name=str(page.get("name") or ""),
                    page_access_token=str(page.get("access_token") or long_token),
                    user_access_token=long_token,
                    ig_user_id=str(ig.get("id") or fallback_ig),
                    ig_username=str(ig.get("username") or DEFAULT_IG_USERNAME),
                    auth_mode="preferred_page" if ig.get("id") else "preferred_page_fallback_ig",
                )
        except InstagramError as exc:
            logger.warning("preferred page lookup failed: %s", exc)

    page_list = await _list_facebook_pages(long_token, fields=page_fields)
    if preferred:
        chosen = next((page for page in page_list if str(page.get("id")) == preferred), None)
    else:
        chosen = None
    if not chosen:
        chosen = next((page for page in page_list if page.get("instagram_business_account")), None)
    if not chosen and page_list:
        chosen = page_list[0]

    if chosen and chosen.get("id"):
        ig = chosen.get("instagram_business_account") or {}
        return _connection_payload(
            page_id=str(chosen.get("id")),
            page_name=str(chosen.get("name") or ""),
            page_access_token=str(chosen.get("access_token") or long_token),
            user_access_token=long_token,
            ig_user_id=str(ig.get("id") or fallback_ig),
            ig_username=str(ig.get("username") or DEFAULT_IG_USERNAME),
            auth_mode="facebook_page",
        )

    business_ig = await _instagram_from_businesses(long_token)
    if business_ig:
        page = business_ig.get("page") or {}
        return _connection_payload(
            page_id=str(page.get("id") or preferred),
            page_name=str(page.get("name") or ""),
            page_access_token=str(page.get("access_token") or long_token),
            user_access_token=long_token,
            ig_user_id=str(business_ig.get("ig_user_id") or fallback_ig),
            ig_username=str(business_ig.get("ig_username") or DEFAULT_IG_USERNAME),
            auth_mode="business_instagram",
        )

    granted = await _assets_from_debug_token(long_token, app_id=app_id, app_secret=app_secret)
    granted_pages = list(granted.get("page_ids") or [])
    if preferred and preferred not in granted_pages:
        granted_pages.insert(0, preferred)

    for page_id in granted_pages:
        try:
            page = await _graph_get(f"/{page_id}", long_token, {"fields": page_fields})
        except InstagramError as exc:
            logger.warning("granted page %s lookup failed: %s", page_id, exc)
            continue
        if not page.get("id"):
            continue
        ig = page.get("instagram_business_account") or {}
        return _connection_payload(
            page_id=str(page.get("id")),
            page_name=str(page.get("name") or ""),
            page_access_token=str(page.get("access_token") or long_token),
            user_access_token=long_token,
            ig_user_id=str(ig.get("id") or fallback_ig),
            ig_username=str(ig.get("username") or DEFAULT_IG_USERNAME),
            auth_mode="granted_page",
        )

    for ig_id in granted.get("instagram_ids") or []:
        username = await _instagram_username(ig_id, long_token)
        return _connection_payload(
            page_id=preferred,
            page_name="",
            page_access_token=long_token,
            user_access_token=long_token,
            ig_user_id=str(ig_id),
            ig_username=username or DEFAULT_IG_USERNAME,
            auth_mode="granted_instagram",
        )

    ig_direct = await _instagram_user_from_token(long_token, settings)
    if ig_direct:
        return _connection_payload(
            page_id=preferred,
            page_name="",
            page_access_token=long_token,
            user_access_token=long_token,
            ig_user_id=str(ig_direct.get("user_id") or ig_direct.get("id") or fallback_ig),
            ig_username=str(ig_direct.get("username") or DEFAULT_IG_USERNAME),
            auth_mode="instagram_login",
        )

    # Login-for-Business often grants assets in the dialog but Graph still
    # omits /me/accounts. Persist known Page+IG with the user token so CRM can proceed.
    if preferred and long_token:
        logger.warning(
            "forcing preferred page connection page_id=%s ig_user_id=%s",
            preferred,
            fallback_ig,
        )
        return _connection_payload(
            page_id=preferred,
            page_name="",
            page_access_token=long_token,
            user_access_token=long_token,
            ig_user_id=fallback_ig,
            ig_username=DEFAULT_IG_USERNAME,
            auth_mode="preferred_page_forced",
        )
    return None


async def _instagram_from_businesses(token: str) -> dict[str, Any] | None:
    """Prefer Business-owned Instagram accounts and their linked Pages."""
    try:
        businesses = await _graph_get(
            "/me/businesses",
            token,
            {
                "fields": (
                    "id,name,"
                    "owned_pages{id,name,access_token,instagram_business_account{id,username}},"
                    "instagram_accounts{id,username},"
                    "owned_instagram_accounts{id,username},"
                    "client_instagram_accounts{id,username}"
                ),
                "limit": 50,
            },
        )
    except InstagramError as exc:
        logger.warning("business instagram lookup failed: %s", exc)
        return None

    for business in businesses.get("data") or []:
        for page in ((business.get("owned_pages") or {}).get("data") or []):
            ig = page.get("instagram_business_account") or {}
            if ig.get("id"):
                return {
                    "ig_user_id": ig.get("id"),
                    "ig_username": ig.get("username"),
                    "page": page,
                }
        for key in ("instagram_accounts", "owned_instagram_accounts", "client_instagram_accounts"):
            for ig in ((business.get(key) or {}).get("data") or []):
                if ig.get("id"):
                    return {
                        "ig_user_id": ig.get("id"),
                        "ig_username": ig.get("username"),
                        "page": {},
                    }
    return None


async def _assets_from_debug_token(
    user_token: str,
    *,
    app_id: str,
    app_secret: str,
) -> dict[str, list[str]]:
    """Read Page/Instagram asset ids granted by Facebook Login for Business."""
    page_ids: list[str] = []
    instagram_ids: list[str] = []
    try:
        app_token = f"{app_id}|{app_secret}"
        payload = await _graph_get(
            "/debug_token",
            app_token,
            {"input_token": user_token},
        )
        data = payload.get("data") or {}
        for item in data.get("granular_scopes") or []:
            scope = str(item.get("scope") or "").lower()
            for target in item.get("target_ids") or []:
                target_id = str(target).strip()
                if not target_id:
                    continue
                if "instagram" in scope:
                    if target_id not in instagram_ids:
                        instagram_ids.append(target_id)
                elif "page" in scope or scope.startswith("pages_"):
                    if target_id not in page_ids:
                        page_ids.append(target_id)
                else:
                    # Login configs often put asset ids without a clear prefix.
                    if target_id.startswith("178") and target_id not in instagram_ids:
                        instagram_ids.append(target_id)
                    elif target_id not in page_ids:
                        page_ids.append(target_id)
    except InstagramError as exc:
        logger.warning("debug_token failed: %s", exc)
    return {"page_ids": page_ids, "instagram_ids": instagram_ids}


async def _instagram_username(ig_user_id: str, token: str) -> str:
    try:
        data = await _graph_get(f"/{ig_user_id}", token, {"fields": "id,username,name"})
        return str(data.get("username") or data.get("name") or "")
    except InstagramError:
        return ""


async def _list_facebook_pages(token: str, *, fields: str) -> list[dict[str, Any]]:
    """Collect Pages from /me/accounts, nested accounts, and Business owned pages."""
    collected: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(rows: list[dict[str, Any]]) -> None:
        for row in rows:
            page_id = str(row.get("id") or "")
            if not page_id or page_id in seen:
                continue
            seen.add(page_id)
            collected.append(row)

    try:
        pages = await _graph_get("/me/accounts", token, {"fields": fields, "limit": 100})
        _add(pages.get("data") or [])
    except InstagramError as exc:
        logger.warning("me/accounts failed: %s", exc)

    if not collected:
        try:
            me = await _graph_get("/me", token, {"fields": f"id,name,accounts{{{fields}}}"})
            _add(((me.get("accounts") or {}).get("data")) or [])
        except InstagramError as exc:
            logger.warning("me?fields=accounts failed: %s", exc)

    if not collected:
        try:
            businesses = await _graph_get(
                "/me/businesses",
                token,
                {
                    "fields": (
                        "id,name,"
                        f"owned_pages{{{fields}}},"
                        "instagram_accounts{id,username}"
                    ),
                    "limit": 50,
                },
            )
            for business in businesses.get("data") or []:
                _add(((business.get("owned_pages") or {}).get("data")) or [])
        except InstagramError as exc:
            logger.warning("me/businesses failed: %s", exc)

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


async def connect_with_page_token(
    *,
    page_id: str,
    page_access_token: str,
    ig_user_id: str = "",
    ig_username: str = "",
) -> dict[str, Any]:
    """
    Connect using a Page token (Graph API Explorer / Business).
    Use when Login-for-Business OAuth does not return the Page.
    """
    page_id = (page_id or "").strip()
    token = (page_access_token or "").strip()
    if not page_id or not token:
        raise InstagramConfigError("Faltan Page ID y token de la Page")
    page = await _graph_get(
        f"/{page_id}",
        token,
        {"fields": "id,name,access_token,instagram_business_account{id,username}"},
    )
    ig = page.get("instagram_business_account") or {}
    resolved_ig_id = (ig.get("id") or ig_user_id or DEFAULT_IG_USER_ID).strip()
    resolved_ig_username = (ig.get("username") or ig_username or DEFAULT_IG_USERNAME).strip()
    if not resolved_ig_id:
        raise InstagramError(
            "La Page no expone Instagram. Vincula @lamborghinichile a esa Page y reintenta."
        )
    conn = {
        "page_id": page.get("id") or page_id,
        "page_name": page.get("name") or "",
        "page_access_token": page.get("access_token") or token,
        "user_access_token": token,
        "ig_user_id": resolved_ig_id,
        "ig_username": resolved_ig_username,
        "connected_at": _now_iso(),
        "auth_mode": "page_token",
    }
    save_connection(conn)
    try:
        await subscribe_page_webhooks(conn)
    except InstagramError as exc:
        logger.warning("webhook subscribe after page-token connect failed: %s", exc)
    return conn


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
