from __future__ import annotations

from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from starlette.requests import Request

from fashx.b2b.auth.dependencies import get_merchant_context
from fashx.b2b.tenants.router import (
    AcceptInvitationRequest,
    CreatePendingMerchantRequest,
    TenantActionReasonRequest,
    accept_merchant_invitation,
    platform_approve_merchant,
    platform_close_merchant,
    platform_create_pending_merchant,
    platform_reactivate_merchant,
    platform_suspend_merchant,
)
from fashx.catalog.operations.router import _optional_actor_uuid, get_current_merchant_id
from fashx.security.deps import Principal
from fashx.security.errors import ApiError


def _bad_principal(*roles: str) -> Principal:
    return Principal(
        user_id="non-uuid-external",
        subject="non-uuid-external",
        roles=frozenset(roles or ("user",)),
        issuer="https://idp.example.com",
    )


def _dummy_request() -> Request:
    return Request({"type": "http", "method": "POST", "path": "/", "headers": []})


@pytest.mark.asyncio
async def test_b2b_get_merchant_context_returns_401_on_malformed_user_id() -> None:
    with pytest.raises(ApiError) as exc_info:
        await get_merchant_context(
            x_tenant_id=uuid4(),
            tenant_id=None,
            principal=_bad_principal(),
            db=MagicMock(),
        )
    assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_b2b_tenant_router_returns_401_on_malformed_user_id() -> None:
    tid = uuid4()
    req = _dummy_request()
    bad_admin = _bad_principal("admin")
    for call in (
        accept_merchant_invitation(
            payload=AcceptInvitationRequest(token="tok-1234567890abcdef", verified_email="a@example.com"),
            request=req,
            principal=_bad_principal(),
            db=MagicMock(),
        ),
        platform_create_pending_merchant(
            payload=CreatePendingMerchantRequest(slug="demo-brand", name="Demo Brand"),
            request=req,
            principal=bad_admin,
            db=MagicMock(),
        ),
        platform_approve_merchant(tenant_id=tid, request=req, principal=bad_admin, db=MagicMock()),
        platform_suspend_merchant(
            tenant_id=tid,
            payload=TenantActionReasonRequest(reason="compliance review"),
            request=req,
            principal=bad_admin,
            db=MagicMock(),
        ),
        platform_reactivate_merchant(
            tenant_id=tid,
            request=req,
            principal=bad_admin,
            db=MagicMock(),
        ),
        platform_close_merchant(
            tenant_id=tid,
            payload=TenantActionReasonRequest(reason="merchant requested"),
            request=req,
            principal=bad_admin,
            db=MagicMock(),
        ),
    ):
        with pytest.raises(ApiError) as exc_info:
            await call
        assert exc_info.value.status == 401


@pytest.mark.asyncio
async def test_catalog_ops_merchant_resolution_returns_401_and_optional_actor_handles_bad_id() -> (
    None
):
    bad = _bad_principal()
    assert _optional_actor_uuid(bad) is None
    uid = uuid4()
    valid = Principal(
        user_id=str(uid),
        subject=str(uid),
        roles=frozenset({"admin"}),
        issuer="fashx-local",
    )
    assert _optional_actor_uuid(valid) == uid

    with pytest.raises(ApiError) as exc_info:
        await get_current_merchant_id(x_merchant_id=None, principal=bad, session=MagicMock())
    assert exc_info.value.status == 401

    with pytest.raises(ApiError) as exc_info:
        await get_current_merchant_id(x_merchant_id=str(uuid4()), principal=bad, session=MagicMock())
    assert exc_info.value.status == 401
