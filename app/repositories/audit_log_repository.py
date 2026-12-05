from copy import deepcopy

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import audit_log_to_entity, audit_log_to_model
from app.db.models import AuditLogModel
from app.domain.entities import AuditLog
from app.repositories.memory_repository import _next_int_id


class InMemoryAuditLogRepository:
    """Append-only in-memory audit log store."""

    def __init__(self, seed: list[AuditLog] | None = None) -> None:
        self._items: dict[int, AuditLog] = {}
        for item in seed or []:
            item_id = item.id
            if item_id is None or int(item_id) == 0:
                item_id = _next_int_id(self._items)
                item = AuditLog(
                    id=item_id,
                    created_at=item.created_at,
                    action=item.action,
                    resource_type=item.resource_type,
                    summary=item.summary,
                    actor_id=item.actor_id,
                    actor_email=item.actor_email,
                    resource_id=item.resource_id,
                    metadata=item.metadata,
                    ip_address=item.ip_address,
                )
            self._items[int(item_id)] = deepcopy(item)

    def create(self, item: AuditLog) -> AuditLog:
        item_id = int(item.id) if item.id not in (None, 0) else 0
        if not item_id:
            item_id = _next_int_id(self._items)
        stored = deepcopy(item)
        stored.id = item_id
        self._items[item_id] = stored
        return deepcopy(stored)

    def list(
        self,
        *,
        action: str | None = None,
        resource_type: str | None = None,
        actor_email: str | None = None,
        limit: int = 200,
    ) -> list[AuditLog]:
        rows = list(self._items.values())
        if action:
            rows = [row for row in rows if row.action == action]
        if resource_type:
            rows = [row for row in rows if row.resource_type == resource_type]
        if actor_email:
            needle = actor_email.strip().lower()
            rows = [row for row in rows if row.actor_email.lower() == needle]
        rows.sort(key=lambda row: row.created_at, reverse=True)
        return [deepcopy(row) for row in rows[: max(1, min(limit, 500))]]


class SqlAuditLogRepository:
    """Append-only SQLAlchemy audit log store."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create(self, item: AuditLog) -> AuditLog:
        with self._session_factory() as session:
            item_id = int(item.id) if item.id not in (None, 0) else 0
            if item_id and item.id != item_id:
                item = AuditLog(
                    id=item_id,
                    created_at=item.created_at,
                    action=item.action,
                    resource_type=item.resource_type,
                    summary=item.summary,
                    actor_id=item.actor_id,
                    actor_email=item.actor_email,
                    resource_id=item.resource_id,
                    metadata=item.metadata,
                    ip_address=item.ip_address,
                )
            elif not item_id:
                item = AuditLog(
                    id=None,
                    created_at=item.created_at,
                    action=item.action,
                    resource_type=item.resource_type,
                    summary=item.summary,
                    actor_id=item.actor_id,
                    actor_email=item.actor_email,
                    resource_id=item.resource_id,
                    metadata=item.metadata,
                    ip_address=item.ip_address,
                )
            row = audit_log_to_model(item)
            session.add(row)
            session.commit()
            session.refresh(row)
            return audit_log_to_entity(row)

    def list(
        self,
        *,
        action: str | None = None,
        resource_type: str | None = None,
        actor_email: str | None = None,
        limit: int = 200,
    ) -> list[AuditLog]:
        with self._session_factory() as session:
            stmt = select(AuditLogModel)
            if action:
                stmt = stmt.where(AuditLogModel.action == action)
            if resource_type:
                stmt = stmt.where(AuditLogModel.resource_type == resource_type)
            if actor_email:
                stmt = stmt.where(AuditLogModel.actor_email == actor_email.strip().lower())
            stmt = stmt.order_by(AuditLogModel.created_at.desc()).limit(max(1, min(limit, 500)))
            rows = list(session.scalars(stmt).all())
            return [audit_log_to_entity(row) for row in rows]
