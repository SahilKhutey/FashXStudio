"""B2B Storefront Widget API endpoints (/widget/v1) backed by durable DB auth and sessions."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    TenantDomain,
    TenantKey,
    WidgetSession,
)
from fashx.core.database import get_db_session
from fashx.security.errors import forbidden, unauthorized

from .audit.service import MerchantAuditAction, record_merchant_audit

router = APIRouter(prefix="/widget/v1", tags=["B2B Widget"])


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_product_id: str = Field(..., min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=64)


class CreateSessionResponse(BaseModel):
    session_token: str
    tenant_name: str
    expires_at: str
    ephemeral_guarantee: str = "Shopper data is purged automatically within 24h. DPDP Compliant."
    theme: dict[str, Any] = Field(default_factory=dict)


class SubmitTryOnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_token: str = Field(..., min_length=8)
    external_product_id: str = Field(..., min_length=1, max_length=255)
    size: str = Field(default="M", max_length=32)
    photo_base64: str = Field(..., min_length=64)


class SubmitTryOnResponse(BaseModel):
    tryon_id: str
    status: str
    result_image_url: str | None = None
    fit_recommendation: dict[str, Any] = Field(default_factory=dict)
    expires_at: str


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()


def _extract_origin_host(origin: str | None) -> str | None:
    if not origin:
        return None
    parsed = urlparse(origin.strip())
    if parsed.hostname:
        return parsed.hostname.lower().rstrip(".")
    return origin.strip().lower().split(":")[0].rstrip(".")


async def resolve_authenticated_widget_tenant(
    db: AsyncSession,
    *,
    raw_api_key: str | None,
    origin: str | None,
) -> tuple[Tenant, TenantKey]:
    """Authenticate a storefront widget via hashed API key, tenant status, and domain allowlist."""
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
        origin_host = _extract_origin_host(origin)
        allowed = {d.lower().rstrip(".") for d in verified_domains}
        if not origin_host or not any(
            origin_host == d or origin_host.endswith(f".{d}") for d in allowed
        ):
            raise forbidden("ORIGIN_NOT_AUTHORIZED")

    key_record.last_used_at = now
    return tenant, key_record


async def dispatch_widget_tryon(
    *,
    tenant_id: UUID,
    session: WidgetSession,
    payload: SubmitTryOnRequest,
) -> SubmitTryOnResponse:
    """Seam to dispatch widget VTO through the shared VTO job engine."""
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="VTO_SERVICE_UNAVAILABLE",
    )


@router.post("/session", response_model=CreateSessionResponse)
async def create_widget_session(
    request: Request,
    payload: CreateSessionRequest | None = None,
    x_fashx_key: str | None = Header(None, alias="X-FashX-Key"),
    origin: str | None = Header(None),
    db: AsyncSession = Depends(get_db_session),
) -> CreateSessionResponse:
    """Create a durable 24-hour shopper session for an authenticated merchant storefront."""
    tenant, key_record = await resolve_authenticated_widget_tenant(
        db,
        raw_api_key=x_fashx_key,
        origin=origin,
    )
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing session payload.",
        )

    session_token = f"sess_{secrets.token_urlsafe(24)}"
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=24)

    client_ip = request.client.host if request.client else "127.0.0.1"
    ip_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()[:16]

    widget_session = WidgetSession(
        tenant_id=tenant.id,
        key_id=key_record.id,
        session_token=session_token,
        shopper_ip_hash=ip_hash,
        external_product_id=payload.external_product_id,
        tryon_count=0,
        status="active",
        expires_at=expires_at,
    )
    db.add(widget_session)
    await db.flush()

    await record_merchant_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=None,
        actor_type="SYSTEM",
        action=MerchantAuditAction.WIDGET_SESSION_CREATED.value,
        resource_type="widget_session",
        resource_id=widget_session.id,
        request_id=getattr(request.state, "request_id", None),
        ip_hash=ip_hash,
        metadata={"external_product_id": payload.external_product_id},
    )
    await db.commit()

    theme = tenant.config.get("theme", {}) if isinstance(tenant.config, dict) else {}
    return CreateSessionResponse(
        session_token=session_token,
        tenant_name=tenant.name,
        expires_at=expires_at.isoformat(),
        theme=theme or {"primary_color": "#111827", "border_radius": 8},
    )


@router.post("/tryon", response_model=SubmitTryOnResponse)
async def submit_widget_tryon(
    payload: SubmitTryOnRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> SubmitTryOnResponse:
    """Validate durable widget session and route try-on through the shared VTO service."""
    if payload is None or not payload.session_token:
        raise unauthorized("Missing or unauthenticated session token.")

    row = (
        await db.execute(
            select(WidgetSession, Tenant)
            .join(Tenant, Tenant.id == WidgetSession.tenant_id)
            .where(WidgetSession.session_token == payload.session_token)
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Widget session not found or expired.",
        )

    session, tenant = row
    if tenant.status != MerchantStatus.ACTIVE.value:
        raise forbidden("MERCHANT_SUSPENDED")
    if session.status != "active" or session.revoked_at is not None:
        raise forbidden("WIDGET_SESSION_REVOKED")

    now = datetime.now(UTC)
    exp = (
        session.expires_at
        if session.expires_at.tzinfo is not None
        else session.expires_at.replace(tzinfo=UTC)
    )
    if now > exp:
        session.status = "expired"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Widget session has expired (24h ephemeral limit reached).",
        )

    if session.tryon_count >= 10:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Session try-on limit reached (max 10 generations per session).",
        )

    session.tryon_count += 1
    await db.commit()
    return await dispatch_widget_tryon(
        tenant_id=tenant.id,
        session=session,
        payload=payload,
    )


@router.get("/session/{session_token}")
async def get_widget_session(
    session_token: str,
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Retrieve durable session status for the active storefront widget."""
    row = (
        await db.execute(
            select(WidgetSession, Tenant)
            .join(Tenant, Tenant.id == WidgetSession.tenant_id)
            .where(WidgetSession.session_token == session_token)
        )
    ).first()
    if row is None:
        raise unauthorized("Session not found or invalid.")

    session, tenant = row
    if tenant.status != MerchantStatus.ACTIVE.value:
        raise forbidden("MERCHANT_SUSPENDED")

    now = datetime.now(UTC)
    exp = (
        session.expires_at
        if session.expires_at.tzinfo is not None
        else session.expires_at.replace(tzinfo=UTC)
    )
    is_expired = now > exp
    return {
        "session_token": session_token,
        "tenant_id": str(session.tenant_id),
        "external_product_id": session.external_product_id,
        "tryon_count": session.tryon_count,
        "status": "expired" if is_expired else session.status,
        "expires_at": exp.isoformat(),
    }
