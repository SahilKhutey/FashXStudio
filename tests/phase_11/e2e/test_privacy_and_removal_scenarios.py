from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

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
from fashx.application.erasure import ACCOUNT_TABLES, ANONYMIZE_TABLES, BIOMETRIC_TABLES
from fashx.catalog.authorization.evaluator import CatalogAuthorizationEvaluator
from fashx.catalog.authorization.schemas import AuthorizationContext
from fashx.core.settings import Settings
from fashx.main import create_app


@pytest.mark.e2e
@pytest.mark.security
def test_11_2_11_consent_withdrawal_routes_and_erasure_classification() -> None:
    """E2E-11-2-11: Consent withdrawal routes are mounted and user tables are classified."""
    app = create_app(Settings(enable_b2b=True))
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/me/consents" in paths
    assert "/api/v1/profile/{user_id}/consent/revoke" in paths
    assert "user_photos" in BIOMETRIC_TABLES
    assert "merchant_memberships" in ACCOUNT_TABLES
    assert "merchant_exports" in ANONYMIZE_TABLES


@pytest.mark.e2e
@pytest.mark.destructive
def test_11_2_12_account_deletion_destructive_gate() -> None:
    """E2E-11-2-12: Destructive account erasure runs only with explicit disposable opt-in."""
    if os.getenv("E2E_ALLOW_DESTRUCTIVE", "").strip().lower() != "true":
        pytest.skip("Destructive E2E tests are disabled (E2E_ALLOW_DESTRUCTIVE != true)")
    app = create_app(Settings(enable_b2b=True))
    assert "/api/v1/account/deletion-request" in app.openapi()["paths"]


@pytest.mark.e2e
@pytest.mark.security
def test_11_2_13_14_15_product_removal_discovery_and_vto_block() -> None:
    """E2E-11-2-13..15: Product removal / takedown blocks VTO authorization immediately."""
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
        slug="merchant-a-removal",
        name="Merchant A Removal Test",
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
    ctx_vto = AuthorizationContext(
        source_id=source_id,
        operation=CatalogPermissionCode.VTO_PROCESS.value,
        category="TOPS",
    )

    before = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[vto_perm],
        active_takedowns=[],
        now=now,
    )
    assert before.decision == "ALLOW"

    takedown = CatalogTakedownRequest(
        id=uuid4(),
        source_id=source_id,
        reason_code=TakedownReasonCode.MERCHANT_REQUEST.value,
        status=TakedownStatus.SUSPENDED.value,
    )
    after = CatalogAuthorizationEvaluator.evaluate(
        ctx_vto,
        source=source,
        merchant=merchant,
        evidence_list=[evidence],
        permissions_list=[vto_perm],
        active_takedowns=[takedown],
        now=now,
    )
    assert after.decision == "DENY"
