from copy import deepcopy
from dataclasses import fields, replace

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import checkout_session_to_entity, checkout_session_to_model
from app.db.models import CheckoutSessionModel
from app.domain.entities import CheckoutSession


class InMemoryCheckoutSessionRepository:
    """In-memory pending checkout sessions."""

    def __init__(self, seed: list[CheckoutSession] | None = None) -> None:
        self._items: dict[int, CheckoutSession] = {}
        self._seq = 0
        for item in seed or []:
            self.create(item)

    def list(self, *, active_only: bool = False) -> list[CheckoutSession]:
        rows = list(self._items.values())
        if active_only:
            rows = [row for row in rows if row.active]
        rows.sort(key=lambda row: row.created_at, reverse=True)
        return [deepcopy(row) for row in rows]

    def get_by_id(self, item_id: int) -> CheckoutSession | None:
        item = self._items.get(int(item_id))
        return deepcopy(item) if item else None

    def get_by_reference(self, reference: str) -> CheckoutSession | None:
        for item in self._items.values():
            if item.reference == reference:
                return deepcopy(item)
        return None

    def get_by_external_id(self, external_order_id: str) -> CheckoutSession | None:
        for item in self._items.values():
            if item.external_order_id and item.external_order_id == external_order_id:
                return deepcopy(item)
        return None

    def create(self, item: CheckoutSession) -> CheckoutSession:
        self._seq += 1
        item_id = int(item.id) if item.id else self._seq
        stored = deepcopy(item)
        stored.id = item_id
        if item_id in self._items:
            raise ValueError(f"Id already exists: {item_id}")
        self._items[item_id] = stored
        return deepcopy(stored)

    def update(self, item_id: int, **changes) -> CheckoutSession:
        current = self._items.get(int(item_id))
        if not current:
            raise KeyError(item_id)
        allowed = {field.name for field in fields(current)}
        payload = {key: value for key, value in changes.items() if key in allowed and value is not None}
        updated = replace(current, **payload)
        self._items[int(item_id)] = updated
        return deepcopy(updated)


class SqlCheckoutSessionRepository:
    """SQLAlchemy checkout session store."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list(self, *, active_only: bool = False) -> list[CheckoutSession]:
        with self._session_factory() as session:
            stmt = select(CheckoutSessionModel).order_by(CheckoutSessionModel.created_at.desc())
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [checkout_session_to_entity(row) for row in rows]

    def get_by_id(self, item_id: int) -> CheckoutSession | None:
        with self._session_factory() as session:
            row = session.get(CheckoutSessionModel, int(item_id))
            return checkout_session_to_entity(row) if row else None

    def get_by_reference(self, reference: str) -> CheckoutSession | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(CheckoutSessionModel).where(CheckoutSessionModel.reference == reference)
            )
            return checkout_session_to_entity(row) if row else None

    def get_by_external_id(self, external_order_id: str) -> CheckoutSession | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(CheckoutSessionModel).where(
                    CheckoutSessionModel.external_order_id == external_order_id
                )
            )
            return checkout_session_to_entity(row) if row else None

    def create(self, item: CheckoutSession) -> CheckoutSession:
        with self._session_factory() as session:
            row = checkout_session_to_model(item)
            session.add(row)
            session.commit()
            session.refresh(row)
            return checkout_session_to_entity(row)

    def update(self, item_id: int, **changes) -> CheckoutSession:
        with self._session_factory() as session:
            row = session.get(CheckoutSessionModel, int(item_id))
            if not row:
                raise KeyError(item_id)
            for key, value in changes.items():
                if value is None:
                    continue
                if hasattr(row, key):
                    setattr(row, key, value)
            session.commit()
            session.refresh(row)
            return checkout_session_to_entity(row)
