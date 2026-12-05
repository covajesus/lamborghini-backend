"""create_location_address_tables

Revision ID: l2f3a4b5c6d7
Revises: k1e2f3a4b5c6
Create Date: 2026-12-02 13:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "l2f3a4b5c6d7"
down_revision: Union[str, Sequence[str], None] = "k1e2f3a4b5c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "regions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_regions_slug"), "regions", ["slug"], unique=True)
    op.create_index(op.f("ix_regions_sort_order"), "regions", ["sort_order"], unique=False)

    op.create_table(
        "communes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("region_id", sa.String(length=64), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_communes_region_id"), "communes", ["region_id"], unique=False)
    op.create_index(op.f("ix_communes_slug"), "communes", ["slug"], unique=False)
    op.create_index(op.f("ix_communes_sort_order"), "communes", ["sort_order"], unique=False)

    op.create_table(
        "street_suggestions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("commune_id", sa.String(length=64), nullable=False),
        sa.Column("street", sa.String(length=200), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_street_suggestions_commune_id"), "street_suggestions", ["commune_id"], unique=False)
    op.create_index(op.f("ix_street_suggestions_street"), "street_suggestions", ["street"], unique=False)

    op.create_table(
        "customer_addresses",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("recipient_name", sa.String(length=160), nullable=False),
        sa.Column("phone", sa.String(length=60), nullable=False),
        sa.Column("street", sa.String(length=255), nullable=False),
        sa.Column("region_id", sa.String(length=64), nullable=False),
        sa.Column("commune_id", sa.String(length=64), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_customer_addresses_email"), "customer_addresses", ["email"], unique=False)
    op.create_index(op.f("ix_customer_addresses_region_id"), "customer_addresses", ["region_id"], unique=False)
    op.create_index(op.f("ix_customer_addresses_commune_id"), "customer_addresses", ["commune_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_customer_addresses_commune_id"), table_name="customer_addresses")
    op.drop_index(op.f("ix_customer_addresses_region_id"), table_name="customer_addresses")
    op.drop_index(op.f("ix_customer_addresses_email"), table_name="customer_addresses")
    op.drop_table("customer_addresses")
    op.drop_index(op.f("ix_street_suggestions_street"), table_name="street_suggestions")
    op.drop_index(op.f("ix_street_suggestions_commune_id"), table_name="street_suggestions")
    op.drop_table("street_suggestions")
    op.drop_index(op.f("ix_communes_sort_order"), table_name="communes")
    op.drop_index(op.f("ix_communes_slug"), table_name="communes")
    op.drop_index(op.f("ix_communes_region_id"), table_name="communes")
    op.drop_table("communes")
    op.drop_index(op.f("ix_regions_sort_order"), table_name="regions")
    op.drop_index(op.f("ix_regions_slug"), table_name="regions")
    op.drop_table("regions")
