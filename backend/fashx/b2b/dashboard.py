"""B2B Merchant Portal and Analytics endpoints (/merchant) scoped by MerchantContext."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import TenantProduct, TenantUsage
from fashx.core.database import get_db_session

from .auth.context import MerchantContext
from .auth.dependencies import require_merchant_permission
from .auth.permissions import MerchantPermission
from .tenants.service import MerchantTenantService

router = APIRouter(prefix="/merchant", tags=["B2B Merchant Portal"])


class MerchantProductPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_product_id: str
    title: str
    handle: str
    category: str
    image_url: str
    size_chart: dict[str, Any] | None = None

    @field_validator("image_url")
    @classmethod
    def _validate_https_image_url(cls, value: str) -> str:
        trimmed = value.strip()
        parsed = urlsplit(trimmed)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ValueError("image_url must be a valid HTTPS URL without credentials")
        return trimmed


@router.get("/dashboard")
async def get_merchant_dashboard(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.ANALYTICS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Retrieve tenant-scoped dashboard summary from persisted tenant & usage records."""
    tenant = await MerchantTenantService(db).get_tenant(context.tenant_id)
    active_products = int(
        (
            await db.execute(
                select(func.count(TenantProduct.id)).where(
                    TenantProduct.tenant_id == context.tenant_id,
                    TenantProduct.is_active.is_(True),
                )
            )
        ).scalar_one()
        or 0
    )
    usage_rows = (
        await db.execute(
            select(TenantUsage)
            .where(TenantUsage.tenant_id == context.tenant_id)
            .order_by(TenantUsage.billing_period.desc())
        )
    ).scalars().all()
    latest_usage = usage_rows[0] if usage_rows else None

    return {
        "tenant_id": str(tenant.id),
        "tenant_name": tenant.name,
        "slug": tenant.slug,
        "plan": tenant.plan,
        "status": tenant.status,
        "summary": {
            "active_products": active_products,
            "sessions_period": latest_usage.session_count if latest_usage else 0,
            "tryon_generations_period": latest_usage.tryon_count if latest_usage else 0,
            "billing_period": latest_usage.billing_period if latest_usage else None,
        },
    }


@router.get("/analytics")
async def get_merchant_analytics(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.ANALYTICS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Retrieve tenant-scoped usage metrics across billing periods."""
    usage_rows = (
        await db.execute(
            select(TenantUsage)
            .where(TenantUsage.tenant_id == context.tenant_id)
            .order_by(TenantUsage.billing_period.desc())
        )
    ).scalars().all()
    return {
        "tenant_id": str(context.tenant_id),
        "periods": [
            {
                "billing_period": row.billing_period,
                "sessions": row.session_count,
                "tryons": row.tryon_count,
                "cost_inr": row.cost_inr,
            }
            for row in usage_rows
        ],
    }


@router.post("/products")
async def sync_merchant_product(
    payload: MerchantProductPayload | None = None,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.CATALOG_PRODUCT_UPDATE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Upsert a tenant-scoped product record."""
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing product payload.",
        )

    existing = (
        await db.execute(
            select(TenantProduct).where(
                TenantProduct.tenant_id == context.tenant_id,
                TenantProduct.external_product_id == payload.external_product_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        product = TenantProduct(
            tenant_id=context.tenant_id,
            external_product_id=payload.external_product_id,
            title=payload.title,
            handle=payload.handle,
            category=payload.category,
            image_url=payload.image_url,
            size_chart=payload.size_chart,
            is_active=True,
        )
        db.add(product)
    else:
        existing.title = payload.title
        existing.handle = payload.handle
        existing.category = payload.category
        existing.image_url = payload.image_url
        existing.size_chart = payload.size_chart
        existing.is_active = True
        product = existing

    await db.commit()
    await db.refresh(product)
    return {
        "id": str(product.id),
        "tenant_id": str(product.tenant_id),
        "status": "synced",
        "external_product_id": product.external_product_id,
        "title": product.title,
        "category": product.category,
    }
