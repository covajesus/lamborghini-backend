from copy import deepcopy
from dataclasses import replace

from app.domain.entities import Audience, Product
from app.repositories.memory_repository import _next_int_id


class InMemoryProductRepository:
    """In-memory product repository (replace with SQL adapter later)."""

    def __init__(self, seed: list[Product] | None = None) -> None:
        """
        Initialize the repository with optional seed data.

        @param seed: Initial list of Product entities
        @return: None
        """
        self._items: dict[int, Product] = {}
        for product in seed or []:
            product_id = product.id
            if product_id is None or int(product_id) == 0:
                product_id = _next_int_id(self._items)
                product = replace(product, id=product_id)
            self._items[int(product_id)] = deepcopy(product)

    def list(
        self,
        *,
        audience: Audience | None = None,
        active_only: bool = True,
    ) -> list[Product]:
        """
        List products with optional filters.

        @param audience: Audience segment filter or None for all
        @param active_only: When True, exclude inactive products
        @return: Sorted list of Product entities
        """
        items = list(self._items.values())
        if active_only:
            items = [item for item in items if item.active]
        if audience:
            items = [item for item in items if item.audience == audience]
        return sorted(items, key=lambda item: item.name)

    def get_by_id(self, product_id: int) -> Product | None:
        """
        Find a product by id.

        @param product_id: Product identifier
        @return: Product entity or None
        """
        try:
            key = int(product_id)
        except (TypeError, ValueError):
            return None
        product = self._items.get(key)
        return deepcopy(product) if product else None

    def get_by_slug(self, slug: str) -> Product | None:
        """
        Find a product by slug.

        @param slug: Product slug
        @return: Product entity or None
        """
        for product in self._items.values():
            if product.slug == slug:
                return deepcopy(product)
        return None

    def create(self, product: Product) -> Product:
        """
        Persist a new product.

        @param product: Product entity to store
        @return: Stored Product entity copy
        """
        product_id = int(product.id) if product.id not in (None, 0) else 0
        if not product_id:
            product_id = _next_int_id(self._items)
            product = replace(product, id=product_id)
        if product_id in self._items:
            raise ValueError(f"Product id already exists: {product_id}")
        self._items[product_id] = deepcopy(product)
        return deepcopy(product)

    def update(self, product_id: int, **changes) -> Product:
        """
        Update fields of an existing product.

        @param product_id: Product identifier
        @param changes: Field names and values to apply
        @return: Updated Product entity copy
        """
        key = int(product_id)
        current = self._items.get(key)
        if not current:
            raise KeyError(product_id)
        payload = {name: value for name, value in changes.items() if value is not None}
        updated = replace(current, **payload)
        self._items[key] = updated
        return deepcopy(updated)

    def delete(self, product_id: int) -> None:
        """
        Soft-delete a product (active=false). Row is kept for audit/history.

        @param product_id: Product identifier
        @return: None
        """
        key = int(product_id)
        if key not in self._items:
            raise KeyError(product_id)
        self.update(key, active=False)
