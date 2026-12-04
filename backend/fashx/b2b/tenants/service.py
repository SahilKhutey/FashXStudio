from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import MerchantStatus, Tenant, TenantKey, WidgetSession

from ..audit.service import MerchantAuditAction, record_merchant_audit
from .config import validate_merchant_config
from .lifecycle import validate_tenant_transition


class MerchantTenantService:
    """Tenant lifecycle, validated settings, and suspension enforcement."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_tenant(self, tenant_id: UUID) -> Tenant:
        result = await self.db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()
        if tenant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="MERCHANT_NOT_FOUND",
            )
        return tenant

    async def list_tenants(self, *, limit: int = 50, offset: int = 0) -> list[Tenant]:
        stmt = (
            select(Tenant)
            .order_by(Tenant.created_at.desc())
            .limit(max(1, min(limit, 100)))
            .offset(max(0, offset))
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def create_pending_tenant(
        self,
        *,
        slug: str,
        name: str,
        plan: str = "pilot",
        actor_id: UUID | None = None,
        request_id: str | None = None,
    ) -> Tenant:
        normalized_slug = slug.strip().lower()
        existing = (
            await self.db.execute(select(Tenant).where(Tenant.slug == normalized_slug))
        ).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="MERCHANT_SLUG_EXISTS",
            )

        tenant = Tenant(
            slug=normalized_slug,
            name=name.strip(),
            plan=plan,
            status=MerchantStatus.PENDING.value,
            config=validate_merchant_config({}),
        )
        self.db.add(tenant)
        await self.db.flush()

        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="PLATFORM_ADMIN" if actor_id else "SYSTEM",
            action=MerchantAuditAction.MERCHANT_CREATED.value,
            resource_type="tenant",
            resource_id=tenant.id,
            request_id=request_id,
            metadata={"slug": tenant.slug, "plan": tenant.plan},
        )
        return tenant

    async def approve_tenant(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        request_id: str | None = None,
    ) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        try:
            validate_tenant_transition(tenant.status, MerchantStatus.ACTIVE.value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVALID_TENANT_STATE_TRANSITION",
            ) from exc

        now = datetime.now(UTC)
        tenant.status = MerchantStatus.ACTIVE.value
        tenant.approved_at = now
        tenant.approved_by = actor_id

        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="PLATFORM_ADMIN",
            action=MerchantAuditAction.MERCHANT_APPROVED.value,
            resource_type="tenant",
            resource_id=tenant.id,
            request_id=request_id,
        )
        return tenant

    async def suspend_tenant(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        reason: str,
        request_id: str | None = None,
    ) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        try:
            validate_tenant_transition(tenant.status, MerchantStatus.SUSPENDED.value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVALID_TENANT_STATE_TRANSITION",
            ) from exc

        now = datetime.now(UTC)
        tenant.status = MerchantStatus.SUSPENDED.value
        tenant.suspended_at = now
        tenant.suspended_reason = reason.strip()

        await self.db.execute(
            update(TenantKey)
            .where(TenantKey.tenant_id == tenant.id, TenantKey.is_active.is_(True))
            .values(is_active=False, revoked_at=now)
        )
        await self.db.execute(
            update(WidgetSession)
            .where(WidgetSession.tenant_id == tenant.id, WidgetSession.status == "active")
            .values(status="revoked", revoked_at=now)
        )

        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="PLATFORM_ADMIN",
            action=MerchantAuditAction.MERCHANT_SUSPENDED.value,
            resource_type="tenant",
            resource_id=tenant.id,
            reason_code=reason.strip()[:80],
            request_id=request_id,
            metadata={"reason": reason.strip()},
        )
        return tenant

    async def reactivate_tenant(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        reason: str | None = None,
        request_id: str | None = None,
    ) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        if tenant.status == MerchantStatus.CLOSED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVALID_TENANT_STATE_TRANSITION",
            )
        try:
            validate_tenant_transition(tenant.status, MerchantStatus.ACTIVE.value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVALID_TENANT_STATE_TRANSITION",
            ) from exc

        tenant.status = MerchantStatus.ACTIVE.value
        tenant.suspended_at = None
        tenant.suspended_reason = None

        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="PLATFORM_ADMIN",
            action=MerchantAuditAction.MERCHANT_REACTIVATED.value,
            resource_type="tenant",
            resource_id=tenant.id,
            request_id=request_id,
            metadata={"reason": reason or ""},
        )
        return tenant

    async def close_tenant(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        reason: str,
        request_id: str | None = None,
    ) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        try:
            validate_tenant_transition(tenant.status, MerchantStatus.CLOSED.value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVALID_TENANT_STATE_TRANSITION",
            ) from exc

        now = datetime.now(UTC)
        tenant.status = MerchantStatus.CLOSED.value
        tenant.closed_at = now

        await self.db.execute(
            update(TenantKey)
            .where(TenantKey.tenant_id == tenant.id, TenantKey.is_active.is_(True))
            .values(is_active=False, revoked_at=now)
        )
        await self.db.execute(
            update(WidgetSession)
            .where(WidgetSession.tenant_id == tenant.id, WidgetSession.status == "active")
            .values(status="revoked", revoked_at=now)
        )

        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="PLATFORM_ADMIN",
            action=MerchantAuditAction.MERCHANT_CLOSED.value,
            resource_type="tenant",
            resource_id=tenant.id,
            reason_code=reason.strip()[:80],
            request_id=request_id,
            metadata={"reason": reason.strip()},
        )
        return tenant

    async def update_config(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        config_payload: dict[str, Any],
        request_id: str | None = None,
    ) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        try:
            validated = validate_merchant_config(config_payload)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="INVALID_MERCHANT_CONFIGURATION",
            ) from exc

        tenant.config = validated
        await record_merchant_audit(
            self.db,
            tenant_id=tenant.id,
            actor_user_id=actor_id,
            actor_type="MERCHANT_USER",
            action=MerchantAuditAction.MERCHANT_SETTINGS_UPDATED.value,
            resource_type="tenant_config",
            resource_id=tenant.id,
            request_id=request_id,
            metadata={"schema_version": validated["schema_version"]},
        )
        return tenant

    async def assert_tenant_active(self, tenant_id: UUID) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        if tenant.status != MerchantStatus.ACTIVE.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MERCHANT_SUSPENDED",
            )
        return tenant
