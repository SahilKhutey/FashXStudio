from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin


class DashboardRole(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    CATALOG_MANAGER = "CATALOG_MANAGER"
    ANALYST = "ANALYST"
    SUPPORT = "SUPPORT"


class DashboardMembershipStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class ExportStatus(StrEnum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class SupportTicketStatus(StrEnum):
    OPEN = "OPEN"
    TRIAGED = "TRIAGED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_FOR_MERCHANT = "WAITING_FOR_MERCHANT"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REJECTED = "REJECTED"


class MerchantMembership(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_memberships"
    __table_args__ = (
        UniqueConstraint("merchant_id", "user_id", name="uq_merchant_membership_merchant_user"),
        Index("ix_merchant_memberships_user_status", "user_id", "status"),
        Index("ix_merchant_memberships_merchant_status", "merchant_id", "status"),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')",
            name="ck_merchant_memberships_status",
        ),
    )

    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(32), default=DashboardRole.ANALYST.value, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=DashboardMembershipStatus.ACTIVE.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class MerchantAnalyticsAttribution(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_analytics_attribution"
    __table_args__ = (
        Index("ix_merchant_event_attribution_merchant", "merchant_id", "event_id"),
    )

    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("domain_events.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    merchant_product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_products.id", ondelete="SET NULL"), nullable=True
    )
    merchant_offer_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("merchant_offers.id", ondelete="SET NULL"), nullable=True
    )
    attribution_method: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantTryOnUsage(Base, UUIDPrimaryKeyMixin):
    """Privacy-minimized merchant cost allocation ledger without shopper identity."""

    __tablename__ = "merchant_tryon_usage"
    __table_args__ = (
        Index("ix_merchant_tryon_usage_merchant_occurred", "merchant_id", "occurred_at"),
    )

    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False
    )
    job_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    usage_units: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    invoiced_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    pricing_version: Mapped[str] = mapped_column(String(64), nullable=False)
    allocation_status: Mapped[str] = mapped_column(String(24), default="ALLOCATED", nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantExport(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_exports"
    __table_args__ = (
        Index("ix_merchant_exports_merchant_created", "merchant_id", "created_at"),
        CheckConstraint(
            "status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'EXPIRED')",
            name="ck_merchant_exports_status",
        ),
    )

    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    export_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ExportStatus.QUEUED.value, nullable=False
    )
    filters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MerchantSupportTicket(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "merchant_support_tickets"
    __table_args__ = (
        Index("ix_merchant_support_merchant_created", "merchant_id", "created_at"),
        CheckConstraint(
            "status IN ('OPEN', 'TRIAGED', 'IN_PROGRESS', 'WAITING_FOR_MERCHANT', "
            "'RESOLVED', 'CLOSED', 'REJECTED')",
            name="ck_merchant_support_status",
        ),
    )

    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(nullable=True)
    ingest_run_id: Mapped[UUID | None] = mapped_column(nullable=True)
    job_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=SupportTicketStatus.OPEN.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
