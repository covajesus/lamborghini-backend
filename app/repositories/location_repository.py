"""Location catalog and customer address repositories."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.mappers import (
    commune_to_entity,
    commune_to_model,
    customer_address_to_entity,
    customer_address_to_model,
    region_to_entity,
    region_to_model,
    street_suggestion_to_entity,
    street_suggestion_to_model,
)
from app.db.models import CommuneModel, CustomerAddressModel, RegionModel, StreetSuggestionModel
from app.domain.entities import Commune, CustomerAddress, Region, StreetSuggestion
from app.repositories.memory_repository import _next_int_id


class InMemoryLocationRepository:
    """In-memory Chile location catalog + address book (tests / memory mode)."""

    def __init__(
        self,
        regions: list[Region],
        communes: list[Commune],
        streets: list[StreetSuggestion],
        addresses: list[CustomerAddress] | None = None,
    ) -> None:
        self._regions: dict[int, Region] = {}
        for item in regions:
            item_id = item.id if item.id not in (None, 0) else _next_int_id(self._regions)
            stored = replace(item, id=int(item_id))
            self._regions[int(item_id)] = deepcopy(stored)
        self._communes: dict[int, Commune] = {}
        for item in communes:
            item_id = item.id if item.id not in (None, 0) else _next_int_id(self._communes)
            stored = replace(item, id=int(item_id))
            self._communes[int(item_id)] = deepcopy(stored)
        self._streets: dict[int, StreetSuggestion] = {}
        for item in streets:
            item_id = item.id if item.id not in (None, 0) else _next_int_id(self._streets)
            stored = replace(item, id=int(item_id))
            self._streets[int(item_id)] = deepcopy(stored)
        self._addresses: dict[int, CustomerAddress] = {}
        for item in addresses or []:
            item_id = item.id if item.id not in (None, 0) else _next_int_id(self._addresses)
            stored = replace(item, id=int(item_id))
            self._addresses[int(item_id)] = deepcopy(stored)

    def list_regions(self, *, active_only: bool = True) -> list[Region]:
        rows = list(self._regions.values())
        if active_only:
            rows = [row for row in rows if row.active]
        return sorted(rows, key=lambda item: (item.sort_order, item.name))

    def list_communes(self, region_id: int, *, active_only: bool = True) -> list[Commune]:
        rows = [row for row in self._communes.values() if row.region_id == int(region_id)]
        if active_only:
            rows = [row for row in rows if row.active]
        return sorted(rows, key=lambda item: (item.sort_order, item.name))

    def search_streets(self, *, query: str, commune_id: int, limit: int = 10) -> list[StreetSuggestion]:
        needle = query.strip().lower()
        if len(needle) < 2:
            return []
        rows = [
            row
            for row in self._streets.values()
            if row.active and row.commune_id == int(commune_id) and needle in row.street.lower()
        ]
        rows.sort(key=lambda item: item.street.lower())
        return rows[: max(1, min(limit, 20))]

    def get_region(self, region_id: int) -> Region | None:
        return deepcopy(self._regions.get(int(region_id)))

    def get_commune(self, commune_id: int) -> Commune | None:
        return deepcopy(self._communes.get(int(commune_id)))

    def list_addresses(self, email: str) -> list[CustomerAddress]:
        key = email.strip().lower()
        rows = [row for row in self._addresses.values() if row.active and row.email.lower() == key]
        return sorted(rows, key=lambda item: (not item.is_default, item.created_at, item.id or 0))

    def create_address(self, item: CustomerAddress) -> CustomerAddress:
        item_id = int(item.id) if item.id not in (None, 0) else 0
        if not item_id:
            item_id = _next_int_id(self._addresses)
        created_at = item.created_at or datetime.now(timezone.utc).isoformat()
        email = item.email.strip().lower()
        make_default = item.is_default or not self.list_addresses(email)
        if make_default:
            for row in self._addresses.values():
                if row.email.lower() == email and row.is_default and row.id is not None:
                    self._addresses[row.id] = replace(row, is_default=False)
        stored = replace(
            item,
            id=item_id,
            email=email,
            is_default=make_default,
            created_at=created_at,
            active=True,
        )
        self._addresses[item_id] = stored
        return deepcopy(stored)

    def set_default_address(self, address_id: int, email: str) -> CustomerAddress:
        key = email.strip().lower()
        target = self._addresses.get(int(address_id))
        if not target or target.email.lower() != key or not target.active:
            raise KeyError(address_id)
        for row in self._addresses.values():
            if row.email.lower() == key and row.id is not None:
                self._addresses[row.id] = replace(row, is_default=row.id == int(address_id))
        return deepcopy(self._addresses[int(address_id)])


class SqlLocationRepository:
    """SQLAlchemy location catalog + address book."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list_regions(self, *, active_only: bool = True) -> list[Region]:
        with self._session_factory() as session:
            stmt = select(RegionModel).order_by(RegionModel.sort_order, RegionModel.name)
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [region_to_entity(row) for row in rows]

    def list_communes(self, region_id: int, *, active_only: bool = True) -> list[Commune]:
        with self._session_factory() as session:
            stmt = (
                select(CommuneModel)
                .where(CommuneModel.region_id == int(region_id))
                .order_by(CommuneModel.sort_order, CommuneModel.name)
            )
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [commune_to_entity(row) for row in rows]

    def search_streets(self, *, query: str, commune_id: int, limit: int = 10) -> list[StreetSuggestion]:
        needle = query.strip()
        if len(needle) < 2:
            return []
        capped = max(1, min(limit, 20))
        with self._session_factory() as session:
            stmt = (
                select(StreetSuggestionModel)
                .where(
                    StreetSuggestionModel.active.is_(True),
                    StreetSuggestionModel.commune_id == int(commune_id),
                    StreetSuggestionModel.street.ilike(f"%{needle}%"),
                )
                .order_by(StreetSuggestionModel.street)
                .limit(capped)
            )
            return [street_suggestion_to_entity(row) for row in session.scalars(stmt).all()]

    def get_region(self, region_id: int) -> Region | None:
        with self._session_factory() as session:
            row = session.get(RegionModel, int(region_id))
            return region_to_entity(row) if row else None

    def get_commune(self, commune_id: int) -> Commune | None:
        with self._session_factory() as session:
            row = session.get(CommuneModel, int(commune_id))
            return commune_to_entity(row) if row else None

    def list_addresses(self, email: str) -> list[CustomerAddress]:
        key = email.strip().lower()
        with self._session_factory() as session:
            stmt = (
                select(CustomerAddressModel)
                .where(
                    CustomerAddressModel.active.is_(True),
                    CustomerAddressModel.email == key,
                )
                .order_by(CustomerAddressModel.is_default.desc(), CustomerAddressModel.created_at, CustomerAddressModel.id)
            )
            return [customer_address_to_entity(row) for row in session.scalars(stmt).all()]

    def create_address(self, item: CustomerAddress) -> CustomerAddress:
        email = item.email.strip().lower()
        item_id = int(item.id) if item.id not in (None, 0) else 0
        created_at = item.created_at or datetime.now(timezone.utc).isoformat()
        with self._session_factory() as session:
            existing = list(
                session.scalars(
                    select(CustomerAddressModel).where(
                        CustomerAddressModel.email == email,
                        CustomerAddressModel.active.is_(True),
                    )
                ).all()
            )
            make_default = item.is_default or not existing
            if make_default:
                for row in existing:
                    row.is_default = False
            entity = CustomerAddress(
                id=item_id or None,
                email=email,
                recipient_name=item.recipient_name,
                street=item.street,
                region_id=int(item.region_id),
                commune_id=int(item.commune_id),
                phone=item.phone,
                label=item.label,
                is_default=make_default,
                created_at=created_at,
                active=True,
            )
            row = customer_address_to_model(entity)
            session.add(row)
            session.commit()
            session.refresh(row)
            return customer_address_to_entity(row)

    def set_default_address(self, address_id: int, email: str) -> CustomerAddress:
        key = email.strip().lower()
        with self._session_factory() as session:
            target = session.get(CustomerAddressModel, int(address_id))
            if not target or target.email != key or not target.active:
                raise KeyError(address_id)
            rows = list(
                session.scalars(
                    select(CustomerAddressModel).where(
                        CustomerAddressModel.email == key,
                        CustomerAddressModel.active.is_(True),
                    )
                ).all()
            )
            for row in rows:
                row.is_default = row.id == int(address_id)
            session.commit()
            session.refresh(target)
            return customer_address_to_entity(target)


def seed_location_entities() -> tuple[list[Region], list[Commune], list[StreetSuggestion]]:
    """
    Build domain entities from Chile seed data.

    @return: regions, communes, streets
    """
    from app.data.seed_locations import seed_communes, seed_regions, seed_street_suggestions

    regions = [
        Region(id=item.id, slug=item.slug, name=item.name, sort_order=item.sort_order, active=item.active)
        for item in seed_regions()
    ]
    communes = [
        Commune(
            id=item.id,
            region_id=item.region_id,
            slug=item.slug,
            name=item.name,
            sort_order=item.sort_order,
            active=item.active,
        )
        for item in seed_communes()
    ]
    streets = [
        StreetSuggestion(id=item.id, commune_id=item.commune_id, street=item.street, active=item.active)
        for item in seed_street_suggestions()
    ]
    return regions, communes, streets
