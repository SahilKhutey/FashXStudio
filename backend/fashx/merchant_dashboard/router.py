from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.catalog import CatalogSource, Merchant
from database.models.merchant_dashboard import (
    DashboardMembershipStatus,
    MerchantMembership,
)
from fashx.core.database import get_db_session
from fashx.core.dependencies import get_storage
from fashx.security.deps import Principal, get_principal, parse_principal_uuid

from .dependencies import MerchantContext
from .export_service import MerchantExportService
from .permissions import require_merchant_permission
from .reporting_service import MerchantReportingService
from .schemas import (
    CatalogStatusSummary,
    DashboardOverview,
    EngagementSummary,
    ExportCreateRequest,
    ExportStatusResponse,
    ImageStatusSummary,
    IngestionSummary,
    MerchantMembershipSummary,
    SupportTicketCreate,
    SupportTicketResponse,
    UsageCostSummary,
    VtoAnalyticsSummary,
)
from .support_service import MerchantSupportService

router = APIRouter(prefix="/merchant/dashboard", tags=["Merchant Dashboard"])


@router.get("/memberships", response_model=list[MerchantMembershipSummary])
async def list_merchant_memberships(
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> list[MerchantMembershipSummary]:
    user_id = parse_principal_uuid(principal)
    rows = (
        await db.execute(
            select(MerchantMembership, Merchant)
            .join(Merchant, Merchant.id == MerchantMembership.merchant_id)
            .where(
                MerchantMembership.user_id == user_id,
                MerchantMembership.status == DashboardMembershipStatus.ACTIVE.value,
            )
            .order_by(Merchant.name.asc(), Merchant.id.asc())
        )
    ).all()
    return [
        MerchantMembershipSummary(
            merchant_id=membership.merchant_id,
            merchant_name=merchant.display_name or merchant.name,
            role=membership.role,
        )
        for membership, merchant in rows
    ]


@router.get("/overview", response_model=DashboardOverview)
async def get_dashboard_overview(
    start_date: date = Query(...),
    end_date: date = Query(...),
    timezone_name: str = Query("Asia/Kolkata", alias="timezone", max_length=64),
    context: MerchantContext = Depends(require_merchant_permission("dashboard:view")),
    db: AsyncSession = Depends(get_db_session),
) -> DashboardOverview:
    return await MerchantReportingService(db).get_overview(
        context.merchant_id,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )


@router.get("/catalog", response_model=CatalogStatusSummary)
async def get_dashboard_catalog(
    context: MerchantContext = Depends(require_merchant_permission("catalog:view")),
    db: AsyncSession = Depends(get_db_session),
) -> CatalogStatusSummary:
    return await MerchantReportingService(db).get_catalog_summary(context.merchant_id)


@router.get("/ingestion", response_model=IngestionSummary)
async def get_dashboard_ingestion(
    limit: int = Query(20, ge=1, le=100),
    context: MerchantContext = Depends(require_merchant_permission("ingestion:view")),
    db: AsyncSession = Depends(get_db_session),
) -> IngestionSummary:
    return await MerchantReportingService(db).get_ingestion_summary(
        context.merchant_id, limit=limit
    )


@router.get("/images", response_model=ImageStatusSummary)
async def get_dashboard_images(
    context: MerchantContext = Depends(require_merchant_permission("catalog:view")),
    db: AsyncSession = Depends(get_db_session),
) -> ImageStatusSummary:
    return await MerchantReportingService(db).get_image_summary(context.merchant_id)


@router.get("/vto", response_model=VtoAnalyticsSummary)
async def get_dashboard_vto(
    start_date: date = Query(...),
    end_date: date = Query(...),
    timezone_name: str = Query("Asia/Kolkata", alias="timezone", max_length=64),
    context: MerchantContext = Depends(require_merchant_permission("analytics:view")),
    db: AsyncSession = Depends(get_db_session),
) -> VtoAnalyticsSummary:
    return await MerchantReportingService(db).get_vto_summary(
        context.merchant_id,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )


@router.get("/engagement", response_model=EngagementSummary)
async def get_dashboard_engagement(
    start_date: date = Query(...),
    end_date: date = Query(...),
    timezone_name: str = Query("Asia/Kolkata", alias="timezone", max_length=64),
    context: MerchantContext = Depends(require_merchant_permission("analytics:view")),
    db: AsyncSession = Depends(get_db_session),
) -> EngagementSummary:
    return await MerchantReportingService(db).get_engagement_summary(
        context.merchant_id,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )


@router.get("/usage", response_model=UsageCostSummary)
async def get_dashboard_usage(
    start_date: date = Query(...),
    end_date: date = Query(...),
    timezone_name: str = Query("Asia/Kolkata", alias="timezone", max_length=64),
    context: MerchantContext = Depends(require_merchant_permission("usage:view")),
    db: AsyncSession = Depends(get_db_session),
) -> UsageCostSummary:
    return await MerchantReportingService(db).get_usage_summary(
        context.merchant_id,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )


@router.post(
    "/exports",
    response_model=ExportStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_dashboard_export(
    payload: ExportCreateRequest,
    context: MerchantContext = Depends(require_merchant_permission("analytics:export")),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> ExportStatusResponse:
    record = await MerchantExportService(db, storage).create_export(
        merchant_id=context.merchant_id,
        requested_by=context.user_id,
        payload=payload,
    )
    await db.commit()
    await db.refresh(record)
    return ExportStatusResponse.model_validate(record)


@router.get("/exports/{export_id}", response_model=ExportStatusResponse)
async def get_dashboard_export(
    export_id: UUID,
    context: MerchantContext = Depends(require_merchant_permission("analytics:export")),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> ExportStatusResponse:
    record = await MerchantExportService(db, storage).get_export(
        merchant_id=context.merchant_id,
        export_id=export_id,
    )
    return ExportStatusResponse.model_validate(record)


@router.get("/exports/{export_id}/download")
async def download_dashboard_export(
    export_id: UUID,
    context: MerchantContext = Depends(require_merchant_permission("analytics:export")),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> dict[str, str]:
    try:
        url = await MerchantExportService(db, storage).get_download_url(
            merchant_id=context.merchant_id,
            export_id=export_id,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_410_GONE:
            await db.commit()
        raise
    return {"download_url": url}


@router.get("/integrations")
async def get_dashboard_integrations(
    context: MerchantContext = Depends(require_merchant_permission("integrations:view")),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    sources = (
        await db.execute(
            select(CatalogSource).where(CatalogSource.merchant_id == context.merchant_id)
        )
    ).scalars().all()
    return {
        "merchant_id": str(context.merchant_id),
        "sources": [
            {
                "id": str(s.id),
                "name": s.name,
                "source_type": str(s.source_type or s.kind),
                "status": str(s.status),
            }
            for s in sources
        ],
    }


@router.post(
    "/support",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_support_ticket(
    payload: SupportTicketCreate,
    context: MerchantContext = Depends(require_merchant_permission("support:create")),
    db: AsyncSession = Depends(get_db_session),
) -> SupportTicketResponse:
    ticket = await MerchantSupportService(db).create_ticket(
        merchant_id=context.merchant_id,
        created_by=context.user_id,
        payload=payload,
    )
    await db.commit()
    await db.refresh(ticket)
    return SupportTicketResponse.model_validate(ticket)


@router.get("/support", response_model=list[SupportTicketResponse])
async def list_support_tickets(
    limit: int = Query(50, ge=1, le=200),
    context: MerchantContext = Depends(require_merchant_permission("support:create")),
    db: AsyncSession = Depends(get_db_session),
) -> list[SupportTicketResponse]:
    tickets = await MerchantSupportService(db).list_tickets(
        merchant_id=context.merchant_id,
        limit=limit,
    )
    return [SupportTicketResponse.model_validate(t) for t in tickets]
