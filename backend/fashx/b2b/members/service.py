from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import MembershipStatus, MerchantRole, TenantMember

from ..audit.service import MerchantAuditAction, record_merchant_audit
from ..auth.permissions import ROLE_RANK, MerchantRoleName


class MembershipService:
    """Tenant-scoped membership listing, role updates, and revocation."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_members(self, *, tenant_id: UUID) -> list[TenantMember]:
        stmt = (
            select(TenantMember)
            .where(TenantMember.tenant_id == tenant_id)
            .order_by(TenantMember.created_at.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def _count_active_owners(self, tenant_id: UUID) -> int:
        stmt = select(func.count(TenantMember.id)).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.status == MembershipStatus.ACTIVE.value,
            TenantMember.role == MerchantRoleName.OWNER.value,
        )
        return int((await self.db.execute(stmt)).scalar_one() or 0)

    async def update_member_role(
        self,
        *,
        tenant_id: UUID,
        membership_id: UUID,
        new_role_name: str,
        actor_id: UUID,
        actor_role: str,
        request_id: str | None = None,
    ) -> TenantMember:
        target_role = new_role_name.strip().upper()
        if ROLE_RANK.get(target_role, 0) == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="INVALID_MERCHANT_ROLE",
            )
        if ROLE_RANK[target_role] > ROLE_RANK.get(actor_role.upper(), 0):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MERCHANT_ACCESS_DENIED",
            )

        member = (
            await self.db.execute(
                select(TenantMember).where(
                    TenantMember.id == membership_id,
                    TenantMember.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="MEMBERSHIP_NOT_FOUND",
            )

        if (
            member.role.upper() == MerchantRoleName.OWNER.value
            and target_role != MerchantRoleName.OWNER.value
        ):
            if actor_role.upper() != MerchantRoleName.OWNER.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="MERCHANT_ACCESS_DENIED",
                )
            if await self._count_active_owners(tenant_id) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="LAST_OWNER_CANNOT_BE_DEMOTED",
                )

        role_row = (
            await self.db.execute(select(MerchantRole).where(MerchantRole.name == target_role))
        ).scalar_one_or_none()
        if role_row is not None:
            member.role_id = role_row.id
        previous_role = member.role
        member.role = target_role

        await record_merchant_audit(
            self.db,
            tenant_id=tenant_id,
            actor_user_id=actor_id,
            actor_type="MERCHANT_USER",
            action=MerchantAuditAction.MEMBER_ROLE_CHANGED.value,
            resource_type="tenant_member",
            resource_id=member.id,
            request_id=request_id,
            metadata={"previous_role": previous_role, "new_role": target_role},
        )
        return member

    async def revoke_membership(
        self,
        *,
        tenant_id: UUID,
        membership_id: UUID,
        actor_id: UUID,
        actor_role: str | None = None,
        request_id: str | None = None,
    ) -> TenantMember:
        member = (
            await self.db.execute(
                select(TenantMember).where(
                    TenantMember.id == membership_id,
                    TenantMember.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="MEMBERSHIP_NOT_FOUND",
            )

        if member.role.upper() == MerchantRoleName.OWNER.value:
            if actor_role is not None and actor_role.upper() != MerchantRoleName.OWNER.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="MERCHANT_ACCESS_DENIED",
                )
            if await self._count_active_owners(tenant_id) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="LAST_OWNER_CANNOT_BE_REVOKED",
                )

        member.status = MembershipStatus.REVOKED.value
        member.revoked_at = datetime.now(UTC)
        member.revoked_by = actor_id

        await record_merchant_audit(
            self.db,
            tenant_id=tenant_id,
            actor_user_id=actor_id,
            actor_type="MERCHANT_USER",
            action=MerchantAuditAction.MEMBER_REVOKED.value,
            resource_type="tenant_member",
            resource_id=member.id,
            request_id=request_id,
        )
        return member
