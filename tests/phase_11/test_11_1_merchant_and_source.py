from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException

from database.models.catalog import CatalogSource, Merchant
from database.models.catalog_auth import (
    CatalogAuthorizationEvidence,
    CatalogPermissionCode,
    CatalogPermissionStatus,
    CatalogSourcePermission,
    CatalogSourceStatus,
    CatalogTakedownRequest,
    EvidenceVerificationStatus,
    MerchantVerificationStatus,
    TakedownReasonCode,
    TakedownStatus,
)
from database.models.tenant import MerchantStatus
from fashx.b2b.auth.permissions import MerchantPermission, permissions_for_role
from fashx.b2b.tenants.service import MerchantTenantService
from fashx.catalog.authorization.evaluator import CatalogAuthorizationEvaluator
from fashx.catalog.authorization.schemas import AuthorizationContext
from fashx.merchant_dashboard.dependencies import resolve_merchant_context
from tests.phase_11.conftest import FakeAsyncDB, FakeResult, run_sync
from tests.phase_11.factories import make_merchant_pair


@pytest.mark.integration
@pytest.mark.security
def test_11_1_1_merchant_onboarding_rbac_and_isolation() -> None:
    """11.1.1: Merchant onboarding, approval, RBAC permissions, and tenant isolation."""
    merchant_a, merchant_b = make_merchant_pair()

    db = FakeAsyncDB(
        results=[
            FakeResult(scalar=None),
            FakeResult(scalar=None),
        ]
    )
    svc = MerchantTenantService(db)  # type: ignore[arg-type]
    tenant = run_sync(
        svc.create_pending_tenant(
            slug=merchant_a.slug,
            name=merchant_a.name,
            actor_id=merchant_a.owner_user_id,
        )
    )
    assert tenant.status == MerchantStatus.PENDING.value

    approve_db = FakeAsyncDB(results=[FakeResult(scalar=tenant)])
    approved = run_sync(
        MerchantTenantService(approve_db).approve_tenant(
            tenant_id=tenant.id,
            actor_id=uuid4(),
        )
    )
    assert approved.status == MerchantStatus.ACTIVE.value

    viewer_perms = permissions_for_role("VIEWER")
    catalog_mgr_perms = permissions_for_role("CATALOG_MANAGER")
    assert MerchantPermission.CATALOG_READ in viewer_perms
    assert MerchantPermission.SETTINGS_UPDATE not in viewer_perms
    assert MerchantPermission.CATALOG_SYNC in catalog_mgr_perms

    with pytest.raises(HTTPException) as exc:
        run_sync(
            resolve_merchant_context(
                FakeAsyncDB(results=[FakeResult(scalar=None)]),  # type: ignore[arg-type]
                user_id=merchant_a.owner_user_id,
                selected_merchant_id=merchant_b.tenant_id,
            )
        )
    assert exc.value.status_code in (401, 403)


@pytest.mark.integration
@pytest.mark.security
def test_11_1_2_source_authorization_and_vto_permission_boundary() -> None:
    """11.1.2: Active permission allowed; missing VTO_PROCESS, expired, or takedown fails closed."""
    now = datetime.now(UTC)
    source_id = uuid4()
    merchant_id = uuid4()
    evidence_id = uuid4()

    merchant = Merchant(
        id=merchant_id,
        name="Merchant A",
        verification_status=MerchantVerificationStatus.VERIFIED.value,
    )
    source = CatalogSource(
        id=source_id,
        merchant_id=merchant_id,
        slug="shopify-a",
        name="Shopify A",
        kind="shopify",
        source_status=CatalogSourceStatus.ACTIVE.value,
        source_type="SHOPIFY_API",
        access_method="OAUTH_GRAPHQL",
    )
    evidence = CatalogAuthorizationEvidence(
        id=evidence_id,
        source_id=source_id,
        evidence_type="MERCHANT_SIGNED_AGREEMENT",
        verification_status=EvidenceVerificationStatus.VERIFIED.value,
        effective_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=30),
    )
    vto_perm = CatalogSourcePermission(
        id=uuid4(),
        source_id=source_id,
        evidence_id=evidence_id,
        permission_code=CatalogPermissionCode.VTO_PROCESS.value,
        permission_status=CatalogPermissionStatus.GRANTED.value,
        effective_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=30),
    )
    read_perm = CatalogSourcePermission(
        id=uuid4(),
        source_id=source_id,
        evidence_id=evidence_id,
        permission_code=CatalogPermissionCode.PRODUCT_DATA_READ.value,
        permission_status=CatalogPermissionStatus.GRANTED.value,
        effective_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=30),
    )

    ctx_vto = AuthorizationContext(
        source_id=source_id,
        operation=CatalogPermissionCode.VTO_PROCESS.value,
        category="TOPS",
    )
    active_decision = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[read_perm, vto_perm],
        active_takedowns=[],
        now=now,
    )
    assert active_decision.decision == "ALLOW"

    data_only_decision = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[read_perm],
        active_takedowns=[],
        now=now,
    )
    assert data_only_decision.decision == "DENY"

    expired_perm = CatalogSourcePermission(
        id=uuid4(),
        source_id=source_id,
        evidence_id=evidence_id,
        permission_code=CatalogPermissionCode.VTO_PROCESS.value,
        permission_status=CatalogPermissionStatus.GRANTED.value,
        effective_at=now - timedelta(days=2),
        expires_at=now - timedelta(minutes=1),
    )
    expired_decision = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[expired_perm],
        active_takedowns=[],
        now=now,
    )
    assert expired_decision.decision == "DENY"

    takedown = CatalogTakedownRequest(
        id=uuid4(),
        source_id=source_id,
        reason_code=TakedownReasonCode.LICENSE_REVOKED.value,
        status=TakedownStatus.SUSPENDED.value,
    )
    takedown_decision = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[vto_perm],
        active_takedowns=[takedown],
        now=now,
    )
    assert takedown_decision.decision == "DENY"
