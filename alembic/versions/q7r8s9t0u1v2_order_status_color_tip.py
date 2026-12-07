"""Add color_tip to order_statuses.

Revision ID: q7r8s9t0u1v2
Revises: p6q7r8s9t0u1
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "q7r8s9t0u1v2"
down_revision: Union[str, Sequence[str], None] = "p6q7r8s9t0u1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLOR_BY_CODE = {
    "pending": "warning",
    "paid": "success",
    "rejected": "danger",
    "simulated": "info",
}


def upgrade() -> None:
    op.add_column(
        "order_statuses",
        sa.Column("color_tip", sa.String(length=20), nullable=False, server_default="info"),
    )
    conn = op.get_bind()
    for code, tip in COLOR_BY_CODE.items():
        conn.execute(
            sa.text("UPDATE order_statuses SET color_tip = :tip WHERE code = :code"),
            {"tip": tip, "code": code},
        )


def downgrade() -> None:
    op.drop_column("order_statuses", "color_tip")
