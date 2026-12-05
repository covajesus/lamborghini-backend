"""extend_payments_for_gateways

Revision ID: j0d1e2f3a4b5
Revises: i9c0d1e2f3a4
Create Date: 2026-12-02 11:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "j0d1e2f3a4b5"
down_revision: Union[str, Sequence[str], None] = "i9c0d1e2f3a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("provider", sa.String(length=40), nullable=False, server_default=""))
    op.add_column("payments", sa.Column("external_id", sa.String(length=120), nullable=False, server_default=""))
    op.add_column("payments", sa.Column("customer_email", sa.String(length=160), nullable=False, server_default=""))
    op.add_column("payments", sa.Column("customer_phone", sa.String(length=60), nullable=False, server_default=""))
    op.add_column("payments", sa.Column("redirect_url", sa.String(length=500), nullable=False, server_default=""))
    op.add_column(
        "payments",
        sa.Column("provider_payload", sa.JSON(), nullable=False, server_default=sa.text("(JSON_OBJECT())")),
    )
    op.create_index(op.f("ix_payments_external_id"), "payments", ["external_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payments_external_id"), table_name="payments")
    op.drop_column("payments", "provider_payload")
    op.drop_column("payments", "redirect_url")
    op.drop_column("payments", "customer_phone")
    op.drop_column("payments", "customer_email")
    op.drop_column("payments", "external_id")
    op.drop_column("payments", "provider")
