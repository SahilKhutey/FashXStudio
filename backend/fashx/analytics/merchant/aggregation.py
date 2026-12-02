from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_analytics import MerchantAnalyticsDaily

from .repository import MerchantAnalyticsRepository


async def recompute_daily_aggregate(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    metric_date: date,
    dimension_type: str = "OVERALL",
    dimension_id: str | None = None,
) -> MerchantAnalyticsDaily:
    """Recompute and replace daily counts idempotently from merchant_analytics_events."""
    start_at = datetime.combine(metric_date, time.min, tzinfo=UTC)
    end_at = start_at + timedelta(days=1)

    counts = await MerchantAnalyticsRepository(session).get_event_counts(
        tenant_id=tenant_id,
        start_at=start_at,
        end_at=end_at,
    )

    existing = (
        await session.execute(
            select(MerchantAnalyticsDaily).where(
                MerchantAnalyticsDaily.tenant_id == tenant_id,
                MerchantAnalyticsDaily.metric_date == metric_date,
                MerchantAnalyticsDaily.dimension_type == dimension_type,
                MerchantAnalyticsDaily.dimension_id == dimension_id,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if existing is None:
        row = MerchantAnalyticsDaily(
            tenant_id=tenant_id,
            metric_date=metric_date,
            dimension_type=dimension_type,
            dimension_id=dimension_id,
            computed_at=now,
            **counts,
        )
        session.add(row)
        await session.flush()
        return row

    existing.widget_impressions = counts["widget_impressions"]
    existing.product_detail_views = counts["product_detail_views"]
    existing.tryon_started = counts["tryon_started"]
    existing.tryon_completed = counts["tryon_completed"]
    existing.tryon_failed = counts["tryon_failed"]
    existing.merchant_redirects = counts["merchant_redirects"]
    existing.product_saves = counts["product_saves"]
    existing.computed_at = now
    await session.flush()
    return existing
