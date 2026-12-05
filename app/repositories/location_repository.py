"""Location catalog and customer address repositories."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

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


class InMemoryLocationRepository:
    """In-memory Chile location catalog + address book (tests / memory mode)."""

    def __init__(
        self,
        regions: list[Region],
        communes: list[Commune],
        streets: list[StreetSuggestion],
        addresses: list[CustomerAddress] | None = None,
    ) -> None:
        self._regions = {item.id: deepcopy(item) for item in regions}
        self._communes = {item.id: deepcopy(item) for item in communes}
        self._streets = {item.id: deepcopy(item) for item in streets}
        self._addresses = {item.id: deepcopy(item) for item in (addresses or [])}

    def list_regions(self, *, active_only: bool = True) -> list[Region]:
        rows = list(self._regions.values())
        if active_only:
            rows = [row for row in rows if row.active]
        return sorted(rows, key=lambda item: (item.sort_order, item.name))

    def list_communes(self, region_id: str, *, active_only: bool = True) -> list[Commune]:
        rows = [row for row in self._communes.values() if row.region_id == region_id]
        if active_only:
            rows = [row for row in rows if row.active]
        return sorted(rows, key=lambda item: (item.sort_order, item.name))

    def search_streets(self, *, query: str, commune_id: str, limit: int = 10) -> list[StreetSuggestion]:
        needle = query.strip().lower()
        if len(needle) < 2:
            return []
        rows = [
            row
            for row in self._streets.values()
            if row.active and row.commune_id == commune_id and needle in row.street.lower()
        ]
        rows.sort(key=lambda item: item.street.lower())
        return rows[: max(1, min(limit, 20))]

    def get_region(self, region_id: str) -> Region | None:
        return deepcopy(self._regions.get(region_id))

    def get_commune(self, commune_id: str) -> Commune | None:
        return deepcopy(self._communes.get(commune_id))

    def list_addresses(self, email: str) -> list[CustomerAddress]:
        key = email.strip().lower()
        rows = [row for row in self._addresses.values() if row.active and row.email.lower() == key]
        return sorted(rows, key=lambda item: (not item.is_default, item.created_at, item.id))

    def create_address(self, item: CustomerAddress) -> CustomerAddress:
        item_id = item.id or str(uuid4())
        created_at = item.created_at or datetime.now(timezone.utc).isoformat()
        email = item.email.strip().lower()
        make_default = item.is_default or not self.list_addresses(email)
        if make_default:
            for row in self._addresses.values():
                if row.email.lower() == email and row.is_default:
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

    def set_default_address(self, address_id: str, email: str) -> CustomerAddress:
        key = email.strip().lower()
        target = self._addresses.get(address_id)
        if not target or target.email.lower() != key or not target.active:
            raise KeyError(address_id)
        for row in self._addresses.values():
            if row.email.lower() == key:
                self._addresses[row.id] = replace(row, is_default=row.id == address_id)
        return deepcopy(self._addresses[address_id])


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

    def list_communes(self, region_id: str, *, active_only: bool = True) -> list[Commune]:
        with self._session_factory() as session:
            stmt = (
                select(CommuneModel)
                .where(CommuneModel.region_id == region_id)
                .order_by(CommuneModel.sort_order, CommuneModel.name)
            )
            rows = list(session.scalars(stmt).all())
            if active_only:
                rows = [row for row in rows if row.active]
            return [commune_to_entity(row) for row in rows]

    def search_streets(self, *, query: str, commune_id: str, limit: int = 10) -> list[StreetSuggestion]:
        needle = query.strip()
        if len(needle) < 2:
            return []
        capped = max(1, min(limit, 20))
        with self._session_factory() as session:
            stmt = (
                select(StreetSuggestionModel)
                .where(
                    StreetSuggestionModel.active.is_(True),
                    StreetSuggestionModel.commune_id == commune_id,
                    StreetSuggestionModel.street.ilike(f"%{needle}%"),
                )
                .order_by(StreetSuggestionModel.street)
                .limit(capped)
            )
            return [street_suggestion_to_entity(row) for row in session.scalars(stmt).all()]

    def get_region(self, region_id: str) -> Region | None:
        with self._session_factory() as session:
            row = session.get(RegionModel, region_id)
            return region_to_entity(row) if row else None

    def get_commune(self, commune_id: str) -> Commune | None:
        with self._session_factory() as session:
            row = session.get(CommuneModel, commune_id)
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
        item_id = item.id or str(uuid4())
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
                id=item_id,
                email=email,
                recipient_name=item.recipient_name,
                street=item.street,
                region_id=item.region_id,
                commune_id=item.commune_id,
                phone=item.phone,
                label=item.label,
                is_default=make_default,
                created_at=created_at,
                active=True,
            )
            session.add(customer_address_to_model(entity))
            session.commit()
            stored = session.get(CustomerAddressModel, item_id)
            assert stored is not None
            return customer_address_to_entity(stored)

    def set_default_address(self, address_id: str, email: str) -> CustomerAddress:
        key = email.strip().lower()
        with self._session_factory() as session:
            target = session.get(CustomerAddressModel, address_id)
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
                row.is_default = row.id == address_id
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
