from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_analytics import MerchantAnalyticsEvent

from .enums import MerchantEventName
from .policy import validate_event_properties

MAX_PAST_SKEW = timedelta(days=30)
MAX_FUTURE_SKEW = timedelta(minutes=5)


def validate_event_timestamp(
    occurred_at: datetime,
    *,
    now: datetime | None = None,
) -> datetime:
    if occurred_at.tzinfo is None:
        raise ValueError("EVENT_TIMESTAMP_MUST_BE_TZ_AWARE")
    ref = now or datetime.now(UTC)
    if occurred_at > ref + MAX_FUTURE_SKEW:
        raise ValueError("EVENT_TIMESTAMP_IN_FUTURE")
    if occurred_at < ref - MAX_PAST_SKEW:
        raise ValueError("EVENT_TIMESTAMP_TOO_OLD")
    return occurred_at.astimezone(UTC)


async def insert_merchant_event(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    event_id: UUID,
    event_name: MerchantEventName | str,
    occurred_at: datetime,
    source: str,
    schema_version: int = 1,
    properties: dict[str, Any] | None = None,
    widget_instance_id: UUID | None = None,
    merchant_product_id: UUID | None = None,
    merchant_offer_id: UUID | None = None,
    canonical_garment_id: UUID | None = None,
    tryon_job_id: UUID | None = None,
    redirect_id: UUID | None = None,
    save_operation_id: UUID | None = None,
    session_pseudonym: str | None = None,
) -> bool:
    """Atomically insert a validated merchant analytics event; returns False if deduplicated."""
    canonical_name = (
        event_name.value if isinstance(event_name, MerchantEventName) else MerchantEventName(event_name).value
    )
    validated_ts = validate_event_timestamp(occurred_at)
    validated_props = validate_event_properties(canonical_name, properties)

    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = (
            pg_insert(MerchantAnalyticsEvent)
            .values(
                tenant_id=tenant_id,
                event_id=event_id,
                event_name=canonical_name,
                schema_version=schema_version,
                occurred_at=validated_ts,
                source=source,
                widget_instance_id=widget_instance_id,
                merchant_product_id=merchant_product_id,
                merchant_offer_id=merchant_offer_id,
                canonical_garment_id=canonical_garment_id,
                tryon_job_id=tryon_job_id,
                redirect_id=redirect_id,
                save_operation_id=save_operation_id,
                session_pseudonym=session_pseudonym,
                properties=validated_props,
            )
            .on_conflict_do_nothing(constraint="uq_merchant_analytics_tenant_event")
        )
        res = await session.execute(stmt)
        return bool(getattr(res, "rowcount", 0))

    existing = (
        await session.execute(
            select(MerchantAnalyticsEvent.id).where(
                MerchantAnalyticsEvent.tenant_id == tenant_id,
                MerchantAnalyticsEvent.event_id == event_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False

    session.add(
        MerchantAnalyticsEvent(
            tenant_id=tenant_id,
            event_id=event_id,
            event_name=canonical_name,
            schema_version=schema_version,
            occurred_at=validated_ts,
            source=source,
            widget_instance_id=widget_instance_id,
            merchant_product_id=merchant_product_id,
            merchant_offer_id=merchant_offer_id,
            canonical_garment_id=canonical_garment_id,
            tryon_job_id=tryon_job_id,
            redirect_id=redirect_id,
            save_operation_id=save_operation_id,
            session_pseudonym=session_pseudonym,
            properties=validated_props,
        )
    )
    await session.flush()
    return True
