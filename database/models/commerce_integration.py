from __future__ import annotations

from datetime import datetime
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
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin


class CommerceConnectionStatus(StrEnum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REAUTH_REQUIRED = "REAUTH_REQUIRED"
    SUSPENDED = "SUSPENDED"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"


class WebhookDeliveryStatus(StrEnum):
    RECEIVED = "RECEIVED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    RETRY_PENDING = "RETRY_PENDING"
    FAILED = "FAILED"
    IGNORED = "IGNORED"


class CommerceIntegration(Base, UUIDPrimaryKeyMixin):
    """Merchant-scoped commerce platform connection storing only secret references."""

    __tablename__ = "commerce_integrations"
    __table_args__ = (
        UniqueConstraint(
            "merchant_id",
            "provider",
            "shop_domain",
            name="uq_commerce_shopify_connection",
        ),
        Index("ix_commerce_integrations_shop_domain", "shop_domain"),
        CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'REAUTH_REQUIRED', 'SUSPENDED', 'DISCONNECTED', 'ERROR')",
            name="ck_commerce_integrations_status",
        ),
    )

    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("catalog_sources.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(32), default="shopify", nullable=False)
    shop_domain: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_shop_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=CommerceConnectionStatus.PENDING.value, nullable=False
    )
    granted_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    secret_ref: Mapped[str] = mapped_column(Text, nullable=False)
    api_version: Mapped[str] = mapped_column(String(24), default="2026-10", nullable=False)
    last_authenticated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_webhook_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CommerceSyncCheckpoint(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "commerce_sync_checkpoints"
    __table_args__ = (
        Index("ix_commerce_sync_checkpoints_integration", "integration_id", "started_at"),
    )

    integration_id: Mapped[UUID] = mapped_column(
        ForeignKey("commerce_integrations.id", ondelete="CASCADE"), nullable=False
    )
    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingest_run_id: Mapped[UUID | None] = mapped_column(nullable=True)
    sync_mode: Mapped[str] = mapped_column(String(24), default="FULL", nullable=False)
    cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    bulk_operation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    pages_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="RUNNING", nullable=False)
    source_watermark: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShopifyWebhookDelivery(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "shopify_webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("integration_id", "delivery_id", name="uq_shopify_delivery"),
        Index("ix_shopify_delivery_status_received", "status", "received_at"),
        CheckConstraint(
            "status IN ('RECEIVED', 'QUEUED', 'PROCESSING', 'PROCESSED', 'RETRY_PENDING', 'FAILED', 'IGNORED')",
            name="ck_shopify_webhook_status",
        ),
    )

    integration_id: Mapped[UUID] = mapped_column(
        ForeignKey("commerce_integrations.id", ondelete="CASCADE"), nullable=False
    )
    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delivery_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    shop_domain: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=WebhookDeliveryStatus.RECEIVED.value, nullable=False
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
