"""Instagram CRM inbox: comments + DMs (JSON store, webhook + Graph sync)."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.services import instagram_meta as meta

logger = logging.getLogger(__name__)

INBOX_FILE = meta.connection_path().parent / "instagram_inbox.json"
_inbox_lock = threading.Lock()
_inbox_cache: dict[str, Any] | None = None

WINDOW_CLOSED_MESSAGE = (
    "La ventana de 24 horas ya cerró. Instagram solo permite responder "
    "si la persona escribió en las últimas 24 horas."
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_inbox_raw() -> dict[str, Any]:
    global _inbox_cache
    with _inbox_lock:
        if _inbox_cache is not None:
            return _inbox_cache
    INBOX_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not INBOX_FILE.exists():
        return {"items": []}
    try:
        data = json.loads(INBOX_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"items": []}
    if not isinstance(data, dict):
        return {"items": []}
    if not isinstance(data.get("items"), list):
        data["items"] = []
    with _inbox_lock:
        _inbox_cache = data
    return data


def _save_inbox_raw(data: dict[str, Any]) -> None:
    global _inbox_cache
    INBOX_FILE.parent.mkdir(parents=True, exist_ok=True)
    INBOX_FILE.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    with _inbox_lock:
        _inbox_cache = data


def list_inbox(*, item_type: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
    items = list(_load_inbox_raw().get("items") or [])
    if item_type:
        items = [i for i in items if i.get("type") == item_type]
    if status:
        items = [i for i in items if i.get("status") == status]
    items.sort(key=lambda i: i.get("created_at") or "", reverse=True)
    return items


def get_inbox_item(item_id: str) -> dict[str, Any] | None:
    for item in _load_inbox_raw().get("items") or []:
        if item.get("id") == item_id:
            return item
    return None


def find_by_external_id(external_id: str) -> dict[str, Any] | None:
    if not external_id:
        return None
    for item in _load_inbox_raw().get("items") or []:
        if item.get("external_id") == external_id:
            return item
    return None


def upsert_inbox_item(item: dict[str, Any]) -> dict[str, Any]:
    data = _load_inbox_raw()
    items = data.get("items") or []
    external_id = item.get("external_id")
    for idx, existing in enumerate(items):
        if external_id and existing.get("external_id") == external_id:
            merged = {**existing, **item, "id": existing.get("id") or item.get("id")}
            items[idx] = merged
            data["items"] = items
            _save_inbox_raw(data)
            return merged
        if existing.get("id") == item.get("id"):
            merged = {**existing, **item}
            items[idx] = merged
            data["items"] = items
            _save_inbox_raw(data)
            return merged
    if not item.get("id"):
        item["id"] = str(uuid.uuid4())
    items.insert(0, item)
    items.sort(key=lambda row: row.get("created_at") or "", reverse=True)
    data["items"] = items[:5000]
    _save_inbox_raw(data)
    return item


def delete_inbox_item_local(item_id: str) -> bool:
    data = _load_inbox_raw()
    items = data.get("items") or []
    next_items = [row for row in items if row.get("id") != item_id]
    if len(next_items) == len(items):
        return False
    data["items"] = next_items
    _save_inbox_raw(data)
    return True


def _own_ids() -> set[str]:
    conn = meta.load_connection() or {}
    return {str(item) for item in (conn.get("ig_user_id"), conn.get("page_id")) if item}


def _own_username() -> str:
    conn = meta.load_connection() or {}
    return str(conn.get("ig_username") or "").strip().lstrip("@").lower()


def _clean_handle(value: Any) -> str:
    name = str(value or "").strip().lstrip("@")
    if not name or (name.isdigit() and len(name) >= 6):
        return ""
    return name


def _is_own_message(item: dict[str, Any]) -> bool:
    if item.get("direction") == "out":
        return True
    if str(item.get("author_id") or "") in _own_ids():
        return True
    name = _clean_handle(item.get("author_username")).lower()
    own = _own_username()
    return bool(own and name and name == own)


def _is_own_actor(*, author_id: str = "", author_username: str = "") -> bool:
    if str(author_id or "") in _own_ids():
        return True
    own = _own_username()
    name = _clean_handle(author_username).lower()
    return bool(own and name and name == own)


def _guest_id(item: dict[str, Any]) -> str:
    own = _own_ids()
    author = str(item.get("author_id") or "")
    peer = str(item.get("peer_id") or "")
    if item.get("direction") == "out" or author in own:
        return "" if not peer or peer in own else peer
    if author and author not in own:
        return author
    return "" if not peer or peer in own else peer


def _group_dm_items(messages: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    parent = list(range(len(messages)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    by_thread: dict[str, int] = {}
    by_guest: dict[str, int] = {}
    for index, item in enumerate(messages):
        thread = str(item.get("thread_id") or "")
        guest = _guest_id(item)
        if thread:
            previous = by_thread.get(thread)
            if previous is not None:
                union(index, previous)
            by_thread[thread] = index
        if guest:
            previous = by_guest.get(guest)
            if previous is not None:
                union(index, previous)
            by_guest[guest] = index
    buckets: dict[int, list[dict[str, Any]]] = {}
    for index, item in enumerate(messages):
        buckets.setdefault(find(index), []).append(item)
    return list(buckets.values())


def _comment_group_key(item: dict[str, Any]) -> str:
    media = str(item.get("media_id") or item.get("thread_id") or "")
    author = str(item.get("author_id") or "").strip() or _clean_handle(item.get("author_username")).lower()
    if not author:
        anon = (
            str(item.get("meta_comment_id") or "").strip()
            or str(item.get("external_id") or "").strip()
            or str(item.get("id") or "").strip()
        )
        return f"{media}|anon:{anon}"
    return f"{media}|{author}"


def _group_comment_items(comments: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for item in comments:
        buckets.setdefault(_comment_group_key(item), []).append(item)
    return list(buckets.values())


def _client_username(group: list[dict[str, Any]]) -> str:
    ig_username = _own_username()
    for row in group:
        peer = _clean_handle(row.get("peer_username"))
        if peer:
            return peer
        if not _is_own_message(row):
            name = _clean_handle(row.get("author_username"))
            if name and name.lower() != ig_username:
                return name
    return ""


def _page_row(
    item: dict[str, Any],
    *,
    message_count: int = 1,
    peer_username: str | None = None,
) -> dict[str, Any]:
    text = str(item.get("text") or "").strip()
    if len(text) > 180:
        text = text[:177].rstrip() + "..."
    return {
        "id": item.get("id"),
        "type": item.get("type"),
        "thread_id": item.get("thread_id"),
        "media_id": item.get("media_id"),
        "author_username": item.get("author_username"),
        "author_id": item.get("author_id"),
        "peer_id": item.get("peer_id"),
        "peer_username": peer_username if peer_username is not None else item.get("peer_username"),
        "direction": item.get("direction"),
        "text": text,
        "created_at": item.get("created_at"),
        "status": item.get("status"),
        "escalation_reason": item.get("escalation_reason"),
        "message_count": message_count,
    }


def _pick_group_latest(group: list[dict[str, Any]], *, status: str | None) -> dict[str, Any] | None:
    if not group:
        return None
    if status == "pending":
        pending = [row for row in group if row.get("status") == "pending"]
        if not pending:
            return None
        return max(pending, key=lambda row: str(row.get("created_at") or ""))
    latest = max(group, key=lambda row: str(row.get("created_at") or ""))
    if status and latest.get("status") != status:
        if not any(row.get("status") == status for row in group):
            return None
        matching = [row for row in group if row.get("status") == status]
        return max(matching, key=lambda row: str(row.get("created_at") or ""))
    return latest


def list_inbox_page(*, item_type: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
    items = list_inbox(item_type=item_type)
    comments = [item for item in items if item.get("type") != "message"]
    messages = [item for item in items if item.get("type") == "message"]
    rows: list[dict[str, Any]] = []
    for group in _group_dm_items(messages):
        latest = _pick_group_latest(group, status=status)
        if not latest:
            continue
        guest = _guest_id(latest) or _guest_id(group[0])
        row = _page_row(latest, message_count=len(group), peer_username=_client_username(group) or None)
        if guest:
            row["peer_id"] = guest
        rows.append(row)
    for group in _group_comment_items(comments):
        latest = _pick_group_latest(group, status=status)
        if not latest:
            continue
        row = _page_row(latest, message_count=len(group))
        row["author_username"] = latest.get("author_username")
        rows.append(row)
    rows.sort(key=lambda row: row.get("created_at") or "", reverse=True)
    return rows


def get_dm_thread_by_peer(peer_id: str) -> dict[str, Any] | None:
    guest = str(peer_id or "").strip()
    if not guest:
        return None
    matches = [item for item in list_inbox(item_type="message") if _guest_id(item) == guest]
    if not matches:
        return None
    return max(matches, key=lambda row: str(row.get("created_at") or ""))


def delete_dm_thread_local(peer_id: str) -> dict[str, Any]:
    guest = str(peer_id or "").strip()
    if not guest:
        raise meta.InstagramError("Falta peer_id")
    data = _load_inbox_raw()
    items = data.get("items") or []
    kept: list[dict[str, Any]] = []
    removed = 0
    for row in items:
        if row.get("type") == "message" and _guest_id(row) == guest:
            removed += 1
            continue
        kept.append(row)
    if removed == 0:
        raise meta.InstagramError("Conversación no encontrada")
    data["items"] = kept
    _save_inbox_raw(data)
    return {"ok": True, "removed": removed}


def _related_dm_items(item: dict[str, Any]) -> list[dict[str, Any]]:
    messages = [row for row in list_inbox() if row.get("type") == "message"]
    item_id = item.get("id")
    for group in _group_dm_items(messages):
        if any(row.get("id") == item_id for row in group):
            group.sort(key=lambda row: str(row.get("created_at") or ""))
            return group
    return [item]


def _related_comment_items(item: dict[str, Any]) -> list[dict[str, Any]]:
    if item.get("type") not in {"comment", "mention"}:
        return [item]
    key = _comment_group_key(item)
    related = [
        row
        for row in list_inbox()
        if row.get("type") in {"comment", "mention"} and _comment_group_key(row) == key
    ]
    related.sort(key=lambda row: str(row.get("created_at") or ""))
    return related or [item]


def conversation_turns(item: dict[str, Any]) -> list[dict[str, Any]]:
    if item.get("type") != "message":
        turns: list[dict[str, Any]] = []
        for row in _related_comment_items(item):
            turns.append(
                {
                    "role": "in",
                    "text": row.get("text") or "",
                    "created_at": row.get("created_at"),
                    "author": row.get("author_username") or row.get("author_id") or "",
                    "item_id": row.get("id"),
                    "reply_index": None,
                    "status": row.get("status"),
                }
            )
            for index, reply in enumerate(row.get("replies") or []):
                turns.append(
                    {
                        "role": "out",
                        "text": reply.get("text") or "",
                        "created_at": reply.get("created_at"),
                        "source": reply.get("source") or "human",
                        "author": "Tú",
                        "item_id": row.get("id"),
                        "reply_index": index,
                    }
                )
        return turns

    related = _related_dm_items(item)
    seen_out: set[str] = set()
    for row in related:
        for reply in row.get("replies") or []:
            mid = str(reply.get("meta_message_id") or "").strip()
            if mid:
                seen_out.add(f"message:{mid}")
            text = str(reply.get("text") or "").strip()
            if text:
                seen_out.add(f"text:{text}")

    turns = []
    for row in related:
        direction = "out" if row.get("direction") == "out" else "in"
        external_id = str(row.get("external_id") or "")
        text = str(row.get("text") or "").strip()
        if direction == "out" and (external_id in seen_out or f"text:{text}" in seen_out):
            continue
        turns.append(
            {
                "role": direction,
                "text": row.get("text") or "",
                "created_at": row.get("created_at"),
                "author": row.get("author_username")
                or ("Tú" if direction == "out" else row.get("author_id") or ""),
                "source": "human" if direction == "out" else "",
                "item_id": row.get("id"),
                "reply_index": None,
            }
        )
        if direction == "in":
            for index, reply in enumerate(row.get("replies") or []):
                reply_text = str(reply.get("text") or "").strip()
                turns.append(
                    {
                        "role": "out",
                        "text": reply.get("text") or "",
                        "created_at": reply.get("created_at"),
                        "source": reply.get("source") or "human",
                        "author": "Tú",
                        "item_id": row.get("id"),
                        "reply_index": index,
                    }
                )
                if reply_text:
                    seen_out.add(f"text:{reply_text}")
    turns.sort(key=lambda turn: str(turn.get("created_at") or ""))
    return turns


def ingest_inbound(
    *,
    item_type: str,
    external_id: str,
    text: str,
    author_id: str | None = None,
    author_username: str | None = None,
    thread_id: str | None = None,
    meta_comment_id: str | None = None,
    media_id: str | None = None,
    peer_id: str | None = None,
    direction: str = "in",
) -> dict[str, Any]:
    existing = find_by_external_id(external_id)
    if existing:
        return existing
    return upsert_inbox_item(
        {
            "id": str(uuid.uuid4()),
            "type": item_type,
            "thread_id": thread_id or author_id or external_id,
            "external_id": external_id,
            "meta_comment_id": meta_comment_id,
            "media_id": media_id,
            "author_username": author_username,
            "author_id": author_id,
            "peer_id": peer_id or author_id,
            "direction": direction if direction in {"in", "out"} else "in",
            "text": text or "",
            "created_at": _now_iso(),
            "status": "replied_human" if direction == "out" else "pending",
            "replies": [],
            "escalation_reason": None,
        }
    )


def _require_connection() -> dict[str, Any]:
    conn = meta.load_connection()
    if not conn:
        raise meta.InstagramConfigError("Instagram no está conectado.")
    return conn


def _meta_error_message(err: dict[str, Any], fallback: str) -> str:
    raw = str(err.get("message") or fallback or "").strip()
    sample = raw.lower()
    if (
        "fuera del período" in sample
        or "outside of the allowed window" in sample
        or "outside the allowed window" in sample
    ):
        return WINDOW_CLOSED_MESSAGE
    code = err.get("code")
    sub = err.get("error_subcode")
    if code == 10 and sub in {2018278, 2534022, 1545041}:
        return WINDOW_CLOSED_MESSAGE
    return raw or fallback


async def _graph_pages(
    path: str,
    token: str,
    params: dict[str, Any] | None = None,
    *,
    max_pages: int = 20,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    next_url: str | None = None
    for _ in range(max_pages):
        if next_url:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.get(next_url)
            data = response.json() if response.content else {}
            if not isinstance(data, dict) or response.status_code >= 400 or data.get("error"):
                break
        else:
            data = await meta._graph_get(path, token, params)
        collected.extend(data.get("data") or [])
        next_url = ((data.get("paging") or {}).get("next") or "").strip() or None
        if not next_url:
            break
    return collected


async def send_dm(recipient_id: str, message: str) -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        raise meta.InstagramError("Mensaje vacío")
    conn = _require_connection()
    page_id = conn["page_id"]
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(
            f"{meta._graph_base()}/{page_id}/messages",
            params={"access_token": conn["page_access_token"]},
            json={"recipient": {"id": recipient_id}, "message": {"text": text}},
        )
    data = response.json() if response.content else {}
    if response.status_code >= 400 or data.get("error"):
        err = data.get("error") or {}
        raise meta.InstagramError(_meta_error_message(err, "No se pudo enviar el DM"), details=data)
    return data


async def reply_to_comment(comment_id: str, message: str) -> dict[str, Any]:
    conn = _require_connection()
    return await meta._graph_post(
        f"/{comment_id}/replies",
        conn["page_access_token"],
        {"message": message},
    )


async def send_inbox_reply(item_id: str, message: str, *, source: str = "human") -> dict[str, Any]:
    item = get_inbox_item(item_id)
    if not item:
        raise meta.InstagramError("Item de inbox no encontrado")
    text = (message or "").strip()
    if not text:
        raise meta.InstagramError("Mensaje vacío")

    try:
        if item.get("type") in {"comment", "mention"}:
            comment_id = item.get("meta_comment_id")
            if not comment_id:
                raise meta.InstagramError("Falta meta_comment_id")
            meta_result = await reply_to_comment(str(comment_id), text)
        else:
            recipient_id = item.get("peer_id") or item.get("author_id")
            own = _own_ids()
            if recipient_id and str(recipient_id) in own:
                recipient_id = item.get("peer_id") or ""
            if not recipient_id:
                raise meta.InstagramError("Falta peer_id para responder el DM")
            meta_result = await send_dm(str(recipient_id), text)
    except meta.InstagramError as exc:
        if WINDOW_CLOSED_MESSAGE[:20].lower() in str(exc).lower():
            item["status"] = "window_closed"
            item["escalation_reason"] = WINDOW_CLOSED_MESSAGE
            upsert_inbox_item(item)
        raise

    replies = list(item.get("replies") or [])
    replies.append(
        {
            "text": text,
            "source": source,
            "created_at": _now_iso(),
            "meta_message_id": str(
                (meta_result or {}).get("message_id")
                or (meta_result or {}).get("id")
                or ""
            ),
        }
    )
    item["replies"] = replies
    item["status"] = "replied_human"
    item["escalation_reason"] = None
    item["updated_at"] = _now_iso()
    return upsert_inbox_item(item)


async def sync_recent_comments(*, limit_media: int = 25) -> list[dict[str, Any]]:
    conn = _require_connection()
    ig_user_id = conn["ig_user_id"]
    token = conn["page_access_token"]
    media_rows = await _graph_pages(
        f"/{ig_user_id}/media",
        token,
        {"fields": "id,caption,permalink,media_type,comments_count", "limit": 25},
        max_pages=2,
    )
    synced: list[dict[str, Any]] = []
    for media in media_rows[: max(1, min(limit_media, 40))]:
        media_id = str(media.get("id") or "")
        if not media_id:
            continue
        try:
            comments = await meta._graph_get(
                f"/{media_id}/comments",
                token,
                {"fields": "id,text,username,timestamp,from", "limit": 30},
            )
        except meta.InstagramError as exc:
            logger.warning("comments fetch failed for %s: %s", media_id, exc)
            continue
        for comment in comments.get("data") or []:
            comment_id = comment.get("id")
            if not comment_id:
                continue
            from_user = comment.get("from") or {}
            author_id = str(from_user.get("id") or "")
            author_username = str(comment.get("username") or from_user.get("username") or "")
            if _is_own_actor(author_id=author_id, author_username=author_username):
                continue
            external_id = f"comment:{comment_id}"
            if find_by_external_id(external_id):
                continue
            synced.append(
                upsert_inbox_item(
                    {
                        "id": str(uuid.uuid4()),
                        "type": "comment",
                        "thread_id": media_id,
                        "external_id": external_id,
                        "meta_comment_id": comment_id,
                        "media_id": media_id,
                        "author_username": author_username or None,
                        "author_id": author_id or None,
                        "text": str(comment.get("text") or ""),
                        "created_at": comment.get("timestamp") or _now_iso(),
                        "status": "pending",
                        "replies": [],
                        "permalink": media.get("permalink"),
                    }
                )
            )
    return synced


async def sync_recent_messages(*, limit_conversations: int = 30) -> list[dict[str, Any]]:
    conn = _require_connection()
    token = conn["page_access_token"]
    ig_user_id = str(conn.get("ig_user_id") or "")
    page_id = str(conn.get("page_id") or "")
    ig_username = str(conn.get("ig_username") or "").lower()
    params = {
        "platform": "instagram",
        "fields": "id,updated_time,participants",
        "limit": max(1, min(limit_conversations, 50)),
    }
    conversations: list[dict[str, Any]] | None = None
    last_error = "No se pudieron leer los mensajes privados"
    for path in (f"/{ig_user_id}/conversations", f"/{page_id}/conversations"):
        try:
            conversations = await _graph_pages(path, token, params, max_pages=10)
            break
        except meta.InstagramError as exc:
            last_error = str(exc)
    if conversations is None:
        raise meta.InstagramError(last_error)

    own_ids = {item for item in (ig_user_id, page_id) if item}
    synced: list[dict[str, Any]] = []
    for conv in conversations:
        thread_id = str(conv.get("id") or "")
        names = {
            str(person.get("id") or ""): person.get("username") or person.get("name") or ""
            for person in ((conv.get("participants") or {}).get("data") or [])
            if person.get("id")
        }
        if not thread_id:
            continue
        try:
            messages = await _graph_pages(
                f"/{thread_id}/messages",
                token,
                {"fields": "id,message,from,created_time", "limit": 50},
                max_pages=5,
            )
        except meta.InstagramError:
            messages = []
        peer_ids = [pid for pid in names if pid not in own_ids]
        peer_id = peer_ids[0] if peer_ids else ""
        peer_username = str(names.get(peer_id) or "").strip().lstrip("@")
        for msg in messages:
            sender = msg.get("from") if isinstance(msg.get("from"), dict) else {}
            sender_id = str(sender.get("id") or "")
            username = str(sender.get("username") or names.get(sender_id) or "").strip().lstrip("@")
            if not sender_id:
                continue
            own = sender_id in own_ids or (bool(username) and username.lower() == ig_username)
            external_id = f"message:{msg.get('id') or uuid.uuid4()}"
            if find_by_external_id(external_id):
                continue
            guest_id = peer_id or ("" if own else sender_id)
            guest_name = peer_username or ("" if own else username)
            synced.append(
                upsert_inbox_item(
                    {
                        "id": str(uuid.uuid4()),
                        "type": "message",
                        "thread_id": guest_id or thread_id or sender_id,
                        "meta_conversation_id": thread_id or None,
                        "external_id": external_id,
                        "author_username": None if own else (username or guest_name or None),
                        "author_id": sender_id,
                        "peer_id": guest_id,
                        "peer_username": guest_name or None,
                        "direction": "out" if own else "in",
                        "text": str(msg.get("message") or "").strip() or "[archivo]",
                        "created_at": msg.get("created_time") or _now_iso(),
                        "status": "replied_human" if own else "pending",
                        "replies": [],
                    }
                )
            )
    return synced


def _dm_event_text(event: dict[str, Any]) -> tuple[str, str, str]:
    sender = str(((event.get("sender") or {}).get("id")) or "")
    message = event.get("message") or {}
    if not isinstance(message, dict):
        return "", "", ""
    mid = str(message.get("mid") or message.get("id") or "")
    text = str(message.get("text") or "").strip()
    if not text and message.get("attachments"):
        text = "[archivo]"
    return sender, mid, text


async def _store_dm_event(event: dict[str, Any]) -> dict[str, Any] | None:
    if isinstance(event.get("reaction"), dict):
        return None
    message = event.get("message") or {}
    is_echo = bool(isinstance(message, dict) and message.get("is_echo"))
    sender, mid, text = _dm_event_text(event)
    if is_echo:
        recipient = str(((event.get("recipient") or {}).get("id")) or "")
        if not recipient or not text:
            return None
        return ingest_inbound(
            item_type="message",
            external_id=f"message:{mid or f'{recipient}-{int(time.time())}'}",
            text=text,
            author_id=next(iter(_own_ids()), recipient),
            thread_id=recipient,
            peer_id=recipient,
            direction="out",
        )
    if not sender or not text:
        return None
    if sender in _own_ids():
        return None
    return ingest_inbound(
        item_type="message",
        external_id=f"message:{mid or f'{sender}-{int(time.time())}'}",
        text=text,
        author_id=sender,
        thread_id=sender,
        peer_id=sender,
        direction="in",
    )


async def process_webhook_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    dm_fields = {"messages", "message_echoes", "messaging_postbacks", "message_reactions"}
    for entry in payload.get("entry") or []:
        for messaging in (entry.get("messaging") or []) + (entry.get("standby") or []):
            item = await _store_dm_event(messaging)
            if item:
                results.append(item)

        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            field = str(change.get("field") or "")
            if field in dm_fields or (
                isinstance(value.get("message"), dict) and value.get("sender")
            ):
                item = await _store_dm_event(value)
                if item:
                    results.append(item)
                continue

            if field not in {"comments", "live_comments"} and "text" not in value:
                continue
            comment_id = value.get("id") or value.get("comment_id")
            text = value.get("text") or ""
            if isinstance(text, dict):
                continue
            from_user = value.get("from") or {}
            media = value.get("media") or {}
            if not comment_id and not str(text).strip():
                continue
            author_id = str(from_user.get("id") or value.get("user_id") or "")
            author_username = str(from_user.get("username") or value.get("username") or "")
            if _is_own_actor(author_id=author_id, author_username=author_username):
                continue
            results.append(
                ingest_inbound(
                    item_type="comment",
                    external_id=f"comment:{comment_id or uuid.uuid4()}",
                    text=str(text),
                    author_id=author_id or None,
                    author_username=author_username or None,
                    thread_id=media.get("id") or value.get("media_id"),
                    meta_comment_id=str(comment_id) if comment_id else None,
                    media_id=media.get("id") or value.get("media_id"),
                )
            )
    return results
