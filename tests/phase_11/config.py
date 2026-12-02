from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse

_ALLOWED_TEST_ENVS = frozenset({"staging", "test"})
_FORBIDDEN_PROD_MARKERS = ("prod", "production", "live")


@dataclass(frozen=True)
class IntegrationTestSettings:
    """Validated configuration for Phase 11 CI (`test`) and staging (`staging`) runs."""

    environment: str
    database_url: str
    redis_url: str
    test_bucket: str
    allow_live_provider: bool


def assert_not_production_database(database_url: str) -> None:
    """Refuse destructive integration runs against anything resembling production."""
    parsed = urlparse(database_url)
    host = (parsed.hostname or "").lower()
    db_name = parsed.path.lstrip("/").lower()
    for marker in _FORBIDDEN_PROD_MARKERS:
        if marker in host or marker in db_name:
            raise RuntimeError(
                f"Refusing to run Phase 11 integration tests against production-like target: {host}/{db_name}"
            )


def load_test_settings() -> IntegrationTestSettings:
    """Load and validate isolated staging or CI integration test settings."""
    environment = os.environ.get("FASHX_ENV", "").strip().lower()
    if environment not in _ALLOWED_TEST_ENVS:
        raise RuntimeError(
            "Phase 11 integration tests require FASHX_ENV='staging' or 'test'"
        )

    database_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    redis_url = os.environ.get("TEST_REDIS_URL", "").strip()
    test_bucket = os.environ.get("TEST_S3_BUCKET", "").strip()

    if not database_url.startswith(("postgresql://", "postgresql+")):
        raise RuntimeError("A PostgreSQL TEST_DATABASE_URL is required")
    assert_not_production_database(database_url)

    if not redis_url:
        raise RuntimeError("TEST_REDIS_URL is required")
    if environment == "staging" and not test_bucket:
        raise RuntimeError("TEST_S3_BUCKET is required in staging mode")

    allow_live_provider = (
        environment == "staging"
        and os.environ.get("ALLOW_LIVE_VTO_TESTS", "").strip().lower() == "true"
    )

    return IntegrationTestSettings(
        environment=environment,
        database_url=database_url,
        redis_url=redis_url,
        test_bucket=test_bucket or "fashx-ci-test-bucket",
        allow_live_provider=allow_live_provider,
    )
