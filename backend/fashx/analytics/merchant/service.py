from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .repository import MerchantAnalyticsRepository


def safe_rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 6)


class MerchantAnalyticsService:
    """Tenant-scoped descriptive engagement & VTO analytics service (no sales/returns claims)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = MerchantAnalyticsRepository(session)

    async def get_summary(
        self,
        *,
        tenant_id: UUID,
        start_at: datetime,
        end_at: datetime,
        offer_id: UUID | None = None,
    ) -> dict[str, Any]:
        counts = await self.repository.get_event_counts(
            tenant_id=tenant_id,
            start_at=start_at,
            end_at=end_at,
            offer_id=offer_id,
        )
        started = counts["tryon_started"]
        completed = counts["tryon_completed"]
        failed = counts["tryon_failed"]

        return {
            "data": {
                "reporting_window": {
                    "start_at": start_at.isoformat(),
                    "end_at": end_at.isoformat(),
                    "timezone": "UTC",
                },
                "metrics": {
                    **counts,
                    "tryon_completion_rate": safe_rate(completed, started),
                    "tryon_failure_rate": safe_rate(failed, started),
                },
                "data_quality": {
                    "late_events_pending": False,
                    "attribution_coverage": "VERIFIED" if offer_id is None else "OFFER_SCOPED",
                    "transaction_data_available": False,
                },
            },
            "meta": {
                "computed_at": datetime.now(UTC).isoformat(),
                "aggregation_version": 1,
            },
        }

    async def get_funnel(
        self,
        *,
        tenant_id: UUID,
        start_at: datetime,
        end_at: datetime,
    ) -> dict[str, Any]:
        counts = await self.repository.get_event_counts(
            tenant_id=tenant_id,
            start_at=start_at,
            end_at=end_at,
        )
        impressions = counts["widget_impressions"]
        views = counts["product_detail_views"]
        started = counts["tryon_started"]
        completed = counts["tryon_completed"]
        redirects = counts["merchant_redirects"]

        return {
            "stages": counts,
            "rates": {
                "widget_to_detail_rate": safe_rate(views, impressions),
                "detail_to_tryon_rate": safe_rate(started, views),
                "tryon_completion_rate": safe_rate(completed, started),
                "tryon_to_redirect_rate": safe_rate(redirects, completed),
            },
            "transaction_data_available": False,
        }
