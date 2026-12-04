"""Commerce integrations, durable sync checkpoints, and Shopify webhook delivery inbox.

Revision ID: 0064_phase10_commerce_integration
Revises: 0063_phase10_merchant_dashboard
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0064_phase10_commerce_integration"
down_revision: str | None = "0063_phase10_merchant_dashboard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "commerce_integrations",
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
            "source_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("catalog_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(32), nullable=False, server_default="shopify"),
        sa.Column("shop_domain", sa.String(255), nullable=False),
        sa.Column("provider_shop_id", sa.String(128), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("granted_scopes", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("secret_ref", sa.Text(), nullable=False),
        sa.Column("api_version", sa.String(24), nullable=False, server_default="2026-10"),
        sa.Column("last_authenticated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_webhook_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.UniqueConstraint(
            "merchant_id",
            "provider",
            "shop_domain",
            name="uq_commerce_shopify_connection",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'REAUTH_REQUIRED', 'SUSPENDED', 'DISCONNECTED', 'ERROR')",
            name="ck_commerce_integrations_status",
        ),
    )
    op.create_index("ix_commerce_integrations_merchant_id", "commerce_integrations", ["merchant_id"])
    op.create_index("ix_commerce_integrations_shop_domain", "commerce_integrations", ["shop_domain"])

    op.create_table(
        "commerce_sync_checkpoints",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "integration_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("commerce_integrations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ingest_run_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("sync_mode", sa.String(24), nullable=False, server_default="FULL"),
        sa.Column("cursor", sa.Text(), nullable=True),
        sa.Column("bulk_operation_id", sa.String(128), nullable=True),
        sa.Column("pages_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fetched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="RUNNING"),
        sa.Column("source_watermark", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_commerce_sync_checkpoints_merchant_id",
        "commerce_sync_checkpoints",
        ["merchant_id"],
    )
    op.create_index(
        "ix_commerce_sync_checkpoints_integration",
        "commerce_sync_checkpoints",
        ["integration_id", "started_at"],
    )

    op.create_table(
        "shopify_webhook_deliveries",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "integration_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("commerce_integrations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("delivery_id", sa.String(255), nullable=False),
        sa.Column("event_id", sa.String(255), nullable=True),
        sa.Column("topic", sa.String(100), nullable=False),
        sa.Column("shop_domain", sa.String(255), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="RECEIVED"),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(64), nullable=True),
        sa.UniqueConstraint("integration_id", "delivery_id", name="uq_shopify_delivery"),
        sa.CheckConstraint(
            "status IN ('RECEIVED', 'QUEUED', 'PROCESSING', 'PROCESSED', 'RETRY_PENDING', 'FAILED', 'IGNORED')",
            name="ck_shopify_webhook_status",
        ),
    )
    op.create_index(
        "ix_shopify_webhook_deliveries_merchant_id",
        "shopify_webhook_deliveries",
        ["merchant_id"],
    )
    op.create_index(
        "ix_shopify_delivery_status_received",
        "shopify_webhook_deliveries",
        ["status", "received_at"],
    )


def downgrade() -> None:
    op.drop_table("shopify_webhook_deliveries")
    op.drop_table("commerce_sync_checkpoints")
    op.drop_table("commerce_integrations")
