"""Merchant memberships, TryOn/event attribution, usage ledger, exports, and support tickets.

Revision ID: 0063_phase10_merchant_dashboard
Revises: 0062_widget_production_integration
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0063_phase10_merchant_dashboard"
down_revision: str | None = "0062_widget_production_integration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. merchant_memberships
    op.create_table(
        "merchant_memberships",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False, server_default="ANALYST"),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("merchant_id", "user_id", name="uq_merchant_membership_merchant_user"),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')",
            name="ck_merchant_memberships_status",
        ),
    )
    op.create_index(
        "ix_merchant_memberships_user_status",
        "merchant_memberships",
        ["user_id", "status"],
    )
    op.create_index(
        "ix_merchant_memberships_merchant_status",
        "merchant_memberships",
        ["merchant_id", "status"],
    )

    # 2. TryOnJob merchant attribution columns
    op.add_column(
        "tryon_jobs",
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "tryon_jobs",
        sa.Column(
            "merchant_offer_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_offers.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_tryon_jobs_merchant_id", "tryon_jobs", ["merchant_id"])
    op.create_index("ix_tryon_jobs_merchant_offer_id", "tryon_jobs", ["merchant_offer_id"])
    op.create_index("ix_tryon_jobs_merchant_created", "tryon_jobs", ["merchant_id", "created_at"])

    # 3. merchant_analytics_attribution
    op.create_table(
        "merchant_analytics_attribution",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "event_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("domain_events.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "merchant_product_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_products.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "merchant_offer_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_offers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("attribution_method", sa.String(32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_merchant_analytics_attribution_merchant_id",
        "merchant_analytics_attribution",
        ["merchant_id"],
    )
    op.create_index(
        "ix_merchant_event_attribution_merchant",
        "merchant_analytics_attribution",
        ["merchant_id", "event_id"],
    )

    # 4. merchant_tryon_usage
    op.create_table(
        "merchant_tryon_usage",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_reference", sa.String(128), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("usage_units", sa.Numeric(12, 4), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(12, 4), nullable=True),
        sa.Column("invoiced_cost", sa.Numeric(12, 4), nullable=True),
        sa.Column("currency", sa.String(8), nullable=False, server_default="USD"),
        sa.Column("pricing_version", sa.String(64), nullable=False),
        sa.Column("allocation_status", sa.String(24), nullable=False, server_default="ALLOCATED"),
        sa.Column("outcome", sa.String(24), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_merchant_tryon_usage_merchant_occurred",
        "merchant_tryon_usage",
        ["merchant_id", "occurred_at"],
    )

    # 5. merchant_exports
    op.create_table(
        "merchant_exports",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "requested_by",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("export_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="QUEUED"),
        sa.Column("filters", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("storage_key", sa.Text(), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'EXPIRED')",
            name="ck_merchant_exports_status",
        ),
    )
    op.create_index("ix_merchant_exports_merchant_id", "merchant_exports", ["merchant_id"])
    op.create_index(
        "ix_merchant_exports_merchant_created",
        "merchant_exports",
        ["merchant_id", "created_at"],
    )

    # 6. merchant_support_tickets
    op.create_table(
        "merchant_support_tickets",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("ingest_run_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("job_reference", sa.String(128), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="OPEN"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'TRIAGED', 'IN_PROGRESS', 'WAITING_FOR_MERCHANT', "
            "'RESOLVED', 'CLOSED', 'REJECTED')",
            name="ck_merchant_support_status",
        ),
    )
    op.create_index(
        "ix_merchant_support_tickets_merchant_id",
        "merchant_support_tickets",
        ["merchant_id"],
    )
    op.create_index(
        "ix_merchant_support_merchant_created",
        "merchant_support_tickets",
        ["merchant_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_table("merchant_support_tickets")
    op.drop_table("merchant_exports")
    op.drop_table("merchant_tryon_usage")
    op.drop_table("merchant_analytics_attribution")

    op.drop_index("ix_tryon_jobs_merchant_created", table_name="tryon_jobs")
    op.drop_index("ix_tryon_jobs_merchant_offer_id", table_name="tryon_jobs")
    op.drop_index("ix_tryon_jobs_merchant_id", table_name="tryon_jobs")
    op.drop_column("tryon_jobs", "merchant_offer_id")
    op.drop_column("tryon_jobs", "merchant_id")

    op.drop_table("merchant_memberships")
