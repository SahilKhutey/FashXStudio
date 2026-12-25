from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.catalog import CatalogSource, IngestRun, MerchantProduct
from database.models.catalog_image import CatalogImageAsset, ImageAssetStatus
from database.models.commerce_feedback import DomainEvent
from database.models.merchant_dashboard import (
    MerchantAnalyticsAttribution,
    MerchantTryOnUsage,
)
from database.models.tryon import TryOnJob

from .schemas import (
    CatalogStatusSummary,
    DashboardOverview,
    EngagementSummary,
    ImageStatusSummary,
    IngestionRunItem,
    IngestionSummary,
    ReportingWindow,
    UsageCostSummary,
    VtoAnalyticsSummary,
)


def reporting_bounds(
    start_date: date,
    end_date: date,
    timezone_name: str,
) -> tuple[datetime, datetime]:
    """Convert inclusive start_date and inclusive end_date to [start_utc, end_utc) half-open bounds."""
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="INVALID_REPORTING_WINDOW",
        )
    if (end_date - start_date).days > 365:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="REPORTING_WINDOW_TOO_LARGE",
        )
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="INVALID_TIMEZONE",
        ) from exc

    start_local = datetime.combine(start_date, time.min, tzinfo=tz)
    end_local = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def compute_latency_stats(durations_seconds: list[float]) -> tuple[float | None, float | None, float | None]:
    if not durations_seconds:
        return None, None, None
    sorted_vals = sorted(durations_seconds)
    n = len(sorted_vals)
    avg = sum(sorted_vals) / n

    def _percentile(p: float) -> float:
        if n == 1:
            return sorted_vals[0]
        idx = p * (n - 1)
        lo = int(idx)
        hi = min(lo + 1, n - 1)
        frac = idx - lo
        return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac

    return round(avg, 3), round(_percentile(0.50), 3), round(_percentile(0.95), 3)


class MerchantReportingService:
    """Tenant-scoped reporting aggregator over persisted catalog, VTO, attribution, and usage tables."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_catalog_summary(self, merchant_id: UUID) -> CatalogStatusSummary:
        total = int(
            (
                await self.db.execute(
                    select(func.count(MerchantProduct.id)).where(
                        MerchantProduct.merchant_id == merchant_id
                    )
                )
            ).scalar_one()
            or 0
        )
        active = int(
            (
                await self.db.execute(
                    select(func.count(MerchantProduct.id)).where(
                        MerchantProduct.merchant_id == merchant_id,
                        func.lower(MerchantProduct.status) == "active",
                    )
                )
            ).scalar_one()
            or 0
        )
        return CatalogStatusSummary(
            merchant_id=merchant_id,
            total_products=total,
            active_products=active,
            inactive_products=max(0, total - active),
            last_updated_at=datetime.now(UTC) if total > 0 else None,
        )

    async def get_ingestion_summary(
        self,
        merchant_id: UUID,
        *,
        limit: int = 20,
    ) -> IngestionSummary:
        runs = (
            await self.db.execute(
                select(IngestRun)
                .join(CatalogSource, CatalogSource.id == IngestRun.source_id)
                .where(CatalogSource.merchant_id == merchant_id)
                .order_by(IngestRun.started_at.desc())
                .limit(max(1, min(limit, 100)))
            )
        ).scalars().all()

        items = []
        for r in runs:
            counts = r.counts if isinstance(r.counts, dict) else {}
            items.append(
                IngestionRunItem(
                    run_id=r.id,
                    source_id=r.source_id,
                    status=str(getattr(r, "status", "unknown")),
                    fetched=int(counts.get("fetched", counts.get("total", 0)) or 0),
                    inserted=int(counts.get("inserted", counts.get("created", 0)) or 0),
                    updated=int(counts.get("updated", 0) or 0),
                    rejected=int(counts.get("rejected", counts.get("quarantined", 0)) or 0),
                    started_at=r.started_at,
                    finished_at=getattr(r, "finished_at", None),
                )
            )
        return IngestionSummary(merchant_id=merchant_id, runs=items, total=len(items))

    async def get_image_summary(self, merchant_id: UUID) -> ImageStatusSummary:
        rows = (
            await self.db.execute(
                select(CatalogImageAsset.status, func.count(CatalogImageAsset.id))
                .where(CatalogImageAsset.merchant_id == merchant_id)
                .group_by(CatalogImageAsset.status)
            )
        ).all()

        counts: dict[str, int] = {}
        for status_val, count_val in rows:
            key = str(getattr(status_val, "value", status_val)).upper()
            counts[key] = counts.get(key, 0) + int(count_val or 0)

        ready = counts.get(ImageAssetStatus.ACTIVE.value, 0)
        failed = (
            counts.get(ImageAssetStatus.REJECTED.value, 0)
            + counts.get(ImageAssetStatus.DELETION_FAILED.value, 0)
        )
        pending = (
            counts.get(ImageAssetStatus.PENDING.value, 0)
            + counts.get(ImageAssetStatus.DELETION_PENDING.value, 0)
        )
        blocked = counts.get(ImageAssetStatus.SUSPENDED.value, 0)
        total = ready + failed + pending + blocked

        return ImageStatusSummary(
            merchant_id=merchant_id,
            total_images=total,
            ready_images=ready,
            failed_images=failed,
            pending_images=pending,
            blocked_images=blocked,
        )

    async def get_vto_summary(
        self,
        merchant_id: UUID,
        *,
        start_date: date,
        end_date: date,
        timezone_name: str,
    ) -> VtoAnalyticsSummary:
        start_utc, end_utc = reporting_bounds(start_date, end_date, timezone_name)
        jobs = (
            await self.db.execute(
                select(TryOnJob).where(
                    TryOnJob.merchant_id == merchant_id,
                    TryOnJob.created_at >= start_utc,
                    TryOnJob.created_at < end_utc,
                )
            )
        ).scalars().all()

        total = len(jobs)
        successful = 0
        failed = 0
        pending = 0
        durations: list[float] = []

        for job in jobs:
            st = str(job.status).lower()
            if st in ("completed", "succeeded"):
                successful += 1
                if job.completed_at and job.created_at:
                    durations.append((job.completed_at - job.created_at).total_seconds())
            elif st in ("failed", "cancelled", "expired"):
                failed += 1
            else:
                pending += 1

        avg_s, p50_s, p95_s = compute_latency_stats(durations)
        return VtoAnalyticsSummary(
            merchant_id=merchant_id,
            reporting_window=ReportingWindow(
                start_date=start_date,
                end_date=end_date,
                timezone=timezone_name,
            ),
            total_jobs=total,
            successful_jobs=successful,
            failed_jobs=failed,
            pending_jobs=pending,
            success_rate=round(successful / total, 4) if total > 0 else None,
            failure_rate=round(failed / total, 4) if total > 0 else None,
            average_completion_seconds=avg_s,
            p50_completion_seconds=p50_s,
            p95_completion_seconds=p95_s,
        )

    async def get_engagement_summary(
        self,
        merchant_id: UUID,
        *,
        start_date: date,
        end_date: date,
        timezone_name: str,
    ) -> EngagementSummary:
        start_utc, end_utc = reporting_bounds(start_date, end_date, timezone_name)
        events = (
            await self.db.execute(
                select(DomainEvent.event_type)
                .join(
                    MerchantAnalyticsAttribution,
                    MerchantAnalyticsAttribution.event_id == DomainEvent.id,
                )
                .where(
                    MerchantAnalyticsAttribution.merchant_id == merchant_id,
                    MerchantAnalyticsAttribution.created_at >= start_utc,
                    MerchantAnalyticsAttribution.created_at < end_utc,
                )
            )
        ).scalars().all()

        impressions = sum(1 for e in events if str(e).lower() in ("impression", "product_impression"))
        clicks = sum(1 for e in events if str(e).lower() in ("click", "product_clicked"))
        ctr = round(clicks / impressions, 4) if impressions > 0 else None

        return EngagementSummary(
            merchant_id=merchant_id,
            reporting_window=ReportingWindow(
                start_date=start_date,
                end_date=end_date,
                timezone=timezone_name,
            ),
            impressions=impressions,
            product_clicks=clicks,
            click_through_rate=ctr,
        )

    async def get_usage_summary(
        self,
        merchant_id: UUID,
        *,
        start_date: date,
        end_date: date,
        timezone_name: str,
    ) -> UsageCostSummary:
        start_utc, end_utc = reporting_bounds(start_date, end_date, timezone_name)
        rows = (
            await self.db.execute(
                select(MerchantTryOnUsage).where(
                    MerchantTryOnUsage.merchant_id == merchant_id,
                    MerchantTryOnUsage.occurred_at >= start_utc,
                    MerchantTryOnUsage.occurred_at < end_utc,
                )
            )
        ).scalars().all()

        if not rows:
            return UsageCostSummary(
                merchant_id=merchant_id,
                reporting_window=ReportingWindow(
                    start_date=start_date,
                    end_date=end_date,
                    timezone=timezone_name,
                ),
                usage_units=None,
                estimated_cost=None,
                invoiced_cost=None,
                currency=None,
                allocation_status="UNAVAILABLE",
            )

        units = sum((r.usage_units for r in rows), Decimal("0"))
        est = sum((r.estimated_cost for r in rows if r.estimated_cost is not None), Decimal("0"))
        inv_vals = [r.invoiced_cost for r in rows if r.invoiced_cost is not None]
        inv = sum(inv_vals, Decimal("0")) if inv_vals else None
        currencies = {r.currency for r in rows}
        currency = next(iter(currencies)) if len(currencies) == 1 else None
        is_partial = any(r.allocation_status != "ALLOCATED" for r in rows)

        return UsageCostSummary(
            merchant_id=merchant_id,
            reporting_window=ReportingWindow(
                start_date=start_date,
                end_date=end_date,
                timezone=timezone_name,
            ),
            usage_units=units,
            estimated_cost=est,
            invoiced_cost=inv,
            currency=currency,
            allocation_status="PARTIAL" if is_partial else "ALLOCATED",
        )

    async def get_overview(
        self,
        merchant_id: UUID,
        *,
        start_date: date,
        end_date: date,
        timezone_name: str,
    ) -> DashboardOverview:
        catalog = await self.get_catalog_summary(merchant_id)
        ingestion = await self.get_ingestion_summary(merchant_id)
        images = await self.get_image_summary(merchant_id)
        vto = await self.get_vto_summary(
            merchant_id,
            start_date=start_date,
            end_date=end_date,
            timezone_name=timezone_name,
        )
        engagement = await self.get_engagement_summary(
            merchant_id,
            start_date=start_date,
            end_date=end_date,
            timezone_name=timezone_name,
        )
        usage = await self.get_usage_summary(
            merchant_id,
            start_date=start_date,
            end_date=end_date,
            timezone_name=timezone_name,
        )

        failed_runs = sum(1 for r in ingestion.runs if r.status.lower() in ("failed", "rejected"))
        return DashboardOverview(
            merchant_id=merchant_id,
            reporting_window=ReportingWindow(
                start_date=start_date,
                end_date=end_date,
                timezone=timezone_name,
            ),
            total_products=catalog.total_products,
            active_products=catalog.active_products,
            ingestion_runs=ingestion.total,
            ingestion_failures=failed_runs,
            image_assets_processed=images.ready_images,
            image_assets_failed=images.failed_images,
            vto_jobs=vto.total_jobs,
            vto_successful=vto.successful_jobs,
            vto_failed=vto.failed_jobs,
            vto_pending=vto.pending_jobs,
            average_completion_seconds=vto.average_completion_seconds,
            p50_completion_seconds=vto.p50_completion_seconds,
            p95_completion_seconds=vto.p95_completion_seconds,
            product_impressions=engagement.impressions,
            product_clicks=engagement.product_clicks,
            product_ctr=engagement.click_through_rate,
            usage_units=usage.usage_units,
            estimated_cost=usage.estimated_cost,
            invoiced_cost=usage.invoiced_cost,
            currency=usage.currency,
            computed_at=datetime.now(UTC),
        )
