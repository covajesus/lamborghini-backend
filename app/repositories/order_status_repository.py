from copy import deepcopy
from dataclasses import fields, replace

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import order_status_to_entity, order_status_to_model
from app.db.models import OrderStatusModel
from app.domain.entities import OrderStatus

DEFAULT_ORDER_STATUSES: list[OrderStatus] = [
    OrderStatus(
        code="pending",
        name="Pendiente de pago",
        color_tip="warning",
        sort_order=10,
        is_terminal=False,
        is_open=False,
        allows_manual=False,
    ),
    OrderStatus(
        code="paid",
        name="Pagado",
        color_tip="success",
        sort_order=20,
        is_terminal=False,
        is_open=True,
        allows_manual=False,
    ),
    OrderStatus(
        code="rejected",
        name="Rechazado",
        color_tip="danger",
        sort_order=30,
        is_terminal=True,
        is_open=False,
        allows_manual=False,
    ),
    OrderStatus(
        code="simulated",
        name="Pago simulado",
        color_tip="info",
        sort_order=40,
        is_terminal=False,
        is_open=True,
        allows_manual=False,
    ),
    OrderStatus(
        code="processing",
        name="En proceso",
        color_tip="warning",
        sort_order=50,
        is_terminal=False,
        is_open=True,
        allows_manual=True,
    ),
    OrderStatus(
        code="confirmed",
        name="Confirmado",
        color_tip="success",
        sort_order=60,
        is_terminal=False,
        is_open=True,
        allows_manual=True,
    ),
    OrderStatus(
        code="shipped",
        name="Enviado",
        color_tip="info",
        sort_order=70,
        is_terminal=False,
        is_open=True,
        allows_manual=True,
    ),
    OrderStatus(
        code="returned",
        name="Devuelto",
        color_tip="danger",
        sort_order=80,
        is_terminal=True,
        is_open=False,
        allows_manual=True,
    ),
]


class InMemoryOrderStatusRepository:
    """In-memory order status catalog."""

    def __init__(self, seed: list[OrderStatus] | None = None) -> None:
        self._items: dict[int, OrderStatus] = {}
        self._seq = 0
        for item in seed or DEFAULT_ORDER_STATUSES:
            self.create(item)

    def list(self, *, active_only: bool = True) -> list[OrderStatus]:
        rows = list(self._items.values())
        if active_only:
            rows = [row for row in rows if row.active]
        rows.sort(key=lambda row: (row.sort_order, row.code))
        return [deepcopy(row) for row in rows]

    def get_by_id(self, item_id: int) -> OrderStatus | None:
        item = self._items.get(int(item_id))
        return deepcopy(item) if item else None

    def get_by_code(self, code: str) -> OrderStatus | None:
        needle = (code or "").strip().lower()
        for item in self._items.values():
            if item.code == needle:
                return deepcopy(item)
        return None

    def create(self, item: OrderStatus) -> OrderStatus:
        self._seq += 1
        item_id = int(item.id) if item.id else self._seq
        stored = replace(item, id=item_id)
        self._items[item_id] = stored
        return deepcopy(stored)

    def update(self, item_id: int, **changes) -> OrderStatus:
        current = self._items.get(int(item_id))
        if not current:
            raise KeyError(item_id)
        allowed = {field.name for field in fields(current)}
        payload = {key: value for key, value in changes.items() if key in allowed and value is not None}
        updated = replace(current, **payload)
        self._items[int(item_id)] = updated
        return deepcopy(updated)


class SqlOrderStatusRepository:
    """SQLAlchemy order status catalog."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list(self, *, active_only: bool = True) -> list[OrderStatus]:
        with self._session_factory() as session:
            stmt = select(OrderStatusModel).order_by(OrderStatusModel.sort_order, OrderStatusModel.code)
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [order_status_to_entity(row) for row in rows]

    def get_by_id(self, item_id: int) -> OrderStatus | None:
        with self._session_factory() as session:
            row = session.get(OrderStatusModel, int(item_id))
            return order_status_to_entity(row) if row else None

    def get_by_code(self, code: str) -> OrderStatus | None:
        needle = (code or "").strip().lower()
        with self._session_factory() as session:
            row = session.scalar(select(OrderStatusModel).where(OrderStatusModel.code == needle))
            return order_status_to_entity(row) if row else None

    def create(self, item: OrderStatus) -> OrderStatus:
        with self._session_factory() as session:
            row = order_status_to_model(item)
            session.add(row)
            session.commit()
            session.refresh(row)
            return order_status_to_entity(row)

    def ensure_seeded(self) -> None:
        """Insert missing catalog statuses and refresh canonical labels."""
        with self._session_factory() as session:
            existing = {
                row.code: row for row in session.scalars(select(OrderStatusModel)).all()
            }
            for item in DEFAULT_ORDER_STATUSES:
                row = existing.get(item.code)
                if row is None:
                    session.add(order_status_to_model(item))
                    continue
                row.name = item.name
                row.color_tip = item.color_tip
                row.sort_order = item.sort_order
                row.is_terminal = item.is_terminal
                row.is_open = item.is_open
                row.allows_manual = item.allows_manual
                row.active = True
            session.commit()
