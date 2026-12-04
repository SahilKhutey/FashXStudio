from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin


class MerchantAnalyticsEvent(Base, UUIDPrimaryKeyMixin):
    """Immutable, tenant-scoped merchant analytics event ledger."""

    __tablename__ = "merchant_analytics_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_id", name="uq_merchant_analytics_tenant_event"),
        Index("ix_merchant_analytics_tenant_time", "tenant_id", "occurred_at"),
        Index("ix_merchant_analytics_tenant_event_time", "tenant_id", "event_name", "occurred_at"),
        Index("ix_merchant_analytics_offer_time", "tenant_id", "merchant_offer_id", "occurred_at"),
        CheckConstraint("schema_version >= 1", name="ck_merchant_analytics_schema_version"),
        CheckConstraint(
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

    tenant_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    event_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    event_name: Mapped[str] = mapped_column(String(80), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    widget_instance_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    merchant_product_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    merchant_offer_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    canonical_garment_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    tryon_job_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    redirect_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    save_operation_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    session_pseudonym: Mapped[str | None] = mapped_column(String(128), nullable=True)
    properties: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class MerchantAnalyticsDaily(Base, UUIDPrimaryKeyMixin):
    """Idempotent daily merchant analytics rollup keyed by tenant, date, and dimension."""

    __tablename__ = "merchant_analytics_daily"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "metric_date",
            "dimension_type",
            "dimension_id",
            name="uq_merchant_analytics_daily_dimension",
        ),
        Index("ix_merchant_analytics_daily_lookup", "tenant_id", "metric_date"),
    )

    tenant_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    dimension_type: Mapped[str] = mapped_column(String(20), default="OVERALL", nullable=False)
    dimension_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    widget_impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    product_detail_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tryon_started: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tryon_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tryon_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    merchant_redirects: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    product_saves: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
