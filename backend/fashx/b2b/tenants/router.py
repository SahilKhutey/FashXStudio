from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models.tenant import TenantUsage
from fashx.core.database import get_db_session
from fashx.security.deps import Principal, get_principal, parse_principal_uuid

from ..auth.context import MerchantContext
from ..auth.dependencies import require_merchant_permission, require_platform_admin
from ..auth.permissions import MerchantPermission
from ..members.invitations import InvitationService
from ..members.service import MembershipService
from .service import MerchantTenantService

merchant_router = APIRouter(prefix="/merchant", tags=["Merchant"])
platform_router = APIRouter(prefix="/platform/merchants", tags=["Platform Merchants"])


class MerchantSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    status: str
    plan: str
    config: dict[str, Any] = Field(default_factory=dict)


class MerchantSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any]


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    user_id: UUID
    role: str
    status: str
    created_at: datetime


class InviteMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: str = Field(default="VIEWER", min_length=2, max_length=40)


class InviteMemberResponse(BaseModel):
    invitation_id: UUID
    tenant_id: UUID
    email_normalized: str
    status: str
    expires_at: datetime


class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16)
    verified_email: EmailStr


class UpdateMemberRoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(..., min_length=2, max_length=40)


class CreatePendingMerchantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str = Field(..., min_length=2, max_length=80)
    name: str = Field(..., min_length=2, max_length=200)
    plan: str = Field(default="pilot", min_length=2, max_length=40)


class TenantActionReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500)


@merchant_router.get("/me", response_model=MerchantSummaryResponse)
async def get_current_merchant(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MERCHANT_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).get_tenant(context.tenant_id)
    return MerchantSummaryResponse.model_validate(tenant)


@merchant_router.get("/settings")
async def get_merchant_settings(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.SETTINGS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    tenant = await MerchantTenantService(db).get_tenant(context.tenant_id)
    return {"tenant_id": str(tenant.id), "config": tenant.config}


@merchant_router.patch("/settings", response_model=MerchantSummaryResponse)
async def update_merchant_settings(
    payload: MerchantSettingsPatch,
    request: Request,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.SETTINGS_UPDATE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).update_config(
        tenant_id=context.tenant_id,
        actor_id=context.user_id,
        config_payload=payload.config,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)


@merchant_router.get("/members", response_model=list[MemberResponse])
async def list_merchant_members(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MEMBERS_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> list[MemberResponse]:
    members = await MembershipService(db).list_members(tenant_id=context.tenant_id)
    return [MemberResponse.model_validate(m) for m in members]


@merchant_router.post(
    "/members/invitations",
    response_model=InviteMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def invite_merchant_member(
    payload: InviteMemberRequest,
    request: Request,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MEMBERS_INVITE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> InviteMemberResponse:
    invitation, _raw_token = await InvitationService(db).create_invitation(
        tenant_id=context.tenant_id,
        email=payload.email,
        role_name=payload.role,
        invited_by=context.user_id,
        inviter_role=context.role,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    return InviteMemberResponse(
        invitation_id=invitation.id,
        tenant_id=invitation.tenant_id,
        email_normalized=invitation.email_normalized,
        status=invitation.status,
        expires_at=invitation.expires_at,
    )


@merchant_router.post("/members/invitations/accept", response_model=MemberResponse)
async def accept_merchant_invitation(
    payload: AcceptInvitationRequest,
    request: Request,
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    member = await InvitationService(db).accept_invitation(
        raw_token=payload.token,
        user_id=parse_principal_uuid(principal),
        verified_email=payload.verified_email,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(member)
    return MemberResponse.model_validate(member)


@merchant_router.patch("/members/{membership_id}/role", response_model=MemberResponse)
async def update_merchant_member_role(
    membership_id: UUID,
    payload: UpdateMemberRoleRequest,
    request: Request,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MEMBERS_UPDATE_ROLE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    member = await MembershipService(db).update_member_role(
        tenant_id=context.tenant_id,
        membership_id=membership_id,
        new_role_name=payload.role,
        actor_id=context.user_id,
        actor_role=context.role,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(member)
    return MemberResponse.model_validate(member)


@merchant_router.delete("/members/{membership_id}", response_model=MemberResponse)
async def revoke_merchant_member(
    membership_id: UUID,
    request: Request,
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.MEMBERS_REVOKE)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    member = await MembershipService(db).revoke_membership(
        tenant_id=context.tenant_id,
        membership_id=membership_id,
        actor_id=context.user_id,
        actor_role=context.role,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(member)
    return MemberResponse.model_validate(member)


@merchant_router.get("/usage")
async def get_merchant_usage(
    context: MerchantContext = Depends(
        require_merchant_permission(MerchantPermission.USAGE_READ)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    rows = (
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
                "tryon_count": row.tryon_count,
                "session_count": row.session_count,
                "cost_inr": row.cost_inr,
            }
            for row in rows
        ],
    }


@platform_router.post(
    "",
    response_model=MerchantSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def platform_create_pending_merchant(
    payload: CreatePendingMerchantRequest,
    request: Request,
    principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).create_pending_tenant(
        slug=payload.slug,
        name=payload.name,
        plan=payload.plan,
        actor_id=parse_principal_uuid(principal),
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)


@platform_router.get("", response_model=list[MerchantSummaryResponse])
async def platform_list_merchants(
    limit: int = 50,
    offset: int = 0,
    _principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[MerchantSummaryResponse]:
    tenants = await MerchantTenantService(db).list_tenants(limit=limit, offset=offset)
    return [MerchantSummaryResponse.model_validate(t) for t in tenants]


@platform_router.get("/{tenant_id}", response_model=MerchantSummaryResponse)
async def platform_get_merchant(
    tenant_id: UUID,
    _principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).get_tenant(tenant_id)
    return MerchantSummaryResponse.model_validate(tenant)


@platform_router.post("/{tenant_id}/approve", response_model=MerchantSummaryResponse)
async def platform_approve_merchant(
    tenant_id: UUID,
    request: Request,
    principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).approve_tenant(
        tenant_id=tenant_id,
        actor_id=parse_principal_uuid(principal),
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)


@platform_router.post("/{tenant_id}/suspend", response_model=MerchantSummaryResponse)
async def platform_suspend_merchant(
    tenant_id: UUID,
    payload: TenantActionReasonRequest,
    request: Request,
    principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).suspend_tenant(
        tenant_id=tenant_id,
        actor_id=parse_principal_uuid(principal),
        reason=payload.reason,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)


@platform_router.post("/{tenant_id}/reactivate", response_model=MerchantSummaryResponse)
async def platform_reactivate_merchant(
    tenant_id: UUID,
    request: Request,
    principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).reactivate_tenant(
        tenant_id=tenant_id,
        actor_id=parse_principal_uuid(principal),
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)


@platform_router.post("/{tenant_id}/close", response_model=MerchantSummaryResponse)
async def platform_close_merchant(
    tenant_id: UUID,
    payload: TenantActionReasonRequest,
    request: Request,
    principal: Principal = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
) -> MerchantSummaryResponse:
    tenant = await MerchantTenantService(db).close_tenant(
        tenant_id=tenant_id,
        actor_id=parse_principal_uuid(principal),
        reason=payload.reason,
        request_id=getattr(request.state, "request_id", None),
    )
    await db.commit()
    await db.refresh(tenant)
    return MerchantSummaryResponse.model_validate(tenant)
