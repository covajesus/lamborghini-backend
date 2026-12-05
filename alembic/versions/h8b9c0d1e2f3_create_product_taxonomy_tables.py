"""create_product_taxonomy_tables

Revision ID: h8b9c0d1e2f3
Revises: g7a8b9c0d1e2
Create Date: 2026-12-01 08:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "h8b9c0d1e2f3"
down_revision: Union[str, Sequence[str], None] = "g7a8b9c0d1e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_taxonomy_table(name: str) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f(f"ix_{name}_slug"), name, ["slug"], unique=True)
    op.create_index(op.f(f"ix_{name}_sort_order"), name, ["sort_order"], unique=False)


def _drop_taxonomy_table(name: str) -> None:
    op.drop_index(op.f(f"ix_{name}_sort_order"), table_name=name)
    op.drop_index(op.f(f"ix_{name}_slug"), table_name=name)
    op.drop_table(name)


def upgrade() -> None:
    _create_taxonomy_table("product_groups")
    _create_taxonomy_table("product_types")
    _create_taxonomy_table("product_lines")


def downgrade() -> None:
    _drop_taxonomy_table("product_lines")
    _drop_taxonomy_table("product_types")
    _drop_taxonomy_table("product_groups")
