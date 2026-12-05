from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.domain.entities import AdminUser, AuditLog


class AuditLogService:
    """Use cases for recording and listing audit trail entries."""

    def __init__(self, repository: Any) -> None:
        self._repository = repository

    def record(
        self,
        *,
        action: str,
        resource_type: str,
        summary: str,
        actor: AdminUser | None = None,
        actor_email: str = "",
        resource_id: str = "",
        metadata: dict | None = None,
        ip_address: str = "",
    ) -> AuditLog:
        """
        Persist one audit event.

        @param action: Verb such as create, update, delete, login, login_failed
        @param resource_type: Resource family (products, inventory, auth, …)
        @param summary: Short human-readable description
        @param actor: Authenticated admin when available
        @param actor_email: Email fallback when actor is absent
        @param resource_id: Affected entity id
        @param metadata: Extra structured context
        @param ip_address: Client IP when known
        @return: Stored audit log
        """
        email = (actor.email if actor else actor_email or "").strip().lower()
        entry = AuditLog(
            id=str(uuid4()),
            created_at=datetime.now(timezone.utc).isoformat(),
            action=action,
            resource_type=resource_type,
            summary=summary[:500],
            actor_id=actor.id if actor else "",
            actor_email=email,
            resource_id=resource_id or "",
            metadata=dict(metadata or {}),
            ip_address=ip_address or "",
        )
        return self._repository.create(entry)

    def list_logs(
        self,
        *,
        action: str | None = None,
        resource_type: str | None = None,
        actor_email: str | None = None,
        limit: int = 200,
    ) -> list[AuditLog]:
        return self._repository.list(
            action=action or None,
            resource_type=resource_type or None,
            actor_email=actor_email or None,
            limit=limit,
        )
