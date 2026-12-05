"""create_faq_items_table

Revision ID: i9c0d1e2f3a4
Revises: h8b9c0d1e2f3
Create Date: 2026-12-01 11:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "i9c0d1e2f3a4"
down_revision: Union[str, Sequence[str], None] = "h8b9c0d1e2f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "faq_items",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("topic", sa.String(length=120), nullable=False),
        sa.Column("question", sa.String(length=255), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_faq_items_topic"), "faq_items", ["topic"], unique=False)
    op.create_index(op.f("ix_faq_items_sort_order"), "faq_items", ["sort_order"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_faq_items_sort_order"), table_name="faq_items")
    op.drop_index(op.f("ix_faq_items_topic"), table_name="faq_items")
    op.drop_table("faq_items")
