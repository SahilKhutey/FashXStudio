"""Phase 12.1 — Closed pilot preparation readiness checks.

Verifies fail-closed governance preconditions without fabricating live merchant,
participant, or release-gate evidence.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from database.models.catalog_auth import (
    CatalogPermissionCode,
    CatalogSourceStatus,
    MerchantVerificationStatus,
)
from fashx.catalog.admin_router import router as admin_catalog_router
from fashx.catalog.authorization.evaluator import CatalogAuthorizationEvaluator
from fashx.catalog.authorization.schemas import AuthorizationContext
from fashx.catalog.operations.router import router as catalog_operations_router
from scripts.rc13.evaluate_release_gates import (
    REQUIRED_GATES,
    GateEvidence,
    GateStatus,
    MarketDecision,
    evaluate_release_gates,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PACK_DIR = REPO_ROOT / "docs" / "phase-12" / "12.1-pilot-preparation"

EXPECTED_PACK_FILES = (
    "README.md",
    "12.1.01-merchant-selection-record.md",
    "12.1.02-merchant-pilot-authorization.md",
    "12.1.03-data-and-image-permission-matrix.csv",
    "12.1.04-pilot-category-scope.md",
    "12.1.05-feed-validation-report.md",
    "12.1.06-merchant-test-environment-acceptance.md",
    "12.1.07-pilot-timeline-and-milestones.md",
    "12.1.08-success-metrics-and-measurement-plan.md",
    "12.1.09-support-and-responsibility-matrix.md",
    "12.1.10-participant-recruitment-plan.md",
    "12.1.11-participant-consent.md",
    "12.1.12-participant-quick-start-guide.md",
    "12.1.13-shopper-questionnaire.md",
    "12.1.14-merchant-questionnaire.md",
    "12.1.15-support-contact-and-ticketing.md",
    "12.1.16-incident-response-runbook.md",
    "12.1.17-pilot-release-freeze-record.md",
    "12.1.18-pilot-release-manifest.json",
)


@pytest.mark.unit
def test_phase12_1_preparation_pack_complete_and_fail_closed() -> None:
    missing = [name for name in EXPECTED_PACK_FILES if not (PACK_DIR / name).is_file()]
    assert missing == [], f"Missing Phase 12.1 artifacts: {missing}"

    manifest = json.loads((PACK_DIR / "12.1.18-pilot-release-manifest.json").read_text(encoding="utf-8"))
    assert manifest["phase"] == "12.1"
    assert manifest["status"] == "HOLD"
    assert manifest["live_pilot_authorized"] is False
    for gate in REQUIRED_GATES:
        assert manifest["release_gates"][gate] == "NOT_MEASURED"


@pytest.mark.unit
def test_phase12_1_release_gates_hold_when_unmeasured() -> None:
    evidence_map = {
        gate: GateEvidence(gate_id=gate, status=GateStatus.UNKNOWN) for gate in REQUIRED_GATES
    }
    result = evaluate_release_gates(evidence_map)
    assert result.decision == MarketDecision.HOLD
    assert result.unknown == REQUIRED_GATES


@pytest.mark.unit
@pytest.mark.parametrize(
    "operation",
    [
        CatalogPermissionCode.VTO_PROCESS.value,
        CatalogPermissionCode.IMAGE_AI_PROCESS.value,
        CatalogPermissionCode.MERCHANT_REDIRECT.value,
    ],
)
def test_phase12_1_catalog_auth_denies_without_verified_evidence(operation: str) -> None:
    source_id = uuid4()
    merchant_id = uuid4()
    source = SimpleNamespace(
        id=source_id,
        merchant_id=merchant_id,
        source_status=CatalogSourceStatus.ACTIVE.value,
    )
    merchant = SimpleNamespace(
        id=merchant_id,
        verification_status=MerchantVerificationStatus.VERIFIED.value,
    )
    ctx = AuthorizationContext(source_id=source_id, operation=operation)
    decision = CatalogAuthorizationEvaluator.evaluate(
        context=ctx,
        source=source,
        merchant=merchant,
        evidence_list=[],
        permissions_list=[],
        active_takedowns=[],
    )
    assert not decision.is_allowed
    assert decision.decision == "DENY"


@pytest.mark.unit
def test_phase12_1_emergency_takedown_and_deactivation_routes_mounted() -> None:
    admin_paths = {getattr(route, "path", "") for route in admin_catalog_router.routes}
    ops_paths = {getattr(route, "path", "") for route in catalog_operations_router.routes}
    assert "/admin/catalog/sources/{source_id}/takedown" in admin_paths
    assert "/merchant/offers/{offer_id}/deactivate" in ops_paths
    assert "/admin/sources/{source_id}/takedown" in ops_paths
