from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.commerce_integration import (
    CommerceConnectionStatus,
    CommerceIntegration,
    CommerceSyncCheckpoint,
)
from fashx.commerce.shopify.client import validate_shop_domain
from fashx.commerce.shopify.config import (
    APPROVED_INITIAL_SCOPES,
    PROHIBITED_INITIAL_SCOPES,
)
from fashx.commerce.shopify.config import (
    settings as shopify_settings,
)
from fashx.core.database import get_db_session
from fashx.merchant_dashboard.dependencies import MerchantContext
from fashx.merchant_dashboard.permissions import require_merchant_permission

router = APIRouter(prefix="/merchant/commerce", tags=["Merchant Commerce"])


class ConnectShopifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_domain: str = Field(..., min_length=4, max_length=255)
    scopes: list[str] = Field(default_factory=lambda: sorted(APPROVED_INITIAL_SCOPES))


class CommerceConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    merchant_id: UUID
    provider: str
    shop_domain: str
    status: str
    granted_scopes: list[str]
    api_version: str
    last_synced_at: datetime | None = None
    last_webhook_at: datetime | None = None


class StartSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["FULL", "INCREMENTAL"] = "FULL"


class SyncCheckpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    integration_id: UUID
    sync_mode: str
    status: str
    fetched_count: int
    accepted_count: int
    rejected_count: int
    failed_count: int
    started_at: datetime


@router.get("/connections", response_model=list[CommerceConnectionResponse])
async def list_commerce_connections(
    context: MerchantContext = Depends(require_merchant_permission("integrations:view")),
    db: AsyncSession = Depends(get_db_session),
) -> list[CommerceConnectionResponse]:
    rows = (
        await db.execute(
            select(CommerceIntegration).where(
                CommerceIntegration.merchant_id == context.merchant_id
            )
        )
    ).scalars().all()
    return [CommerceConnectionResponse.model_validate(r) for r in rows]


@router.post(
    "/shopify/connect",
    response_model=CommerceConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def connect_shopify_store(
    payload: ConnectShopifyRequest,
    context: MerchantContext = Depends(require_merchant_permission("integrations:manage")),
    db: AsyncSession = Depends(get_db_session),
) -> CommerceConnectionResponse:
    try:
        normalized_domain = validate_shop_domain(payload.shop_domain)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="INVALID_SHOPIFY_DOMAIN",
        ) from exc

    requested_scopes = set(payload.scopes)
    if requested_scopes & PROHIBITED_INITIAL_SCOPES or not requested_scopes.issubset(
        APPROVED_INITIAL_SCOPES
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="PROHIBITED_SHOPIFY_SCOPES",
        )

    existing = (
        await db.execute(
            select(CommerceIntegration).where(
                CommerceIntegration.merchant_id == context.merchant_id,
                CommerceIntegration.provider == "shopify",
                CommerceIntegration.shop_domain == normalized_domain,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SHOPIFY_CONNECTION_EXISTS",
        )

    integration = CommerceIntegration(
        merchant_id=context.merchant_id,
        provider="shopify",
        shop_domain=normalized_domain,
        status=CommerceConnectionStatus.PENDING.value,
        granted_scopes=sorted(requested_scopes),
        secret_ref=f"/fashx/merchants/{context.merchant_id}/shopify-access-token",
        api_version=shopify_settings.api_version,
    )
    db.add(integration)
    await db.commit()
    await db.refresh(integration)
    return CommerceConnectionResponse.model_validate(integration)


@router.get("/shopify/status", response_model=CommerceConnectionResponse)
async def get_shopify_status(
    context: MerchantContext = Depends(require_merchant_permission("integrations:view")),
    db: AsyncSession = Depends(get_db_session),
) -> CommerceConnectionResponse:
    integration = (
        await db.execute(
            select(CommerceIntegration).where(
                CommerceIntegration.merchant_id == context.merchant_id,
                CommerceIntegration.provider == "shopify",
            )
        )
    ).scalar_one_or_none()
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SHOPIFY_CONNECTION_NOT_FOUND",
        )
    return CommerceConnectionResponse.model_validate(integration)


@router.post(
    "/shopify/sync",
    response_model=SyncCheckpointResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_shopify_sync(
    payload: StartSyncRequest,
    context: MerchantContext = Depends(require_merchant_permission("integrations:manage")),
    db: AsyncSession = Depends(get_db_session),
) -> SyncCheckpointResponse:
    integration = (
        await db.execute(
            select(CommerceIntegration).where(
                CommerceIntegration.merchant_id == context.merchant_id,
                CommerceIntegration.provider == "shopify",
                CommerceIntegration.status == CommerceConnectionStatus.ACTIVE.value,
            )
        )
    ).scalar_one_or_none()
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SHOPIFY_CONNECTION_NOT_ACTIVE",
        )

    checkpoint = CommerceSyncCheckpoint(
        integration_id=integration.id,
        merchant_id=context.merchant_id,
        sync_mode=payload.mode,
        status="QUEUED",
    )
    db.add(checkpoint)
    await db.commit()
    await db.refresh(checkpoint)
    from fashx.catalog.acquisition.automation_service import enqueue_shopify_checkpoint_sync

    enqueue_shopify_checkpoint_sync(checkpoint.id)
    return SyncCheckpointResponse.model_validate(checkpoint)


@router.delete("/shopify/connection", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_shopify_store(
    context: MerchantContext = Depends(require_merchant_permission("integrations:manage")),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    integration = (
        await db.execute(
            select(CommerceIntegration).where(
                CommerceIntegration.merchant_id == context.merchant_id,
                CommerceIntegration.provider == "shopify",
            )
        )
    ).scalar_one_or_none()
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SHOPIFY_CONNECTION_NOT_FOUND",
        )
    integration.status = CommerceConnectionStatus.DISCONNECTED.value
    await db.commit()
