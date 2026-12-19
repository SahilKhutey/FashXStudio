from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    MembershipStatus,
    MerchantPermissionDef,
    MerchantRole,
    MerchantRolePermission,
    MerchantStatus,
    Tenant,
    TenantMember,
)
from fashx.core.database import get_db_session
from fashx.security.deps import Principal, get_principal, parse_principal_uuid
from fashx.security.errors import forbidden, unauthorized

from .context import MerchantContext
from .permissions import MerchantPermission, permissions_for_role
from .tenant_resolver import set_database_tenant


async def load_effective_permissions(
    db: AsyncSession,
    *,
    role_id: UUID | None,
    fallback_role: str,
) -> tuple[str, frozenset[str]]:
    """Resolve role name and permission set from persisted tables, falling back to seeded defaults."""
    if role_id is not None:
        role_row = (
            await db.execute(select(MerchantRole).where(MerchantRole.id == role_id))
        ).scalar_one_or_none()
        if role_row is not None:
            perm_rows = (
                await db.execute(
                    select(MerchantPermissionDef.code)
                    .join(
                        MerchantRolePermission,
                        MerchantRolePermission.permission_id == MerchantPermissionDef.id,
                    )
                    .where(MerchantRolePermission.role_id == role_row.id)
                )
            ).scalars().all()
            if perm_rows:
                return role_row.name, frozenset(perm_rows)
            return role_row.name, permissions_for_role(role_row.name)

    normalized = fallback_role.upper()
    return normalized, permissions_for_role(normalized)


async def resolve_merchant_context(
    db: AsyncSession,
    *,
    user_id: UUID,
    tenant_id: UUID,
) -> MerchantContext:
    """Resolve and validate active membership + active tenant server-side."""
    stmt = (
        select(TenantMember, Tenant)
        .join(Tenant, Tenant.id == TenantMember.tenant_id)
        .where(
            TenantMember.user_id == user_id,
            TenantMember.tenant_id == tenant_id,
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MERCHANT_ACCESS_DENIED",
        )

    membership, tenant = row
    if membership.status != MembershipStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MEMBERSHIP_REVOKED",
        )
    if tenant.status != MerchantStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MERCHANT_SUSPENDED",
        )

    role_name, perms = await load_effective_permissions(
        db,
        role_id=membership.role_id,
        fallback_role=membership.role,
    )
    await set_database_tenant(db, tenant.id)
    return MerchantContext(
        user_id=user_id,
        tenant_id=tenant.id,
        membership_id=membership.id,
        role=role_name,
        permissions=perms,
        tenant_status=tenant.status,
        membership_status=membership.status,
    )


async def get_merchant_context(
    x_tenant_id: UUID | None = Header(default=None, alias="X-Tenant-ID"),
    tenant_id: UUID | None = Query(default=None),
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantContext:
    if not principal or not principal.user_id:
        raise unauthorized("AUTHENTICATION_REQUIRED")

    selected_tenant = x_tenant_id or tenant_id
    if selected_tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TENANT_SELECTOR_REQUIRED",
        )

    return await resolve_merchant_context(
        db,
        user_id=parse_principal_uuid(principal),
        tenant_id=selected_tenant,
    )


def require_merchant_permission(
    permission: MerchantPermission | str,
) -> Callable[[MerchantContext], Coroutine[Any, Any, MerchantContext]]:
    target = permission.value if isinstance(permission, MerchantPermission) else permission

    async def _dependency(
        context: MerchantContext = Depends(get_merchant_context),
    ) -> MerchantContext:
        if not context.allows(target):
            raise forbidden("MERCHANT_ACCESS_DENIED")
        return context

    _dependency.__name__ = f"require_merchant_{target.replace('.', '_')}"
    return _dependency


def require_platform_admin(
    principal: Principal = Depends(get_principal),
) -> Principal:
    if not principal.is_admin:
        raise forbidden("PLATFORM_ADMIN_REQUIRED")
    return principal
