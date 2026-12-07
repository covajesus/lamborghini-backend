"""Add fulfillment order statuses and allow paid orders to move forward.

Revision ID: r8s9t0u1v2w3
Revises: q7r8s9t0u1v2
Create Date: 2026-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "r8s9t0u1v2w3"
down_revision: Union[str, Sequence[str], None] = "q7r8s9t0u1v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_STATUSES = (
    ("processing", "En proceso", "warning", 50, 0),
    ("confirmed", "Confirmado", "success", 60, 0),
    ("shipped", "Enviado", "info", 70, 0),
    ("returned", "Devuelto", "danger", 80, 1),
)


def upgrade() -> None:
    conn = op.get_bind()
    for code, name, tip, sort_order, terminal in NEW_STATUSES:
        exists = conn.execute(
            sa.text("SELECT id FROM order_statuses WHERE code = :code"),
            {"code": code},
        ).first()
        if exists:
            continue
        conn.execute(
            sa.text(
                """
                INSERT INTO order_statuses (code, name, color_tip, sort_order, is_terminal, active)
                VALUES (:code, :name, :tip, :sort_order, :terminal, 1)
                """
            ),
            {
                "code": code,
                "name": name,
                "tip": tip,
                "sort_order": sort_order,
                "terminal": terminal,
            },
        )
    conn.execute(sa.text("UPDATE order_statuses SET is_terminal = 0 WHERE code IN ('paid', 'simulated')"))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "UPDATE order_statuses SET is_terminal = 1 WHERE code IN ('paid', 'simulated')"
        )
    )
    conn.execute(
        sa.text(
            "DELETE FROM order_statuses WHERE code IN ('processing', 'confirmed', 'shipped', 'returned')"
        )
    )
