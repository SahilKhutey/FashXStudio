from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    MerchantStatus,
    Tenant,
    WidgetConfig,
    WidgetConfigStatus,
    WidgetSession,
    WidgetSessionStatus,
)
from fashx.security.errors import forbidden, unauthorized


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def create_session_token() -> tuple[str, str]:
    raw_token = f"wses_{secrets.token_urlsafe(32)}"
    return raw_token, hash_token(raw_token)


class WidgetSessionService:
    """Durable, hashed-token, tenant- and product-scoped widget sessions."""

    def __init__(self, db: AsyncSession, *, lifetime_minutes: int = 30) -> None:
        self.db = db
        self.lifetime = timedelta(minutes=lifetime_minutes)

    async def create_session(
        self,
        *,
        tenant_id: UUID,
        widget_config_id: UUID | None,
        merchant_product_id: UUID | None,
        merchant_offer_id: UUID | None,
        external_product_id: str,
        shopper_ip_hash: str,
        origin_domain: str | None,
        consent_policy_version: str | None,
        widget_version: str = "2.0.0",
        key_id: UUID | None = None,
    ) -> tuple[WidgetSession, str]:
        raw_token, token_hash = create_session_token()
        now = datetime.now(UTC)
        session = WidgetSession(
            tenant_id=tenant_id,
            key_id=key_id,
            widget_config_id=widget_config_id,
            session_token=token_hash,
            token_hash=token_hash,
            shopper_ip_hash=shopper_ip_hash,
            merchant_product_id=merchant_product_id,
            merchant_offer_id=merchant_offer_id,
            external_product_id=external_product_id,
            origin_domain=origin_domain,
            consent_policy_version=consent_policy_version,
            widget_version=widget_version,
            tryon_count=0,
            status=WidgetSessionStatus.ACTIVE.value,
            last_activity_at=now,
            expires_at=now + self.lifetime,
        )
        self.db.add(session)
        await self.db.flush()
        return session, raw_token

    async def resolve_session(self, raw_token: str) -> tuple[WidgetSession, Tenant]:
        if not raw_token or not raw_token.strip():
            raise unauthorized("WIDGET_SESSION_EXPIRED")

        token_hash = hash_token(raw_token)
        row = (
            await self.db.execute(
                select(WidgetSession, Tenant)
                .join(Tenant, Tenant.id == WidgetSession.tenant_id)
                .where(
                    (WidgetSession.token_hash == token_hash)
                    | (WidgetSession.session_token == token_hash)
                )
            )
        ).first()
        if row is None:
            raise unauthorized("WIDGET_SESSION_EXPIRED")

        session, tenant = row
        if tenant.status != MerchantStatus.ACTIVE.value:
            raise forbidden("MERCHANT_SUSPENDED")

        if session.widget_config_id is not None:
            cfg = (
                await self.db.execute(
                    select(WidgetConfig).where(WidgetConfig.id == session.widget_config_id)
                )
            ).scalar_one_or_none()
            if cfg is not None and cfg.status != WidgetConfigStatus.ACTIVE.value:
                raise forbidden("WIDGET_DISABLED")

        if session.status != WidgetSessionStatus.ACTIVE.value or session.revoked_at is not None:
            raise unauthorized("WIDGET_SESSION_EXPIRED")

        now = datetime.now(UTC)
        exp = (
            session.expires_at
            if session.expires_at.tzinfo is not None
            else session.expires_at.replace(tzinfo=UTC)
        )
        if now >= exp:
            session.status = WidgetSessionStatus.EXPIRED.value
            await self.db.flush()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="WIDGET_SESSION_EXPIRED",
            )

        session.last_activity_at = now
        return session, tenant

    async def revoke_session(self, session: WidgetSession) -> None:
        now = datetime.now(UTC)
        session.status = WidgetSessionStatus.REVOKED.value
        session.revoked_at = now
