from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_analytics import MerchantAnalyticsDaily, MerchantAnalyticsEvent

from .enums import MerchantEventName


class MerchantAnalyticsRepository:
    """Strictly tenant-scoped read repository for merchant analytics events and daily rollups."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_event_counts(
        self,
        *,
        tenant_id: UUID,
        start_at: datetime,
        end_at: datetime,
        offer_id: UUID | None = None,
    ) -> dict[str, int]:
        stmt = (
            select(MerchantAnalyticsEvent.event_name, func.count())
            .where(
                MerchantAnalyticsEvent.tenant_id == tenant_id,
                MerchantAnalyticsEvent.occurred_at >= start_at,
                MerchantAnalyticsEvent.occurred_at < end_at,
            )
            .group_by(MerchantAnalyticsEvent.event_name)
        )
        if offer_id is not None:
            stmt = stmt.where(MerchantAnalyticsEvent.merchant_offer_id == offer_id)

        rows = (await self.session.execute(stmt)).all()
        counts: dict[str, int] = {
            "widget_impressions": 0,
            "product_detail_views": 0,
            "tryon_started": 0,
            "tryon_completed": 0,
            "tryon_failed": 0,
            "merchant_redirects": 0,
            "product_saves": 0,
        }
        name_map = {
            MerchantEventName.WIDGET_IMPRESSION.value: "widget_impressions",
            MerchantEventName.PRODUCT_DETAIL_VIEWED.value: "product_detail_views",
            MerchantEventName.TRYON_STARTED.value: "tryon_started",
            MerchantEventName.TRYON_COMPLETED.value: "tryon_completed",
            MerchantEventName.TRYON_FAILED.value: "tryon_failed",
            MerchantEventName.MERCHANT_REDIRECTED.value: "merchant_redirects",
            MerchantEventName.PRODUCT_SAVED.value: "product_saves",
        }
        for event_name, cnt in rows:
            key = name_map.get(str(event_name))
            if key is not None:
                counts[key] = int(cnt)
        return counts

    async def list_daily_rollups(
        self,
        *,
        tenant_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> list[MerchantAnalyticsDaily]:
        stmt = (
            select(MerchantAnalyticsDaily)
            .where(
                MerchantAnalyticsDaily.tenant_id == tenant_id,
                MerchantAnalyticsDaily.metric_date >= start_date.date(),
                MerchantAnalyticsDaily.metric_date < end_date.date(),
                MerchantAnalyticsDaily.dimension_type == "OVERALL",
            )
            .order_by(MerchantAnalyticsDaily.metric_date.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())
