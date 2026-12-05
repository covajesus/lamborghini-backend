from copy import deepcopy
from dataclasses import fields, replace
from typing import Generic, TypeVar

T = TypeVar("T")


def _next_int_id(existing: dict[int, T]) -> int:
    return (max(existing.keys()) if existing else 0) + 1


class InMemoryRepository(Generic[T]):
    """
    Generic in-memory CRUD repository.

    @param seed: Optional initial entities
    """

    def __init__(self, seed: list[T] | None = None) -> None:
        """
        @param seed: Optional initial entities
        @return: None
        """
        self._items: dict[int, T] = {}
        for item in seed or []:
            item_id = getattr(item, "id")
            if item_id is None or int(item_id) == 0:
                item_id = _next_int_id(self._items)
                item = replace(item, id=item_id)  # type: ignore[arg-type]
            self._items[int(item_id)] = deepcopy(item)

    def list(self, *, active_only: bool = False) -> list[T]:
        """
        @param active_only: When True, keep only active rows
        @return: List of entities
        """
        items = list(self._items.values())
        if active_only:
            items = [item for item in items if getattr(item, "active", True)]
        return [deepcopy(item) for item in items]

    def get_by_id(self, item_id: int) -> T | None:
        """
        @param item_id: Entity id
        @return: Entity copy or None
        """
        item = self._items.get(int(item_id))
        return deepcopy(item) if item else None

    def create(self, item: T) -> T:
        """
        @param item: Entity to persist
        @return: Stored entity copy
        """
        raw_id = getattr(item, "id", None)
        item_id = int(raw_id) if raw_id not in (None, "", 0, "0") else 0
        if not item_id:
            item_id = _next_int_id(self._items)
            if hasattr(item, "id"):
                item = replace(item, id=item_id)  # type: ignore[arg-type]
        elif hasattr(item, "id"):
            item = replace(item, id=item_id)  # type: ignore[arg-type]
        if item_id in self._items:
            raise ValueError(f"Id already exists: {item_id}")
        self._items[item_id] = deepcopy(item)
        return deepcopy(item)

    def update(self, item_id: int, **changes) -> T:
        """
        @param item_id: Entity id
        @param changes: Fields to update
        @return: Updated entity copy
        """
        key = int(item_id)
        current = self._items.get(key)
        if not current:
            raise KeyError(item_id)
        allowed = {field.name for field in fields(current)}  # type: ignore[arg-type]
        payload = {key_name: value for key_name, value in changes.items() if key_name in allowed and value is not None}
        updated = replace(current, **payload)  # type: ignore[arg-type]
        self._items[key] = updated
        return deepcopy(updated)

    def delete(self, item_id: int) -> None:
        """
        Soft-delete when the entity has an `active` flag; otherwise hard-delete.

        @param item_id: Entity id
        @return: None
        """
        key = int(item_id)
        current = self._items.get(key)
        if not current:
            raise KeyError(item_id)
        if hasattr(current, "active"):
            self.update(key, active=False)
            return
        del self._items[key]
