from copy import deepcopy
from dataclasses import fields, replace

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import order_to_entity, order_to_model
from app.db.models import OrderModel
from app.domain.entities import Order
from app.repositories.memory_repository import _next_int_id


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
        return [deepcopy(row) for row in rows]

    def get_by_id(self, item_id: int) -> Order | None:
        item = self._items.get(int(item_id))
        return deepcopy(item) if item else None

    def get_by_reference(self, reference: str) -> Order | None:
        for item in self._items.values():
            if item.reference == reference:
                return deepcopy(item)
        return None

    def get_by_external_id(self, external_order_id: str) -> Order | None:
        for item in self._items.values():
            if item.external_order_id and item.external_order_id == external_order_id:
                return deepcopy(item)
        return None

    def create(self, item: Order) -> Order:
        item_id = int(item.id) if item.id not in (None, 0) else 0
        if not item_id:
            item_id = _next_int_id(self._items)
        stored = deepcopy(item)
        stored.id = item_id
        if item_id in self._items:
            raise ValueError(f"Id already exists: {item_id}")
        self._items[item_id] = stored
        return deepcopy(stored)

    def update(self, item_id: int, **changes) -> Order:
        key = int(item_id)
        current = self._items.get(key)
        if not current:
            raise KeyError(item_id)
        allowed = {field.name for field in fields(current)}
        payload = {name: value for name, value in changes.items() if name in allowed and value is not None}
        updated = replace(current, **payload)
        self._items[key] = updated
        return deepcopy(updated)


class SqlOrderRepository:
    """SQLAlchemy order store."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list(self, *, active_only: bool = False) -> list[Order]:
        with self._session_factory() as session:
            stmt = select(OrderModel).order_by(OrderModel.created_at.desc())
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [order_to_entity(row) for row in rows]

    def get_by_id(self, item_id: int) -> Order | None:
        with self._session_factory() as session:
            row = session.get(OrderModel, int(item_id))
            return order_to_entity(row) if row else None

    def get_by_reference(self, reference: str) -> Order | None:
        with self._session_factory() as session:
            row = session.scalar(select(OrderModel).where(OrderModel.reference == reference))
            return order_to_entity(row) if row else None

    def get_by_external_id(self, external_order_id: str) -> Order | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(OrderModel).where(OrderModel.external_order_id == external_order_id)
            )
            return order_to_entity(row) if row else None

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
                payment_method=item.payment_method,
                payment_provider=item.payment_provider,
                external_order_id=item.external_order_id,
                redirect_url=item.redirect_url,
                provider_payload=item.provider_payload,
                active=item.active,
            )
            row = order_to_model(entity)
            session.add(row)
            session.commit()
            session.refresh(row)
            return order_to_entity(row)

    def update(self, item_id: int, **changes) -> Order:
        with self._session_factory() as session:
            row = session.get(OrderModel, int(item_id))
            if not row:
                raise KeyError(item_id)
            for key, value in changes.items():
                if value is None:
                    continue
                if hasattr(row, key):
                    setattr(row, key, value)
            session.commit()
            session.refresh(row)
            return order_to_entity(row)
