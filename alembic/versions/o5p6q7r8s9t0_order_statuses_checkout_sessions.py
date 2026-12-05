"""Create order_statuses and checkout_sessions; add orders.status_id.

Revision ID: o5p6q7r8s9t0
Revises: n4o5p6q7r8s9
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "o5p6q7r8s9t0"
down_revision: Union[str, Sequence[str], None] = "n4o5p6q7r8s9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ORDER_STATUSES = [
    ("pending", "Pendiente de pago", 10, 0),
    ("paid", "Pagado", 20, 1),
    ("rejected", "Rechazado", 30, 1),
    ("simulated", "Pago simulado", 40, 1),
]


def upgrade() -> None:
    op.create_table(
        "order_statuses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_terminal", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_order_statuses_code", "order_statuses", ["code"])
    op.create_index("ix_order_statuses_sort_order", "order_statuses", ["sort_order"])

    order_statuses = sa.table(
        "order_statuses",
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("is_terminal", sa.Boolean),
        sa.column("active", sa.Boolean),
    )
    op.bulk_insert(
        order_statuses,
        [
            {
                "code": code,
                "name": name,
                "sort_order": sort_order,
                "is_terminal": bool(is_terminal),
                "active": True,
            }
            for code, name, sort_order, is_terminal in ORDER_STATUSES
        ],
    )

    op.add_column("orders", sa.Column("status_id", sa.Integer(), nullable=True))
    op.create_index("ix_orders_status_id", "orders", ["status_id"])

    conn = op.get_bind()
    for code, _name, _sort, _term in ORDER_STATUSES:
        status_id = conn.execute(
            sa.text("SELECT id FROM order_statuses WHERE code = :code"),
            {"code": code},
        ).scalar()
        if status_id is not None:
            conn.execute(
                sa.text("UPDATE orders SET status_id = :sid WHERE status = :code"),
                {"sid": status_id, "code": code},
            )

    op.create_table(
        "checkout_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("reference", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.Column("customer_name", sa.String(length=160), nullable=False),
        sa.Column("customer_email", sa.String(length=160), nullable=False),
        sa.Column("customer_phone", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("address_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("address_snapshot", sa.JSON(), nullable=False),
        sa.Column("lines", sa.JSON(), nullable=False),
        sa.Column("subtotal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shipping", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tax", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="pending"),
        sa.Column("payment_provider", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("external_order_id", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("redirect_url", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("provider_payload", sa.JSON(), nullable=False),
        sa.Column("reservations", sa.JSON(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reference"),
    )
    op.create_index("ix_checkout_sessions_reference", "checkout_sessions", ["reference"])
    op.create_index("ix_checkout_sessions_created_at", "checkout_sessions", ["created_at"])
    op.create_index("ix_checkout_sessions_customer_email", "checkout_sessions", ["customer_email"])
    op.create_index("ix_checkout_sessions_status", "checkout_sessions", ["status"])
    op.create_index("ix_checkout_sessions_external_order_id", "checkout_sessions", ["external_order_id"])
    op.create_index("ix_checkout_sessions_order_id", "checkout_sessions", ["order_id"])


def downgrade() -> None:
    op.drop_table("checkout_sessions")
    op.drop_index("ix_orders_status_id", table_name="orders")
    op.drop_column("orders", "status_id")
    op.drop_index("ix_order_statuses_sort_order", table_name="order_statuses")
    op.drop_index("ix_order_statuses_code", table_name="order_statuses")
    op.drop_table("order_statuses")
