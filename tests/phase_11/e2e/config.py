from __future__ import annotations

import os
from dataclasses import dataclass

from tests.phase_11.config import assert_not_production_database


@dataclass(frozen=True)
class E2ESettings:
    environment: str
    api_base_url: str
    merchant_token: str
    shopper_token: str
    test_bucket: str
    live_vto_enabled: bool
    allow_destructive_tests: bool


def load_e2e_settings() -> E2ESettings:
    """Load and validate Phase 11.2 E2E settings for isolated test or staging runs."""
    environment = os.getenv("FASHX_ENV", "").strip().lower()
    if environment not in {"test", "staging"}:
        raise RuntimeError(
            "Phase 11.2 E2E tests require FASHX_ENV='test' or 'staging'"
        )

    api_base_url = os.getenv("E2E_API_BASE_URL", "").strip().rstrip("/")
    if not api_base_url:
        raise RuntimeError("E2E_API_BASE_URL is required")
    if environment == "staging" and not api_base_url.startswith("https://"):
        raise RuntimeError("Staging E2E_API_BASE_URL must use HTTPS")

    database_url = os.getenv("TEST_DATABASE_URL", "").strip()
    if database_url:
        assert_not_production_database(database_url)

    return E2ESettings(
        environment=environment,
        api_base_url=api_base_url,
        merchant_token=os.getenv("E2E_MERCHANT_TOKEN", ""),
        shopper_token=os.getenv("E2E_SHOPPER_TOKEN", ""),
        test_bucket=os.getenv("TEST_S3_BUCKET", "fashx-ci-test-bucket"),
        live_vto_enabled=(
            environment == "staging"
            and os.getenv("E2E_LIVE_VTO", "").strip().lower() == "true"
        ),
        allow_destructive_tests=(
            os.getenv("E2E_ALLOW_DESTRUCTIVE", "").strip().lower() == "true"
        ),
    )
