from app.domain.entities import InventoryItem
from app.domain.inventory_cost import apply_stock_receipt
from app.schemas.admin_resources import InventoryCreate, InventoryUpdate


def _max_numeric_code(values: list[str]) -> int:
    """
    @param values: Existing id/sku values
    @return: Highest numeric portion found
    """
    highest = 0
    for value in values:
        raw = str(value or "").strip().upper()
        for prefix in ("SKU-", "INV-", "LB-"):
            if raw.startswith(prefix):
                raw = raw[len(prefix) :]
                break
        if raw.isdigit():
            highest = max(highest, int(raw))
    return highest


class InventoryService:
    """Inventory use cases including weighted average cost."""

    def __init__(self, repository) -> None:
        """
        @param repository: Inventory repository
        @return: None
        """
        self._repository = repository

    def list_items(self) -> list[InventoryItem]:
        """
        @return: Inventory rows
        """
        return self._repository.list()

    def get_item(self, item_id: int) -> InventoryItem | None:
        """
        @param item_id: Inventory id
        @return: Inventory item or None
        """
        return self._repository.get_by_id(item_id)

    def next_auto_number(self) -> int:
        """
        @return: Next autonumeric inventory code
        """
        items = self._repository.list()
        ids = [int(item.id) for item in items if item.id]
        skus = [item.sku for item in items]
        return max([0, *ids, _max_numeric_code(skus)]) + 1

    def create_item(self, payload: InventoryCreate) -> InventoryItem:
        """
        @param payload: Create DTO
        @return: Created inventory item
        """
        data = payload.model_dump()
        auto_number = self.next_auto_number()
        data["id"] = data.get("id") or None
        sku = str(data.get("sku") or "").strip()
        data["sku"] = sku or str(auto_number)
        return self._repository.create(InventoryItem(**data))

    def update_item(self, item_id: int, payload: InventoryUpdate) -> InventoryItem:
        """
        @param item_id: Inventory id
        @param payload: Update DTO (supports optional stock receipt)
        @return: Updated inventory item
        """
        current = self._repository.get_by_id(item_id)
        if not current:
            raise KeyError(item_id)

        changes = payload.model_dump(exclude_unset=True)
        incoming_qty = changes.pop("incoming_quantity", None)
        outgoing_qty = changes.pop("outgoing_quantity", None)
        unit_cost = changes.pop("unit_cost", None)

        if incoming_qty and outgoing_qty:
            raise ValueError("Use either incoming_quantity or outgoing_quantity, not both")

        if incoming_qty:
            next_qty, next_avg = apply_stock_receipt(
                current.quantity,
                current.average_cost,
                int(incoming_qty),
                float(unit_cost or 0),
            )
            changes["quantity"] = next_qty
            changes["average_cost"] = next_avg

        if outgoing_qty:
            amount = int(outgoing_qty)
            next_qty = current.quantity - amount
            if next_qty < 0:
                raise ValueError("Insufficient stock for outgoing quantity")
            if next_qty < current.reserved:
                raise ValueError("Outgoing quantity would leave less than reserved stock")
            changes["quantity"] = next_qty

        return self._repository.update(item_id, **changes)

    def delete_item(self, item_id: int) -> None:
        """
        @param item_id: Inventory id
        @return: None
        """
        self._repository.delete(item_id)

    def available_quantity(self, item: InventoryItem) -> int:
        """
        @param item: Inventory row
        @return: Sellable units (on hand minus reserved)
        """
        return max(0, int(item.quantity) - int(item.reserved or 0))

    def find_stock_row(self, product_id: int, *, required_qty: int) -> InventoryItem:
        """
        Pick an active inventory row for a product with enough sellable stock.

        @param product_id: Catalog product id
        @param required_qty: Units needed
        @return: Matching inventory item
        """
        candidates = [
            item
            for item in self._repository.list()
            if item.product_id == product_id and getattr(item, "active", True)
        ]
        if not candidates:
            raise LookupError(f"No inventory for product {product_id}")
        for item in sorted(candidates, key=lambda row: self.available_quantity(row), reverse=True):
            if self.available_quantity(item) >= required_qty:
                return item
        raise ValueError(f"Insufficient stock for product {product_id}")

    def decrement_product_stock(self, product_id: int, quantity: int) -> InventoryItem:
        """
        Decrease on-hand stock for a catalog product (checkout / sale).

        @param product_id: Catalog product id
        @param quantity: Units to remove
        @return: Updated inventory item
        """
        amount = int(quantity)
        if amount <= 0:
            raise ValueError("Quantity must be positive")
        item = self.find_stock_row(product_id, required_qty=amount)
        return self.update_item(item.id, InventoryUpdate(outgoing_quantity=amount))

    def reserve_stock(self, item_id: int, quantity: int) -> InventoryItem:
        """
        Hold units for an unpaid checkout session.

        @param item_id: Inventory row id
        @param quantity: Units to reserve
        @return: Updated inventory item
        """
        amount = int(quantity)
        if amount <= 0:
            raise ValueError("Quantity must be positive")
        current = self._repository.get_by_id(item_id)
        if not current:
            raise KeyError(item_id)
        if self.available_quantity(current) < amount:
            raise ValueError("Insufficient stock to reserve")
        return self._repository.update(item_id, reserved=int(current.reserved or 0) + amount)

    def release_reservation(self, item_id: int, quantity: int) -> InventoryItem:
        """
        Release previously reserved units (rejected / cancelled checkout).

        @param item_id: Inventory row id
        @param quantity: Units to release
        @return: Updated inventory item
        """
        amount = int(quantity)
        if amount <= 0:
            raise ValueError("Quantity must be positive")
        current = self._repository.get_by_id(item_id)
        if not current:
            raise KeyError(item_id)
        next_reserved = max(0, int(current.reserved or 0) - amount)
        return self._repository.update(item_id, reserved=next_reserved)

    def restock_product(
        self,
        product_id: int,
        quantity: int,
        *,
        inventory_id: int | None = None,
    ) -> InventoryItem:
        """
        Put returned units back on hand without changing average cost.

        @param product_id: Catalog product id
        @param quantity: Units to add
        @param inventory_id: Preferred inventory row when the sale recorded one
        @return: Updated inventory item
        """
        amount = int(quantity)
        if amount <= 0:
            raise ValueError("Quantity must be positive")
        current = self._repository.get_by_id(int(inventory_id)) if inventory_id else None
        if current is None or int(current.product_id) != int(product_id):
            candidates = [
                item
                for item in self._repository.list()
                if int(item.product_id) == int(product_id) and getattr(item, "active", True)
            ]
            if not candidates:
                raise LookupError(f"No inventory for product {product_id}")
            current = candidates[0]
        return self._repository.update(current.id, quantity=int(current.quantity) + amount)

    def commit_reservation(self, item_id: int, quantity: int) -> InventoryItem:
        """
        Convert reserved units into sold stock (paid checkout).

        @param item_id: Inventory row id
        @param quantity: Units to commit
        @return: Updated inventory item
        """
        amount = int(quantity)
        if amount <= 0:
            raise ValueError("Quantity must be positive")
        current = self._repository.get_by_id(item_id)
        if not current:
            raise KeyError(item_id)
        reserved = int(current.reserved or 0)
        if reserved < amount:
            raise ValueError("Cannot commit more than reserved quantity")
        next_qty = int(current.quantity) - amount
        if next_qty < 0:
            raise ValueError("Insufficient on-hand stock to commit reservation")
        return self._repository.update(
            item_id,
            quantity=next_qty,
            reserved=reserved - amount,
        )

