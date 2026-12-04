"""Phase 12.2 — Shopper recruitment & activation infrastructure audit tests.

Maps Phase 12.2 requirements to existing FashXStudio pilot, consent, account,
analytics, and merchant-redirect modules without fabricating participant data.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from fashx.account.router import router as account_router
from fashx.analytics.router import router as analytics_router
from fashx.api.v1.me import REQUIRED_CONSENTS, consent_ok
from fashx.commerce.shopify.redirect import RedirectDenied, validate_merchant_url
from fashx.pilot.router import hash_invite_code
from fashx.pilot.router import router as pilot_router

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = REPO_ROOT / "docs" / "phase-12" / "12.2-shopper-recruitment-activation"
OPS_DIR = REPO_ROOT / "pilot-operations"

EXPECTED_DOCS = (
    "README.md",
    "12.2.01-recruitment-strategy.md",
    "12.2.02-eligibility-criteria.md",
    "12.2.03-participant-consent.md",
    "12.2.04-participant-segmentation.md",
    "12.2.05-device-recording.md",
    "12.2.06-invitation-workflow.md",
    "12.2.07-registration-activation.md",
    "12.2.08-onboarding-tracking.md",
    "12.2.09-pilot-event-taxonomy.md",
    "12.2.10-activation-dashboard.md",
    "12.2.11-participant-support-procedure.md",
    "12.2.12-privacy-and-data-handling.md",
    "12.2.13-test-plan.md",
    "12.2.14-test-execution-report.md",
    "12.2.15-participant-funnel-report.md",
    "12.2.16-phase-12.2-acceptance-report.md",
)

EXPECTED_CSVS = (
    "participant-recruitment-register.csv",
    "participant-eligibility-register.csv",
    "participant-consent-register.csv",
    "participant-device-register.csv",
    "participant-segment-register.csv",
    "participant-invitation-register.csv",
    "participant-support-register.csv",
    "participant-funnel-report.csv",
)


@pytest.mark.unit
def test_phase12_2_docs_and_header_only_registers_exist() -> None:
    missing_docs = [name for name in EXPECTED_DOCS if not (DOC_DIR / name).is_file()]
    assert missing_docs == [], f"Missing Phase 12.2 docs: {missing_docs}"

    missing_csvs = [name for name in EXPECTED_CSVS if not (OPS_DIR / name).is_file()]
    assert missing_csvs == [], f"Missing pilot-operations CSV templates: {missing_csvs}"

    for name in EXPECTED_CSVS:
        lines = [
            line
            for line in (OPS_DIR / name).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(lines) == 1, f"{name} must remain header-only (no PII/fake rows) in git"


@pytest.mark.unit
def test_phase12_2_invite_hashing_normalizes_and_obscures_code() -> None:
    h1 = hash_invite_code("  pilot-ab12 ")
    h2 = hash_invite_code("PILOT-AB12")
    assert h1 == h2
    assert len(h1) == 64
    assert "PILOT" not in h1


@pytest.mark.unit
def test_phase12_2_required_consents_fail_closed() -> None:
    assert REQUIRED_CONSENTS == ("terms_and_privacy", "body_photo")
    incomplete = [
        SimpleNamespace(data_type="terms_and_privacy", granted=True, consent_version="2026.1")
    ]
    assert not consent_ok(incomplete, "2026.1")

    wrong_version = [
        SimpleNamespace(data_type="terms_and_privacy", granted=True, consent_version="2025.0"),
        SimpleNamespace(data_type="body_photo", granted=True, consent_version="2026.1"),
    ]
    assert not consent_ok(wrong_version, "2026.1")

    valid = [
        SimpleNamespace(data_type="terms_and_privacy", granted=True, consent_version="2026.1"),
        SimpleNamespace(data_type="body_photo", granted=True, consent_version="2026.1"),
    ]
    assert consent_ok(valid, "2026.1")


@pytest.mark.unit
def test_phase12_2_merchant_redirect_validation() -> None:
    approved = validate_merchant_url(
        "https://shop.example.com/products/shirt-1",
        approved_host="shop.example.com",
    )
    assert approved == "https://shop.example.com/products/shirt-1"

    with pytest.raises(RedirectDenied, match="HTTPS_REQUIRED"):
        validate_merchant_url("http://shop.example.com/p/1", approved_host="shop.example.com")

    with pytest.raises(RedirectDenied, match="HOST_NOT_APPROVED"):
        validate_merchant_url("https://evil.example.com/p/1", approved_host="shop.example.com")


@pytest.mark.unit
def test_phase12_2_audited_routers_expose_expected_endpoints() -> None:
    pilot_paths = {getattr(r, "path", "") for r in pilot_router.routes}
    analytics_paths = {getattr(r, "path", "") for r in analytics_router.routes}
    account_paths = {getattr(r, "path", "") for r in account_router.routes}

    assert "/pilot/join" in pilot_paths
    assert "/api/v1/analytics/session-events" in analytics_paths
    assert "/api/v1/analytics/validation" in analytics_paths
    assert "/account/provision" in account_paths
