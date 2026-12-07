"""Normalize orders: InnoDB, singular primary keys, status FK, order lines.

Revision ID: s9t0u1v2w3x4
Revises: r8s9t0u1v2w3
Create Date: 2026-12-07
"""

import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "s9t0u1v2w3x4"
down_revision: Union[str, Sequence[str], None] = "r8s9t0u1v2w3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(conn, table: str, column: str) -> bool:
    found = conn.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :table AND COLUMN_NAME = :column
            """
        ),
        {"table": table, "column": column},
    ).scalar()
    return bool(found)


def _has_constraint(conn, name: str) -> bool:
    found = conn.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE() AND CONSTRAINT_NAME = :name
            """
        ),
        {"name": name},
    ).scalar()
    return bool(found)


def _has_table(conn, table: str) -> bool:
    found = conn.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :table
            """
        ),
        {"table": table},
    ).scalar()
    return bool(found)


def upgrade() -> None:
    conn = op.get_bind()
    for table in ("orders", "order_statuses", "checkout_sessions"):
        conn.execute(sa.text(f"ALTER TABLE {table} ENGINE=InnoDB"))

    if _has_column(conn, "order_statuses", "id") and not _has_column(conn, "order_statuses", "order_status_id"):
        conn.execute(
            sa.text(
                "ALTER TABLE order_statuses CHANGE id order_status_id INT NOT NULL AUTO_INCREMENT"
            )
        )
    if _has_column(conn, "orders", "id") and not _has_column(conn, "orders", "order_id"):
        conn.execute(sa.text("ALTER TABLE orders CHANGE id order_id INT NOT NULL AUTO_INCREMENT"))
    if _has_column(conn, "orders", "status_id") and not _has_column(conn, "orders", "order_status_id"):
        conn.execute(sa.text("ALTER TABLE orders CHANGE status_id order_status_id INT NULL"))
    if _has_column(conn, "checkout_sessions", "id") and not _has_column(
        conn, "checkout_sessions", "checkout_session_id"
    ):
        conn.execute(
            sa.text(
                "ALTER TABLE checkout_sessions CHANGE id checkout_session_id INT NOT NULL AUTO_INCREMENT"
            )
        )

    if not _has_column(conn, "order_statuses", "is_open"):
        op.add_column("order_statuses", sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    if not _has_column(conn, "order_statuses", "allows_manual"):
        op.add_column(
            "order_statuses",
            sa.Column("allows_manual", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        )
    conn.execute(
        sa.text(
            """
            UPDATE order_statuses
            SET is_open = CASE code
                WHEN 'paid' THEN 1 WHEN 'simulated' THEN 1
                WHEN 'processing' THEN 1 WHEN 'confirmed' THEN 1 WHEN 'shipped' THEN 1
                ELSE 0 END,
                allows_manual = CASE code
                WHEN 'processing' THEN 1 WHEN 'confirmed' THEN 1
                WHEN 'shipped' THEN 1 WHEN 'returned' THEN 1
                ELSE 0 END,
                is_terminal = CASE code WHEN 'rejected' THEN 1 WHEN 'returned' THEN 1 ELSE 0 END
            """
        )
    )

    if not _has_constraint(conn, "fk_orders_order_status_id"):
        conn.execute(
            sa.text(
                """
                ALTER TABLE orders
                ADD CONSTRAINT fk_orders_order_status_id
                FOREIGN KEY (order_status_id) REFERENCES order_statuses (order_status_id)
                """
            )
        )

    if not _has_table(conn, "order_lines"):
        conn.execute(
            sa.text(
                """
                CREATE TABLE order_lines (
                    order_line_id INT NOT NULL AUTO_INCREMENT,
                    order_id INT NOT NULL,
                    product_id INT NOT NULL,
                    variant_id VARCHAR(80) NOT NULL DEFAULT '',
                    name VARCHAR(200) NOT NULL DEFAULT '',
                    qty INT NOT NULL,
                    unit_price INT NOT NULL DEFAULT 0,
                    line_total INT NOT NULL DEFAULT 0,
                    inventory_id INT NULL,
                    PRIMARY KEY (order_line_id),
                    KEY ix_order_lines_order_id (order_id),
                    KEY ix_order_lines_product_id (product_id),
                    CONSTRAINT fk_order_lines_order_id
                        FOREIGN KEY (order_id) REFERENCES orders (order_id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
        )

    if _has_column(conn, "orders", "lines"):
        rows = conn.execute(sa.text("SELECT order_id, `lines` FROM orders")).all()
        for order_id, raw in rows:
            payload = raw
            if isinstance(payload, str):
                payload = json.loads(payload or "[]")
            for line in payload or []:
                qty = int(line.get("qty") or line.get("quantity") or 1)
                unit = int(line.get("unit_price") or 0)
                inventory = line.get("inventory_id")
                conn.execute(
                    sa.text(
                        """
                        INSERT INTO order_lines
                            (order_id, product_id, variant_id, name, qty, unit_price, line_total, inventory_id)
                        VALUES
                            (:order_id, :product_id, :variant_id, :name, :qty, :unit_price, :line_total, :inventory_id)
                        """
                    ),
                    {
                        "order_id": order_id,
                        "product_id": int(line.get("product_id") or 0),
                        "variant_id": str(line.get("variant_id") or ""),
                        "name": str(line.get("name") or "")[:200],
                        "qty": qty,
                        "unit_price": unit,
                        "line_total": int(line.get("line_total") or unit * qty),
                        "inventory_id": int(inventory) if inventory else None,
                    },
                )
        conn.execute(sa.text("ALTER TABLE orders DROP COLUMN `lines`"))

    conn.execute(sa.text("ALTER TABLE checkout_sessions MODIFY order_id INT NULL"))
    conn.execute(
        sa.text(
            """
            UPDATE checkout_sessions
            SET order_id = NULL
            WHERE order_id = 0
               OR order_id NOT IN (SELECT order_id FROM orders)
            """
        )
    )
    if not _has_constraint(conn, "fk_checkout_sessions_order_id"):
        conn.execute(
            sa.text(
                """
                ALTER TABLE checkout_sessions
                ADD CONSTRAINT fk_checkout_sessions_order_id
                FOREIGN KEY (order_id) REFERENCES orders (order_id)
                """
            )
        )


def downgrade() -> None:
    conn = op.get_bind()
    if _has_constraint(conn, "fk_checkout_sessions_order_id"):
        conn.execute(sa.text("ALTER TABLE checkout_sessions DROP FOREIGN KEY fk_checkout_sessions_order_id"))
    if _has_constraint(conn, "fk_orders_order_status_id"):
        conn.execute(sa.text("ALTER TABLE orders DROP FOREIGN KEY fk_orders_order_status_id"))
    if _has_table(conn, "order_lines"):
        conn.execute(sa.text("DROP TABLE order_lines"))
    if not _has_column(conn, "orders", "lines"):
        op.add_column("orders", sa.Column("lines", sa.JSON(), nullable=True))
