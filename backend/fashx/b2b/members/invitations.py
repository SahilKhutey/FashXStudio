from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import (
    InvitationStatus,
    MembershipStatus,
    MerchantInvitation,
    MerchantRole,
    TenantMember,
)

from ..audit.service import MerchantAuditAction, record_merchant_audit
from ..auth.permissions import ROLE_RANK


def hash_invitation_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def normalize_email(email: str) -> str:
    return email.strip().lower()


class InvitationService:
    """Secure single-use merchant invitation lifecycle."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_invitation(
        self,
        *,
        tenant_id: UUID,
        email: str,
        role_name: str,
        invited_by: UUID,
        inviter_role: str | None = None,
        actor_type: str = "MERCHANT_USER",
        ttl_hours: int = 48,
        request_id: str | None = None,
    ) -> tuple[MerchantInvitation, str]:
        normalized_role = role_name.strip().upper()
        if inviter_role is not None:
            if ROLE_RANK.get(normalized_role, 0) > ROLE_RANK.get(inviter_role.upper(), 0):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="MERCHANT_ACCESS_DENIED",
                )

        role_row = (
            await self.db.execute(
                select(MerchantRole).where(MerchantRole.name == normalized_role)
            )
        ).scalar_one_or_none()
        if role_row is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="INVALID_MERCHANT_ROLE",
            )

        raw_token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        invitation = MerchantInvitation(
            tenant_id=tenant_id,
            email_normalized=normalize_email(email),
            role_id=role_row.id,
            token_hash=hash_invitation_token(raw_token),
            status=InvitationStatus.PENDING.value,
            invited_by=invited_by,
            expires_at=now + timedelta(hours=max(1, min(ttl_hours, 168))),
        )
        self.db.add(invitation)
        await self.db.flush()

        await record_merchant_audit(
            self.db,
            tenant_id=tenant_id,
            actor_user_id=invited_by,
            actor_type=actor_type,
            action=MerchantAuditAction.MEMBER_INVITED.value,
            resource_type="merchant_invitation",
            resource_id=invitation.id,
            request_id=request_id,
            metadata={"role": normalized_role},
        )
        return invitation, raw_token

    async def accept_invitation(
        self,
        *,
        raw_token: str,
        user_id: UUID,
        verified_email: str,
        request_id: str | None = None,
    ) -> TenantMember:
        token_hash = hash_invitation_token(raw_token)
        invitation = (
            await self.db.execute(
                select(MerchantInvitation).where(MerchantInvitation.token_hash == token_hash)
            )
        ).scalar_one_or_none()
        if invitation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="INVITATION_NOT_FOUND",
            )

        if invitation.status != InvitationStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVITATION_ALREADY_USED",
            )

        now = datetime.now(UTC)
        expires_at = invitation.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if now >= expires_at:
            invitation.status = InvitationStatus.EXPIRED.value
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVITATION_EXPIRED",
            )

        if normalize_email(verified_email) != invitation.email_normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="INVITATION_EMAIL_MISMATCH",
            )

        role_row = (
            await self.db.execute(
                select(MerchantRole).where(MerchantRole.id == invitation.role_id)
            )
        ).scalar_one()

        existing_member = (
            await self.db.execute(
                select(TenantMember).where(
                    TenantMember.tenant_id == invitation.tenant_id,
                    TenantMember.user_id == user_id,
                )
            )
        ).scalar_one_or_none()

        if existing_member is not None:
            existing_member.role_id = role_row.id
            existing_member.role = role_row.name
            existing_member.status = MembershipStatus.ACTIVE.value
            existing_member.revoked_at = None
            existing_member.revoked_by = None
            member = existing_member
        else:
            member = TenantMember(
                tenant_id=invitation.tenant_id,
                user_id=user_id,
                role_id=role_row.id,
                role=role_row.name,
                status=MembershipStatus.ACTIVE.value,
            )
            self.db.add(member)
            await self.db.flush()

        invitation.status = InvitationStatus.ACCEPTED.value
        invitation.accepted_by = user_id
        invitation.accepted_at = now

        await record_merchant_audit(
            self.db,
            tenant_id=invitation.tenant_id,
            actor_user_id=user_id,
            actor_type="MERCHANT_USER",
            action=MerchantAuditAction.MEMBER_INVITATION_ACCEPTED.value,
            resource_type="merchant_invitation",
            resource_id=invitation.id,
            request_id=request_id,
            metadata={"role": role_row.name},
        )
        return member

    async def revoke_invitation(
        self,
        *,
        tenant_id: UUID,
        invitation_id: UUID,
        actor_id: UUID,
        request_id: str | None = None,
    ) -> MerchantInvitation:
        invitation = (
            await self.db.execute(
                select(MerchantInvitation).where(
                    MerchantInvitation.id == invitation_id,
                    MerchantInvitation.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if invitation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="INVITATION_NOT_FOUND",
            )
        if invitation.status != InvitationStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="INVITATION_ALREADY_USED",
            )

        invitation.status = InvitationStatus.REVOKED.value
        invitation.revoked_at = datetime.now(UTC)

        await record_merchant_audit(
            self.db,
            tenant_id=tenant_id,
            actor_user_id=actor_id,
            actor_type="MERCHANT_USER",
            action=MerchantAuditAction.MEMBER_INVITATION_REVOKED.value,
            resource_type="merchant_invitation",
            resource_id=invitation.id,
            request_id=request_id,
        )
        return invitation
