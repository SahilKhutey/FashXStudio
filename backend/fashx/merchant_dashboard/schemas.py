from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReportingWindow(BaseModel):
    start_date: date
    end_date: date
    timezone: str = "Asia/Kolkata"


class DashboardOverview(BaseModel):
    merchant_id: UUID
    reporting_window: ReportingWindow
    total_products: int
    active_products: int
    ingestion_runs: int
    ingestion_failures: int
    image_assets_processed: int | None = None
    image_assets_failed: int | None = None
    vto_jobs: int
    vto_successful: int
    vto_failed: int
    vto_pending: int
    average_completion_seconds: float | None = None
    p50_completion_seconds: float | None = None
    p95_completion_seconds: float | None = None
    product_impressions: int
    product_clicks: int
    product_ctr: float | None = None
    usage_units: Decimal | None = None
    estimated_cost: Decimal | None = None
    invoiced_cost: Decimal | None = None
    currency: str | None = None
    computed_at: datetime


class CatalogStatusSummary(BaseModel):
    merchant_id: UUID
    total_products: int
    active_products: int
    inactive_products: int
    last_updated_at: datetime | None = None


class IngestionRunItem(BaseModel):
    run_id: UUID
    source_id: UUID
    status: str
    fetched: int
    inserted: int
    updated: int
    rejected: int
    started_at: datetime
    finished_at: datetime | None = None


class IngestionSummary(BaseModel):
    merchant_id: UUID
    runs: list[IngestionRunItem]
    total: int


class ImageStatusSummary(BaseModel):
    merchant_id: UUID
    total_images: int
    ready_images: int
    failed_images: int
    pending_images: int
    blocked_images: int


class VtoAnalyticsSummary(BaseModel):
    merchant_id: UUID
    reporting_window: ReportingWindow
    total_jobs: int
    successful_jobs: int
    failed_jobs: int
    pending_jobs: int
    success_rate: float | None = None
    failure_rate: float | None = None
    average_completion_seconds: float | None = None
    p50_completion_seconds: float | None = None
    p95_completion_seconds: float | None = None


class EngagementSummary(BaseModel):
    merchant_id: UUID
    reporting_window: ReportingWindow
    impressions: int
    product_clicks: int
    click_through_rate: float | None = None


class UsageCostSummary(BaseModel):
    merchant_id: UUID
    reporting_window: ReportingWindow
    usage_units: Decimal | None = None
    estimated_cost: Decimal | None = None
    invoiced_cost: Decimal | None = None
    currency: str | None = None
    allocation_status: Literal["ALLOCATED", "PARTIAL", "UNAVAILABLE"]


class ExportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    export_type: Literal["overview", "catalog", "vto", "usage", "engagement"] = "overview"
    start_date: date
    end_date: date
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    metrics: list[str] = Field(default_factory=list)


class ExportStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    merchant_id: UUID
    export_type: str
    status: str
    row_count: int | None = None
    expires_at: datetime | None = None
    created_at: datetime


class SupportTicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal["catalog", "ingestion", "vto", "billing", "access", "other"]
    severity: Literal["low", "medium", "high", "critical"]
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=10, max_length=4000)
    source_id: UUID | None = None
    ingest_run_id: UUID | None = None
    job_reference: str | None = Field(default=None, max_length=128)


class SupportTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    merchant_id: UUID
    category: str
    severity: str
    title: str
    status: str
    created_at: datetime


class MerchantMembershipSummary(BaseModel):
    merchant_id: UUID
    merchant_name: str
    role: str
