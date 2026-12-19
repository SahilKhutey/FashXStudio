from __future__ import annotations

import csv
import io
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_dashboard import ExportStatus, MerchantExport

from .reporting_service import MerchantReportingService
from .schemas import ExportCreateRequest

logger = logging.getLogger(__name__)

EXPORTABLE_METRICS: frozenset[str] = frozenset(
    {
        "products",
        "ingestion_runs",
        "image_processing",
        "vto_jobs",
        "vto_successful",
        "vto_failed",
        "vto_latency",
        "product_impressions",
        "product_clicks",
        "product_ctr",
        "provider_usage",
        "estimated_cost",
    }
)


def safe_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection across untrusted text cells."""
    text = "" if value is None else str(value)
    stripped = text.lstrip(" \t\r\n")
    if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) or stripped.startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + text
    return text


def build_overview_csv(overview: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "schema_version",
            "merchant_id",
            "start_date",
            "end_date",
            "timezone",
            "metric",
            "value",
        ]
    )
    window = overview.get("reporting_window", {})
    base = [
        "1",
        safe_csv_cell(overview.get("merchant_id")),
        safe_csv_cell(window.get("start_date")),
        safe_csv_cell(window.get("end_date")),
        safe_csv_cell(window.get("timezone")),
    ]
    for key in (
        "total_products",
        "active_products",
        "ingestion_runs",
        "ingestion_failures",
        "image_assets_processed",
        "image_assets_failed",
        "vto_jobs",
        "vto_successful",
        "vto_failed",
        "vto_pending",
        "average_completion_seconds",
        "p50_completion_seconds",
        "p95_completion_seconds",
        "product_impressions",
        "product_clicks",
        "product_ctr",
        "usage_units",
        "estimated_cost",
        "invoiced_cost",
        "currency",
    ):
        writer.writerow([*base, key, safe_csv_cell(overview.get(key))])
    return buf.getvalue()


class MerchantExportService:
    """Tenant-scoped, formula-safe, expiring CSV export service."""

    def __init__(self, db: AsyncSession, storage: Any, *, ttl_hours: int = 24) -> None:
        self.db = db
        self.storage = storage
        self.ttl = timedelta(hours=ttl_hours)

    async def create_export(
        self,
        *,
        merchant_id: UUID,
        requested_by: UUID,
        payload: ExportCreateRequest,
    ) -> MerchantExport:
        if payload.metrics:
            invalid = set(payload.metrics) - EXPORTABLE_METRICS
            if invalid:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="INVALID_EXPORT_METRICS",
                )

        overview = await MerchantReportingService(self.db).get_overview(
            merchant_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            timezone_name=payload.timezone,
        )
        csv_text = build_overview_csv(overview.model_dump())

        export_id = uuid4()
        storage_key = f"merchant-exports/{merchant_id}/{export_id}.csv"
        self.storage.put(storage_key, csv_text.encode("utf-8"), content_type="text/csv")

        now = datetime.now(UTC)
        record = MerchantExport(
            id=export_id,
            merchant_id=merchant_id,
            requested_by=requested_by,
            export_type=payload.export_type,
            status=ExportStatus.COMPLETED.value,
            filters=payload.model_dump(mode="json"),
            storage_key=storage_key,
            row_count=len(csv_text.splitlines()) - 1,
            expires_at=now + self.ttl,
            completed_at=now,
        )
        self.db.add(record)
        try:
            await self.db.flush()
        except Exception:
            if hasattr(self.storage, "delete"):
                try:
                    self.storage.delete(storage_key)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Failed to clean up orphaned export object %s after DB error: %s",
                        storage_key,
                        cleanup_exc,
                    )
            raise
        return record

    async def get_export(self, *, merchant_id: UUID, export_id: UUID) -> MerchantExport:
        record = (
            await self.db.execute(
                select(MerchantExport).where(
                    MerchantExport.id == export_id,
                    MerchantExport.merchant_id == merchant_id,
                )
            )
        ).scalar_one_or_none()
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="EXPORT_NOT_FOUND",
            )
        return record

    async def get_download_url(
        self,
        *,
        merchant_id: UUID,
        export_id: UUID,
        signed_ttl_s: int = 300,
    ) -> str:
        record = await self.get_export(merchant_id=merchant_id, export_id=export_id)
        if not record.storage_key or record.status != ExportStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="EXPORT_NOT_READY",
            )
        now = datetime.now(UTC)
        if record.expires_at is not None:
            exp = (
                record.expires_at
                if record.expires_at.tzinfo is not None
                else record.expires_at.replace(tzinfo=UTC)
            )
            if now >= exp:
                record.status = ExportStatus.EXPIRED.value
                await self.db.flush()
                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="EXPORT_EXPIRED",
                )
        return str(self.storage.signed_get_url(record.storage_key, ttl_s=signed_ttl_s))
