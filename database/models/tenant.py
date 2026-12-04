from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin


class MerchantStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class MembershipStatus(StrEnum):
    INVITED = "invited"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class WidgetConfigStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    REVOKED = "revoked"


class WidgetSessionStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    SUSPENDED = "suspended"


class WidgetUploadStatus(StrEnum):
    RESERVED = "reserved"
    VALIDATED = "validated"
    FAILED = "failed"
    EXPIRED = "expired"


class Tenant(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenants"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_tenants_slug"),
        Index("ix_tenants_slug", "slug"),
        CheckConstraint(
            "status IN ('pending', 'active', 'suspended', 'closed')",
            name="ck_tenants_status",
        ),
    )

    slug: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    plan: Mapped[str] = mapped_column(Text, default="pilot", nullable=False)
    status: Mapped[str] = mapped_column(
        Text, default=MerchantStatus.PENDING.value, nullable=False
    )
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    merchant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchants.id", ondelete="SET NULL"), index=True, nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[UUID | None] = mapped_column(nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TenantDomain(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenant_domains"
    __table_args__ = (
        UniqueConstraint("domain", name="uq_tenant_domains_domain"),
        Index("ix_tenant_domains_domain", "domain"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TenantKey(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenant_keys"
    __table_args__ = (
        UniqueConstraint("key_hash", name="uq_tenant_keys_key_hash"),
        Index("ix_tenant_keys_key_hash", "key_hash"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    key_prefix: Mapped[str] = mapped_column(Text, nullable=False)
    key_hash: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, default="default", nullable=False)
    scopes: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["widget:session"], nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TenantProduct(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenant_products"
    __table_args__ = (
        UniqueConstraint("tenant_id", "external_product_id", name="uq_tenant_external_product"),
        UniqueConstraint("tenant_id", "id", name="uq_tenant_products_tenant_id_id"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    external_product_id: Mapped[str] = mapped_column(Text, index=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    handle: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    size_chart: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantRole(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_roles"
    __table_args__ = (UniqueConstraint("name", name="uq_merchant_roles_name"),)

    name: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_system_role: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantPermissionDef(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_permissions"
    __table_args__ = (UniqueConstraint("code", name="uq_merchant_permissions_code"),)

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantRolePermission(Base):
    __tablename__ = "merchant_role_permissions"

    role_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchant_roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchant_permissions.id", ondelete="CASCADE"), primary_key=True
    )


class TenantMember(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenant_members"
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", name="uq_tenant_member"),
        CheckConstraint(
            "status IN ('invited', 'active', 'suspended', 'revoked')",
            name="ck_tenant_members_status",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(Text, default="VIEWER", nullable=False)
    role_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_roles.id", ondelete="RESTRICT"), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default=MembershipStatus.ACTIVE.value, nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by: Mapped[UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class MerchantInvitation(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_invitations"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_merchant_invitations_token_hash"),
        Index("ix_merchant_invitations_tenant_email", "tenant_id", "email_normalized"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'revoked', 'expired')",
            name="ck_merchant_invitations_status",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    role_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchant_roles.id", ondelete="RESTRICT"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=InvitationStatus.PENDING.value, nullable=False
    )
    invited_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WidgetConfig(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "widget_configs"
    __table_args__ = (
        UniqueConstraint("public_widget_id", name="uq_widget_configs_public_id"),
        Index("ix_widget_configs_public_id", "public_widget_id"),
        CheckConstraint(
            "status IN ('active', 'disabled', 'revoked')",
            name="ck_widget_configs_status",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    public_widget_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(120), default="default", nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=WidgetConfigStatus.ACTIVE.value, nullable=False
    )
    allowed_origins: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    theme: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    features: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    privacy_policy_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    consent_policy_version: Mapped[str] = mapped_column(
        String(32), default="2026.1", nullable=False
    )
    locale: Mapped[str] = mapped_column(String(16), default="en-IN", nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class WidgetSession(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "widget_sessions"
    __table_args__ = (
        UniqueConstraint("session_token", name="uq_widget_sessions_token"),
        UniqueConstraint("token_hash", name="uq_widget_sessions_token_hash"),
        Index("ix_widget_sessions_session_token", "session_token"),
        Index("ix_widget_sessions_token_hash", "token_hash"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    key_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tenant_keys.id", ondelete="SET NULL"), index=True, nullable=True
    )
    widget_config_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("widget_configs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    session_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    shopper_ip_hash: Mapped[str] = mapped_column(Text, nullable=False)
    merchant_product_id: Mapped[UUID | None] = mapped_column(nullable=True)
    merchant_offer_id: Mapped[UUID | None] = mapped_column(nullable=True)
    external_product_id: Mapped[str] = mapped_column(Text, nullable=False)
    origin_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    consent_policy_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_granted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    widget_version: Mapped[str] = mapped_column(String(32), default="2.0.0", nullable=False)
    tryon_job_id: Mapped[UUID | None] = mapped_column(nullable=True)
    tryon_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(Text, default="active", nullable=False)
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WidgetUploadReservation(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "widget_uploads"
    __table_args__ = (
        CheckConstraint(
            "status IN ('reserved', 'validated', 'failed', 'expired')",
            name="ck_widget_uploads_status",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("widget_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=WidgetUploadStatus.RESERVED.value, nullable=False
    )
    sha256_hex: Mapped[str | None] = mapped_column(String(64), nullable=True)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WidgetAnalyticsEvent(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "widget_events"
    __table_args__ = (
        Index("ix_widget_events_tenant_occurred", "tenant_id", "occurred_at"),
        Index("ix_widget_events_session", "session_id", "occurred_at"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("widget_sessions.id", ondelete="CASCADE"), nullable=False
    )
    widget_config_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("widget_configs.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="server", nullable=False)
    job_id: Mapped[UUID | None] = mapped_column(nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TenantUsage(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "tenant_usage"
    __table_args__ = (
        UniqueConstraint("tenant_id", "billing_period", name="uq_tenant_billing_period"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    billing_period: Mapped[str] = mapped_column(Text, index=True, nullable=False)
    tryon_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    session_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
