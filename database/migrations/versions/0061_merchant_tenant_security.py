"""Merchant roles, permissions, invitations, audit trail, and RLS hardening.

Revision ID: 0061_merchant_tenant_security
Revises: 0060_add_feedback_loop_tables
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0061_merchant_tenant_security"
down_revision: str | None = "0060_add_feedback_loop_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SYSTEM_ROLES: tuple[tuple[str, str], ...] = (
    ("OWNER", "Full control of one merchant tenant"),
    ("ADMIN", "Manage merchant users, catalog connections, and settings"),
    ("CATALOG_MANAGER", "Manage product feeds, catalog data, and sync operations"),
    ("ANALYST", "Read merchant dashboard, usage, and permitted analytics"),
    ("VIEWER", "Read-only access to permitted merchant resources"),
)

_PERMISSIONS: tuple[tuple[str, str], ...] = (
    ("merchant.read", "Read current merchant workspace"),
    ("merchant.settings.read", "Read merchant tenant configuration"),
    ("merchant.settings.update", "Update merchant tenant configuration"),
    ("merchant.members.read", "List merchant tenant members"),
    ("merchant.members.invite", "Invite users to merchant tenant"),
    ("merchant.members.update_role", "Update merchant member role"),
    ("merchant.members.revoke", "Revoke merchant membership"),
    ("catalog.read", "Read merchant catalog and offers"),
    ("catalog.sync", "Trigger merchant catalog sync"),
    ("catalog.product.update", "Update merchant product attributes or overrides"),
    ("analytics.read", "Read merchant analytics"),
    ("usage.read", "Read merchant usage summaries"),
)

_ROLE_GRANTS: dict[str, tuple[str, ...]] = {
    "OWNER": tuple(code for code, _ in _PERMISSIONS),
    "ADMIN": (
        "merchant.read",
        "merchant.settings.read",
        "merchant.settings.update",
        "merchant.members.read",
        "merchant.members.invite",
        "merchant.members.update_role",
        "merchant.members.revoke",
        "catalog.read",
        "catalog.sync",
        "catalog.product.update",
        "analytics.read",
        "usage.read",
    ),
    "CATALOG_MANAGER": (
        "merchant.read",
        "merchant.settings.read",
        "catalog.read",
        "catalog.sync",
        "catalog.product.update",
    ),
    "ANALYST": (
        "merchant.read",
        "merchant.settings.read",
        "analytics.read",
        "usage.read",
    ),
    "VIEWER": (
        "merchant.read",
        "merchant.settings.read",
        "catalog.read",
    ),
}

_RLS_TABLES: tuple[str, ...] = (
    "tenant_domains",
    "tenant_keys",
    "tenant_products",
    "widget_sessions",
    "tenant_usage",
    "merchant_invitations",
)


def upgrade() -> None:
    # 1. Roles, permissions, and role-permission mappings
    op.create_table(
        "merchant_roles",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system_role", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("name", name="uq_merchant_roles_name"),
    )

    op.create_table(
        "merchant_permissions",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("code", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("code", name="uq_merchant_permissions_code"),
    )

    op.create_table(
        "merchant_role_permissions",
        sa.Column(
            "role_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_permissions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    # 2. Seed deterministic roles and permissions
    for name, desc in _SYSTEM_ROLES:
        op.execute(
            sa.text(
                "INSERT INTO merchant_roles (name, description, is_system_role) "
                "VALUES (:name, :desc, true) ON CONFLICT (name) DO NOTHING"
            ).bindparams(name=name, desc=desc)
        )
    for code, desc in _PERMISSIONS:
        op.execute(
            sa.text(
                "INSERT INTO merchant_permissions (code, description) "
                "VALUES (:code, :desc) ON CONFLICT (code) DO NOTHING"
            ).bindparams(code=code, desc=desc)
        )
    for role_name, perm_codes in _ROLE_GRANTS.items():
        for perm_code in perm_codes:
            op.execute(
                sa.text(
                    "INSERT INTO merchant_role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM merchant_roles r, merchant_permissions p "
                    "WHERE r.name = :role_name AND p.code = :perm_code "
                    "ON CONFLICT DO NOTHING"
                ).bindparams(role_name=role_name, perm_code=perm_code)
            )

    # 3. Extend tenants
    op.add_column(
        "tenants",
        sa.Column(
            "merchant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("tenants", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("approved_by", pg.UUID(as_uuid=True), nullable=True))
    op.add_column("tenants", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("suspended_reason", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_tenants_merchant_id", "tenants", ["merchant_id"])
    op.create_check_constraint(
        "ck_tenants_status",
        "tenants",
        "status IN ('pending', 'active', 'suspended', 'closed')",
    )

    # 4. Extend tenant_keys
    op.add_column(
        "tenant_keys",
        sa.Column("scopes", sa.JSON(), nullable=False, server_default='["widget:session"]'),
    )
    op.add_column("tenant_keys", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenant_keys", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "tenant_keys", sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True)
    )

    # 5. Composite uniqueness on tenant_products
    op.create_unique_constraint(
        "uq_tenant_products_tenant_id_id", "tenant_products", ["tenant_id", "id"]
    )

    # 6. Extend tenant_members and backfill role_id safely (never escalate 'member' to admin)
    op.add_column(
        "tenant_members",
        sa.Column(
            "role_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_roles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.add_column(
        "tenant_members",
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
    )
    op.add_column(
        "tenant_members", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("tenant_members", sa.Column("revoked_by", pg.UUID(as_uuid=True), nullable=True))
    op.add_column(
        "tenant_members",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_tenant_members_role_id", "tenant_members", ["role_id"])
    op.create_check_constraint(
        "ck_tenant_members_status",
        "tenant_members",
        "status IN ('invited', 'active', 'suspended', 'revoked')",
    )
    op.execute(
        sa.text(
            "UPDATE tenant_members tm SET role_id = r.id "
            "FROM merchant_roles r "
            "WHERE r.name = CASE UPPER(COALESCE(tm.role, 'VIEWER')) "
            "WHEN 'OWNER' THEN 'OWNER' "
            "WHEN 'ADMIN' THEN 'ADMIN' "
            "WHEN 'CATALOG_MANAGER' THEN 'CATALOG_MANAGER' "
            "WHEN 'ANALYST' THEN 'ANALYST' "
            "ELSE 'VIEWER' END "
            "AND tm.role_id IS NULL"
        )
    )

    # 7. Merchant invitations
    op.create_table(
        "merchant_invitations",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("email_normalized", sa.String(320), nullable=False),
        sa.Column(
            "role_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("merchant_roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column(
            "invited_by",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "accepted_by",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("token_hash", name="uq_merchant_invitations_token_hash"),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'revoked', 'expired')",
            name="ck_merchant_invitations_status",
        ),
    )
    op.create_index("ix_merchant_invitations_tenant_id", "merchant_invitations", ["tenant_id"])
    op.create_index(
        "ix_merchant_invitations_tenant_email",
        "merchant_invitations",
        ["tenant_id", "email_normalized"],
    )

    # 8. Extend widget_sessions
    op.add_column(
        "widget_sessions",
        sa.Column(
            "key_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenant_keys.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "widget_sessions",
        sa.Column("tryon_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "widget_sessions",
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_widget_sessions_key_id", "widget_sessions", ["key_id"])

    # 9. Append-only merchant_audit_events
    op.create_table(
        "merchant_audit_events",
        sa.Column(
            "id",
            pg.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_user_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(32), nullable=False, server_default="SYSTEM"),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=True),
        sa.Column("outcome", sa.String(24), nullable=False, server_default="SUCCESS"),
        sa.Column("reason_code", sa.String(80), nullable=True),
        sa.Column("request_id", sa.String(128), nullable=True),
        sa.Column("ip_hash", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_merchant_audit_tenant_created",
        "merchant_audit_events",
        ["tenant_id", "created_at"],
    )
    op.create_index(
        "ix_merchant_audit_actor_created",
        "merchant_audit_events",
        ["actor_user_id", "created_at"],
    )
    op.create_index(
        "ix_merchant_audit_action_created",
        "merchant_audit_events",
        ["action", "created_at"],
    )

    # 10. PostgreSQL Row-Level Security policies (defence in depth)
    if op.get_bind().dialect.name == "postgresql":
        for table in _RLS_TABLES:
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
        for table in _RLS_TABLES:
            op.execute(sa.text(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}"))
            op.execute(sa.text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
            op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))

    op.drop_table("merchant_audit_events")
    op.drop_index("ix_widget_sessions_key_id", table_name="widget_sessions")
    op.drop_column("widget_sessions", "revoked_at")
    op.drop_column("widget_sessions", "tryon_count")
    op.drop_column("widget_sessions", "key_id")

    op.drop_index("ix_merchant_invitations_tenant_email", table_name="merchant_invitations")
    op.drop_index("ix_merchant_invitations_tenant_id", table_name="merchant_invitations")
    op.drop_table("merchant_invitations")

    op.drop_constraint("ck_tenant_members_status", "tenant_members", type_="check")
    op.drop_index("ix_tenant_members_role_id", table_name="tenant_members")
    op.drop_column("tenant_members", "updated_at")
    op.drop_column("tenant_members", "revoked_by")
    op.drop_column("tenant_members", "revoked_at")
    op.drop_column("tenant_members", "status")
    op.drop_column("tenant_members", "role_id")

    op.drop_constraint("uq_tenant_products_tenant_id_id", "tenant_products", type_="unique")

    op.drop_column("tenant_keys", "last_used_at")
    op.drop_column("tenant_keys", "revoked_at")
    op.drop_column("tenant_keys", "expires_at")
    op.drop_column("tenant_keys", "scopes")

    op.drop_constraint("ck_tenants_status", "tenants", type_="check")
    op.drop_index("ix_tenants_merchant_id", table_name="tenants")
    op.drop_column("tenants", "closed_at")
    op.drop_column("tenants", "suspended_reason")
    op.drop_column("tenants", "suspended_at")
    op.drop_column("tenants", "approved_by")
    op.drop_column("tenants", "approved_at")
    op.drop_column("tenants", "merchant_id")

    op.drop_table("merchant_role_permissions")
    op.drop_table("merchant_permissions")
    op.drop_table("merchant_roles")
