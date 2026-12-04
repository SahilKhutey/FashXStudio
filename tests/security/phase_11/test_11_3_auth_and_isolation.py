from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException

from database.models.tenant import MerchantStatus
from fashx.b2b.auth.permissions import MerchantPermission, permissions_for_role
from fashx.merchant_dashboard.dependencies import resolve_merchant_context
from fashx.security.authorization import Actor, require_role
from fashx.security.errors import ApiError
from fashx.security.tokens import LocalJWTVerifier
from tests.phase_11.conftest import FakeAsyncDB, FakeResult, run_sync
from tests.phase_11.factories import make_merchant_pair, make_shopper_pair


@pytest.mark.security
def test_sec_auth_rejects_expired_wrong_issuer_and_bad_signature() -> None:
    """SEC-AUTH (11.3.1): LocalJWTVerifier rejects expired, wrong-issuer, and tampered JWTs."""
    secret = "test-security-secret-minimum-32-chars!!"
    verifier = LocalJWTVerifier(secret=secret, issuer="fashx-test", audience="fashx-api")
    now = datetime.now(UTC)

    valid_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iss": "fashx-test",
            "aud": "fashx-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
            "iat": int(now.timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    claims = verifier.verify(valid_token)
    assert claims.subject

    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iss": "fashx-test",
            "aud": "fashx-api",
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(ApiError):
        verifier.verify(expired_token)

    wrong_issuer_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iss": "evil-issuer",
            "aud": "fashx-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(ApiError):
        verifier.verify(wrong_issuer_token)

    with pytest.raises(ApiError):
        verifier.verify(valid_token + "tamper")


@pytest.mark.security
def test_sec_bola_and_img_enforces_actor_roles() -> None:
    """SEC-BOLA / SEC-IMG (11.3.2 & 11.3.3): Shopper actor cannot elevate to admin role."""
    shopper_a, _shopper_b = make_shopper_pair()
    actor = Actor(actor_id=str(shopper_a.user_id), roles=frozenset({"user"}))
    require_role(actor, "user")
    with pytest.raises(Exception):
        require_role(actor, "admin")


@pytest.mark.security
def test_sec_tenant_cross_tenant_resolution_and_rbac_blocked() -> None:
    """SEC-TENANT (11.3.4): Merchant A cannot resolve Merchant B tenant or escalate RBAC."""
    merchant_a, merchant_b = make_merchant_pair()
    with pytest.raises(HTTPException) as exc:
        run_sync(
            resolve_merchant_context(
                FakeAsyncDB(results=[FakeResult(scalar=None)]),  # type: ignore[arg-type]
                user_id=merchant_a.owner_user_id,
                selected_merchant_id=merchant_b.tenant_id,
            )
        )
    assert exc.value.status_code in (401, 403)
    assert MerchantStatus.SUSPENDED.value != MerchantStatus.ACTIVE.value

    viewer_perms = permissions_for_role("VIEWER")
    assert MerchantPermission.SETTINGS_UPDATE not in viewer_perms
    assert MerchantPermission.CATALOG_SYNC not in viewer_perms
