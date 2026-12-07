from copy import deepcopy
from dataclasses import fields, replace

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import order_line_models, order_to_entity, order_to_model
from app.db.models import OrderModel, OrderStatusModel
from app.domain.entities import Order
from app.domain.order_statuses import order_status_color_tip, order_status_label_es
from app.repositories.memory_repository import _next_int_id


def _with_status_label(order: Order) -> Order:
    code = order.status_code or order.status
    label = order.status_name or order_status_label_es(code)
    tip = order.status_color_tip or order_status_color_tip(code)
    return replace(
        order,
        status_code=code,
        status_name=label,
        status_color_tip=tip,
    )


class InMemoryOrderRepository:
    """In-memory order store for tests."""

    def __init__(self, seed: list[Order] | None = None) -> None:
        self._items: dict[int, Order] = {}
        for item in seed or []:
            item_id = item.id
            if item_id is None or int(item_id) == 0:
                item_id = _next_int_id(self._items)
                item = replace(item, id=item_id)
            self._items[int(item_id)] = deepcopy(item)

    def list(self, *, active_only: bool = False) -> list[Order]:
        rows = list(self._items.values())
        if active_only:
            rows = [row for row in rows if row.active]
        rows.sort(key=lambda row: row.created_at, reverse=True)
        return [_with_status_label(deepcopy(row)) for row in rows]

    def list_by_email(self, email: str) -> "list[Order]":
        normalized = (email or "").strip().lower()
        if not normalized:
            return []
        rows = [
            row
            for row in self._items.values()
            if (row.customer_email or "").strip().lower() == normalized and row.active
        ]
        rows.sort(key=lambda row: row.created_at, reverse=True)
        return [_with_status_label(deepcopy(row)) for row in rows]

    def get_by_id(self, item_id: int) -> Order | None:
        item = self._items.get(int(item_id))
        return _with_status_label(deepcopy(item)) if item else None

    def get_by_reference(self, reference: str) -> Order | None:
        for item in self._items.values():
            if item.reference == reference:
                return _with_status_label(deepcopy(item))
        return None

    def get_by_external_id(self, external_order_id: str) -> Order | None:
        for item in self._items.values():
            if item.external_order_id and item.external_order_id == external_order_id:
                return _with_status_label(deepcopy(item))
        return None

    def create(self, item: Order) -> Order:
        item_id = int(item.id) if item.id not in (None, 0) else 0
        if not item_id:
            item_id = _next_int_id(self._items)
        stored = deepcopy(item)
        stored.id = item_id
        if not stored.status_name:
            stored.status_name = order_status_label_es(stored.status_code or stored.status)
        if item_id in self._items:
            raise ValueError(f"Id already exists: {item_id}")
        self._items[item_id] = stored
        return _with_status_label(deepcopy(stored))

    def update(self, item_id: int, **changes) -> Order:
        key = int(item_id)
        current = self._items.get(key)
        if not current:
            raise KeyError(item_id)
        allowed = {field.name for field in fields(current)}
        payload = {name: value for name, value in changes.items() if name in allowed and value is not None}
        if "status" in payload and "status_name" not in payload:
            payload["status_name"] = order_status_label_es(payload["status"])
            payload.setdefault("status_code", payload["status"])
        updated = replace(current, **payload)
        self._items[key] = updated
        return _with_status_label(deepcopy(updated))


class SqlOrderRepository:
    """SQLAlchemy order store."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def _status_map(self, session) -> dict[int, OrderStatusModel]:
        rows = list(session.scalars(select(OrderStatusModel)).all())
        by_id = {int(row.id): row for row in rows if row.id is not None}
        return by_id

    def _status_for(self, session, row: OrderModel) -> OrderStatusModel | None:
        if row.status_id:
            found = session.get(OrderStatusModel, int(row.status_id))
            if found:
                return found
        if row.status:
            return session.scalar(
                select(OrderStatusModel).where(OrderStatusModel.code == row.status)
            )
        return None

    def list(self, *, active_only: bool = False) -> list[Order]:
        with self._session_factory() as session:
            stmt = select(OrderModel).order_by(OrderModel.created_at.desc())
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            status_by_id = self._status_map(session)
            result: list[Order] = []
            for row in rows:
                status_row = status_by_id.get(int(row.status_id)) if row.status_id else None
                if status_row is None and row.status:
                    status_row = next(
                        (s for s in status_by_id.values() if s.code == row.status),
                        None,
                    )
                result.append(order_to_entity(row, status_row))
            return result

    def get_by_id(self, item_id: int) -> Order | None:
        with self._session_factory() as session:
            row = session.get(OrderModel, int(item_id))
            if not row:
                return None
            return order_to_entity(row, self._status_for(session, row))

    def list_by_email(self, email: str) -> "list[Order]":
        normalized = (email or "").strip().lower()
        if not normalized:
            return []
        with self._session_factory() as session:
            stmt = (
                select(OrderModel)
                .where(func.lower(OrderModel.customer_email) == normalized)
                .where(OrderModel.active.is_(True))
                .order_by(OrderModel.created_at.desc())
            )
            rows = list(session.scalars(stmt).all())
            status_by_id = self._status_map(session)
            result: list[Order] = []
            for row in rows:
                status_row = status_by_id.get(int(row.status_id)) if row.status_id else None
                if status_row is None and row.status:
                    status_row = next(
                        (item for item in status_by_id.values() if item.code == row.status),
                        None,
                    )
                result.append(order_to_entity(row, status_row))
            return result

    def get_by_reference(self, reference: str) -> Order | None:
        with self._session_factory() as session:
            row = session.scalar(select(OrderModel).where(OrderModel.reference == reference))
            if not row:
                return None
            return order_to_entity(row, self._status_for(session, row))

    def get_by_external_id(self, external_order_id: str) -> Order | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(OrderModel).where(OrderModel.external_order_id == external_order_id)
            )
            if not row:
                return None
            return order_to_entity(row, self._status_for(session, row))

    def create(self, item: Order) -> Order:
        with self._session_factory() as session:
            item_id = int(item.id) if item.id not in (None, 0) else 0
            if item_id and session.get(OrderModel, item_id):
                raise ValueError(f"Id already exists: {item_id}")
            entity = Order(
                id=item_id or None,
                reference=item.reference,
                created_at=item.created_at,
                customer_name=item.customer_name,
                customer_email=item.customer_email,
                total=item.total,
                status=item.status,
                lines=item.lines,
                customer_phone=item.customer_phone,
                address_id=int(item.address_id or 0),
                address_snapshot=item.address_snapshot,
                subtotal=item.subtotal,
                shipping=item.shipping,
                tax=item.tax,
                status_id=item.status_id,
                status_code=item.status_code or item.status,
                status_name=item.status_name or order_status_label_es(item.status),
                payment_method=item.payment_method,
                payment_provider=item.payment_provider,
                external_order_id=item.external_order_id,
                redirect_url=item.redirect_url,
                provider_payload=item.provider_payload,
                active=item.active,
            )
            row = order_to_model(entity)
            row.line_rows = order_line_models(entity.lines)
            session.add(row)
            session.commit()
            session.refresh(row)
            return order_to_entity(row, self._status_for(session, row))

    def update(self, item_id: int, **changes) -> Order:
        with self._session_factory() as session:
            row = session.get(OrderModel, int(item_id))
            if not row:
                raise KeyError(item_id)
            line_changes = changes.pop("lines", None)
            for key, value in changes.items():
                if value is None:
                    continue
                if hasattr(row, key) and key != "line_rows":
                    setattr(row, key, value)
            if line_changes is not None:
                row.line_rows.clear()
                row.line_rows.extend(order_line_models(line_changes))
            session.commit()
            session.refresh(row)
            return order_to_entity(row, self._status_for(session, row))
