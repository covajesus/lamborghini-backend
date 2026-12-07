"""Add orders.receipt_filename for admin-uploaded boletas.

Revision ID: t0u1v2w3x4y5
Revises: s9t0u1v2w3x4
Create Date: 2026-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "t0u1v2w3x4y5"
down_revision: Union[str, Sequence[str], None] = "s9t0u1v2w3x4"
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


def upgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "mysql" and _has_column(conn, "orders", "receipt_filename"):
        return
    op.add_column(
        "orders",
        sa.Column("receipt_filename", sa.String(length=180), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("orders", "receipt_filename")
