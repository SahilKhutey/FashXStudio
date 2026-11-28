from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.merchant_dashboard import (
    DashboardMembershipStatus,
    MerchantMembership,
)
from fashx.core.database import get_db_session
from fashx.security.deps import Principal, get_principal


@dataclass(frozen=True)
class MerchantContext:
    merchant_id: UUID
    user_id: UUID
    role: str


async def resolve_merchant_context(
    db: AsyncSession,
    *,
    user_id: UUID,
    selected_merchant_id: UUID | None = None,
) -> MerchantContext:
    """Resolve active MerchantMembership server-side; never trust client-supplied merchant_id alone."""
    if selected_merchant_id is not None:
        membership = (
            await db.execute(
                select(MerchantMembership).where(
                    MerchantMembership.merchant_id == selected_merchant_id,
                    MerchantMembership.user_id == user_id,
                    MerchantMembership.status == DashboardMembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MERCHANT_ACCESS_DENIED",
            )
        return MerchantContext(
            merchant_id=membership.merchant_id,
            user_id=user_id,
            role=membership.role,
        )

    memberships = (
        await db.execute(
            select(MerchantMembership).where(
                MerchantMembership.user_id == user_id,
                MerchantMembership.status == DashboardMembershipStatus.ACTIVE.value,
            )
        )
    ).scalars().all()
    if len(memberships) == 1:
        m = memberships[0]
        return MerchantContext(merchant_id=m.merchant_id, user_id=user_id, role=m.role)
    if len(memberships) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MERCHANT_SELECTOR_REQUIRED",
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="MERCHANT_ACCESS_DENIED",
    )


async def get_merchant_context(
    x_merchant_id: str | None = Header(default=None, alias="X-Merchant-ID"),
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantContext:
    if not principal or not principal.user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="AUTHENTICATION_REQUIRED",
        )
    try:
        user_id = UUID(principal.user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="AUTHENTICATION_REQUIRED",
        ) from exc

    selected: UUID | None = None
    if x_merchant_id:
        try:
            selected = UUID(x_merchant_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="INVALID_MERCHANT_ID",
            ) from exc

    return await resolve_merchant_context(db, user_id=user_id, selected_merchant_id=selected)
