"""Convert string UUID primary keys to Integer AUTO_INCREMENT.

Revision ID: p6q7r8s9t0u1
Revises: o5p6q7r8s9t0
Create Date: 2026-12-05

Also remaps FK-like columns and checkout_sessions.address_id / order_id to Integer.
order_statuses and checkout_sessions primary keys are already Integer (left untouched).
"""

from __future__ import annotations

import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "p6q7r8s9t0u1"
down_revision: Union[str, Sequence[str], None] = "o5p6q7r8s9t0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tables whose `id` is still String(64) PK before this migration.
STRING_PK_TABLES: tuple[str, ...] = (
    "products",
    "admin_users",
    "inventory_items",
    "payments",
    "staff_users",
    "roles",
    "settings",
    "slides",
    "categories",
    "content_pages",
    "faq_items",
    "product_reviews",
    "product_groups",
    "product_types",
    "product_lines",
    "regions",
    "communes",
    "street_suggestions",
    "customer_addresses",
    "audit_logs",
    "orders",
)


def _id_map(conn, table: str) -> dict[str, int]:
    rows = conn.execute(sa.text(f"SELECT id, new_id FROM `{table}`")).mappings().all()
    return {str(row["id"]): int(row["new_id"]) for row in rows}


def _column_names(conn, table: str) -> set[str]:
    rows = conn.execute(sa.text(f"SHOW COLUMNS FROM `{table}`")).fetchall()
    return {str(row[0]) for row in rows}


def _column_type(conn, table: str, column: str) -> str:
    rows = conn.execute(sa.text(f"SHOW COLUMNS FROM `{table}`")).fetchall()
    for row in rows:
        if str(row[0]) == column:
            return str(row[1]).lower()
    return ""


def _add_new_id(conn, table: str) -> None:
    cols = _column_names(conn, table)
    if "new_id" in cols:
        return
    # Already converted in a previous partial run.
    if "id" in cols and _column_type(conn, table, "id").startswith("int"):
        return
    # MySQL fills AUTO_INCREMENT values for existing rows when the column is added.
    op.execute(
        sa.text(
            f"ALTER TABLE `{table}` ADD COLUMN `new_id` INT NOT NULL AUTO_INCREMENT UNIQUE"
        )
    )


def _has_primary_key(conn, table: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT COUNT(*) FROM information_schema.table_constraints "
            "WHERE table_schema = DATABASE() AND table_name = :table "
            "AND constraint_type = 'PRIMARY KEY'"
        ),
        {"table": table},
    ).scalar()
    return bool(row)


def _swap_pk(conn, table: str) -> None:
    cols = _column_names(conn, table)
    if "new_id" not in cols:
        # Already swapped or never needed.
        return
    # Promote new_id to PK (keep AUTO_INCREMENT keyed), then drop old string id.
    if _has_primary_key(conn, table):
        op.execute(sa.text(f"ALTER TABLE `{table}` DROP PRIMARY KEY, ADD PRIMARY KEY (`new_id`)"))
    else:
        op.execute(sa.text(f"ALTER TABLE `{table}` ADD PRIMARY KEY (`new_id`)"))
    op.execute(sa.text(f"ALTER TABLE `{table}` DROP COLUMN `id`"))
    op.execute(
        sa.text(
            f"ALTER TABLE `{table}` CHANGE `new_id` `id` INT NOT NULL AUTO_INCREMENT"
        )
    )


def _remap_column(conn, table: str, column: str, mapping: dict[str, int], *, default: int = 0) -> None:
    cols = _column_names(conn, table)
    if column not in cols and f"{column}_int" not in cols:
        return
    if column in cols and _column_type(conn, table, column).startswith("int"):
        return
    if f"{column}_int" not in cols:
        op.add_column(table, sa.Column(f"{column}_int", sa.Integer(), nullable=False, server_default="0"))
    rows = conn.execute(sa.text(f"SELECT `{column}` AS old_val FROM `{table}`")).mappings().all()
    # Distinct values only for updates
    seen: set[str] = set()
    for row in rows:
        old = "" if row["old_val"] is None else str(row["old_val"])
        if old in seen:
            continue
        seen.add(old)
        new_val = mapping.get(old, default) if old not in ("", "0", "None") else default
        conn.execute(
            sa.text(
                f"UPDATE `{table}` SET `{column}_int` = :new_val WHERE `{column}` = :old_val OR "
                f"(`{column}` IS NULL AND :old_val = '')"
            ),
            {"new_val": new_val, "old_val": old},
        )
    if column in _column_names(conn, table):
        op.drop_column(table, column)
    op.execute(sa.text(f"ALTER TABLE `{table}` CHANGE `{column}_int` `{column}` INT NOT NULL DEFAULT 0"))


def _remap_json_product_ids(conn, table: str, column: str, product_map: dict[str, int]) -> None:
    rows = conn.execute(sa.text(f"SELECT id, `{column}` AS payload FROM `{table}`")).mappings().all()
    for row in rows:
        payload = row["payload"]
        if payload is None:
            continue
        if isinstance(payload, str):
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                continue
        else:
            data = payload
        if not isinstance(data, list):
            continue
        changed = False
        for item in data:
            if not isinstance(item, dict):
                continue
            for key in ("product_id", "inventory_id"):
                if key not in item:
                    continue
                old = item.get(key)
                if old is None or old == "":
                    item[key] = 0
                    changed = True
                    continue
                if isinstance(old, int):
                    continue
                mapped = product_map.get(str(old))
                if mapped is not None:
                    item[key] = mapped
                    changed = True
                else:
                    try:
                        item[key] = int(old)
                        changed = True
                    except (TypeError, ValueError):
                        item[key] = 0
                        changed = True
        if changed:
            conn.execute(
                sa.text(f"UPDATE `{table}` SET `{column}` = :payload WHERE id = :id"),
                {"payload": json.dumps(data, ensure_ascii=False), "id": row["id"]},
            )


def upgrade() -> None:
    conn = op.get_bind()

    for table in STRING_PK_TABLES:
        _add_new_id(conn, table)

    product_map = _id_map(conn, "products")
    region_map = _id_map(conn, "regions")
    commune_map = _id_map(conn, "communes")
    address_map = _id_map(conn, "customer_addresses")
    admin_map = _id_map(conn, "admin_users")
    inventory_map = _id_map(conn, "inventory_items")
    # Broad resource map for audit logs (union of common tables)
    resource_map: dict[str, int] = {}
    for table in STRING_PK_TABLES:
        resource_map.update(_id_map(conn, table))
    resource_map.update(admin_map)

    # Remap FK-like string columns before swapping PKs (still can join on old string ids).
    _remap_column(conn, "inventory_items", "product_id", product_map)
    _remap_column(conn, "communes", "region_id", region_map)
    _remap_column(conn, "street_suggestions", "commune_id", commune_map)
    _remap_column(conn, "customer_addresses", "region_id", region_map)
    _remap_column(conn, "customer_addresses", "commune_id", commune_map)
    _remap_column(conn, "audit_logs", "resource_id", resource_map, default=0)
    _remap_column(conn, "audit_logs", "actor_id", admin_map, default=0)
    _remap_column(conn, "orders", "address_id", address_map, default=0)

    # checkout_sessions already has Integer PK; convert address_id / order_id strings.
    order_map = _id_map(conn, "orders")
    _remap_column(conn, "checkout_sessions", "address_id", address_map, default=0)
    _remap_column(conn, "checkout_sessions", "order_id", order_map, default=0)

    # JSON line product_id remap (orders still keyed by old string id until swap)
    # Skip if PK already swapped (id is int) — JSON may already be remapped.
    if not _column_type(conn, "orders", "id").startswith("int"):
        _remap_json_product_ids(conn, "orders", "lines", {**product_map, **inventory_map})
    _remap_json_product_ids(conn, "checkout_sessions", "lines", {**product_map, **inventory_map})
    _remap_json_product_ids(conn, "checkout_sessions", "reservations", {**product_map, **inventory_map})

    for table in STRING_PK_TABLES:
        _swap_pk(conn, table)


def downgrade() -> None:
    # Irreversible data migration (int ids cannot safely restore original UUIDs).
    raise NotImplementedError("Integer primary key migration cannot be downgraded safely")
