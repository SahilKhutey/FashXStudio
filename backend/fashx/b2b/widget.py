"""B2B Storefront Widget API endpoints (/widget/v1) backed by durable DB auth, uploads, and VTO."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    TenantDomain,
    TenantKey,
    TenantProduct,
    WidgetConfig,
    WidgetConfigStatus,
    WidgetSession,
)
from fashx.core.database import get_db_session
from fashx.core.dependencies import get_storage
from fashx.security.errors import forbidden, unauthorized

from .audit.service import MerchantAuditAction, record_merchant_audit
from .widget_core.analytics_service import WidgetAnalyticsService
from .widget_core.origin_service import verify_tenant_origin
from .widget_core.schemas import (
    WidgetConsentCreate,
    WidgetEventCreate,
    WidgetSessionCreate,
    WidgetSessionResponse,
    WidgetTryOnCreate,
    WidgetUploadCreate,
    WidgetUploadResponse,
)
from .widget_core.session_service import WidgetSessionService
from .widget_core.tryon_service import WidgetTryOnService
from .widget_core.upload_service import WidgetUploadService

router = APIRouter(prefix="/widget/v1", tags=["B2B Widget"])


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()


async def resolve_authenticated_widget_tenant(
    db: AsyncSession,
    *,
    raw_api_key: str | None,
    origin: str | None,
) -> tuple[Tenant, TenantKey]:
    """Authenticate a machine caller via hashed X-FashX-Key, active tenant, and verified domain."""
    if not raw_api_key or not raw_api_key.strip():
        raise unauthorized("Missing or invalid X-FashX-Key header.")

    key_hash = hash_api_key(raw_api_key)
    row = (
        await db.execute(
            select(TenantKey, Tenant)
            .join(Tenant, Tenant.id == TenantKey.tenant_id)
            .where(TenantKey.key_hash == key_hash)
        )
    ).first()
    if row is None:
        raise unauthorized("Missing or invalid X-FashX-Key header.")

    key_record, tenant = row
    now = datetime.now(UTC)

    if not key_record.is_active or key_record.revoked_at is not None:
        raise unauthorized("API key has been revoked.")

    if key_record.expires_at is not None:
        exp = (
            key_record.expires_at
            if key_record.expires_at.tzinfo is not None
            else key_record.expires_at.replace(tzinfo=UTC)
        )
        if now >= exp:
            raise unauthorized("API key has expired.")

    if tenant.status != MerchantStatus.ACTIVE.value:
        raise forbidden("MERCHANT_SUSPENDED")

    verified_domains = (
        await db.execute(
            select(TenantDomain.domain).where(
                TenantDomain.tenant_id == tenant.id,
                TenantDomain.is_verified.is_(True),
            )
        )
    ).scalars().all()
    if verified_domains and origin:
        await verify_tenant_origin(
            db,
            tenant_id=tenant.id,
            origin=origin,
            require_https=False,
        )

    key_record.last_used_at = now
    return tenant, key_record


async def get_active_widget_session(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> tuple[WidgetSession, Tenant]:
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized("WIDGET_SESSION_EXPIRED")
    raw_token = authorization[7:].strip()
    return await WidgetSessionService(db).resolve_session(raw_token)


@router.get("/config/{public_widget_id}")
async def get_public_widget_config(
    public_widget_id: str,
    origin: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Resolve public widget configuration without exposing secrets."""
    row = (
        await db.execute(
            select(WidgetConfig, Tenant)
            .join(Tenant, Tenant.id == WidgetConfig.tenant_id)
            .where(WidgetConfig.public_widget_id == public_widget_id)
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="WIDGET_NOT_CONFIGURED",
        )

    cfg, tenant = row
    if tenant.status != MerchantStatus.ACTIVE.value:
        raise forbidden("MERCHANT_SUSPENDED")
    if cfg.status != WidgetConfigStatus.ACTIVE.value:
        raise forbidden("WIDGET_DISABLED")

    if origin:
        await verify_tenant_origin(
            db,
            tenant_id=tenant.id,
            origin=origin,
            allowed_origins=cfg.allowed_origins or None,
        )

    return {
        "widget_id": cfg.public_widget_id,
        "tenant_name": tenant.name,
        "theme": cfg.theme,
        "features": cfg.features,
        "privacy_policy_url": cfg.privacy_policy_url,
        "consent_policy_version": cfg.consent_policy_version,
        "locale": cfg.locale,
    }


@router.post("/session", response_model=WidgetSessionResponse)
async def create_widget_session(
    request: Request,
    payload: WidgetSessionCreate,
    origin: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> WidgetSessionResponse:
    """Create a durable, hashed-token shopper session bound to widget config, tenant, and product."""
    row = (
        await db.execute(
            select(WidgetConfig, Tenant)
            .join(Tenant, Tenant.id == WidgetConfig.tenant_id)
            .where(WidgetConfig.public_widget_id == payload.widget_id)
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="WIDGET_NOT_CONFIGURED",
        )

    cfg, tenant = row
    if tenant.status != MerchantStatus.ACTIVE.value:
        raise forbidden("MERCHANT_SUSPENDED")
    if cfg.status != WidgetConfigStatus.ACTIVE.value:
        raise forbidden("WIDGET_DISABLED")

    normalized_origin = await verify_tenant_origin(
        db,
        tenant_id=tenant.id,
        origin=origin,
        allowed_origins=cfg.allowed_origins or None,
    )

    product = (
        await db.execute(
            select(TenantProduct).where(
                TenantProduct.tenant_id == tenant.id,
                TenantProduct.external_product_id == payload.product_id,
                TenantProduct.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PRODUCT_UNAVAILABLE",
        )

    client_ip = request.client.host if request.client else "127.0.0.1"
    ip_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()[:16]

    merchant_offer_id: UUID | None = None
    if payload.offer_id:
        try:
            merchant_offer_id = UUID(payload.offer_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="INVALID_OFFER_ID",
            ) from exc

    session, raw_token = await WidgetSessionService(db).create_session(
        tenant_id=tenant.id,
        widget_config_id=cfg.id,
        merchant_product_id=product.id,
        merchant_offer_id=merchant_offer_id,
        external_product_id=product.external_product_id,
        shopper_ip_hash=ip_hash,
        origin_domain=normalized_origin,
        consent_policy_version=cfg.consent_policy_version,
        widget_version=payload.widget_version,
    )
    await WidgetAnalyticsService(db).record_event(
        tenant_id=tenant.id,
        session_id=session.id,
        widget_config_id=cfg.id,
        event_type="WIDGET_SESSION_CREATED",
        source="server",
        context={"widget_version": payload.widget_version},
    )
    await record_merchant_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=None,
        actor_type="SYSTEM",
        action=MerchantAuditAction.WIDGET_SESSION_CREATED.value,
        resource_type="widget_session",
        resource_id=session.id,
        request_id=getattr(request.state, "request_id", None),
        ip_hash=ip_hash,
        metadata={"external_product_id": product.external_product_id},
    )
    await db.commit()

    return WidgetSessionResponse(
        session_id=session.id,
        session_token=raw_token,
        expires_at=session.expires_at,
        product={
            "product_id": product.external_product_id,
            "offer_id": payload.offer_id,
            "title": product.title,
            "category": product.category,
            "image_url": product.image_url,
            "available_variants": [],
        },
        configuration={
            "theme": cfg.theme,
            "features": cfg.features,
        },
        privacy={
            "privacy_policy_url": cfg.privacy_policy_url,
            "consent_policy_version": cfg.consent_policy_version,
        },
    )


@router.get("/session")
async def get_current_widget_session(
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
) -> dict[str, Any]:
    session, tenant = session_and_tenant
    return {
        "session_id": str(session.id),
        "tenant_id": str(tenant.id),
        "external_product_id": session.external_product_id,
        "status": session.status,
        "tryon_count": session.tryon_count,
        "expires_at": session.expires_at.isoformat(),
    }


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
async def end_widget_session(
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    session, _tenant = session_and_tenant
    await WidgetSessionService(db).revoke_session(session)
    await db.commit()


@router.get("/product")
async def get_session_product(
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    session, tenant = session_and_tenant
    product = (
        await db.execute(
            select(TenantProduct).where(
                TenantProduct.tenant_id == tenant.id,
                TenantProduct.external_product_id == session.external_product_id,
                TenantProduct.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PRODUCT_UNAVAILABLE",
        )
    return {
        "product_id": product.external_product_id,
        "title": product.title,
        "category": product.category,
        "image_url": product.image_url,
        "available_variants": [],
    }


@router.post("/consents")
async def record_widget_consent(
    payload: WidgetConsentCreate,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    session, tenant = session_and_tenant
    if not payload.granted:
        await WidgetAnalyticsService(db).record_event(
            tenant_id=tenant.id,
            session_id=session.id,
            widget_config_id=session.widget_config_id,
            event_type="WIDGET_CONSENT_DECLINED",
            source="server",
            context={"policy_version": payload.policy_version},
        )
        await db.commit()
        return {"granted": False}

    session.consent_policy_version = payload.policy_version
    session.consent_granted_at = datetime.now(UTC)
    await WidgetAnalyticsService(db).record_event(
        tenant_id=tenant.id,
        session_id=session.id,
        widget_config_id=session.widget_config_id,
        event_type="WIDGET_CONSENT_GRANTED",
        source="server",
        context={"policy_version": payload.policy_version},
    )
    await db.commit()
    return {"granted": True, "policy_version": payload.policy_version}


@router.post("/uploads", response_model=WidgetUploadResponse)
async def create_widget_upload(
    payload: WidgetUploadCreate,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> WidgetUploadResponse:
    session, _tenant = session_and_tenant
    if session.consent_granted_at is None:
        raise forbidden("CONSENT_REQUIRED")
    reservation, upload_url = await WidgetUploadService(db, storage).create_reservation(
        session=session,
        content_type=payload.content_type,
        size_bytes=payload.size_bytes,
    )
    await db.commit()
    return WidgetUploadResponse(
        upload_id=reservation.id,
        upload_url=upload_url,
        required_headers={"Content-Type": payload.content_type},
        expires_at=reservation.expires_at,
    )


@router.post("/uploads/{upload_id}/complete")
async def complete_widget_upload(
    upload_id: UUID,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> dict[str, Any]:
    session, tenant = session_and_tenant
    reservation = await WidgetUploadService(db, storage).complete_reservation(
        session=session,
        upload_id=upload_id,
    )
    await WidgetAnalyticsService(db).record_event(
        tenant_id=tenant.id,
        session_id=session.id,
        widget_config_id=session.widget_config_id,
        event_type="WIDGET_UPLOAD_COMPLETED",
        source="server",
        context={"width_px": reservation.width_px, "height_px": reservation.height_px},
    )
    await db.commit()
    return {
        "upload_id": str(reservation.id),
        "status": reservation.status,
        "width_px": reservation.width_px,
        "height_px": reservation.height_px,
    }


@router.post("/tryon")
async def submit_widget_tryon(
    payload: WidgetTryOnCreate,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> dict[str, Any]:
    session, _tenant = session_and_tenant
    await WidgetTryOnService(db, storage).validate_submission_preconditions(
        session=session,
        upload_id=payload.upload_id,
    )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="VTO_SERVICE_UNAVAILABLE",
    )


@router.get("/tryon/{job_id}")
async def get_widget_tryon_status(
    job_id: UUID,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> dict[str, Any]:
    session, _tenant = session_and_tenant
    job = await WidgetTryOnService(db, storage).get_job_for_session(
        session=session,
        job_id=job_id,
    )
    return {
        "job_id": str(job.id),
        "status": str(job.status).lower(),
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
        "retryable": str(job.status).lower() in ("failed",),
    }


@router.get("/tryon/{job_id}/result")
async def get_widget_tryon_result(
    job_id: UUID,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
    storage: Any = Depends(get_storage),
) -> dict[str, Any]:
    session, tenant = session_and_tenant
    return await WidgetTryOnService(db, storage).get_signed_result(
        session=session,
        tenant=tenant,
        job_id=job_id,
    )


@router.post("/events", status_code=status.HTTP_202_ACCEPTED)
async def record_widget_browser_event(
    payload: WidgetEventCreate,
    session_and_tenant: tuple[WidgetSession, Tenant] = Depends(get_active_widget_session),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, bool]:
    session, tenant = session_and_tenant
    await WidgetAnalyticsService(db).record_event(
        tenant_id=tenant.id,
        session_id=session.id,
        widget_config_id=session.widget_config_id,
        event_type=payload.event_type,
        source="browser",
        job_id=payload.job_id,
        context=payload.context,
    )
    await db.commit()
    return {"accepted": True}
