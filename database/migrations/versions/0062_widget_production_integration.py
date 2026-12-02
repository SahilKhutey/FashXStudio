"""Production widget configs, hashed session tokens, uploads, events, and RLS.

Revision ID: 0062_widget_production_integration
Revises: 0061_merchant_tenant_security
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0062_widget_production_integration"
down_revision: str | None = "0061_merchant_tenant_security"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_WIDGET_RLS_TABLES: tuple[str, ...] = (
    "widget_configs",
    "widget_uploads",
    "widget_events",
)


def upgrade() -> None:
    op.create_table(
        "widget_configs",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("public_widget_id", sa.String(128), nullable=False),
        sa.Column("name", sa.String(120), nullable=False, server_default="default"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("allowed_origins", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("theme", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("features", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("privacy_policy_url", sa.Text(), nullable=True),
        sa.Column("consent_policy_version", sa.String(32), nullable=False, server_default="2026.1"),
        sa.Column("locale", sa.String(16), nullable=False, server_default="en-IN"),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.UniqueConstraint("public_widget_id", name="uq_widget_configs_public_id"),
        sa.CheckConstraint(
            "status IN ('active', 'disabled', 'revoked')",
            name="ck_widget_configs_status",
        ),
    )
    op.create_index("ix_widget_configs_tenant_id", "widget_configs", ["tenant_id"])
    op.create_index("ix_widget_configs_public_id", "widget_configs", ["public_widget_id"])

    # Extend widget_sessions with hashed tokens and product/offer bindings
    op.add_column(
        "widget_sessions",
        sa.Column(
            "widget_config_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("widget_configs.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("widget_sessions", sa.Column("token_hash", sa.String(128), nullable=True))
    op.add_column(
        "widget_sessions",
        sa.Column("merchant_product_id", pg.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "widget_sessions",
        sa.Column("merchant_offer_id", pg.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("widget_sessions", sa.Column("origin_domain", sa.String(255), nullable=True))
    op.add_column(
        "widget_sessions",
        sa.Column("consent_policy_version", sa.String(32), nullable=True),
    )
    op.add_column(
        "widget_sessions",
        sa.Column("consent_granted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "widget_sessions",
        sa.Column("widget_version", sa.String(32), nullable=False, server_default="2.0.0"),
    )
    op.add_column("widget_sessions", sa.Column("tryon_job_id", pg.UUID(as_uuid=True), nullable=True))
    op.add_column(
        "widget_sessions",
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_widget_sessions_widget_config_id", "widget_sessions", ["widget_config_id"])
    op.create_index("ix_widget_sessions_token_hash", "widget_sessions", ["token_hash"])
    op.create_unique_constraint("uq_widget_sessions_token_hash", "widget_sessions", ["token_hash"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            sa.text(
                "UPDATE widget_sessions SET token_hash = encode(sha256(convert_to(session_token, 'UTF8')), 'hex') "
                "WHERE token_hash IS NULL AND session_token IS NOT NULL"
            )
        )

    op.create_table(
        "widget_uploads",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("widget_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="reserved"),
        sa.Column("sha256_hex", sa.String(64), nullable=True),
        sa.Column("width_px", sa.Integer(), nullable=True),
        sa.Column("height_px", sa.Integer(), nullable=True),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('reserved', 'validated', 'failed', 'expired')",
            name="ck_widget_uploads_status",
        ),
    )
    op.create_index("ix_widget_uploads_tenant_id", "widget_uploads", ["tenant_id"])
    op.create_index("ix_widget_uploads_session_id", "widget_uploads", ["session_id"])

    op.create_table(
        "widget_events",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("widget_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "widget_config_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("widget_configs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("source", sa.String(16), nullable=False, server_default="server"),
        sa.Column("job_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_widget_events_tenant_id", "widget_events", ["tenant_id"])
    op.create_index(
        "ix_widget_events_tenant_occurred",
        "widget_events",
        ["tenant_id", "occurred_at"],
    )
    op.create_index(
        "ix_widget_events_session",
        "widget_events",
        ["session_id", "occurred_at"],
    )

    if op.get_bind().dialect.name == "postgresql":
        for table in _WIDGET_RLS_TABLES:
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
        for table in _WIDGET_RLS_TABLES:
            op.execute(sa.text(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}"))
            op.execute(sa.text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
            op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))

    op.drop_table("widget_events")
    op.drop_table("widget_uploads")

    op.drop_constraint("uq_widget_sessions_token_hash", "widget_sessions", type_="unique")
    op.drop_index("ix_widget_sessions_token_hash", table_name="widget_sessions")
    op.drop_index("ix_widget_sessions_widget_config_id", table_name="widget_sessions")
    op.drop_column("widget_sessions", "last_activity_at")
    op.drop_column("widget_sessions", "tryon_job_id")
    op.drop_column("widget_sessions", "widget_version")
    op.drop_column("widget_sessions", "consent_granted_at")
    op.drop_column("widget_sessions", "consent_policy_version")
    op.drop_column("widget_sessions", "origin_domain")
    op.drop_column("widget_sessions", "merchant_offer_id")
    op.drop_column("widget_sessions", "merchant_product_id")
    op.drop_column("widget_sessions", "token_hash")
    op.drop_column("widget_sessions", "widget_config_id")

    op.drop_table("widget_configs")
