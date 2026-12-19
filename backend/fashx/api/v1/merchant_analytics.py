from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from fashx.analytics.merchant.contracts import (
    ProductDetailViewRequest,
    WidgetImpressionRequest,
)
from fashx.analytics.merchant.enums import MerchantEventName, MerchantEventSource
from fashx.analytics.merchant.event_writer import insert_merchant_event
from fashx.analytics.merchant.policy import make_session_pseudonym
from fashx.analytics.merchant.repository import MerchantAnalyticsRepository
from fashx.analytics.merchant.service import MerchantAnalyticsService
from fashx.b2b.auth.context import MerchantContext
from fashx.b2b.auth.dependencies import require_merchant_permission
from fashx.b2b.auth.permissions import MerchantPermission
from fashx.b2b.widget_core.session_service import WidgetSessionService
from fashx.core.database import get_db_session
from fashx.core.settings import get_settings

router = APIRouter(prefix="/merchant/analytics", tags=["Merchant Analytics"])


def _analytics_pseudonym_secret() -> bytes:
    settings = get_settings()
    if settings.auth_jwt_secret is not None:
        raw = settings.auth_jwt_secret.get_secret_value().strip()
        if raw:
            return raw.encode("utf-8")
    if settings.is_production:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ANALYTICS_PSEUDONYM_SECRET_NOT_CONFIGURED",
        )
    return b"fashx-widget-analytics"


def _validate_window(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must not precede start_date",
        )
    if (end_date - start_date).days > 90:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Synchronous reporting range cannot exceed 90 days",
        )
    start_at = datetime.combine(start_date, time.min, tzinfo=UTC)
    end_at = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=UTC)
    return start_at, end_at


@router.get("/summary")
async def get_merchant_analytics_summary(
    start_date: date = Query(...),
    end_date: date = Query(...),
    offer_id: UUID | None = Query(default=None),
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.ANALYTICS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    start_at, end_at = _validate_window(start_date, end_date)
    return await MerchantAnalyticsService(db).get_summary(
        tenant_id=context.tenant_id,
        start_at=start_at,
        end_at=end_at,
        offer_id=offer_id,
    )


@router.get("/funnel")
async def get_merchant_analytics_funnel(
    start_date: date = Query(...),
    end_date: date = Query(...),
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.ANALYTICS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    start_at, end_at = _validate_window(start_date, end_date)
    return await MerchantAnalyticsService(db).get_funnel(
        tenant_id=context.tenant_id,
        start_at=start_at,
        end_at=end_at,
    )


@router.get("/timeseries")
async def get_merchant_analytics_timeseries(
    start_date: date = Query(...),
    end_date: date = Query(...),
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.ANALYTICS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    start_at, end_at = _validate_window(start_date, end_date)
    rows = await MerchantAnalyticsRepository(db).list_daily_rollups(
        tenant_id=context.tenant_id,
        start_date=start_at,
        end_date=end_at,
    )
    return {
        "tenant_id": str(context.tenant_id),
        "days": [
            {
                "metric_date": r.metric_date.isoformat(),
                "widget_impressions": r.widget_impressions,
                "product_detail_views": r.product_detail_views,
                "tryon_started": r.tryon_started,
                "tryon_completed": r.tryon_completed,
                "tryon_failed": r.tryon_failed,
                "merchant_redirects": r.merchant_redirects,
                "product_saves": r.product_saves,
            }
            for r in rows
        ],
    }


def _require_widget_session_header(
    x_widget_session: str | None = Header(default=None, alias="X-Widget-Session"),
    authorization: str | None = Header(default=None),
) -> str | None:
    if not x_widget_session and not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Widget session token required",
        )
    return x_widget_session


@router.post("/events/impression", status_code=status.HTTP_202_ACCEPTED)
async def ingest_widget_impression(
    payload: WidgetImpressionRequest,
    widget_session_header: str | None = Depends(_require_widget_session_header),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    token = (widget_session_header or payload.widget_session_token or "").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Widget session token required",
        )
    session, tenant = await WidgetSessionService(db).resolve_session(token)
    pseudonym = make_session_pseudonym(
        _analytics_pseudonym_secret(), str(tenant.id), str(session.id)
    )
    try:
        accepted = await insert_merchant_event(
            db,
            tenant_id=tenant.id,
            event_id=payload.event_id,
            event_name=MerchantEventName.WIDGET_IMPRESSION,
            occurred_at=payload.occurred_at,
            source=MerchantEventSource.WIDGET.value,
            widget_instance_id=session.widget_config_id,
            merchant_product_id=session.merchant_product_id,
            merchant_offer_id=payload.merchant_offer_id,
            session_pseudonym=pseudonym,
            properties={
                "placement": payload.placement,
                "widget_version": payload.widget_version,
                "surface": payload.surface,
            },
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    await db.commit()
    return {"accepted": accepted}


@router.post("/events/pdp-view", status_code=status.HTTP_202_ACCEPTED)
async def ingest_pdp_view(
    payload: ProductDetailViewRequest,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MERCHANT_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    props: dict[str, Any] = {"surface": payload.surface}
    if payload.category:
        props["category"] = payload.category
    try:
        accepted = await insert_merchant_event(
            db,
            tenant_id=context.tenant_id,
            event_id=payload.event_id,
            event_name=MerchantEventName.PRODUCT_DETAIL_VIEWED,
            occurred_at=payload.occurred_at,
            source=MerchantEventSource.PRODUCT_DETAIL.value,
            merchant_offer_id=payload.merchant_offer_id,
            properties=props,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    await db.commit()
    return {"accepted": accepted}
