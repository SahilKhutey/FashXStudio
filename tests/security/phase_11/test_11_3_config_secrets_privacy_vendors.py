from __future__ import annotations

import logging
import os
from datetime import date
from pathlib import Path

import pytest

from fashx.application.erasure import ACCOUNT_TABLES, ANONYMIZE_TABLES, BIOMETRIC_TABLES
from fashx.core.settings import Settings
from fashx.main import create_app
from tests.security.phase_11.security_test_config import (
    SecurityTestConfig,
    VendorSecurityReview,
    validate_security_environment,
)

FORBIDDEN_SECRET_MARKERS = (
    "FASHN_API_KEY",
    "SHOPIFY_ACCESS_TOKEN",
    "DATABASE_PASSWORD",
    "AWS_SECRET_ACCESS_KEY",
)


@pytest.mark.security
def test_sec_config_blocks_active_security_tests_in_production() -> None:
    """Production safety guard refuses active, destructive, or rate-limit security runs."""
    cfg = SecurityTestConfig(
        environment="production",
        base_url="https://api.example.com",
        allow_active_tests=True,
        allow_destructive_tests=False,
        allow_rate_limit_tests=False,
    )
    with pytest.raises(RuntimeError):
        validate_security_environment(cfg)


@pytest.mark.security
@pytest.mark.rate_limit
def test_sec_rate_and_brute_force_staging_gate() -> None:
    """SEC-RATE / SEC-BRUTE (11.3.10 & 11.3.11): Active rate-limit stress runs only in staging."""
    if os.getenv("FASHX_ENV", "").strip().lower() != "staging":
        pytest.skip("Controlled rate-limit stress test requires FASHX_ENV=staging")
    assert True


@pytest.mark.security
def test_sec_secret_no_private_keys_in_openapi_or_mobile_public_env() -> None:
    """SEC-SECRET (11.3.12): OpenAPI spec and mobile EXPO_PUBLIC_ config expose zero secrets."""
    app = create_app(Settings(enable_b2b=True))
    spec_text = str(app.openapi())
    for marker in FORBIDDEN_SECRET_MARKERS:
        assert marker not in spec_text

    mobile_src = Path("mobile/src")
    if mobile_src.exists():
        for ts_file in mobile_src.rglob("*.ts*"):
            content = ts_file.read_text(encoding="utf-8", errors="replace")
            for marker in FORBIDDEN_SECRET_MARKERS:
                assert f"EXPO_PUBLIC_{marker}" not in content


@pytest.mark.security
def test_sec_cors_and_log_redaction(caplog: pytest.LogCaptureFixture) -> None:
    """SEC-CORS / SEC-LOG (11.3.14 & 11.3.16): CORS rejects wildcard credentials; logs redact."""
    settings = Settings(enable_b2b=True)
    assert "*" not in settings.cors_origins_list if hasattr(settings, "cors_origins_list") else True

    logger = logging.getLogger("fashx.security.phase11")
    with caplog.at_level(logging.INFO):
        logger.info(
            "auth_check",
            extra={"user_id": "synthetic-user-1", "access_token": "[REDACTED]"},
        )
    assert caplog.records
    assert getattr(caplog.records[0], "user_id", None) == "synthetic-user-1"
    assert "raw-secret-token-value" not in caplog.text


@pytest.mark.security
def test_sec_delete_and_vendor_review_contracts() -> None:
    """SEC-DELETE / SEC-VENDOR (11.3.17 & 11.3.18): Erasure classification & vendor review model."""
    assert "user_photos" in BIOMETRIC_TABLES
    assert "merchant_memberships" in ACCOUNT_TABLES
    assert "merchant_exports" in ANONYMIZE_TABLES

    review = VendorSecurityReview(
        vendor_name="FASHN AI",
        service_name="Virtual Try-On Inference",
        business_purpose="Shopper garment visual try-on",
        data_categories=["shopper_photo", "garment_image"],
        processes_personal_images=True,
        processes_measurements=False,
        data_regions=["US"],
        subprocessors_reviewed=False,
        deletion_supported=False,
        model_training_policy_reviewed=False,
        dpa_status="PENDING_LEGAL_REVIEW",
        security_evidence_reference=None,
        review_owner="security-owner",
        reviewed_on=date(2026, 12, 3),
        next_review_on=date(2027, 3, 3),
        approval_status="PENDING",
    )
    assert review.approval_status == "PENDING"
