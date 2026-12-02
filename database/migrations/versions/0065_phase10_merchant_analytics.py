"""Tenant-scoped merchant analytics event ledger, daily rollups, and RLS policies.

Revision ID: 0065_phase10_merchant_analytics
Revises: 0064_phase10_commerce_integration
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0065_phase10_merchant_analytics"
down_revision: str | None = "0064_phase10_commerce_integration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ANALYTICS_RLS_TABLES: tuple[str, ...] = (
    "merchant_analytics_events",
    "merchant_analytics_daily",
)


def upgrade() -> None:
    op.create_table(
        "merchant_analytics_events",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("event_name", sa.String(80), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("widget_instance_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("merchant_product_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("merchant_offer_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("canonical_garment_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("tryon_job_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("redirect_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("save_operation_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("session_pseudonym", sa.String(128), nullable=True),
        sa.Column("properties", sa.JSON(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("tenant_id", "event_id", name="uq_merchant_analytics_tenant_event"),
        sa.CheckConstraint("schema_version >= 1", name="ck_merchant_analytics_schema_version"),
        sa.CheckConstraint(
            "event_name IN ("
            "'merchant_widget_impression', "
            "'merchant_product_detail_viewed', "
            "'merchant_tryon_started', "
            "'merchant_tryon_completed', "
            "'merchant_tryon_failed', "
            "'merchant_redirected', "
            "'merchant_product_saved'"
            ")",
            name="ck_merchant_analytics_event_name",
        ),
    )
    op.create_index(
        "ix_merchant_analytics_tenant_time",
        "merchant_analytics_events",
        ["tenant_id", "occurred_at"],
    )
    op.create_index(
        "ix_merchant_analytics_tenant_event_time",
        "merchant_analytics_events",
        ["tenant_id", "event_name", "occurred_at"],
    )
    op.create_index(
        "ix_merchant_analytics_offer_time",
        "merchant_analytics_events",
        ["tenant_id", "merchant_offer_id", "occurred_at"],
    )

    op.create_table(
        "merchant_analytics_daily",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("metric_date", sa.Date(), nullable=False),
        sa.Column("dimension_type", sa.String(20), nullable=False, server_default="OVERALL"),
        sa.Column("dimension_id", sa.String(128), nullable=True),
        sa.Column("widget_impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("product_detail_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tryon_started", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tryon_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tryon_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("merchant_redirects", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("product_saves", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "metric_date",
            "dimension_type",
            "dimension_id",
            name="uq_merchant_analytics_daily_dimension",
        ),
    )
    op.create_index(
        "ix_merchant_analytics_daily_lookup",
        "merchant_analytics_daily",
        ["tenant_id", "metric_date"],
    )

    if op.get_bind().dialect.name == "postgresql":
        for table in _ANALYTICS_RLS_TABLES:
            op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
            op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
            op.execute(
                sa.text(
                    f"CREATE POLICY {table}_tenant_isolation ON {table} "
                    "USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid) "
                    "WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)"
                )
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in _ANALYTICS_RLS_TABLES:
            op.execute(sa.text(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}"))
            op.execute(sa.text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
            op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))

    op.drop_table("merchant_analytics_daily")
    op.drop_table("merchant_analytics_events")
